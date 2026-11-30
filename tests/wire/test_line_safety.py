"""Safety on one line (``flint.verifier.line_safety``): the property and its checks.

Decided on 2026-11-24 (``docs/founding.md``, open point 2): a protocol is
accepted when it is shown safe on one line.  The specification defines the
property once (no second production in any run on one line); transfer from
LoST's role histories, mutual visibility and the pair solver asked about the
exposed pairs only are proved sufficient checks for it
(``docs/theory/one_line_safety_proofs.md``, hand proofs, not mechanically
checked).

What these tests hold:

* which pairs of producers are exposed, on protocols written for each case;
* which checks show each example protocol safe, against its verdict under
  LoST;
* the property itself, by walking every run on one line at a small palette:
  a protocol a check shows safe has no second production there, and the
  controls no check shows safe do have one, or (the known gap) have none.

The example protocols are the proof reader's, from the scripts under
``experiments/``; the walk follows ``experiments/at_d3a0d5e/one_line_safety.py``.
"""

from __future__ import annotations

import json
from itertools import product
from pathlib import Path

import pytest

from flint.ail import CharterError, Charters
from flint.verifier.history import History, Instance, is_enabled
from flint.verifier.constraints.machine import Covered, coverage
from flint.verifier.line_safety import Check, Exposed, _by_constraints, exposed_pairs, exposed_search, line_safety
from flint.model.models import Adornment
from flint.model.protocol import Protocol
from flint.verifier.search import Verdict, safety_under_lost
from flint.verifier.synthetic import synthetic_value

ROOT = Path(__file__).parents[2]
MAX_STATES = 3_000
"""The cap on each search under LoST and on each walk of one line."""

EITHER_OPENS = """protocol EitherOpens {
  roles { buyer: Agent; seller: Agent; }
  bindings { id: String @key; price: String; deal: String; }
  messages {
    buyer  -> seller.Bid  { out id; out price; }
    seller -> buyer.Ask   { out id; out price; }
    buyer  -> seller.Take { in id; in price; out deal; }
    seller -> buyer.Sell  { in id; in price; out deal; }
  }
}"""
SPLIT_SEED = """protocol SplitSeed {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; v: String @external; p: String; }
  messages { a -> b.X { in id; in v; out p; } b -> a.Y { in id; in v; out p; } }
}"""
CO_OUTPUT = """protocol CoOutput {
  roles { a: Agent; b: Agent; }
  bindings { t: String @key @external; r: String @key; z: String; }
  messages { a -> b.Mint { in t; out r; out z; } b -> a.Use { in t; in r; out z; } }
}"""
TOKEN_CHOICE = """protocol TokenChoice {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; tok: String @nilable; p: String; }
  messages {
    a -> b.Open { out id; }
    a -> c.Give { in id; out tok; nil p; }
    a -> b.X { in id; out p; nil tok; }
    c -> b.Y { in id; in tok; out p; }
  }
}"""
MIXED_PAIRS = """protocol MixedPairs {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; p: String; pa: String @nilable; pb: String @nilable; q: String; }
  messages {
    a -> b.Open { out id; }
    a -> b.Pa   { in id; out p; out pa; }
    b -> a.Pb   { in id; out p; out pb; }
    a -> c.Qa   { in id; in pa; out q; }
    b -> c.Qb   { in id; in pb; out q; }
  }
}"""
COINCIDENT = """protocol Coincident {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { t: String @key @external; r: String @key; p: String; }
  messages {
    a -> c.M1 { in t; out r; }
    a -> b.P  { in t; in r; out p; }
    c -> a.M2 { in t; out r; out p; }
  }
}"""
THIRD_PRODUCER = """protocol ThirdProducer {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key @external; p: String; }
  messages { a -> b.X { in id; out p; } c -> b.Y { in id; out p; } }
}"""
ONE_WAY = THIRD_PRODUCER.replace("ThirdProducer", "OneWay").replace("c -> b.Y", "b -> c.Y")
# One race that needs mutual visibility (either of a, b may open) and one
# exclusion that needs LoST's reasoning (X or Y, which a decides through tok).
RACE_AND_CHOICE = """protocol RaceAndChoice {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; tok: String @nilable; p: String; }
  messages {
    a -> b.OpenA { out id; }
    b -> a.OpenB { out id; }
    a -> c.Give  { in id; out tok; nil p; }
    a -> b.X     { in id; out p; nil tok; }
    c -> b.Y     { in id; in tok; out p; }
  }
}"""
# The same with the exclusion removed: X and Y can both be sent.
RACE_NO_CHOICE = RACE_AND_CHOICE.replace("RaceAndChoice", "RaceNoChoice").replace(" nil tok;", "").replace(" nil p;", "")
# Rounds until stopped: Round reads ask, and Counter tests nil stop, both homed
# at the task, from messages of a round.  Key integrity holds; the strict key
# rule, decided and then relaxed on 2026-11-24, would refuse it.
STOP_ABOVE = """protocol StopAbove {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; r: String @key; ask: String; bid: String; counter: String; stop: String; }
  messages {
    a -> b.Open { out id; out ask; }
    b -> a.Round { in id; out r; in ask; out bid; }
    a -> b.Counter { in id; in r; in bid; out counter; nil stop; }
    a -> b.Stop { in id; out stop; }
  }
}"""
# Either side may open, and whoever opened files the result with a third role.
# The race is on a key (who mints id), and the two filers are not mutually
# visible.  This is the shape of MixedPairs with the race on a key, and the
# exposed pairs show it safe; MixedPairs, where the race is on a non-key, they
# do not.
STARTER_FILES = """protocol StarterFiles {
  roles { buyer: Agent; seller: Agent; registry: Agent; }
  bindings { id: String @key; byBuyer: String @nilable; bySeller: String @nilable; entry: String; }
  messages {
    buyer  -> seller.Bid     { out id; out byBuyer; }
    seller -> buyer.Ask      { out id; out bySeller; }
    buyer  -> registry.FileB { in id; in byBuyer; out entry; }
    seller -> registry.FileS { in id; in bySeller; out entry; }
  }
}"""
LOST_HOME = """protocol LostHome {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; r: String @key; q: String; p: String; }
  messages {
    a -> b.Mint { in id; out r; out q; }
    b -> a.Use { in id; in q; out p; }
  }
}"""


