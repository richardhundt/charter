"""The engine (``flint.engine``): ``decide``, ``apply`` and ``step``.

Decided on 2026-11-25 (``docs/founding.md``, "Direction"): the record is a
seed and slots; a slot is a message's name, the keys it carries and the
values it produced; ``decide`` gives one of five outcomes; ``apply`` appends
the slot of an accepted message; ``step`` is ``apply`` after ``decide``.

Three kinds of test:

* the worked example, each outcome exactly as the specification will show it;
* the engine held to the reference rules (``flint.verifier.history``, LoST's rules on
  role histories): on every one-line run of every charter fixture, at a small
  palette, each transaction gets the outcome the reference rules give, and
  the engine's record has one slot for each message of the run.  That this should hold is
  ``docs/theory/slot_rebuild_proofs.md`` (a hand proof); this is the run;
* each rule of the engine that the reference rules do not have: one
  enactment on a line, the form of a transaction, the form of a record.
"""

from __future__ import annotations

import ast
import json
from functools import reduce
from itertools import product
from pathlib import Path
from typing import Any

import pytest

from flint.ail import CharterError, Charters
from flint.engine import Engine, InvalidSeed
from flint.engine.reading import Reading
from flint.verifier.history import Block, History, Instance, blockers, enabled_candidates, is_done, is_enabled
from flint.model.models import Adornment
from flint.model.protocol import Protocol
from flint.model.names import sorted_names
from flint.model.normal_form import normalize_value
from flint.verifier.synthetic import synthetic_value

ROOT = Path(__file__).parents[2]


def _one(source: str) -> Protocol:
    (protocol,) = Charters().compile(source).values()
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
H = REVIEW.content_hash
"""The hash by which a record, a message template and a transaction say they are of ``Review``."""


def _t(protocol: Protocol, message: str, keys: dict[str, Any], out: dict[str, Any]) -> dict[str, Any]:
    """A transaction of *protocol*."""
    return {"protocol": protocol.content_hash, "message": message, "keys": keys, "out": out}


def _slot(message: str, r: str, **out: Any) -> dict[str, Any]:
    """A slot of the record: every key the message carries, and the non-keys it produced."""
    return {"message": message, "keys": {"id": "PR-482", "r": r}, "out": out}


def _tx(message: str, r: str, **out: Any) -> dict[str, Any]:
    """A transaction: the keys the message reads, and everything it produces.
    ``Submit`` mints the round ``r``, so ``r`` is under ``out``; ``Review``
    reads it, so it is under ``keys``."""
    if message == "Submit":
        return {"protocol": H, "message": message, "keys": {"id": "PR-482"}, "out": {"r": r, **out}}
    return {"protocol": H, "message": message, "keys": {"id": "PR-482", "r": r}, "out": out}


_THREE = [
    ("Submit", "1", {"code": "commit 9f3c1e7"}),
    ("Review", "1", {"verdict": "changes: no test for bursts"}),
    ("Submit", "2", {"code": "commit 4b8d2a0"}),
]
THREE = [_tx(message, r, **out) for message, r, out in _THREE]
"""Three transactions, as they are handed in."""
SLOTS = [_slot(message, r, **out) for message, r, out in _THREE]
"""The slots they leave in the record."""


def _after_three() -> dict[str, Any]:
    record = Engine(REVIEW).initial_record(SEED)
    for transaction in THREE:
        result = Engine(REVIEW).step(record, transaction)
        assert result["outcome"]["outcome"] == "accepted"
        record = result["record"]
    return record


def test_the_record_is_the_seed_and_the_slots_in_the_order_accepted() -> None:
    assert Engine(REVIEW).initial_record(SEED) == {"protocol": H, "seed": SEED, "slots": []}
    assert _after_three() == {"protocol": H, "seed": SEED, "slots": SLOTS}


def test_a_minted_key_is_under_out_in_the_transaction_and_under_keys_in_the_slot() -> None:
    """Decided on 2026-11-25: a transaction's ``out`` is everything the
    message produces, the keys it mints included, so that an entry of
    ``enabled`` with its schema filled in is a transaction.  The record is as
    it was: a slot holds every key the message carries."""
    start = Engine(REVIEW).initial_record(SEED)
    transaction = {"protocol": H, "message": "Submit", "keys": {"id": "PR-482"}, "out": {"r": "1", "code": "commit 9f3c1e7"}}
    result = Engine(REVIEW).step(start, transaction)
    assert result["outcome"] == {
        "outcome": "accepted", "message": "Submit", "keys": {"id": "PR-482", "r": "1"},
        "in": {"spec": SEED["spec"]}, "out": {"code": "commit 9f3c1e7"},
    }
    assert result["record"]["slots"] == [{"message": "Submit", "keys": {"id": "PR-482", "r": "1"}, "out": {"code": "commit 9f3c1e7"}}]
    # the form a slot has is not a transaction: the minted key is in the wrong place
    assert Engine(REVIEW).decide(start, {"protocol": H, **result["record"]["slots"][0]}) == {
        "outcome": "malformed",
        "problems": [{"problem": "not expected", "at": ["keys", "r"]}, {"problem": "missing", "at": ["out", "r"]}],
    }


