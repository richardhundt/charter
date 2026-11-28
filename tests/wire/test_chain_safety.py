"""The safety of a chain of keys by constraints (record 0024, issue 114 step
2), and of two kinds of round under one task (record 0025, issue 135 step
2), over ``vectors/chain_safety.json``.

The file gives, for every protocol of ``vectors/rounds.json``, the named
chains and the named protocols of two kinds, the chain and the kinds
:func:`flint.verifier.rounds.rounds` names, with the count of each kind
(:func:`tests.wire.checks.kind_counts`); for the named cases, the chains
drawn from ``vectors/chains.json``'s seeds and the protocols of two kinds
drawn from its sibling seeds the whole result of
:func:`flint.verifier.constraints.safety.series`; and the result of
:func:`flint.verifier.constraints.safety.safety` at fixed capacities of two
kinds.  The Rust plane reads the same file
(``crates/flint-wire/tests/chain_safety.rs``).  Here each count of a chain
is also checked against section 2.1's definition of ``D_i``
(``docs/theory/key_shapes_proofs.md``), read by depth, and each count of a
kind against section 4.1's ``d_j``; every run reported replays; for a task
with rounds the series is today's, as ``vectors/safety.json`` pinned it; and
the series of two kinds is compared with the rules as code.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache
from typing import Any

import pytest

from flint.ail import compile_charter
from flint.verifier.constraints.safety import Series, safety, series
from flint.model.models import Designation
from flint.model.protocol import Protocol
from flint.verifier.rounds import Basis, rounds
from flint.verifier.runs import Step
from flint.model.synthetic import domain_size
from tests.wire.checks import (
    chain,
    conflict_replays,
    kind_counts,
    rules_graph,
    safety_result,
    series_result,
    two_kinds,
    vector_protocol,
)
from tests.wire.generated import (
    CHAIN_LIMIT,
    CHAIN_PICK,
    CHAIN_SAFETY_BUDGET,
    CHAIN_SAFETY_CASES,
    CHAIN_SAFETY_FIXED,
    CHAIN_SAFETY_PROTOCOLS,
    CHAIN_SAFETY_VECTOR,
    CHAIN_SEEDS,
    CHAIN_VECTOR,
    SIBLING_SEEDS,
)

VECTORS = json.loads(CHAIN_SAFETY_VECTOR.read_text())
GENERATED = json.loads(CHAIN_VECTOR.read_text())["generated"]
SIBLINGS = json.loads(CHAIN_VECTOR.read_text())["siblings"]


@cache
def _protocol(name: str) -> Protocol:
    return vector_protocol(name, VECTORS["protocols"][name])


@cache
def _drawn(seed: int) -> Protocol:
    case = next(c for c in GENERATED if c["seed"] == seed)
    return compile_charter("\n".join(case["protocol"]["charter"]) + "\n")["G"]


@cache
def _drawn_kinds(seed: int) -> Protocol:
    case = next(c for c in SIBLINGS if c["seed"] == seed)
    return compile_charter("\n".join(case["protocol"]["charter"]) + "\n")["G"]


def _chains() -> list[tuple[str, Protocol]]:
    """Every chain of the file: the named protocols that form one, and the
    drawn ones."""
    named = [(name, _protocol(name)) for name, keys in VECTORS["chains"].items() if keys]
    return named + [(f"seed {c['seed']}", _drawn(c["seed"])) for c in GENERATED]


def test_the_file_holds_the_protocols() -> None:
    assert VECTORS["protocols"] == CHAIN_SAFETY_PROTOCOLS
    assert list(VECTORS["chains"]) == list(VECTORS["kinds"]) == list(VECTORS["kind_counts"]) == list(CHAIN_SAFETY_PROTOCOLS)


@pytest.mark.parametrize("name", list(CHAIN_SAFETY_PROTOCOLS))
def test_the_chain_rounds_names(name: str) -> None:
    """The file's chain; a chain is the one step 1 reads from the messages
    (:func:`tests.wire.checks.chain`), and its keys are the keys counted."""
    number = rounds(_protocol(name))
    assert list(number.chain) == VECTORS["chains"][name]
    if number.chain:
        assert number.basis in (Basis.PROVED, Basis.ARGUED)
        assert number.chain == chain(_protocol(name))
        assert sorted(number.chain) == sorted(c.key for c in number.keys)


def test_what_the_chains_are() -> None:
    """Every task with rounds of ``rounds.json`` is a chain of depth one, the
    chains of three keys are the named ones, every chain is proved (record
    0024) and so are two kinds of round (record 0025), ``OutOfOrder``'s chain
    is not its order of keys, and two kinds of round or a first key never
    bound make no chain; the second stays argued."""
    chains = VECTORS["chains"]
    proved = [n for n in chains if rounds(_protocol(n)).basis is Basis.PROVED]
    chained = [n for n, keys in chains.items() if keys]
    assert sorted(proved) == sorted(chained + [n for n, keys in VECTORS["kinds"].items() if keys])
    assert len(chained) == 33
    assert len([n for n, keys in chains.items() if len(keys) == 1]) == 22
    assert sorted(n for n, keys in chains.items() if len(keys) == 2) == [
        "DoneStuck", "FiniteUnderTwo", "GivenDeepValue", "HiddenBad", "MintTwice", "MintTwiceOne", "NeedThree",
        "NewPrefix", "NullRelay", "OutOfOrder", "ThreeLevels",
    ]
    assert [c.key for c in rounds(_protocol("OutOfOrder")).keys] == ["q", "r"]
    assert chains["OutOfOrder"] == ["r", "q"]
    assert rounds(_protocol("TwoKinds")).basis is Basis.PROVED and chains["TwoKinds"] == []
    assert rounds(_protocol("ThreeKinds")).basis is Basis.ARGUED and chains["ThreeKinds"] == []


@pytest.mark.parametrize("name", list(CHAIN_SAFETY_PROTOCOLS))
def test_the_kinds_rounds_names(name: str) -> None:
    """The file's kinds and their counts; two kinds are the round keys step 1
    reads from the messages (:func:`tests.wire.checks.two_kinds`, which does
    not look at the breaches, so ``Sib`` passes it and has no kinds), make no
    chain, and have the basis *proved*, with section 4.1's count of each kind
    as the count of its key and every pair kept (record 0025, issue 135 step
    4)."""
    protocol = _protocol(name)
    number = rounds(protocol)
    assert list(number.kinds) == VECTORS["kinds"][name]
    assert list(kind_counts(protocol)) == VECTORS["kind_counts"][name]
    if number.kinds:
        assert two_kinds(protocol) and number.kinds == chain(protocol) and not number.chain
        assert number.basis is Basis.PROVED
        assert [c.key for c in number.keys] == list(number.kinds)
        assert all(p.way is None for c in number.keys for p in c.pairs)


def test_what_the_kinds_are() -> None:
    """The protocols of two kinds are ``TwoKinds`` and those named for
    record 0025; ``ThreeKinds``, with three kinds under one task, is not one,
    nor any protocol of ``rounds.json``."""
    assert [n for n, keys in VECTORS["kinds"].items() if keys] == [
        "TwoKinds", "SiblingKeys", "Listing14", "SiblingGate", "RelayRows", "RelayStop", "AliasTeacher", "AliasBlocker",
    ]


def _section_4_1(protocol: Protocol, kinds: tuple[str, ...]) -> list[int]:
    """``d_j`` for each kind of *kinds*, read from section 4.1: the triples
    ``(j, X, p)`` where a message of the kind carries a value of ``p``, ``in``
    or ``out``, ``p`` the task key or a parameter of the task's scope, and
    ``X`` its sender or receiver, the values supplied from outside left out.
    A parameter is of the task's scope when a message binds it ``out`` with
    neither kind's key, or, when none binds it, the messages carrying it do
    not all carry one kind's key."""
    task = next(p.name for p in protocol.key_parameters() if p.name not in kinds)
    outside = {p.name for p in protocol.parameters if p.is_ is Designation.IN}

    def of_kind(m: Any, k: str) -> bool:
        return any(mp.name == k for mp in m.parameters)

    def task_scope(p: str) -> bool:
        if p == task:
            return True
        if p in kinds:
            return False
        binders = [m for m in protocol.messages if any(mp.name == p and mp.is_ is Designation.OUT for mp in m.parameters)]
        carriers = [m for m in protocol.messages if of_kind(m, p)]
        if binders:
            return not any(of_kind(m, k) for m in binders for k in kinds)
        return not any(all(of_kind(m, k) for m in carriers) for k in kinds)

    counts: list[int] = []
    for k in kinds:
        triples = {
            (role, mp.name)
            for m in protocol.messages if of_kind(m, k)
            for mp in m.parameters if mp.is_ is not Designation.NIL and mp.name not in outside and task_scope(mp.name)
            for role in (m.sender, m.receiver)
        }
        counts.append(len(triples))
    return counts


