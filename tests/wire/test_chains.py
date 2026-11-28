"""The machine with nested rounds, and with two kinds of round under one
task, against the rules as code (record 0024, issue 114 step 1; record 0025,
issue 135 step 1), over ``vectors/chains.json``.

At fixed capacities, a capacity for each round key at every parent, the
machine's graph (:func:`tests.wire.checks.machine_graph`) and the graph the
rules give (:func:`tests.wire.checks.rules_graph`) hold the same states, the
same states with a conflict, the same done states and the same states that
can reach a done one, as sets; and their numbers are the file's, to which the
Rust plane's machine is held (``crates/flint-wire/tests/chains.rs``).  The
chains: the vectors' ``ThreeLevels`` and ``DoneStuck``; the proofs'
``NewPrefix`` and ``HiddenBad`` (part 2, section 2.5); ``FiniteUnderTwo``, a
finite key under two parents; three tasks with rounds, a chain of depth one;
and the family :func:`tests.wire.generated.chained` draws from
:data:`~tests.wire.generated.CHAIN_SEEDS`.  Two kinds of round: the vectors'
``SiblingKeys`` and ``TwoKinds``; BSPL's Listing 14 with its ``id`` supplied;
``SiblingGate`` and ``RelayRows`` (``docs/theory/key_shapes_proofs.md``,
section 4.1); and the family :func:`tests.wire.generated.siblings` draws from
:data:`~tests.wire.generated.SIBLING_SEEDS`.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from flint.ail import compile_charter
from flint.verifier.constraints.machine import Machine
from flint.model.integrity import Severity, check_key_integrity
from flint.model.protocol import Protocol
from flint.verifier.rounds import rounds
from flint.model.synthetic import domain_size
from tests.wire.checks import Graph, chain, machine_graph, rules_graph, two_kinds
from tests.wire.generated import (
    CHAIN_LIMIT,
    CHAIN_SEEDS,
    CHAIN_VECTOR,
    NAMED_CHAINS,
    SIBLING_CAPACITIES,
    SIBLING_SEEDS,
    chained,
    siblings,
)

VECTORS = json.loads(CHAIN_VECTOR.read_text())
CASES = VECTORS["cases"]
GENERATED = VECTORS["generated"]
SIBLINGS = VECTORS["siblings"]
ROOT = Path(__file__).resolve().parents[2]


def _protocol(name: str, vector: str = "chains.json") -> Protocol:
    spec = json.loads((ROOT / "tests/wire/vectors" / vector).read_text())["protocols"][name]
    if "vector" in spec:
        return _protocol(name, spec["vector"])
    return compile_charter("\n".join(spec["charter"]) + "\n")[name]


@cache
def _drawn(seed: int, family: str = "generated") -> Protocol:
    case = next(c for c in VECTORS[family] if c["seed"] == seed)
    return compile_charter("\n".join(case["protocol"]["charter"]) + "\n")["G"]


def _levels(case: dict[str, Any]) -> list[tuple[str, int]]:
    """A case's round keys with their capacities: a chain's ``levels`` or
    two ``kinds``."""
    return [(k, n) for k, n in case["kinds" if "kinds" in case else "levels"]]


def _first(states: frozenset[Any]) -> list[Any]:
    """The least of *states*, fewest events first, to name a difference."""
    return sorted(min(states, key=lambda s: (len(s), sorted(s))))


def _compare(protocol: Protocol, levels: Sequence[tuple[str, int]], expect: dict[str, int]) -> Graph:
    """The machine's graph and the rules' are one, as sets, and their
    numbers are *expect*."""
    machine = machine_graph(protocol, levels, CHAIN_LIMIT)
    rules = rules_graph(protocol, levels, CHAIN_LIMIT)
    assert machine is not None and rules is not None, f"{protocol.name} at {levels} passes {CHAIN_LIMIT} states"
    for field in ("states", "conflicts", "done", "good"):
        mine, theirs = getattr(machine, field), getattr(rules, field)
        assert not mine - theirs, f"{field}: the machine's only, first {_first(mine - theirs)}"
        assert not theirs - mine, f"{field}: the rules' only, first {_first(theirs - mine)}"
    assert machine.counts() == expect
    return machine


def test_the_file_holds_the_chains() -> None:
    """The named chains and kinds at their capacities, a case of two kinds
    naming them ``kinds``, and the generators' seeds."""
    assert VECTORS["limit"] == CHAIN_LIMIT
    assert [(c["protocol"], "kinds" in c, _levels(c)) for c in CASES] == [
        (name, two_kinds(_protocol(name)), list(zip(chain(_protocol(name)), capacities, strict=True)))
        for name, (_, vectors) in NAMED_CHAINS.items()
        for capacities in vectors
    ]
    assert [c["seed"] for c in GENERATED] == list(CHAIN_SEEDS)
    assert [c["seed"] for c in SIBLINGS] == list(SIBLING_SEEDS)