def test_accepted_carries_the_message_with_what_it_read_filled_in() -> None:
    record = _after_three()
    outcome = Engine(REVIEW).decide(record, _tx("Review", "2", verdict="approved"))
    assert outcome == {
        "outcome": "accepted", "message": "Review", "keys": {"id": "PR-482", "r": "2"},
        "in": {"code": "commit 4b8d2a0"}, "out": {"verdict": "approved"},
    }
    after = Engine.apply(record, outcome)
    assert after["slots"] == [*SLOTS, _slot("Review", "2", verdict="approved")]
    assert record["slots"] == SLOTS                      # the record handed in is not changed


@pytest.mark.parametrize(("transaction", "outcome"), [
    (_tx("Submit", "1", code="commit 9f3c1e7"), {"outcome": "duplicate"}),
    (_tx("Review", "3", verdict="approved"),
     {"outcome": "refused", "reasons": [{"parameter": "code", "reason": "unknown"}, {"parameter": "r", "reason": "unknown"}]}),
    (_tx("Submit", "1", code="other"),
     {"outcome": "refused", "reasons": [{"parameter": "code", "reason": "already known"}, {"parameter": "r", "reason": "already known"}]}),
    (_tx("Review", "1", verdict="approved"),
     {"outcome": "refused", "reasons": [{"parameter": "verdict", "reason": "already known"}]}),
    ({"protocol": H, "message": "Submit", "keys": {"id": "PR-1"}, "out": {"r": "3", "code": "c"}},
     {"outcome": "refused", "reasons": [{"parameter": "id", "reason": "another enactment"}]}),
    ({"protocol": H, "message": "Submit", "keys": {"id": "PR-482"}, "out": {"r": "3"}},
     {"outcome": "malformed", "problems": [{"problem": "missing", "at": ["out", "code"]}]}),
    ({"protocol": H, "message": "Submit", "keys": {"id": 7}, "out": {"code": 1, "x": 2}},
     {"outcome": "malformed", "problems": [
         {"problem": "missing", "at": ["out", "r"]}, {"problem": "not expected", "at": ["out", "x"]},
         {"problem": "wrong type", "at": ["keys", "id"]},
         {"problem": "wrong type", "at": ["out", "code"]},
     ]}),
    ({"protocol": H, "message": "Review", "keys": {"id": "PR-482"}, "out": {"r": "1", "verdict": "approved"}},
     {"outcome": "malformed", "problems": [{"problem": "missing", "at": ["keys", "r"]}, {"problem": "not expected", "at": ["out", "r"]}]}),
    ({"protocol": H, "message": "Merge", "keys": {}, "out": {}}, {"outcome": "malformed", "problems": [{"problem": "unknown message", "at": ["message"]}]}),
    ({"protocol": H, "message": "Submit", "keys": {"id": "PR-482"}},
     {"outcome": "malformed", "problems": [{"problem": "missing", "at": ["out"]}]}),
    ({"protocol": H, "message": "Submit", "keys": {"id": "PR-482"}, "out": {"r": "3", "code": "c"}, "in": {"spec": "x"}, "sender": "author"},
     {"outcome": "malformed", "problems": [{"problem": "not expected", "at": ["in"]}, {"problem": "not expected", "at": ["sender"]}]}),
    ("Submit", {"outcome": "malformed", "problems": [{"problem": "wrong type", "at": []}]}),
], ids=[
    "exactly this again", "a round never submitted", "the same round with other code", "a second verdict",
    "another pull request", "no code", "every problem at once", "a key read put under out", "an unknown message",
    "a member missing",
    "members a transaction does not have", "not an object",
])
def test_every_other_outcome_leaves_the_record_as_it_is(transaction: Any, outcome: dict[str, Any]) -> None:
    record = _after_three()
    assert Engine(REVIEW).decide(record, transaction) == outcome
    assert Engine.apply(record, outcome) is record
    assert Engine(REVIEW).step(record, transaction) == {"outcome": outcome, "record": record}


def test_a_line_is_replayed_by_folding_apply_over_its_accepted_outcomes() -> None:
    """``apply`` runs no rule and needs no protocol: the outcomes recorded
    from one run rebuild its record."""
    record = Engine(REVIEW).initial_record(SEED)
    recorded = []
    for transaction in [*THREE, _tx("Review", "9", verdict="x"), _tx("Review", "2", verdict="approved"), THREE[0]]:
        result = Engine(REVIEW).step(record, transaction)
        recorded.append(result["outcome"])
        record = result["record"]
    assert [o["outcome"] for o in recorded] == ["accepted", "accepted", "accepted", "refused", "accepted", "duplicate"]
    assert reduce(Engine.apply, recorded, Engine(REVIEW).initial_record(SEED)) == record
    assert len(record["slots"]) == 4


