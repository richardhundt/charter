"""Safety on one line (``spall.line_safety``): the property and its checks.

Decided on 2026-11-24 (``docs/founding.md``, open point 2): a protocol is
accepted when it is shown safe on one line, by transfer from LoST's role
histories or by mutual visibility.  The specification defines the property
once (no second production in any run on one line); the two are proved
sufficient checks for it (``docs/theory/one_line_safety_proofs.md``, hand
proofs, not mechanically checked).

What these tests hold:

* which pairs of producers are exposed, on protocols written for each case;
* which checks show each example protocol safe, against its verdict under
  LoST;
* the property itself, by walking every run on one line at a small palette:
  a protocol a check shows safe has no second production there, and the
  controls no check shows safe do have one, or (the known gap) have none.

The example protocols are the proof reader's, from the scripts under
``experiments/``; the walk follows ``experiments/one_line_safety.py``.
"""

from __future__ import annotations

import json
from itertools import product
from pathlib import Path

import pytest

from spall.charter import compile_charter
from spall.history import History, Instance, is_enabled
from spall.line_safety import Check, Exposed, exposed_pairs, line_safety
from spall.models import Designation, Protocol
from spall.search import Verdict, verdicts
from spall.synthetic import synthetic_value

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
LOST_HOME = """protocol LostHome {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; r: String @key; q: String; p: String; }
  messages {
    a -> b.Mint { in id; out r; out q; }
    b -> a.Use { in id; in q; out p; }
  }
}"""


def _one(source: str) -> Protocol:
    (protocol,) = compile_charter(source).values()
    return protocol


def _fixture(path: str, name: str) -> Protocol:
    return compile_charter((ROOT / path).read_text())[name]


# -- the walk of one line -------------------------------------------------------------------


def doubles_on_one_line(protocol: Protocol, sizes: dict[str, int]) -> tuple[set[tuple[str, str]], int]:
    """Every run of *protocol* on one line, up to its first second production,
    with ``sizes[name]`` values for a parameter (one where not given) and one
    seed known to every role.  Returns the pairs (earlier message, later
    message) of the second productions met, and the number of lines held.

    An instance is appended when it is enabled in its sender's view of the
    line: the instances that role sent or received, and the seed.  A second
    production is an instance that shares an output with an earlier one and
    agrees with it on every key both carry.
    """
    keys = {p.name for p in protocol.key_params}
    domains = {
        p.name: [synthetic_value(p.datatype, p.name, i) for i in range(sizes.get(p.name, 1))]
        for p in protocol.parameters
    }
    seed = {p.name: domains[p.name][0] for p in protocol.parameters if p.is_ is Designation.IN}
    rows: list[Instance] = []
    ends: list[tuple[str, str]] = []
    outputs: list[set[str]] = []
    for message in protocol.messages:
        carried = [a.name for a in message.parameters if a.is_ is not Designation.NIL]
        for values in product(*(domains[name] for name in carried)):
            rows.append(Instance(message.name, dict(zip(carried, values, strict=True))))
            ends.append((message.sender, message.receiver))
            outputs.append({a.name for a in message.parameters if a.is_ is Designation.OUT})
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
                assert len(seen) < MAX_STATES, f"{protocol.name}: more than {MAX_STATES} lines"
                seen.add(longer)
                queue.append(longer)
    return found, len(seen)


# -- which pairs of producers are exposed ---------------------------------------------------

