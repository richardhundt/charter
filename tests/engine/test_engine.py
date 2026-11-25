"""The engine (``spall.engine``): ``decide``, ``apply`` and ``step``.

Decided on 2026-11-25 (``docs/founding.md``, "Direction"): the state is a
seed and slots; a slot is a message's name, the keys it carries and the
values it produced; ``decide`` gives one of five outcomes; ``apply`` appends
the slot of an accepted message; ``step`` is ``apply`` after ``decide``.

Three kinds of test:

* the worked example, each outcome exactly as the specification will show it;
* the engine held to the reference rules (``spall.history``, LoST's rules on
  role histories): on every one-line run of every charter fixture, at a small
  palette, each transaction gets the outcome the reference rules give, and
  the engine's state is the line.  That this should hold is
  ``docs/theory/slot_rebuild_proofs.md`` (a hand proof); this is the run;
* each rule of the engine that the reference rules do not have: one
  enactment on a line, the form of a transaction, the form of a state.
"""

from __future__ import annotations

import json
from functools import reduce
from itertools import product
from pathlib import Path
from typing import Any

import pytest

from spall.charter import compile_charter
from spall.engine import _decide, _done, _enabled, _Rules, _value, apply, decide, done, enabled, initial_state, step
from spall.history import Block, History, Instance, blockers, enabled_candidates, is_done, is_enabled
from spall.integrity import check_key_integrity
from spall.models import Designation, Protocol
from spall.schema import normalize_value
from spall.synthetic import synthetic_value

ROOT = Path(__file__).parents[2]


def _one(source: str) -> Protocol:
    (protocol,) = compile_charter(source).values()
    return protocol


# -- the worked example -----------------------------------------------------------------------

REVIEW = _one("""protocol Review {
  roles { author: Agent; reviewer: Agent; }
  bindings { id: String @key @external; spec: String @external; r: String @key; code: String; verdict: String; }
  messages {
    author -> reviewer.Submit { in id; in spec; out r; out code; }
    reviewer -> author.Review { in id; in r; in code; out verdict; }
  }
}""")
SEED = {"id": "PR-482", "spec": "Rate-limit the upload endpoint"}


def _tx(message: str, r: str, **out: Any) -> dict[str, Any]:
    return {"message": message, "keys": {"id": "PR-482", "r": r}, "out": out}


THREE = [
    _tx("Submit", "1", code="commit 9f3c1e7"),
    _tx("Review", "1", verdict="changes: no test for bursts"),
    _tx("Submit", "2", code="commit 4b8d2a0"),
]


def _after_three() -> dict[str, Any]:
    state = initial_state(REVIEW, SEED)
    for transaction in THREE:
        result = step(REVIEW, state, transaction)
        assert result["outcome"]["outcome"] == "accepted"
        state = result["state"]
    return state


def test_the_state_is_the_seed_and_the_slots_in_the_order_accepted() -> None:
    assert initial_state(REVIEW, SEED) == {"seed": SEED, "slots": []}
    assert _after_three() == {"seed": SEED, "slots": THREE}


def test_accepted_carries_the_message_with_what_it_read_filled_in() -> None:
    state = _after_three()
    outcome = decide(REVIEW, state, _tx("Review", "2", verdict="approved"))
    assert outcome == {
        "outcome": "accepted",
        "message": {
            "message": "Review", "keys": {"id": "PR-482", "r": "2"},
            "in": {"code": "commit 4b8d2a0"}, "out": {"verdict": "approved"},
        },
    }
    after = apply(state, outcome)
    assert after["slots"] == [*THREE, _tx("Review", "2", verdict="approved")]
    assert state["slots"] == THREE                      # the state handed in is not changed