def test_enabled_answers_what_a_role_may_send_now() -> None:
    start = Engine(REVIEW).initial_record(SEED)
    assert Engine(REVIEW).enabled(start, "author") == [
        {"protocol": H, "message": "Submit", "keys": {"id": "PR-482"}, "in": {"spec": SEED["spec"]}, "supply": ["code", "r"]},
    ]
    assert Engine(REVIEW).enabled(start, "reviewer") == []
    record = _after_three()
    assert Engine(REVIEW).enabled(record, "reviewer") == [
        {"protocol": H, "message": "Review", "keys": {"id": "PR-482", "r": "2"}, "in": {"code": "commit 4b8d2a0"},
         "supply": ["verdict"]},
    ]
    # a new round is always open to the author: the answer is a shape to fill in
    assert Engine(REVIEW).enabled(record, "author") == Engine(REVIEW).enabled(start, "author")
    with pytest.raises(ValueError, match="'auditor' is not a role of protocol 'Review'"):
        Engine(REVIEW).enabled(record, "auditor")


def test_a_message_template_filled_in_is_a_transaction() -> None:
    """Decided on 2026-11-25: what ``enabled`` returns is a list of message
    templates, and ``fill`` makes a transaction of one: the template's
    protocol, message and keys as they are, and the supplied values as
    ``out``.  The code that fills a role writes values and no structure."""
    start = Engine(REVIEW).initial_record(SEED)
    [template] = Engine(REVIEW).enabled(start, "author")
    assert template["supply"] == ["code", "r"]          # the code it produces and the round it mints, by name
    transaction = Engine.fill(template, {"r": "1", "code": "commit 9f3c1e7"})
    assert transaction == {
        "protocol": H, "message": "Submit", "keys": {"id": "PR-482"}, "out": {"r": "1", "code": "commit 9f3c1e7"},
    }
    assert Engine(REVIEW).decide(start, transaction)["outcome"] == "accepted"
    # fill judges nothing: decide names every problem with what was supplied
    for bad in ({"r": "1"}, {"r": "1", "code": 7}, {"r": "1", "code": "c", "spec": "x"}, {"code": "c"}):
        assert Engine(REVIEW).decide(start, Engine.fill(template, bad))["outcome"] == "malformed"
    # a minted key that is already in use is refused: only the engine can say that
    record = _after_three()
    [template] = Engine(REVIEW).enabled(record, "author")
    assert Engine(REVIEW).decide(record, Engine.fill(template, {"r": "1", "code": "another"}))["outcome"] == "refused"
    # what is filled is a copy: the template is not changed
    made = Engine.fill(template, {"r": "9", "code": "c"})
    made["keys"]["id"] = "other"
    assert template["keys"] == {"id": "PR-482"}
    for wrong in ("Submit", {"message": "Submit"}, {**template, "sender": "author"}, {k: v for k, v in template.items() if k != "protocol"}):
        with pytest.raises(ValueError, match="a message template: an object with exactly"):
            Engine.fill(wrong, {})
    with pytest.raises(ValueError, match="the values to supply are an object, not \\['c'\\]"):
        Engine.fill(template, ["c"])


def test_a_record_a_template_and_a_transaction_name_their_protocol() -> None:
    """Decided on 2026-11-25: a transaction means nothing without its
    protocol, and neither does a record.  Each names the protocol by its
    content hash, and the engine refuses one that names another."""
    assert H.startswith("sha256:") and len(H) == 71
    start = Engine(REVIEW).initial_record(SEED)
    assert start["protocol"] == H
    [template] = Engine(REVIEW).enabled(start, "author")
    assert template["protocol"] == H
    result = Engine(REVIEW).step(start, Engine.fill(template, {"r": "1", "code": "c"}))
    assert result["outcome"]["outcome"] == "accepted"
    assert result["record"]["protocol"] == H                 # the engine builds the next record whole
    # the same charter with one word changed is another protocol
    other = _one("""protocol Review {
      roles { author: Agent; reviewer: Agent; }
      bindings { id: String @key @external; spec: String @external; r: String @key; code: String; verdict: Boolean; }
      messages {
        author -> reviewer.Submit { in id; in spec; out r; out code; }
        reviewer -> author.Review { in id; in r; in code; out verdict; }
      }
    }""")
    assert other.content_hash != H
    stale = Engine.fill(template, {"r": "2", "code": "c"})         # written for the first protocol
    assert Engine(other).decide(Engine(other).initial_record(SEED), stale) == {
        "outcome": "malformed",
        "problems": [{"problem": "another protocol", "at": ["protocol"]}],
    }
    with pytest.raises(ValueError, match="the record is of protocol 'sha256:[0-9a-f]{64}', and this is protocol 'Review'"):
        Engine(other).decide(start, stale)
    with pytest.raises(ValueError, match="the record is of protocol"):
        Engine(other).enabled(start, "author")
    with pytest.raises(ValueError, match="the record is of protocol"):
        Engine(other).done(start)