def _one(source: str) -> Protocol:
    (protocol,) = Charters().compile(source).values()
    return protocol


def _fixture(path: str, name: str) -> Protocol:
    return Charters().compile((ROOT / path).read_text())[name]


# -- the walk of one line -------------------------------------------------------------------


class TooManyLines(Exception):
    """A walk met more lines than its cap."""


def doubles_on_one_line(
    protocol: Protocol, sizes: dict[str, int], cap: int = MAX_STATES,
) -> tuple[set[tuple[str, str]], int]:
    """Every run of *protocol* on one line, up to its first second production,
    with ``sizes[name]`` values for a parameter (one where not given) and one
    seed known to every role.  Returns the pairs (earlier message, later
    message) of the second productions met, and the number of lines held.

    An instance is appended when it is enabled in its sender's view of the
    line: the instances that role sent or received, and the seed.  A second
    production is an instance that shares an output with an earlier one and
    agrees with it on every key both carry.
    """
    keys = {p.name for p in protocol.key_parameters()}
    domains = {
        p.name: [synthetic_value(p.type, p.name, i) for i in range(sizes.get(p.name, 1))]
        for p in protocol.parameters
    }
    seed = {p.name: domains[p.name][0] for p in protocol.parameters if p.external}
    rows: list[Instance] = []
    ends: list[tuple[str, str]] = []
    outputs: list[set[str]] = []
    for message in protocol.messages:
        carried = [a.name for a in message.parameters if a.adornment is not Adornment.NIL]
        for values in product(*(domains[name] for name in carried)):
            rows.append(Instance(message.name, dict(zip(carried, values, strict=True))))
            ends.append((message.sender, message.receiver))
            outputs.append({a.name for a in message.parameters if a.adornment is Adornment.OUT})
    rivals = [
        {
            j for j, u in enumerate(rows)
            if j != i and outputs[i] & outputs[j]
            and all(u.values[k] == t.values[k] for k in keys.intersection(u.values, t.values))
        }
        for i, t in enumerate(rows)
    ]
    found: set[tuple[str, str]] = set()
    seen = {frozenset[int]()}
    queue = [frozenset[int]()]
    while queue:
        line = queue.pop()
        views = {
            role.name: History(tuple(rows[i] for i in sorted(line) if role.name in ends[i]), seed)
            for role in protocol.roles
        }
        for i, t in enumerate(rows):
            if i in line or not is_enabled(protocol, views[ends[i][0]], t):
                continue
            earlier = line & rivals[i]
            if earlier:
                found.update((rows[j].message, t.message) for j in earlier)
                continue
            longer = line | {i}
            if longer not in seen:
                if len(seen) >= cap:
                    raise TooManyLines(protocol.name)
                seen.add(longer)
                queue.append(longer)
    return found, len(seen)