def _kinds() -> list[tuple[str, Protocol]]:
    """Every protocol of two kinds of the file: the named ones and the drawn
    ones."""
    named = [(name, _protocol(name)) for name, keys in VECTORS["kinds"].items() if keys]
    return named + [(f"seed {c['seed']}", _drawn_kinds(c["seed"])) for c in SIBLINGS]


@pytest.mark.parametrize(("name", "protocol"), _kinds(), ids=[n for n, _ in _kinds()])
def test_the_count_is_section_4_1s(name: str, protocol: Protocol) -> None:
    """Each kind's count is section 4.1's ``d_j``, senders included."""
    assert list(kind_counts(protocol)) == _section_4_1(protocol, rounds(protocol).kinds)


def test_the_counts_of_record_0025() -> None:
    """The counts the record and the plan give: ``SiblingKeys`` (2, 2),
    Listing 14 with its ``id`` supplied (0, 0), ``RelayRows`` and
    ``RelayStop`` (6, 4), ``SiblingGate`` and ``TwoKinds`` (2, 2)."""
    counts = {
        n: kind_counts(_protocol(n))
        for n in ("SiblingKeys", "Listing14", "RelayRows", "RelayStop", "SiblingGate", "TwoKinds")
    }
    assert counts == {
        "SiblingKeys": (2, 2), "Listing14": (0, 0), "RelayRows": (6, 4), "RelayStop": (6, 4),
        "SiblingGate": (2, 2), "TwoKinds": (2, 2),
    }