PAIR = """protocol Pair {{
  roles {{ a: Agent; b: Agent; c: Agent; }}
  bindings {{ id: String @key @external; p: String; q: String; }}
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
    assert list(exposed_pairs(_one(PAIR.format(first=first, second=second)))) == exposed


def test_two_minters_of_a_key_are_a_pair_of_producers() -> None:
    assert exposed_pairs(_one(EITHER_OPENS)) == ()
    apart = EITHER_OPENS.replace("roles { buyer: Agent; seller: Agent; }", "roles { buyer: Agent; seller: Agent; broker: Agent; }")
    apart = apart.replace("seller -> buyer.Ask ", "seller -> broker.Ask")
    assert Exposed("Ask", "Bid", "id") in exposed_pairs(_one(apart))


# -- which checks show each protocol safe, and what the line does ----------------------------

T, V = Check.TRANSFER, Check.VISIBILITY

CASES = [
    # name, protocol, verdict under LoST, exposed pairs, checks, palette, second productions on the line
    ("EitherOpens", lambda: _one(EITHER_OPENS), Verdict.UNSAFE, [], (V,), {"id": 2}, set()),
    ("SplitSeed", lambda: _one(SPLIT_SEED), Verdict.UNSAFE, [], (V,), {"p": 2}, set()),
    ("CoOutput", lambda: _one(CO_OUTPUT), Verdict.SAFE, [], (T, V), {"r": 2}, set()),
    ("BuyerOrSellerOffer", lambda: _fixture("tests/bspl/protocols/canonical.charter", "BuyerOrSellerOffer"),
     Verdict.SAFE, [], (T, V), {}, set()),
    ("TokenChoice", lambda: _one(TOKEN_CHOICE), Verdict.SAFE, [Exposed("X", "Y", "p")], (T,), {"id": 2}, set()),
    ("Refund", lambda: _fixture("tests/bspl/protocols/refund.charter", "Refund"), Verdict.SAFE, None, (T,), {}, set()),
    ("MixedPairs", lambda: _one(MIXED_PAIRS), Verdict.UNSAFE, [Exposed("Qa", "Qb", "q")], (), {"id": 2}, set()),
    ("Coincident", lambda: _one(COINCIDENT), Verdict.UNSAFE, [Exposed("M2", "P", "p")], (), {"r": 2}, set()),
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
    transfer, _ = verdicts(protocol, max_states=MAX_STATES)
    assert transfer.verdict is under_lost
    result = line_safety(protocol, transfer)
    assert result.key_integrity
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


def test_a_protocol_shown_by_neither_check_can_still_be_free_of_second_productions() -> None:
    """The known gap: ``MixedPairs`` and ``Coincident`` have no second
    production on the lines walked, and neither check shows them safe.  Not
    shown safe is not unsafe; a stronger check may show them."""
    for source, sizes in ((MIXED_PAIRS, {"id": 2}), (COINCIDENT, {"r": 2})):
        protocol = _one(source)
        result = line_safety(protocol, verdicts(protocol, max_states=MAX_STATES)[0])
        assert not result.shown
        assert doubles_on_one_line(protocol, sizes)[0] == set()


def test_mutual_visibility_needs_key_integrity() -> None:
    """``LostHome``: no two messages produce the same parameter, so no pair is
    exposed; ``Use`` reads ``q`` without carrying its key ``r``, so key
    integrity fails, and the line does hold a second production of ``p``."""
    protocol = _one(LOST_HOME)
    transfer, _ = verdicts(protocol, max_states=MAX_STATES)
    result = line_safety(protocol, transfer)
    assert result.exposed == ()
    assert not result.key_integrity
    assert V not in result.shown_by and not result.shown
    found, _ = doubles_on_one_line(protocol, {"r": 2, "q": 2, "p": 2})
    assert ("Use", "Use") in found


def test_a_bounded_verdict_under_lost_shows_nothing_by_transfer() -> None:
    """``SeenFirst`` with ``Y`` sent back to ``a``: the search under LoST gives
    no number of rounds, so its verdict is bounded, which never means safe.
    Every pair of producers is mutually visible, so the protocol is shown
    safe on one line all the same, with no bound."""
    spec = json.loads((ROOT / "tests/wire/vectors/safety.json").read_text())["protocols"]["SeenFirst"]
    source = "\n".join(spec["charter"]) if isinstance(spec["charter"], list) else spec["charter"]
    protocol = _one(source.replace("c -> b.Y", "c -> a.Y"))
    transfer, _ = verdicts(protocol, max_states=MAX_STATES)
    assert transfer.verdict is Verdict.BOUNDED
    result = line_safety(protocol, transfer)
    assert result.shown_by == (V,)
    assert doubles_on_one_line(protocol, {"s": 2, "r": 2})[0] == set()