def test_the_engine_imports_no_schema_writer_and_no_adapter() -> None:
    """A minimal core: the engine reads the protocol model, the check of a
    value against its type and the equality of values, and nothing else of
    the package.  It asks the protocol for the home of a parameter."""
    import ast

    folder = ROOT / "src" / "flint" / "engine"
    files = sorted(folder.glob("*.py"))
    assert [f.name for f in files] == ["__init__.py", "engine.py", "errors.py", "reading.py", "rules.py", "types.py"]
    froms = []
    for file in files:
        tree = ast.parse(file.read_text())
        froms.extend(node for node in ast.walk(tree) if isinstance(node, ast.ImportFrom))
        assert not [node for node in ast.walk(tree) if isinstance(node, ast.Import) and any(a.name.startswith("flint") for a in node.names)]
    assert not [node for node in froms if node.level], "the engine names what it imports in full"
    # What the engine's modules import of the project, beside each other.
    imported = {
        (node.module, alias.name) for node in froms
        if node.module.startswith("flint") and not node.module.startswith("flint.engine") for alias in node.names
    }
    assert imported == {
        ("flint.model.models", "Adornment"), ("flint.model.models", "MessageDefinition"),
        ("flint.model.models", "MessageParameter"), ("flint.model.models", "ParamType"), ("flint.model.protocol", "Protocol"),
        ("flint.model.check", "MISSING"), ("flint.model.check", "NOT_EXPECTED"), ("flint.model.check", "WRONG_TYPE"),
        ("flint.model.check", "Problem"), ("flint.model.check", "problem"), ("flint.model.check", "type_problem"),
        ("flint.model.normal_form", "normalize_value"),
        ("flint.model.names", "sorted_names"),
        ("flint.model.values", "among"), ("flint.model.values", "same_value"),
    }
    others = {node.module for node in froms if not node.module.startswith("flint")}
    assert others <= {"__future__", "collections.abc", "dataclasses", "typing"}
    # of this project, the engine imports the model and nothing else
    assert {module.rsplit(".", 1)[0] for module, _ in imported} == {"flint.model"}





def test_what_enabled_offers_is_accepted_once_filled_in() -> None:
    record = _after_three()
    [template] = Engine(REVIEW).enabled(record, "reviewer")
    outcome = Engine(REVIEW).decide(record, Engine.fill(template, {"verdict": "approved"}))
    assert outcome["outcome"] == "accepted" and outcome["in"] == template["in"]


def test_done_is_a_level_that_rises_and_falls() -> None:
    """Done is about what is bound, as of a record.  Each round that is
    submitted and not yet reviewed makes it false again; the engine fires no
    event, and a consumer outside it compares one record with the next."""
    record = Engine(REVIEW).initial_record(SEED)
    levels = [Engine(REVIEW).done(record)]
    for transaction in [*THREE, _tx("Review", "2", verdict="approved"), _tx("Submit", "3", code="commit 77aa")]:
        record = Engine(REVIEW).step(record, transaction)["record"]
        levels.append(Engine(REVIEW).done(record))
    assert levels == [False, False, True, False, True, False]
    # and while it is done, the author may still open another round
    after_four = reduce(lambda st, t: Engine(REVIEW).step(st, t)["record"], [*THREE, _tx("Review", "2", verdict="approved")], Engine(REVIEW).initial_record(SEED))
    assert Engine(REVIEW).done(after_four) and Engine(REVIEW).enabled(after_four, "author")


def test_values_are_held_in_their_normal_form() -> None:
    priced = _one("""protocol Priced {
      roles { a: Agent; b: Agent; }
      bindings { id: UUID @key; amount: Decimal; }
      messages { a -> b.Quote { out id; out amount; } }
    }""")
    record = Engine(priced).initial_record({})
    quote = _t(priced, "Quote", {}, {"id": "0F3C7D9E-1B2A-4C5D-8E6F-7A8B9C0D1E2F", "amount": "9.990"})
    record = Engine(priced).step(record, quote)["record"]
    assert record["slots"] == [{"message": "Quote", "keys": {"id": "0f3c7d9e-1b2a-4c5d-8e6f-7a8b9c0d1e2f"}, "out": {"amount": "9.99"}}]
    again = _t(priced, "Quote", {}, {"id": "0f3c7d9e-1b2a-4c5d-8e6f-7a8b9c0d1e2f", "amount": "09.99"})
    assert Engine(priced).decide(record, again) == {"outcome": "duplicate"}
    # A Decimal is a string: the same amount as a JSON number is of the wrong type.
    as_number = _t(priced, "Quote", {}, {"id": "0f3c7d9e-1b2a-4c5d-8e6f-7a8b9c0d1e2f", "amount": 9.99})
    assert Engine(priced).decide(record, as_number) == {"outcome": "malformed", "problems": [{"problem": "wrong type", "at": ["out", "amount"]}]}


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
    record = Engine(third).step(Engine(third).initial_record({"id": "I"}), _t(third, "X", {"id": "I"}, {"p": "one"}))["record"]
    outcome = Engine(third).decide(record, _t(third, "Y", {"id": "I"}, {"p": "two"}))
    assert outcome == {"outcome": "conflict", "collisions": [{"parameter": "p", "message": "X", "keys": {"id": "I"}}]}
    assert Engine.apply(record, outcome) is record