@pytest.mark.parametrize("case", CASES, ids=[f"{c['protocol']}-{_levels(c)}" for c in CASES])
def test_a_named_chain(case: dict[str, Any]) -> None:
    """The machine and the rules give one graph, the file's numbers."""
    _compare(_protocol(case["protocol"]), _levels(case), case["expect"])


def test_the_proofs_chains_are_the_proofs() -> None:
    """``NewPrefix`` and ``HiddenBad`` are the text of the proofs, part 2."""
    proofs = (ROOT / "docs/theory/key_shapes_proofs.md").read_text()
    for name in ("NewPrefix", "HiddenBad"):
        [text] = [s for s in re.findall(r"```text\n(.*?)\n```", proofs, re.S) if s.startswith(f"protocol {name} ")]
        assert compile_charter(text + "\n")[name] == _protocol(name)


def test_three_levels() -> None:
    """Record 0024's confirmation: ``ThreeLevels`` has a conflict from one
    round with two steps, and none from two rounds with one step each."""
    counts = {tuple(n for _, n in c["levels"]): c["expect"]["conflicts"] for c in CASES if c["protocol"] == "ThreeLevels"}
    assert counts[(1, 2)] > 0
    assert counts[(2, 1)] == 0


def test_a_chain_of_depth_one_is_the_task_with_rounds() -> None:
    """The machine with no level below its rounds is the machine of rounds,
    slot for slot; a message that does not carry a prefix of the round keys
    is refused, and so is a capacity past a finite key's values."""
    p = _protocol("StopOther")
    a, b = Machine(p, "r", 2), Machine(p, "r", 2, ())
    assert [(s.message.name, s.position, s.copy) for s in a.slots] == [
        (s.message.name, s.position, s.copy) for s in b.slots
    ]
    assert (a.need, a.forbid, a.exclusive, a.key_observed, a.impossible) == (
        b.need, b.forbid, b.exclusive, b.key_observed, b.impossible
    )
    with pytest.raises(ValueError, match="not a prefix of the round keys"):
        Machine(_protocol("ThreeLevels"), "q", 1, (("r", 1),))
    with pytest.raises(ValueError, match="'s' has 2 values, fewer than 3 rounds"):
        Machine(_protocol("FiniteUnderTwo"), "r", 1, (("s", 3),))


@pytest.mark.parametrize("case", GENERATED, ids=[str(c["seed"]) for c in GENERATED])
def test_a_generated_chain(case: dict[str, Any]) -> None:
    """The generator draws the file's text: it passes record 0013 and is a
    chain; at each of its capacities the machine and the rules give one
    graph, the file's numbers."""
    seed = case["seed"]
    text = chained(seed)
    assert text.splitlines() == case["protocol"]["charter"]
    protocol = _drawn(seed)
    assert compile_charter(text)["G"] == protocol
    assert not [v for v in check_key_integrity(protocol) if v.severity is Severity.ERROR]
    number = rounds(protocol)
    # The chain is in its own order, the first key under the task and each
    # under the one before.  The counts are in the protocol's order of keys,
    # which is the order of names, so the two orders can differ.
    assert not number.breaches and number.chain == chain(protocol)
    assert sorted(c.key for c in number.keys) == sorted(chain(protocol))
    assert 2 <= len(case["cases"]) <= 3
    for c in case["cases"]:
        _compare(protocol, _levels(c), c["expect"])


def test_what_the_family_holds() -> None:
    """Forty seeds: twelve of four levels, the rest of three; a finite round
    key in most, a count of 2 or more in most; three or four roles."""
    drawn = [_drawn(c["seed"]) for c in GENERATED]
    depth = [len(chain(p)) for p in drawn]
    finite = [any(domain_size(next(q.datatype for q in p.parameters if q.name == k)) for k in chain(p)) for p in drawn]
    counts = [max(c.count for c in rounds(p).keys) for p in drawn]
    assert len(drawn) == 40
    assert depth.count(3) == 12 and depth.count(2) == 28
    assert sum(finite) == 28
    assert sum(n >= 2 for n in counts) == 36
    assert {len(p.roles) for p in drawn} == {3, 4}