def _section_2_1(protocol: Protocol, keys: tuple[str, ...]) -> list[int]:
    """``D_i`` for each level ``i`` of the chain *keys* (the first key first),
    read from section 2.1: the distinct pairs ``(p, X)`` where a message at
    depth ``i`` or deeper takes ``p`` ``in`` and ``X`` receives it, ``p`` a key
    of the parent prefix ``k0 … k(i−1)`` or a parameter whose home lies in it,
    less the pairs with an outside witness, those whose receiver sends every
    mint of ``ki`` with ``p`` ``in``, and those where ``p`` is ``in`` on every
    mint of ``ki`` and the receiver sends every producer of ``p``."""
    adorn = {m.name: {mp.name: mp.is_ for mp in m.parameters} for m in protocol.messages}
    external = {p.name for p in protocol.parameters if p.is_ is Designation.IN}
    depth = {m.name: sum(1 for k in keys if k in adorn[m.name]) - 1 for m in protocol.messages}
    home: dict[str, int] = {}
    for p in protocol.parameters:
        if p.name in keys:
            continue
        bound = [depth[m.name] for m in protocol.messages if adorn[m.name].get(p.name) is Designation.OUT]
        carried = [depth[m.name] for m in protocol.messages if p.name in adorn[m.name]]
        home[p.name] = bound[0] if bound else min(carried, default=-1)
    counts: list[int] = []
    for i in range(1, len(keys)):
        prefix = keys[:i]
        mints = [m for m in protocol.messages if adorn[m.name].get(keys[i]) is Designation.OUT]
        kept: set[tuple[str, str]] = set()
        for m in protocol.messages:
            if depth[m.name] < i:
                continue
            for p, a in adorn[m.name].items():
                if a is not Designation.IN or not (p in prefix or p in home and home[p] < i):
                    continue
                on_every_mint = all(adorn[x.name].get(p) is Designation.IN for x in mints)
                producers = [x for x in protocol.messages if adorn[x.name].get(p) is Designation.OUT]
                if p in external or on_every_mint and all(x.sender == m.receiver for x in mints):
                    continue
                if on_every_mint and producers and all(x.sender == m.receiver for x in producers):
                    continue
                kept.add((p, m.receiver))
        counts.append(len(kept))
    return counts