@pytest.mark.parametrize(("transaction", "outcome"), [
    (_tx("Submit", "1", code="commit 9f3c1e7"), {"outcome": "duplicate"}),
    (_tx("Review", "3", verdict="approved"),
     {"outcome": "refused", "reasons": [{"parameter": "r", "reason": "unknown"}, {"parameter": "code", "reason": "unknown"}]}),
    (_tx("Submit", "1", code="other"),
     {"outcome": "refused", "reasons": [{"parameter": "r", "reason": "already known"}, {"parameter": "code", "reason": "already known"}]}),
    (_tx("Review", "1", verdict="approved"),
     {"outcome": "refused", "reasons": [{"parameter": "verdict", "reason": "already known"}]}),
    ({"message": "Submit", "keys": {"id": "PR-1", "r": "3"}, "out": {"code": "c"}},
     {"outcome": "refused", "reasons": [{"parameter": "id", "reason": "another enactment"}]}),
    ({"message": "Submit", "keys": {"id": "PR-482", "r": "3"}, "out": {}},
     {"outcome": "malformed", "problems": ["out: a value for 'code' is required"]}),
    ({"message": "Submit", "keys": {"id": 7}, "out": {"code": 1, "x": 2}},
     {"outcome": "malformed", "problems": [
         "keys: a value for 'r' is required", "out: 'x' is not a non-key 'Submit' produces",
         "expected type 'String'; $.keys.id: 7 is not of type 'String'",
         "expected type 'String'; $.out.code: 1 is not of type 'String'",
     ]}),
    ({"message": "Merge", "keys": {}, "out": {}}, {"outcome": "malformed", "problems": ["'Merge' is not a message of the protocol"]}),
    ({"message": "Submit", "keys": {"id": "PR-482", "r": "3"}},
     {"outcome": "malformed", "problems": ["a transaction has 'out'"]}),
    ({"message": "Submit", "keys": {"id": "PR-482", "r": "3"}, "out": {"code": "c"}, "in": {"spec": "x"}, "sender": "author"},
     {"outcome": "malformed", "problems": ["a transaction has no 'in'", "a transaction has no 'sender'"]}),
    ("Submit", {"outcome": "malformed", "problems": ["a transaction is an object, not 'Submit'"]}),
], ids=[
    "exactly this again", "a round never submitted", "the same round with other code", "a second verdict",
    "another pull request", "no code", "every problem at once", "an unknown message", "a member missing",
    "members a transaction does not have", "not an object",
])
def test_every_other_outcome_leaves_the_state_as_it_is(transaction: Any, outcome: dict[str, Any]) -> None:
    state = _after_three()
    assert decide(REVIEW, state, transaction) == outcome
    assert apply(state, outcome) is state
    assert step(REVIEW, state, transaction) == {"outcome": outcome, "state": state}


def test_a_line_is_replayed_by_folding_apply_over_its_accepted_outcomes() -> None:
    """``apply`` runs no rule and needs no protocol: the outcomes recorded
    from one run rebuild its state."""
    state = initial_state(REVIEW, SEED)
    recorded = []
    for transaction in [*THREE, _tx("Review", "9", verdict="x"), _tx("Review", "2", verdict="approved"), THREE[0]]:
        result = step(REVIEW, state, transaction)
        recorded.append(result["outcome"])
        state = result["state"]
    assert [o["outcome"] for o in recorded] == ["accepted", "accepted", "accepted", "refused", "accepted", "duplicate"]
    assert reduce(apply, recorded, initial_state(REVIEW, SEED)) == state
    assert len(state["slots"]) == 4


def test_enabled_answers_what_a_role_may_send_now() -> None:
    start = initial_state(REVIEW, SEED)
    assert enabled(REVIEW, start, "author") == [
        {"message": "Submit", "keys": {"id": "PR-482"}, "in": {"spec": SEED["spec"]}, "supply": ["r", "code"]},
    ]
    assert enabled(REVIEW, start, "reviewer") == []
    state = _after_three()
    assert enabled(REVIEW, state, "reviewer") == [
        {"message": "Review", "keys": {"id": "PR-482", "r": "2"}, "in": {"code": "commit 4b8d2a0"}, "supply": ["verdict"]},
    ]
    # a new round is always open to the author: the answer is a shape to fill in
    assert enabled(REVIEW, state, "author") == enabled(REVIEW, start, "author")
    with pytest.raises(ValueError, match="'auditor' is not a role of protocol 'Review'"):
        enabled(REVIEW, state, "auditor")


def test_what_enabled_offers_is_accepted_once_filled_in() -> None:
    state = _after_three()
    [offer] = enabled(REVIEW, state, "reviewer")
    transaction = {"message": offer["message"], "keys": offer["keys"], "out": {"verdict": "approved"}}
    outcome = decide(REVIEW, state, transaction)
    assert outcome["outcome"] == "accepted" and outcome["message"]["in"] == offer["in"]