@pytest.mark.parametrize("case", SIBLINGS, ids=[str(c["seed"]) for c in SIBLINGS])
def test_a_drawn_pair_of_kinds(case: dict[str, Any]) -> None:
    """The generator draws the file's text: it passes record 0013 and has
    two kinds of round under its task; at each capacity of
    :data:`~tests.wire.generated.SIBLING_CAPACITIES` that fits its keys'
    types the machine and the rules give one graph, the file's numbers."""
    seed = case["seed"]
    text = siblings(seed)
    assert text.splitlines() == case["protocol"]["charter"]
    protocol = _drawn(seed, "siblings")
    assert compile_charter(text)["G"] == protocol
    assert not [v for v in check_key_integrity(protocol) if v.severity is Severity.ERROR]
    number = rounds(protocol)
    assert two_kinds(protocol) and not number.breaches and tuple(c.key for c in number.keys) == chain(protocol)
    sizes = [domain_size(next(q.datatype for q in protocol.parameters if q.name == k)) for k in chain(protocol)]
    fits = [c for c in SIBLING_CAPACITIES if all(s is None or n <= s for n, s in zip(c, sizes, strict=True))]
    assert [tuple(n for _, n in _levels(c)) for c in case["cases"]] == fits and len(fits) >= 2
    for c in case["cases"]:
        _compare(protocol, _levels(c), c["expect"])


def test_what_the_family_of_kinds_holds() -> None:
    """Forty seeds: the task key supplied in 25, minted in the rest; a finite
    round key in 37, both unlimited in 3; three or four roles; a second
    minter of a kind's key in 8, a conflict the graphs find in 9."""
    drawn = [_drawn(c["seed"], "siblings") for c in SIBLINGS]
    supplied = [any(p.is_.value == "in" for p in d.parameters if p.name == "t") for d in drawn]
    finite = [any(domain_size(q.datatype) for q in d.parameters if q.name in ("r", "s")) for d in drawn]
    unlimited = [all(domain_size(q.datatype) is None for q in d.parameters if q.name in ("r", "s")) for d in drawn]
    rival = [any(m.name == "OtherMint" for m in d.messages) for d in drawn]
    conflicts = [any(c["expect"]["conflicts"] for c in s["cases"]) for s in SIBLINGS]
    assert len(drawn) == 40
    assert sum(supplied) == 25
    assert sum(finite) == 37 and sum(unlimited) == 3
    assert sum(rival) == 8
    assert sum(conflicts) == 9
    assert {len(p.roles) for p in drawn} == {3, 4}


def test_two_kinds_beside_each_other() -> None:
    """The layout of two kinds: the task, then the first kind's children,
    then the second's; each position names its key, so the first child of
    one kind is not the other's.  A slot of one kind counts every
    observation of the other (section 2.4's sibling table).  Refused: kinds
    with a level below them, kinds out of the protocol's order of keys, a
    message that carries both, and the widths of one first-level key."""
    p = _protocol("SiblingKeys")
    # The protocol's order of keys is the order of names: aID, then qID.
    m = Machine(p, "aID", 1, beside=("qID", 2))
    assert m.chain == () and m.kinds == ("aID", "qID") and m.capacities == (1, 2)
    assert [(s.message.name, s.position, s.copy) for s in m.slots] == [
        ("Start", (), None),
        ("Accept", (("aID", 0),), 0),
        ("Quote", (("qID", 0),), 0),
        ("Quote", (("qID", 1),), 1),
    ]
    with pytest.raises(ValueError, match="two kinds, not one key's"):
        _ = m.width
    with pytest.raises(ValueError, match="record 0025 does not decide that shape"):
        Machine(p, "aID", 1, (("qID", 1),), beside=("qID", 1))
    with pytest.raises(ValueError, match="not two kinds in the protocol's order of keys"):
        Machine(p, "qID", 1, beside=("aID", 1))
    both = compile_charter(
        "protocol Both { roles { a: Agent; b: Agent; } bindings { t: String @key; r: String @key; s: String @key; }"
        " messages { a -> b.Open { out t; } a -> b.Row { in t; out r; } b -> a.Column { in t; out s; }"
        " a -> b.Cell { in t; in r; in s; } } }\n"
    )["Both"]
    with pytest.raises(ValueError, match="Cell carries r, s, both kinds of round"):
        Machine(both, "r", 1, beside=("s", 1))
    r = Machine(_protocol("RelayRows"), "r", 1, beside=("s", 1))
    at = {s.message.name: i for i, s in enumerate(r.slots)}
    p1, _ = r.need[at["R1"]]  # b learns p1 at its row from C1, a column's
    assert p1 >> (2 * at["C1"] + 1) & 1