@pytest.mark.parametrize(("name", "protocol"), _chains(), ids=[n for n, _ in _chains()])
def test_the_count_is_section_2_1s(name: str, protocol: Protocol) -> None:
    """Each level's count is section 2.1's ``D_i``, taken by depth."""
    number = rounds(protocol)
    counts = {c.key: c.count for c in number.keys}
    assert [counts[k] for k in number.chain] == _section_2_1(protocol, (*number.entry, *number.chain))


# -- the series: the file's results, the named chains, depth one ---------------------

CASES = VECTORS["cases"]
DRAWN = VECTORS["generated"]
SAFETY = json.loads((CHAIN_SAFETY_VECTOR.parent / "safety.json").read_text())


def test_the_file_holds_the_cases() -> None:
    assert [(c["name"], c["protocol"], c["max_states"], c["why"]) for c in CASES] == list(CHAIN_SAFETY_CASES)
    assert VECTORS["max_states"] == CHAIN_SAFETY_BUDGET
    assert [c["seed"] for c in DRAWN] == [c["seed"] for c in GENERATED] == list(CHAIN_SEEDS)
    assert [c["seed"] for c in VECTORS["siblings"]] == [c["seed"] for c in SIBLINGS] == list(SIBLING_SEEDS)
    assert [
        (c["protocol"], tuple(n for _, n in c["kinds"]), c["max_states"], c["why"]) for c in VECTORS["fixed"]
    ] == list(CHAIN_SAFETY_FIXED)


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_a_case(case: dict[str, Any]) -> None:
    """The whole result: the chain, the counts, the bounds, every point of the
    series with its count and the conflict with its run."""
    assert series_result(_protocol(case["protocol"]), case["max_states"]) == case["expect"]


@pytest.mark.parametrize("case", DRAWN, ids=[str(c["seed"]) for c in DRAWN])
def test_a_drawn_chain(case: dict[str, Any]) -> None:
    assert series_result(_drawn(case["seed"]), VECTORS["max_states"]) == case["expect"]


@pytest.mark.parametrize("case", VECTORS["siblings"], ids=[str(c["seed"]) for c in VECTORS["siblings"]])
def test_a_drawn_protocol_of_two_kinds(case: dict[str, Any]) -> None:
    assert series_result(_drawn_kinds(case["seed"]), VECTORS["max_states"]) == case["expect"]


FIXED = VECTORS["fixed"]


@pytest.mark.parametrize(
    "case",
    [pytest.param(c, marks=pytest.mark.slow) if c["max_states"] > CHAIN_SAFETY_BUDGET else c for c in FIXED],
    ids=[f"{c['protocol']} at {tuple(n for _, n in c['kinds'])}" for c in FIXED],
)
def test_at_fixed_capacities(case: dict[str, Any]) -> None:
    """``RelayRows`` (section 4.1): none at (1, 1) and (2, 1) before any
    support; none at (1, 2), after 126,411 supports, marked ``slow``; a
    conflict on ``q`` at (2, 2) in 255,213 supports, marked ``slow``, which
    replays."""
    protocol = _protocol(case["protocol"])
    kinds = tuple((k, n) for k, n in case["kinds"])
    assert safety_result(protocol, kinds, case["max_states"]) == case["expect"]
    if case["expect"]["conflict"] is not None:
        (inner, n), beside = kinds
        found = safety(protocol, inner, rounds=n, beside=beside, max_states=case["max_states"])
        assert found.conflict is not None and found.conflict.parameter == "q"
        conflict_replays(protocol, found.conflict)


@cache
def _series(name: str) -> Series:
    """The series of the case named *name*, at the budget of the case."""
    [case] = [c for c in CASES if c["name"] == name]
    return series(_protocol(case["protocol"]), max_states=case["max_states"])


def _children(run: tuple[Step, ...], key: str) -> set[Any]:
    return {s.keys[key] for s in run if key in s.keys}