def test_a_line_holds_one_enactment() -> None:
    """An entry key has one value on a line.  Here ``id`` is minted by the
    opening message; a second opening with another ``id`` is another
    enactment, which belongs on another line."""
    either = _one("""protocol EitherOpens {
      roles { buyer: Agent; seller: Agent; }
      bindings { id: String @key; price: String; }
      messages { buyer -> seller.Bid { out id; out price; } seller -> buyer.Ask { out id; out price; } }
    }""")
    record = Engine(either).step(Engine(either).initial_record({}), _t(either, "Bid", {}, {"id": "A", "price": "10"}))["record"]
    assert Engine(either).decide(record, _t(either, "Ask", {}, {"id": "B", "price": "12"})) == {
        "outcome": "refused", "reasons": [{"parameter": "id", "reason": "another enactment"}],
    }
    # the race on one id: the seller has seen the bid, so its ask is refused, not a conflict
    assert Engine(either).decide(record, _t(either, "Ask", {}, {"id": "A", "price": "12"})) == {
        "outcome": "refused",
        "reasons": [{"parameter": "id", "reason": "already known"}, {"parameter": "price", "reason": "already known"}],
    }


ONE_ROUND_WINS = """protocol OneRoundWins {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; r: String @key; pick: String @key; result: String; }
  messages {
    a -> b.Open  { out id; }
    c -> b.Whole { out id; out pick; }
    a -> b.Round { in id; out r; }
    b -> a.Pick  { in id; in r; out pick; }
    a -> b.Close { in id; in pick; out result; }
  }
}"""
"""``Whole`` has no key among its inputs, so ``pick`` is an entry key.
``Pick`` is a message of a round, and it mints ``pick``."""


def _refused(parameter: str, reason: str) -> dict[str, Any]:
    return {"outcome": "refused", "reasons": [{"parameter": parameter, "reason": reason}]}


def test_a_record_mints_an_entry_key_once() -> None:
    """``OUT-11`` (Richard, 2026-11-30: "Yes, build it").  One round gives
    the enactment its ``pick``; the same message in another round is
    refused, and it is not offered.  The rules before ``OUT-11`` keep their
    outcomes: the table of the note of ``OUT-11``, row by row."""
    protocol = _one(ONE_ROUND_WINS)
    engine = Engine(protocol)
    record = engine.initial_record({})
    for message, keys, out in (("Open", {}, {"id": "I"}), ("Round", {"id": "I"}, {"r": "1"}), ("Round", {"id": "I"}, {"r": "2"})):
        record = engine.step(record, _t(protocol, message, keys, out))["record"]
    offered = [(template["message"], template["keys"]) for template in engine.enabled(record, "b")]
    assert offered == [("Pick", {"id": "I", "r": "1"}), ("Pick", {"id": "I", "r": "2"})]

    picked = engine.step(record, _t(protocol, "Pick", {"id": "I", "r": "2"}, {"pick": "P"}))["record"]
    assert len(picked["slots"]) == 4
    assert engine.enabled(picked, "b") == []
    in_round_1 = {"id": "I", "r": "1"}
    assert engine.decide(picked, _t(protocol, "Pick", in_round_1, {"pick": "Q"})) == _refused("pick", "another enactment")
    assert engine.decide(picked, _t(protocol, "Pick", {"id": "I", "r": "2"}, {"pick": "P"})) == {"outcome": "duplicate"}
    assert engine.decide(picked, _t(protocol, "Pick", in_round_1, {"pick": "P"})) == _refused("pick", "already minted")
    # a round that was never opened: what the sender knows comes first (the proof reader, 2026-11-30)
    assert engine.decide(picked, _t(protocol, "Pick", {"id": "I", "r": "3"}, {"pick": "P"})) == _refused("r", "unknown")
    # c has seen nothing: its Whole collides with the slots that minted id and pick
    rival = engine.decide(picked, _t(protocol, "Whole", {}, {"id": "I", "pick": "P"}))
    assert rival == {"outcome": "conflict", "collisions": [
        {"parameter": "id", "message": "Open", "keys": {"id": "I"}},
        {"parameter": "pick", "message": "Pick", "keys": {"id": "I", "pick": "P", "r": "2"}},
    ]}

    closed = engine.step(picked, _t(protocol, "Close", {"id": "I", "pick": "P"}, {"result": "ok"}))["record"]
    assert len(closed["slots"]) == 5 and engine.done(closed)
    # b received Close, a row with id and pick and no round: now b knows pick for a candidate of round 1
    assert engine.decide(closed, _t(protocol, "Pick", in_round_1, {"pick": "P"})) == _refused("pick", "already known")