def test_done_is_a_level_that_rises_and_falls() -> None:
    """Done is about what is bound, as of a state.  Each round that is
    submitted and not yet reviewed makes it false again; the engine fires no
    event, and a consumer outside it compares one state with the next."""
    state = initial_state(REVIEW, SEED)
    levels = [done(REVIEW, state)]
    for transaction in [*THREE, _tx("Review", "2", verdict="approved"), _tx("Submit", "3", code="commit 77aa")]:
        state = step(REVIEW, state, transaction)["state"]
        levels.append(done(REVIEW, state))
    assert levels == [False, False, True, False, True, False]
    # and while it is done, the author may still open another round
    after_four = reduce(lambda st, t: step(REVIEW, st, t)["state"], [*THREE, _tx("Review", "2", verdict="approved")], initial_state(REVIEW, SEED))
    assert done(REVIEW, after_four) and enabled(REVIEW, after_four, "author")


def test_values_are_held_in_their_normal_form() -> None:
    priced = _one("""protocol Priced {
      roles { a: Agent; b: Agent; }
      bindings { id: UUID @key; amount: Decimal; }
      messages { a -> b.Quote { out id; out amount; } }
    }""")
    state = initial_state(priced, {})
    quote = {"message": "Quote", "keys": {"id": "0F3C7D9E-1B2A-4C5D-8E6F-7A8B9C0D1E2F"}, "out": {"amount": "9.990"}}
    state = step(priced, state, quote)["state"]
    assert state["slots"] == [{"message": "Quote", "keys": {"id": "0f3c7d9e-1b2a-4c5d-8e6f-7a8b9c0d1e2f"}, "out": {"amount": "9.99"}}]
    again = {"message": "Quote", "keys": {"id": "0f3c7d9e-1b2a-4c5d-8e6f-7a8b9c0d1e2f"}, "out": {"amount": 9.99}}
    assert decide(priced, state, again) == {"outcome": "duplicate"}


# -- the engine's own rules ---------------------------------------------------------------------


def test_a_conflict_is_an_enabled_message_that_would_produce_what_is_produced() -> None:
    """``ThirdProducer`` is not safe: ``c`` cannot see what ``a`` sent to
    ``b``, so its ``Y`` is enabled and would produce ``p`` again.  A protocol
    shown safe never gets here; the engine protects the line all the same."""
    third = _one("""protocol ThirdProducer {
      roles { a: Agent; b: Agent; c: Agent; }
      bindings { id: String @key @external; p: String; }
      messages { a -> b.X { in id; out p; } c -> b.Y { in id; out p; } }
    }""")
    state = step(third, initial_state(third, {"id": "I"}), {"message": "X", "keys": {"id": "I"}, "out": {"p": "one"}})["state"]
    outcome = decide(third, state, {"message": "Y", "keys": {"id": "I"}, "out": {"p": "two"}})
    assert outcome == {"outcome": "conflict", "collisions": [{"parameter": "p", "slot": {"message": "X", "keys": {"id": "I"}}}]}
    assert apply(state, outcome) is state


def test_a_line_holds_one_enactment() -> None:
    """An entry key has one value on a line.  Here ``id`` is minted by the
    opening message; a second opening with another ``id`` is another
    enactment, which belongs on another line."""
    either = _one("""protocol EitherOpens {
      roles { buyer: Agent; seller: Agent; }
      bindings { id: String @key; price: String; }
      messages { buyer -> seller.Bid { out id; out price; } seller -> buyer.Ask { out id; out price; } }
    }""")
    state = step(either, initial_state(either, {}), {"message": "Bid", "keys": {"id": "A"}, "out": {"price": "10"}})["state"]
    assert decide(either, state, {"message": "Ask", "keys": {"id": "B"}, "out": {"price": "12"}}) == {
        "outcome": "refused", "reasons": [{"parameter": "id", "reason": "another enactment"}],
    }
    # the race on one id: the seller has seen the bid, so its ask is refused, not a conflict
    assert decide(either, state, {"message": "Ask", "keys": {"id": "A"}, "out": {"price": "12"}}) == {
        "outcome": "refused",
        "reasons": [{"parameter": "id", "reason": "already known"}, {"parameter": "price", "reason": "already known"}],
    }