def test_three_levels() -> None:
    """Record 0024's confirmation: a conflict on ``g`` from one round with two
    steps, found at those capacities; none from two rounds with one step
    each."""
    found = _series("ThreeLevels")
    assert [x.capacities for x in found.limits] == [(1, 1), (1, 2)]
    assert found.conflict is not None and found.conflict.parameter == "g"
    assert (len(_children(found.conflict.run, "r")), len(_children(found.conflict.run, "q"))) == (1, 2)
    two = safety(_protocol("ThreeLevels"), "r", rounds=2, below=(("q", 1),), max_states=CHAIN_SAFETY_BUDGET)
    assert two.finished and two.conflict is None


def test_need_three() -> None:
    """The second reader's chain: no conflict at one round with two steps, a
    conflict on ``g`` at three, its run three steps under one round."""
    found = _series("NeedThree")
    assert [(x.capacities, x.finished) for x in found.limits] == [((1, 1), True), ((1, 2), True), ((1, 3), True)]
    assert found.conflict is not None and found.conflict.parameter == "g"
    assert (len(_children(found.conflict.run, "r")), len(_children(found.conflict.run, "q"))) == (1, 3)


@pytest.mark.parametrize("name", ["MintTwice", "MintTwiceOne"])
def test_two_roles_mint_one_child(name: str) -> None:
    """Two roles that can mint ``q`` under one round: the second mints the
    first's value, also when ``q`` has one value and none is left (R-17A-8;
    part 2, A3)."""
    found = _series(name)
    c = found.conflict
    assert c is not None and (c.parameter, c.sender, c.second.message) == ("q", "b", "StepB")
    assert c.first.values["q"] == c.second.values["q"] == ("v1" if name == "MintTwiceOne" else "q_0")
    assert [x.capacities for x in found.limits] == [(1, 1)]


@pytest.mark.parametrize(
    "name",
    ["DoneStuck", "NewPrefix", "HiddenBad", "FiniteUnderTwo", "OutOfOrder", "SiblingKeys", "Listing14", "SiblingGate",
     "TwoKinds"],
)
def test_safe_within_the_bounds(name: str) -> None:
    found = _series(name)
    assert found.conflict is None and found.finished
    assert found.limits[-1].capacities == found.bounds


def test_the_budget_ends_the_series() -> None:
    found = series(_protocol("ThreeLevels"), max_states=100)
    assert not found.finished and found.conflict is None
    assert [(x.capacities, x.tried) for x in found.limits] == [((1, 1), 100)]


def test_a_chain_or_two_kinds_is_needed() -> None:
    """Replaces the test that two kinds make no series: they now have one."""
    with pytest.raises(ValueError, match="form neither a chain nor two kinds of round"):
        series(_protocol("ThreeKinds"), max_states=CHAIN_SAFETY_BUDGET)


def test_two_kinds_are_raised_together() -> None:
    """``RelayRows``' bounds are (7, 5); the series goes from (1, 1) to
    (2, 2), never through (1, 2) to (1, 5), and reports its conflict on
    ``q`` there, with two of each kind in its run."""
    found = _series("RelayRows")
    assert (found.kinds, found.bounds) == (("r", "s"), (7, 5))
    assert [x.capacities for x in found.limits] == [(1, 1), (2, 2)]
    assert found.conflict is not None and found.conflict.parameter == "q"
    assert (len(_children(found.conflict.run, "r")), len(_children(found.conflict.run, "s"))) == (2, 2)


def test_a_teacher_of_the_other_kind() -> None:
    """Section 2.4's control: in ``AliasTeacher`` the receipt of a column is
    the rival row minter's only teacher of ``t``, and the key conflict on
    ``r`` is found, with that receipt in its run; in ``AliasBlocker`` the
    rival has ``nil p``, which that receipt carries, and the pair is
    dismissed before any support.  The rules as code agree at (1, 1)."""
    teacher = _series("AliasTeacher")
    c = teacher.conflict
    assert c is not None and (c.parameter, c.sender, c.second.message) == ("r", "c", "RowB")
    assert any(s.message == "Column" and str(s.move) == "receive" for s in c.run)
    blocker = _series("AliasBlocker")
    assert blocker.conflict is None and [(x.capacities, x.tried) for x in blocker.limits] == [((1, 1), 0)]
    assert _oracle(_protocol("AliasTeacher"), [("r", 1), ("s", 1)]) is True
    assert _oracle(_protocol("AliasBlocker"), [("r", 1), ("s", 1)]) is False