def test_the_entry_keys_are_what_the_model_says_and_nothing_else_works_them_out() -> None:
    """One definition, in the model: an external key, or a key that is an
    output of a message with no key among its inputs.  The engine and the
    verifier read it from the protocol."""
    assert _one(ONE_ROUND_WINS).entry_keys() == ["id", "pick"]
    assert REVIEW.entry_keys() == ["id"]
    assert Engine(REVIEW).rules.entry == {"id"}
    defined: list[str] = []
    for path in sorted((ROOT / "src" / "flint").rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.FunctionDef) and "entry_keys" in node.name and node.name != "_entry_keys_minted_again":
                defined.append(f"{path.name}:{node.name}")
    assert defined == ["protocol.py:entry_keys"]


def test_true_and_1_are_two_values_and_1_and_1_point_0_are_one() -> None:
    keyed = _one("""protocol Keyed {
      roles { a: Agent; b: Agent; }
      bindings { id: String @key @external; k: JSON @key; v: JSON; }
      messages { a -> b.Open { in id; out k; out v; } }
    }""")
    record = Engine(keyed).initial_record({"id": "I"})
    for k in (True, 1):
        result = Engine(keyed).step(record, _t(keyed, "Open", {"id": "I"}, {"k": k, "v": k}))
        assert result["outcome"]["outcome"] == "accepted"
        record = result["record"]
    assert len(record["slots"]) == 2
    assert Engine(keyed).decide(record, _t(keyed, "Open", {"id": "I"}, {"k": 1.0, "v": 1.0})) == {"outcome": "duplicate"}
    assert Engine(keyed).decide(record, _t(keyed, "Open", {"id": "I"}, {"k": 1.0, "v": True}))["outcome"] == "refused"


@pytest.mark.parametrize(("record", "sentence"), [
    ([], "the record: an object with exactly 'protocol', 'seed' and 'slots' is expected"),
    ({"protocol": H, "seed": SEED}, "the record: an object with exactly 'protocol', 'seed' and 'slots' is expected"),
    ({"seed": SEED, "slots": []}, "the record: an object with exactly 'protocol', 'seed' and 'slots' is expected"),
    ({"protocol": "sha256:" + "0" * 64, "seed": SEED, "slots": []}, "the record is of protocol 'sha256:0{64}', and this is protocol 'Review'"),
    ({"protocol": H, "seed": {"id": "PR-482"}, "slots": []}, "the record: the seed has a value for each external parameter and no other"),
    ({"protocol": H, "seed": SEED, "slots": {}}, "the record: 'slots' is a list"),
    ({"protocol": H, "seed": SEED, "slots": [{"message": "Submit", "keys": {"id": "PR-482", "r": "1"}}]},
     "the record: a slot is an object with exactly 'message', 'keys' and 'out'"),
    ({"protocol": H, "seed": SEED, "slots": [{"message": "Merge", "keys": {}, "out": {}}]}, "the record: a slot names 'Merge'"),
    ({"protocol": H, "seed": SEED, "slots": [{"message": "Submit", "keys": {"id": "PR-482"}, "out": {"code": "c"}}]},
     "the record: a slot of 'Submit' has a value for each key the message carries and no other"),
    ({"protocol": H, "seed": SEED, "slots": [{"message": "Submit", "keys": {"id": "PR-482", "r": "1"}, "out": {"code": "c", "spec": "x"}}]},
     "the record: a slot of 'Submit' has a value for each non-key the message produces and no other"),
], ids=["a list", "no slots", "no protocol", "another protocol", "a seed short of a value", "slots not a list",
        "a slot short of a member",
        "a slot of an unknown message", "a slot short of a key", "a slot with a value it only read"])
def test_a_record_whose_form_is_wrong_is_an_error_not_an_outcome(record: Any, sentence: str) -> None:
    with pytest.raises(ValueError, match=sentence):
        Engine(REVIEW).decide(record, _tx("Submit", "1", code="c"))


def test_a_seed_is_a_value_of_its_type_for_each_external_parameter() -> None:
    """A seed that is refused carries every problem as data, each place
    counted from the top of the seed.  The message is for a person."""
    with pytest.raises(InvalidSeed, match="the seed: missing at spec; not expected at r") as refused:
        Engine(REVIEW).initial_record({"id": "PR-482", "r": "1"})
    assert refused.value.problems == [{"problem": "missing", "at": ["spec"]}, {"problem": "not expected", "at": ["r"]}]
    with pytest.raises(InvalidSeed) as refused:
        Engine(REVIEW).initial_record({"id": 7, "spec": "x"})
    assert refused.value.problems == [{"problem": "wrong type", "at": ["id"]}]
    with pytest.raises(InvalidSeed, match="the seed: wrong type") as refused:
        Engine(REVIEW).initial_record(["PR-482"])
    assert refused.value.problems == [{"problem": "wrong type", "at": []}]
    assert isinstance(refused.value, ValueError)