def test_true_and_1_are_two_values_and_1_and_1_point_0_are_one() -> None:
    keyed = _one("""protocol Keyed {
      roles { a: Agent; b: Agent; }
      bindings { id: String @key @external; k: JSON @key; v: JSON; }
      messages { a -> b.Open { in id; out k; out v; } }
    }""")
    state = initial_state(keyed, {"id": "I"})
    for k in (True, 1):
        result = step(keyed, state, {"message": "Open", "keys": {"id": "I", "k": k}, "out": {"v": k}})
        assert result["outcome"]["outcome"] == "accepted"
        state = result["state"]
    assert len(state["slots"]) == 2
    assert decide(keyed, state, {"message": "Open", "keys": {"id": "I", "k": 1.0}, "out": {"v": 1.0}}) == {"outcome": "duplicate"}
    assert decide(keyed, state, {"message": "Open", "keys": {"id": "I", "k": 1.0}, "out": {"v": True}})["outcome"] == "refused"


@pytest.mark.parametrize(("state", "sentence"), [
    ([], "the state: an object with exactly 'seed' and 'slots' is expected"),
    ({"seed": SEED}, "the state: an object with exactly 'seed' and 'slots' is expected"),
    ({"seed": {"id": "PR-482"}, "slots": []}, "the state: the seed has a value for each @external parameter and no other"),
    ({"seed": SEED, "slots": {}}, "the state: 'slots' is a list"),
    ({"seed": SEED, "slots": [{"message": "Submit", "keys": {"id": "PR-482", "r": "1"}}]},
     "the state: a slot is an object with exactly 'message', 'keys' and 'out'"),
    ({"seed": SEED, "slots": [{"message": "Merge", "keys": {}, "out": {}}]}, "the state: a slot names 'Merge'"),
    ({"seed": SEED, "slots": [{"message": "Submit", "keys": {"id": "PR-482"}, "out": {"code": "c"}}]},
     "the state: a slot of 'Submit' has a value for each key the message carries and no other"),
    ({"seed": SEED, "slots": [{"message": "Submit", "keys": {"id": "PR-482", "r": "1"}, "out": {"code": "c", "spec": "x"}}]},
     "the state: a slot of 'Submit' has a value for each non-key the message produces and no other"),
], ids=["a list", "no slots", "a seed short of a value", "slots not a list", "a slot short of a member",
        "a slot of an unknown message", "a slot short of a key", "a slot with a value it only read"])
def test_a_state_whose_form_is_wrong_is_an_error_not_an_outcome(state: Any, sentence: str) -> None:
    with pytest.raises(ValueError, match=sentence):
        decide(REVIEW, state, _tx("Submit", "1", code="c"))


def test_a_seed_is_a_value_of_its_type_for_each_external_parameter() -> None:
    with pytest.raises(ValueError, match="the seed: a value for 'spec' is required; the seed: 'r' is not an @external parameter"):
        initial_state(REVIEW, {"id": "PR-482", "r": "1"})
    with pytest.raises(ValueError, match=r"the seed: \$\.id: 7 is not of type 'String'"):
        initial_state(REVIEW, {"id": 7, "spec": "x"})


def test_a_protocol_that_breaks_key_integrity_is_an_error() -> None:
    """The state is enough for the rules only under key integrity
    (``LostHome``: ``Use`` reads ``q`` without carrying its key ``r``)."""
    lost = _one("""protocol LostHome {
      roles { a: Agent; b: Agent; }
      bindings { id: String @key @external; r: String @key; q: String; p: String; }
      messages { a -> b.Mint { in id; out r; out q; } b -> a.Use { in id; in q; out p; } }
    }""")
    with pytest.raises(ValueError, match="breaks key integrity: 'Use' mentions 'q' without its keys"):
        decide(lost, {"seed": {"id": "I"}, "slots": []}, {"message": "Mint", "keys": {"id": "I", "r": "1"}, "out": {"q": "x"}})


# -- held to the reference rules ----------------------------------------------------------------

CAP = 300
"""The most lines walked for one protocol."""
_WHY = {Block.UNSATISFIED_INPUT: "unknown", Block.UNEXPECTED_OUTPUT: "already known", Block.UNEXPECTED_NIL: "must be unknown"}