def _runs() -> list[tuple[str, Protocol, int]]:
    named = [(c["name"], _protocol(c["protocol"]), c["max_states"]) for c in CASES if c["expect"]["conflict"]]
    drawn = [(f"seed {d['seed']}", _drawn(d["seed"]), VECTORS["max_states"]) for d in DRAWN if d["expect"]["conflict"]]
    kinds = [
        (f"kinds seed {d['seed']}", _drawn_kinds(d["seed"]), VECTORS["max_states"])
        for d in VECTORS["siblings"] if d["expect"]["conflict"]
    ]
    return named + drawn + kinds


@pytest.mark.parametrize(("name", "protocol", "budget"), _runs(), ids=[n for n, _, _ in _runs()])
def test_the_run_replays(name: str, protocol: Protocol, budget: int) -> None:
    """Every run reported replays with :mod:`flint.verifier.history` alone."""
    found = series(protocol, max_states=budget)
    assert found.conflict is not None
    conflict_replays(protocol, found.conflict)


def _depth_one() -> list[dict[str, Any]]:
    """The cases of ``safety.json`` the constraints decide with a round key."""
    return [
        c for c in SAFETY["cases"]
        if c["expect"]["by"] == "constraints" and len(rounds(vector_protocol(c["protocol"], SAFETY["protocols"][c["protocol"]])).chain) == 1
    ]


@pytest.mark.parametrize("case", _depth_one(), ids=lambda c: c["name"])
def test_depth_one_is_todays_safety(case: dict[str, Any]) -> None:
    """For a task with rounds, the series is the safety series of
    :func:`flint.verifier.search.verdicts`, as ``safety.json`` pinned it before
    this step: the same round limits, candidate supports and conflict."""
    found = series_result(vector_protocol(case["protocol"], SAFETY["protocols"][case["protocol"]]), case["max_states"])
    expect = case["expect"]
    assert found["limits"] == expect["searches"]
    assert found["conflict"] == expect["conflict"]


# -- against the oracle: the rules as code ------------------------------------------


def _oracle(protocol: Protocol, levels: list[tuple[str, int]]) -> bool | None:
    """Whether the graph of the rules as code at *levels* holds a conflict,
    or none when it passes :data:`~tests.wire.generated.CHAIN_PICK` states."""
    graph = rules_graph(protocol, levels, CHAIN_PICK)
    return None if graph is None else bool(graph.conflicts)


@dataclass(frozen=True)
class _Compared:
    """What the comparison of one chain with the oracle walked."""

    points: int
    """Points of the series the walk finished at, from the first."""
    bound: bool | None
    """Whether the walk at the bounds holds a conflict, none when it did not finish."""
    more: bool | None
    """The same at one more child of each parent, a finite key kept at its values."""
    deep: bool
    """A count of 2 or more on some level."""


_COMPARED: dict[str, _Compared] = {}


def _compared(name: str, protocol: Protocol) -> _Compared:
    if name not in _COMPARED:
        _COMPARED[name] = _compare(protocol)
    return _COMPARED[name]


def _compare(protocol: Protocol) -> _Compared:
    found = series(protocol, max_states=CHAIN_SAFETY_BUDGET)
    assert found.finished
    sizes = [domain_size(next(p.datatype for p in protocol.parameters if p.name == k)) for k in found.chain]
    walked = 0
    for x in found.limits:
        held = _oracle(protocol, list(zip(found.chain, x.capacities, strict=True)))
        if held is None:
            break
        last = x is found.limits[-1]
        assert held == (last and found.conflict is not None), f"at {x.capacities}"
        walked += 1
    bound = more = None
    if walked == len(found.limits):
        bound = _oracle(protocol, list(zip(found.chain, found.bounds, strict=True)))
    if bound is not None:
        plus = [b if n is not None and b == n else b + 1 for b, n in zip(found.bounds, sizes, strict=True)]
        more = _oracle(protocol, list(zip(found.chain, plus, strict=True)))
    unsafe = found.conflict is not None
    assert bound in (None, unsafe), "the verdict and the walk at the bounds differ"
    assert more in (None, unsafe), "a conflict at one more child of each parent than the bound"
    counts = {c.key: c.count for c in rounds(protocol).keys}
    return _Compared(walked, bound, more, any(counts[k] >= 2 for k in found.chain))