def test_a_protocol_with_a_value_no_message_produces_never_reaches_the_engine() -> None:
    """Found by the proof reader (2026-11-25, ``docs/theory/sealed_values_proofs.md``).
    In ``Never``, ``p`` is public, not external, and no message produces it,
    so ``Use``, which reads it, can never be sent.  The engine used to raise
    ``KeyError`` on it.  Since 2026-11-26 such a protocol is not a protocol
    (``MSG-7`` of the specification, from BSPL section 3.3): the compiler
    refuses the charter and the model refuses the protocol in any other
    form, so the engine is never handed one."""
    with pytest.raises(CharterError, match="Parameter 'p' is not external and no message adorns it out"):
        _one("""protocol Never {
          roles { a: Agent; b: Agent; }
          bindings { id: String @key @external; p: String; }
          messages { a -> b.Use { in id; in p; } b -> a.Clear { in id; nil p; } }
        }""")


def test_no_engine_is_given_a_protocol_that_breaks_key_integrity() -> None:
    """The record is enough for the rules only under key integrity
    (``LostHome``: ``Use`` reads ``q`` without carrying its key ``r``).
    The model refuses such a protocol (``MSG-8``), so there is none to make
    an engine for, and the engine has no check of its own."""
    with pytest.raises(CharterError, match="Message 'Use' mentions 'q' \\(in\\) carrying the keys \\['id'\\]") as refused:
        _one("""protocol LostHome {
          roles { a: Agent; b: Agent; }
          bindings { id: String @key @external; r: String @key; q: String; p: String; }
          messages { a -> b.Mint { in id; out r; out q; } b -> a.Use { in id; in q; out p; } }
        }""")
    assert refused.value.rules == ["MSG-8"]


# -- held to the reference rules ----------------------------------------------------------------

CAP = 300
"""The most lines walked for one protocol."""
_WHY = {Block.UNSATISFIED_INPUT: "unknown", Block.UNEXPECTED_OUTPUT: "already known", Block.UNEXPECTED_NIL: "must be unknown"}


def _corpus() -> list[tuple[str, Protocol]]:
    found: list[tuple[str, Protocol]] = []
    for path in sorted([*(ROOT / "tests").rglob("*.charter"), *(ROOT / "specs").rglob("*.charter")]):
        for name, protocol in Charters().compile(path.read_text()).items():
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
    engine = Engine(protocol)      # made once: it holds the rules of the protocol
    rules = engine.rules
    keys = rules.keys
    # Values in their normal form, as they are on a line: a value is
    # normalised when it is accepted.
    domains = {
        p.name: [
            normalize_value(synthetic_value(p.type, p.name, i), p.type)
            for i in range(1 if p.name in rules.entry else wide if p.key else values)
        ]
        for p in protocol.parameters
    }
    seed = {name: domains[name][0] for name in rules.external}
    messages = {m.name: m for m in protocol.messages}
    rows: list[Instance] = []
    for m in protocol.messages:
        carried = [a.name for a in m.parameters if a.adornment is not Adornment.NIL]
        for chosen in product(*(domains[name] if name not in rules.external else [seed[name]] for name in carried)):
            rows.append(Instance(m.name, dict(zip(carried, chosen, strict=True))))
    outputs = [{a.name for a in messages[t.message].parameters if a.adornment is Adornment.OUT} for t in rows]

    def trimmed(t: Instance) -> dict[str, Any]:
        return {
            "message": t.message,
            "keys": {k: t.values[k] for k in rules.messages[t.message].carried_keys},
            "out": {p: t.values[p] for p in rules.messages[t.message].produced},
        }

    def handed_in(t: Instance) -> dict[str, Any]:
        """The transaction for a row: the keys it reads, and everything it produces."""
        return {
            "protocol": rules.hash,
            "message": t.message,
            "keys": {k: t.values[k] for k in rules.messages[t.message].taken},
            "out": {p: t.values[p] for p in rules.messages[t.message].supplied},
        }

    # A transaction, and its completions: the rows that differ only in what they read.
    groups: dict[str, tuple[dict[str, Any], list[int]]] = {}
    for index, t in enumerate(rows):
        groups.setdefault(json.dumps(handed_in(t), sort_keys=True), (handed_in(t), []))[1].append(index)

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
        record = {"protocol": rules.hash, "seed": seed, "slots": [trimmed(t) for t in on_line]}
        # done, and what each role may send, as the reference rules give them
        assert engine.done(record) is is_done(protocol, views), (protocol.name, record["slots"])
        bound = set(seed) | {k for t in on_line for k in t.values if k in keys}
        for role in protocol.roles:
            templates = engine.enabled(record, role.name)
            assert all(o["protocol"] == rules.hash and o["supply"] == rules.messages[o["message"]].supplied for o in templates), protocol.name
            offered = sorted(json.dumps([o["message"], {**o["keys"], **o["in"]}], sort_keys=True) for o in templates)
            expected = sorted(
                json.dumps([c.message, dict(c.inputs)], sort_keys=True)
                for c in enabled_candidates(protocol, views[role.name], role.name)
                # one enactment on a line: the engine does not offer to mint an entry key the line has
                if not any(k in rules.entry and k in bound for k in rules.messages[c.message].minted)
            )
            assert offered == expected, (protocol.name, role.name, record["slots"])
            met["offers"] += len(offered)
        for transaction, completions in groups.values():
            sender = messages[transaction["message"]].sender
            outcome = engine.decide(record, transaction)
            kind = outcome["outcome"]
            met[kind] += 1
            enabled = [i for i in completions if i not in line and is_enabled(protocol, views[sender], rows[i])]
            # at most one way to complete a transaction is enabled
            assert len(enabled) <= 1, (protocol.name, transaction)
            if any(i in line for i in completions):
                assert kind == "duplicate", (protocol.name, transaction, outcome)
            elif not enabled:
                assert kind == "refused", (protocol.name, transaction, outcome)
                # the reasons, where the record has a value for all the transaction reads and
                # the reference rules can be asked about that same completion
                read = _reads(engine, record, transaction)
                if len(read) == len(rules.messages[transaction["message"]].read):
                    same = Instance(transaction["message"], {**transaction["keys"], **transaction["out"], **read})
                    # the reference rules give the reasons in the message's order; the engine gives them by name
                    why = {b.parameter: _WHY[b.reason] for b in blockers(protocol, views[sender], same)}
                    expected = [{"parameter": p, "reason": why[p]} for p in sorted_names(why)]
                    assert outcome["reasons"] == expected, (protocol.name, transaction)
            elif doubles(line, enabled[0]):
                assert kind == "conflict", (protocol.name, transaction, outcome)
            else:
                [i] = enabled
                assert kind == "accepted", (protocol.name, transaction, outcome)
                assert outcome["in"] == {p: rows[i].values[p] for p in rules.messages[transaction["message"]].read}
                assert Engine.apply(record, outcome)["slots"] == [*record["slots"], trimmed(rows[i])]
                longer = frozenset((*line, i))
                if longer not in seen and len(seen) < CAP:
                    seen.add(longer)
                    queue.append((*line, i))
    return len(seen), met