# -- which pairs of producers are exposed ---------------------------------------------------

PAIR = """protocol Pair {{
  roles {{ a: Agent; b: Agent; c: Agent; }}
  bindings {{ id: String @key @external; p: String;{q} }}
  messages {{ {first} {second} }}
}}"""


@pytest.mark.parametrize(("first", "second", "exposed"), [
    ("a -> b.X { in id; out p; }", "a -> c.Y { in id; out p; }", []),
    ("a -> b.X { in id; out p; }", "b -> a.Y { in id; out p; }", []),
    ("a -> b.X { in id; out p; }", "c -> b.Y { in id; out p; }", [Exposed("X", "Y", "p")]),
    ("a -> b.X { in id; out p; }", "b -> c.Y { in id; out p; }", [Exposed("X", "Y", "p")]),
    ("a -> b.X { in id; out p; }", "c -> a.Y { in id; out p; }", [Exposed("X", "Y", "p")]),
    ("a -> b.X { in id; out p; }", "c -> b.Y { in id; out q; }", []),
    ("a -> b.X { in id; out p; }", "c -> b.Y { in id; in p; out q; }", []),
    ("c -> b.Y { in id; out p; out q; }", "a -> b.X { in id; out p; out q; }", [Exposed("X", "Y", "p"), Exposed("X", "Y", "q")]),
], ids=[
    "the same sender", "opposite directions between two roles", "two senders to one receiver",
    "a chain through the receiver", "the third role sends back", "different parameters",
    "one produces what the other reads", "two parameters in common",
])
def test_which_pairs_of_producers_are_exposed(first: str, second: str, exposed: list[Exposed]) -> None:
    # q is declared where a message produces it: a parameter that no message produces is refused
    q = " q: String;" if "out q;" in first + second else ""
    assert list(exposed_pairs(_one(PAIR.format(first=first, second=second, q=q)))) == exposed


def test_two_minters_of_a_key_are_a_pair_of_producers() -> None:
    assert exposed_pairs(_one(EITHER_OPENS)) == ()
    apart = EITHER_OPENS.replace("roles { buyer: Agent; seller: Agent; }", "roles { buyer: Agent; seller: Agent; broker: Agent; }")
    apart = apart.replace("seller -> buyer.Ask ", "seller -> broker.Ask")
    assert Exposed("Ask", "Bid", "id") in exposed_pairs(_one(apart))


# -- which checks show each protocol safe, and what the line does ----------------------------

T, V, E = Check.TRANSFER, Check.VISIBILITY, Check.EXPOSED

CASES = [
    # name, protocol, verdict under LoST, exposed pairs, checks, palette, second productions on the line
    ("EitherOpens", lambda: _one(EITHER_OPENS), Verdict.UNSAFE, [], (V, E), {"id": 2}, set()),
    ("SplitSeed", lambda: _one(SPLIT_SEED), Verdict.UNSAFE, [], (V, E), {"p": 2}, set()),
    ("CoOutput", lambda: _one(CO_OUTPUT), Verdict.SAFE, [], (T, V, E), {"r": 2}, set()),
    ("BuyerOrSellerOffer", lambda: _fixture("tests/bspl/protocols/canonical.charter", "BuyerOrSellerOffer"),
     Verdict.SAFE, [], (T, V, E), {}, set()),
    ("TokenChoice", lambda: _one(TOKEN_CHOICE), Verdict.SAFE, [Exposed("X", "Y", "p")], (T, E), {"id": 2}, set()),
    ("StopAbove", lambda: _one(STOP_ABOVE), Verdict.SAFE, [], (T, V, E), {"r": 2, "bid": 2}, set()),
    ("Refund", lambda: _fixture("tests/bspl/protocols/refund.charter", "Refund"), Verdict.SAFE, None, (T, E), {}, set()),
    ("RaceAndChoice", lambda: _one(RACE_AND_CHOICE), Verdict.UNSAFE, [Exposed("X", "Y", "p")], (E,), {"id": 2}, set()),
    ("Coincident", lambda: _one(COINCIDENT), Verdict.UNSAFE, [Exposed("M2", "P", "p")], (E,), {"r": 2}, set()),
    ("StarterFiles", lambda: _one(STARTER_FILES), Verdict.UNSAFE, [Exposed("FileB", "FileS", "entry")], (E,), {"id": 2}, set()),
    ("MixedPairs", lambda: _one(MIXED_PAIRS), Verdict.UNSAFE, [Exposed("Qa", "Qb", "q")], (), {"id": 2}, set()),
    ("RaceNoChoice", lambda: _one(RACE_NO_CHOICE), Verdict.UNSAFE, [Exposed("X", "Y", "p")], (), {"id": 2},
     {("X", "Y"), ("Y", "X")}),
    ("ThirdProducer", lambda: _one(THIRD_PRODUCER), Verdict.UNSAFE, [Exposed("X", "Y", "p")], (), {},
     {("X", "Y"), ("Y", "X")}),
    ("OneWay", lambda: _one(ONE_WAY), Verdict.UNSAFE, [Exposed("X", "Y", "p")], (), {}, {("Y", "X")}),
]