def _deep() -> list[tuple[str, Protocol]]:
    """The chains of three keys or more: named and drawn."""
    return [(n, p) for n, p in _chains() if len(rounds(p).chain) >= 2]


@pytest.mark.parametrize(("name", "protocol"), _deep(), ids=[n for n, _ in _deep()])
def test_against_the_rules(name: str, protocol: Protocol) -> None:
    """At each point of the series, in order, while the walk of the rules as
    code finishes within :data:`~tests.wire.generated.CHAIN_PICK` states: a
    conflict there exactly at the point the series reports one, so no smaller
    point holds one.  At the bounds and at one more child of each parent,
    where the walk finishes: a conflict exactly when the series is unsafe."""
    _compared(name, protocol)


def test_how_far_the_rules_reach() -> None:
    """How far the walk reaches: of the 50 chains of three keys or more it
    finishes at the bounds on 10 and at one more child of each parent too on
    4, two of them with a count of 2 or more on some level; on the one of
    those that is safe, no conflict at the bound and none at one more.  Where
    two levels both count 2 or more none fits (record 0024): there the bound
    rests on the proof."""
    compared = [_compared(n, p) for n, p in _deep()]
    both = [c for c in compared if c.more is not None]
    assert (len(compared), sum(c.bound is not None for c in compared), len(both)) == (51, 11, 4)
    assert sum(c.deep for c in both) == 2
    assert sum(c.bound is False for c in both) == 1


# -- two kinds against the oracle ----------------------------------------------------


@pytest.mark.parametrize("seed", SIBLING_SEEDS)
def test_a_drawn_protocol_of_two_kinds_against_the_rules(seed: int) -> None:
    """At each point of the series, in order, while the walk of the rules as
    code finishes within :data:`~tests.wire.generated.CHAIN_PICK` states: a
    conflict there exactly at the point the series reports one.  At each
    capacity ``vectors/chains.json`` pins for the seed, where the walk
    finishes within :data:`~tests.wire.generated.CHAIN_LIMIT` by
    construction: :func:`~flint.verifier.constraints.safety.safety` finds a
    conflict exactly when the walk holds one."""
    protocol = _drawn_kinds(seed)
    found = series(protocol, max_states=CHAIN_SAFETY_BUDGET)
    assert found.finished
    for x in found.limits:
        held = _oracle(protocol, list(zip(found.kinds, x.capacities, strict=True)))
        if held is None:
            break
        assert held == (x is found.limits[-1] and found.conflict is not None), f"at {x.capacities}"
    for case in next(c for c in SIBLINGS if c["seed"] == seed)["cases"]:
        (inner, n), beside = ((k, c) for k, c in case["kinds"])
        at = safety(protocol, inner, rounds=n, beside=beside, max_states=CHAIN_SAFETY_BUDGET)
        graph = rules_graph(protocol, [(k, c) for k, c in case["kinds"]], CHAIN_LIMIT)
        assert at.finished and graph is not None
        assert (at.conflict is not None) == bool(graph.conflicts), f"at {case['kinds']}"


def test_a_drawn_rival_mint() -> None:
    """Seed 28 draws a second minter of ``r`` from another role: ``Row`` by
    ``c`` beside ``OtherMint`` by ``a``, ``t`` supplied.  The series finds
    the key conflict on ``r`` at (1, 1), and the rules as code hold one
    there."""
    protocol = _drawn_kinds(28)
    assert {m.name for m in protocol.messages} >= {"Row", "OtherMint"}
    found = series(protocol, max_states=CHAIN_SAFETY_BUDGET)
    c = found.conflict
    assert c is not None and c.parameter == "r" and {c.first.message, c.second.message} == {"Row", "OtherMint"}
    assert [x.capacities for x in found.limits] == [(1, 1)]
    assert _oracle(protocol, [("r", 1), ("s", 1)]) is True