def _corpus() -> list[tuple[str, Protocol]]:
    found: list[tuple[str, Protocol]] = []
    for path in sorted([*(ROOT / "tests").rglob("*.charter"), *(ROOT / "specs").rglob("*.charter")]):
        for name, protocol in compile_charter(path.read_text()).items():
            found.append((f"{path.relative_to(ROOT)}:{name}", protocol))
    return found


CORPUS = _corpus()


def _walk(protocol: Protocol, wide: int, values: int = 1) -> tuple[int, dict[str, int]]:
    """Every one-line run of *protocol* by the reference rules, with one
    value of each entry key, *wide* values of every other key and *values*
    of each non-key, up to ``CAP`` lines.  At each line, and for each
    transaction over the palette, the engine's outcome is compared with what
    the reference rules say of the transaction's completions: the rows that
    have its message, keys and produced values, with any values for what it
    reads.  Returns the lines walked and how often each outcome was met."""
    rules = _Rules(protocol)
    keys = rules.keys
    # Values in their normal form, as they are on a line: a value is
    # normalised when it is accepted.
    domains = {
        p.name: [
            normalize_value(synthetic_value(p.datatype, p.name, i), p.datatype)
            for i in range(1 if p.name in rules.entry else wide if p.key else values)
        ]
        for p in protocol.parameters
    }
    seed = {name: domains[name][0] for name in rules.external}
    messages = {m.name: m for m in protocol.messages}
    rows: list[Instance] = []
    for m in protocol.messages:
        carried = [a.name for a in m.parameters if a.is_ is not Designation.NIL]
        for chosen in product(*(domains[name] if name not in rules.external else [seed[name]] for name in carried)):
            rows.append(Instance(m.name, dict(zip(carried, chosen, strict=True))))
    outputs = [{a.name for a in messages[t.message].parameters if a.is_ is Designation.OUT} for t in rows]

    def trimmed(t: Instance) -> dict[str, Any]:
        return {
            "message": t.message,
            "keys": {k: t.values[k] for k in rules.carried_keys[t.message]},
            "out": {p: t.values[p] for p in rules.produced[t.message]},
        }

    # A transaction, and its completions: the rows that differ only in what they read.
    groups: dict[str, tuple[dict[str, Any], list[int]]] = {}
    for index, t in enumerate(rows):
        groups.setdefault(json.dumps(trimmed(t), sort_keys=True), (trimmed(t), []))[1].append(index)

    def doubles(line: tuple[int, ...], i: int) -> bool:
        t = rows[i]
        return any(
            outputs[i] & outputs[j] and all(rows[j].values[k] == t.values[k] for k in keys.intersection(rows[j].values, t.values))
            for j in line
        )

    met = dict.fromkeys(("accepted", "duplicate", "refused", "conflict", "offers"), 0)
    seen = {frozenset[int]()}
    queue: list[tuple[int, ...]] = [()]
    while queue:
        line = queue.pop()
        on_line = [rows[i] for i in line]
        views = {
            role.name: History(tuple(t for t in on_line if role.name in (messages[t.message].sender, messages[t.message].receiver)), seed)
            for role in protocol.roles
        }
        state = {"seed": seed, "slots": [trimmed(t) for t in on_line]}
        # done, and what each role may send, as the reference rules give them
        assert _done(rules, state) is is_done(protocol, views), (protocol.name, state["slots"])
        bound = set(seed) | {k for t in on_line for k in t.values if k in keys}
        for role in protocol.roles:
            offered = sorted(json.dumps([o["message"], {**o["keys"], **o["in"]}], sort_keys=True) for o in _enabled(rules, state, role.name))
            expected = sorted(
                json.dumps([c.message, dict(c.inputs)], sort_keys=True)
                for c in enabled_candidates(protocol, views[role.name], role.name)
                # one enactment on a line: the engine does not offer to mint an entry key the line has
                if not any(k in rules.entry and k in bound for k in rules.minted[c.message])
            )
            assert offered == expected, (protocol.name, role.name, state["slots"])
            met["offers"] += len(offered)
        for transaction, completions in groups.values():
            sender = messages[transaction["message"]].sender
            outcome = _decide(rules, state, transaction)
            kind = outcome["outcome"]
            met[kind] += 1
            enabled = [i for i in completions if i not in line and is_enabled(protocol, views[sender], rows[i])]
            # at most one way to complete a transaction is enabled
            assert len(enabled) <= 1, (protocol.name, transaction)
            if any(i in line for i in completions):
                assert kind == "duplicate", (protocol.name, transaction, outcome)
            elif not enabled:
                assert kind == "refused", (protocol.name, transaction, outcome)
                # the reasons, where the state has a value for all the transaction reads and
                # the reference rules can be asked about that same completion
                read = _reads(rules, state, transaction)
                if len(read) == len(rules.read[transaction["message"]]):
                    same = Instance(transaction["message"], {**transaction["keys"], **transaction["out"], **read})
                    expected = [{"parameter": b.parameter, "reason": _WHY[b.reason]} for b in blockers(protocol, views[sender], same)]
                    assert outcome["reasons"] == expected, (protocol.name, transaction)
            elif doubles(line, enabled[0]):
                assert kind == "conflict", (protocol.name, transaction, outcome)
            else:
                [i] = enabled
                assert kind == "accepted", (protocol.name, transaction, outcome)
                assert outcome["message"]["in"] == {p: rows[i].values[p] for p in rules.read[transaction["message"]]}
                assert apply(state, outcome)["slots"] == [*state["slots"], transaction]
                longer = frozenset((*line, i))
                if longer not in seen and len(seen) < CAP:
                    seen.add(longer)
                    queue.append((*line, i))
    return len(seen), met