@pytest.mark.parametrize(
    ("name", "build", "under_lost", "exposed", "checks", "sizes", "doubles"), CASES, ids=[c[0] for c in CASES],
)
def test_the_checks_and_the_line_agree(name, build, under_lost, exposed, checks, sizes, doubles) -> None:
    protocol = build()
    assert protocol.name == name
    transfer = safety_under_lost(protocol, max_states=MAX_STATES)
    assert transfer.verdict is under_lost
    result = line_safety(protocol, transfer, max_states=MAX_STATES)
    if exposed is None:
        assert result.exposed  # Refund: several, not listed here
    else:
        assert list(result.exposed) == exposed
    assert result.shown_by == checks
    assert result.shown is bool(checks)

    found, lines = doubles_on_one_line(protocol, sizes)
    assert found == doubles
    assert lines > 1
    # the property: a protocol some check shows safe has no second production on any line walked
    if result.shown:
        assert not found


# -- the exposed pairs asked of the pair solver ---------------------------------------------


def test_one_race_and_one_exclusion_are_shown_by_the_exposed_pairs_alone() -> None:
    """``RaceAndChoice``: unsafe under LoST for the race between the two
    openers, which are mutually visible; not mutually visible for ``X`` and
    ``Y``, which LoST's reasoning keeps apart.  Asked about ``X`` and ``Y``
    only, the solver finds no support that can be ordered."""
    protocol = _one(RACE_AND_CHOICE)
    transfer = safety_under_lost(protocol, max_states=MAX_STATES)
    assert (transfer.conflict.first.message, transfer.conflict.second.message) in {("OpenA", "OpenB"), ("OpenB", "OpenA")}
    searched = exposed_search(protocol, max_states=MAX_STATES)
    assert (searched.covered, searched.finished, searched.conflict) == (True, True, None)
    assert searched.tried > 0 and searched.safe


def test_a_support_that_can_be_ordered_leaves_it_undecided() -> None:
    """``RaceNoChoice`` returns the conflict of its exposed pair, and the line
    has it.  ``MixedPairs`` returns the conflict of a *visible* pair met
    first in the run, and the line has no second production: the check is
    sufficient, not exact.  That is the gap that remains."""
    exposed = exposed_search(_one(RACE_NO_CHOICE), max_states=MAX_STATES)
    assert not exposed.safe and exposed.finished
    assert (exposed.conflict.first.message, exposed.conflict.second.message, exposed.conflict.parameter) == ("X", "Y", "p")

    mixed = _one(MIXED_PAIRS)
    searched = exposed_search(mixed, max_states=MAX_STATES)
    assert not searched.safe and searched.finished
    assert {searched.conflict.first.message, searched.conflict.second.message} == {"Pa", "Pb"}
    assert searched.conflict.parameter == "p"
    assert doubles_on_one_line(mixed, {"id": 2})[0] == set()
    assert not line_safety(mixed, safety_under_lost(mixed, max_states=MAX_STATES), max_states=MAX_STATES).shown


def test_a_query_stopped_by_its_budget_leaves_it_undecided() -> None:
    protocol = _one(RACE_AND_CHOICE)
    searched = exposed_search(protocol, max_states=1)
    assert searched.covered and not searched.finished and not searched.safe
    transfer = safety_under_lost(protocol, max_states=MAX_STATES)
    assert not line_safety(protocol, transfer, max_states=1).shown