def _reads(engine: Engine, record: dict[str, Any], transaction: dict[str, Any]) -> dict[str, Any]:
    """The values the record has for what *transaction* reads."""
    keys = {**transaction["keys"], **transaction["out"]}
    return Reading(engine.rules, record).read_values(transaction["message"], keys)


@pytest.mark.parametrize(("where", "protocol"), CORPUS, ids=[w for w, _ in CORPUS])
def test_the_engine_gives_what_the_reference_rules_give(where: str, protocol: Protocol) -> None:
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


# -- what the review of 2026-11-26 found ------------------------------------------------------------


def test_apply_and_fill_refuse_a_wrong_form_in_words() -> None:
    """Each used to fail with Python's own ``KeyError`` or ``TypeError``,
    which a port has nothing to imitate.  Every entry point of the engine
    refuses a wrong form with a ``ValueError`` that says what is expected."""
    record = Engine(REVIEW).initial_record({"id": "PR-482", "spec": "x"})
    with pytest.raises(ValueError, match="an outcome: an object whose 'outcome' is one of accepted, duplicate"):
        Engine.apply(record, {})
    with pytest.raises(ValueError, match="an outcome: an object whose 'outcome' is one of"):
        Engine.apply(record, {"outcome": "approved"})
    with pytest.raises(ValueError, match="the record: an object with exactly 'protocol', 'seed' and 'slots'"):
        Engine.apply({"seed": {}}, {"outcome": "refused", "reasons": []})
    with pytest.raises(ValueError, match="an accepted outcome: an object with exactly 'outcome', 'message', 'keys', 'in' and 'out' is expected"):
        Engine.apply(record, {"outcome": "accepted"})
    # the form before 2026-11-27, with the message as an object of its own, is refused
    with pytest.raises(ValueError, match="an accepted outcome: an object with exactly"):
        Engine.apply(record, {"outcome": "accepted", "message": {"message": "Open", "keys": {}, "in": {}, "out": {}}})
    with pytest.raises(ValueError, match="an accepted outcome: its 'keys' and its 'out' are objects"):
        Engine.apply(record, {"outcome": "accepted", "message": "Open", "keys": [], "in": {}, "out": {}})
    with pytest.raises(ValueError, match="a message template: its 'keys' is an object"):
        Engine.fill({"protocol": "p", "message": "Open", "keys": ["a"], "in": {}, "supply": []}, {})
    # any outcome that is not an acceptance leaves the record as it is
    assert Engine.apply(record, {"outcome": "duplicate"}) is record


def test_the_choices_of_keys_come_in_one_stated_order() -> None:
    """One value from each list, the last list varying fastest.  With no list
    there is one way, the empty one: a message that takes no key is still
    offered.  With an empty list there is no way."""
    from flint.engine.engine import _combinations

    assert _combinations([["a", "b"], [1, 2]]) == [["a", 1], ["a", 2], ["b", 1], ["b", 2]]
    assert _combinations([]) == [[]]
    assert _combinations([["a"], []]) == []


def test_the_outcomes_and_the_reasons_are_two_closed_sets() -> None:
    from flint.engine import Engine, OUTCOMES, REASONS

    assert OUTCOMES == ("accepted", "duplicate", "refused", "malformed", "conflict")
    assert REASONS == ("unknown", "already known", "must be unknown", "another enactment", "already minted")