def _reads(rules: _Rules, state: dict[str, Any], transaction: dict[str, Any]) -> dict[str, Any]:
    """The values the state has for what *transaction* reads."""
    found = {}
    for p in rules.read[transaction["message"]]:
        has, value = _value(rules, state["seed"], state["slots"], p, transaction["keys"])
        if has:
            found[p] = value
    return found


@pytest.mark.parametrize(("where", "protocol"), CORPUS, ids=[w for w, _ in CORPUS])
def test_the_engine_gives_what_the_reference_rules_give(where: str, protocol: Protocol) -> None:
    if check_key_integrity(protocol):
        with pytest.raises(ValueError, match="breaks key integrity"):
            _Rules(protocol)
        return
    for wide in (1, 2):
        lines, met = _walk(protocol, wide)
        assert lines >= 1 and met["accepted"] >= 1, (where, wide, met)


EXAMPLES = {
    "EitherOpens": """protocol EitherOpens {
      roles { buyer: Agent; seller: Agent; }
      bindings { id: String @key; price: String; deal: String; }
      messages {
        buyer  -> seller.Bid  { out id; out price; }
        seller -> buyer.Ask   { out id; out price; }
        buyer  -> seller.Take { in id; in price; out deal; }
        seller -> buyer.Sell  { in id; in price; out deal; }
      }
    }""",
    "StopAbove": """protocol StopAbove {
      roles { a: Agent; b: Agent; }
      bindings { id: String @key; r: String @key; ask: String; bid: String; counter: String; stop: String; }
      messages {
        a -> b.Open { out id; out ask; }
        b -> a.Round { in id; out r; in ask; out bid; }
        a -> b.Counter { in id; in r; in bid; out counter; nil stop; }
        a -> b.Stop { in id; out stop; }
      }
    }""",
    "ThirdProducer": """protocol ThirdProducer {
      roles { a: Agent; b: Agent; c: Agent; }
      bindings { id: String @key @external; p: String; }
      messages { a -> b.X { in id; out p; } c -> b.Y { in id; out p; } }
    }""",
    "RoundCarrier": """protocol RoundCarrier {
      roles { a: Agent; b: Agent; c: Agent; }
      bindings { id: String @key @external; r: String @key; p: String; }
      messages {
        a -> b.Make  { in id; out p; }
        b -> c.Tag   { in id; in p; out r; }
        b -> c.Plain { in id; out r; }
        c -> a.Use   { in id; in r; in p; }
      }
    }""",
}


@pytest.mark.parametrize("name", sorted(EXAMPLES))
def test_the_engine_gives_what_the_reference_rules_give_on_the_proof_examples(name: str) -> None:
    """The protocols the proofs turn on: a race settled by mutual visibility,
    a round that reads and tests a task-level value, an unsafe protocol where
    a conflict is met, and the one that needs the message name in a slot."""
    lines, met = _walk(_one(EXAMPLES[name]), 2, values=2)
    assert lines >= 3 and met["accepted"] and met["refused"] and met["duplicate"]
    assert bool(met["conflict"]) is (name == "ThirdProducer")