def test_a_key_shape_the_constraints_do_not_cover_is_not_asked() -> None:
    """``EntryGrid``: two entry keys, and no message carries both."""
    spec = json.loads((ROOT / "tests/wire/vectors/rounds.json").read_text())["protocols"]["EntryGrid"]
    protocol = _one("\n".join(spec["charter"]))
    assert not isinstance(coverage(protocol), Covered)
    searched = exposed_search(protocol, max_states=MAX_STATES)
    assert (searched.covered, searched.finished, searched.conflict, searched.tried) == (False, False, None, 0)
    assert not searched.safe


def _corpus() -> list[tuple[str, Protocol]]:
    found: list[tuple[str, Protocol]] = []
    for path in sorted([*(ROOT / "tests").rglob("*.charter"), *(ROOT / "specs").rglob("*.charter")]):
        for name, protocol in Charters().compile(path.read_text()).items():
            found.append((f"{path.relative_to(ROOT)}:{name}", protocol))
    return found


CORPUS = _corpus()


@pytest.mark.parametrize(("where", "protocol"), CORPUS, ids=[w for w, _ in CORPUS])
def test_asked_about_every_pair_the_series_is_the_verdict_under_lost(where: str, protocol: Protocol) -> None:
    """The series the exposed pairs are asked through is the verifier's own:
    asked about every pair, it is safe exactly when the verdict under LoST of
    a covered protocol is safe, and returns a conflict exactly when that
    verdict is unsafe."""
    if not isinstance(coverage(protocol), Covered):
        assert not _by_constraints(protocol, lambda a, b: True, max_states=MAX_STATES).covered
        return
    transfer = safety_under_lost(protocol, max_states=MAX_STATES)
    whole = _by_constraints(protocol, lambda a, b: True, max_states=MAX_STATES)
    assert whole.safe is (transfer.verdict is Verdict.SAFE)
    assert (whole.conflict is not None) is (transfer.verdict is Verdict.UNSAFE)
    # and asked about fewer pairs it is safe whenever the whole is
    if whole.safe:
        assert exposed_search(protocol, max_states=MAX_STATES).safe


@pytest.mark.parametrize(("where", "protocol"), CORPUS, ids=[w for w, _ in CORPUS])
def test_a_charter_some_check_shows_safe_has_no_second_production_on_one_line(where: str, protocol: Protocol) -> None:
    """Every charter fixture: when a check shows it safe, the walk of one
    line at one value of each parameter meets no second production.  A walk
    that would hold more than the cap is not judged."""
    transfer = safety_under_lost(protocol, max_states=MAX_STATES)
    result = line_safety(protocol, transfer, max_states=MAX_STATES)
    try:
        found, _ = doubles_on_one_line(protocol, {})
    except TooManyLines:
        pytest.skip("more lines than the cap")
    if result.shown:
        assert not found, (where, result.shown_by, found)


def test_mutual_visibility_needs_key_integrity_and_every_protocol_has_it() -> None:
    """``LostHome``: no two messages produce the same parameter, so no pair is
    exposed; ``Use`` reads ``q`` without carrying its key ``r``, so key
    integrity fails.  Until 2026-11-29 the protocol could be made, and the
    walk of one line held a second production of ``p`` (``Use`` twice):
    that is why the check of mutual visibility needs key integrity
    (``docs/theory/one_line_safety_proofs.md``, section 1).  Now key
    integrity is the model's rule ``MSG-8``, and no such protocol exists."""
    with pytest.raises(CharterError) as refused:
        _one(LOST_HOME)
    assert refused.value.rules == ["MSG-8"]


def test_a_bounded_verdict_under_lost_shows_nothing_by_transfer() -> None:
    """``SeenFirst`` with ``Y`` sent back to ``a``: the search under LoST gives
    no number of rounds, so its verdict is bounded, which never means safe.
    Every pair of producers is mutually visible, so the protocol is shown
    safe on one line all the same, with no bound."""
    spec = json.loads((ROOT / "tests/wire/vectors/safety.json").read_text())["protocols"]["SeenFirst"]
    source = "\n".join(spec["charter"]) if isinstance(spec["charter"], list) else spec["charter"]
    protocol = _one(source.replace("c -> b.Y", "c -> a.Y"))
    transfer = safety_under_lost(protocol, max_states=MAX_STATES)
    assert transfer.verdict is Verdict.BOUNDED
    result = line_safety(protocol, transfer, max_states=MAX_STATES)
    assert result.shown_by == (V,)
    assert not result.exposed_search.covered
    assert doubles_on_one_line(protocol, {"s": 2, "r": 2})[0] == set()
