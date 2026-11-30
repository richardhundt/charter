"""The constraints against the search on generated covered protocols (record
0021, issue 109 step 5), over ``vectors/generated.json``.

The vector holds, for each seed of a fixed list, the protocol
:func:`tests.wire.generated.charter` draws and the safety verdict
:func:`~flint.verifier.search.safety_under_lost` gives it.  For each seed: the
generator still draws the file's protocol; the verdict is the pinned one,
and the run it reports replays with :mod:`flint.verifier.history` alone; and
the search, the oracle, gives the same verdict, through the last round limit
at which it finishes within :data:`ORACLE_LIMIT` states (:data:`ORACLE_LAST`
pins it where that is short of the series).

``vectors/generated_outside.json`` holds the family of record 0023's shape
(:func:`tests.wire.generated.outside`); there the constraints and the search
are compared at one round and at two.

Until 2026-11-30 both files also held the liveness verdict under LoST, and
this module compared it with the search; that went with the code.
"""

from __future__ import annotations

import json
from collections import Counter
from functools import cache
from typing import Any

import pytest

from flint.ail import Charters
from flint.verifier.constraints.machine import Covered, coverage
from flint.verifier.constraints.safety import safety as by_constraints
from flint.model.protocol import Protocol
from flint.verifier.rounds import Basis, rounds
from flint.verifier.search import Safety, Verdict, safety_under_lost, search
from flint.verifier.synthetic import domain_size
from tests.wire.checks import conflict_replays, limits
from tests.wire.generated import BUDGET, OUTSIDE_SEEDS, OUTSIDE_VECTOR, SEEDS, VECTOR, charter, outside

VECTORS = json.loads(VECTOR.read_text())
CASES = VECTORS["cases"]
ORACLE_LIMIT = 20_000
"""The states the search, the oracle, holds at each round limit."""
ORACLE_LAST: dict[int, int] = {100: 4, 830: 1}
"""For each seed on which the search does not finish within
:data:`ORACLE_LIMIT` at every round limit a comparison asks of it, the last
round limit at which it does (measured for issue 118).  The comparisons run
through it and no further; within it the search must finish."""


@cache
def _protocol(seed: int) -> Protocol:
    case = next(c for c in CASES if c["seed"] == seed)
    return Charters().compile("\n".join(case["protocol"]["charter"]) + "\n")["G"]


@cache
def _safety(seed: int) -> Safety:
    return safety_under_lost(_protocol(seed), max_states=BUDGET)


def test_the_seeds() -> None:
    """The file holds the generator's seeds, at its budget."""
    assert [c["seed"] for c in CASES] == list(SEEDS)
    assert VECTORS["budget"] == BUDGET


@pytest.mark.parametrize("case", CASES, ids=[str(c["seed"]) for c in CASES])
def test_the_generator_draws_the_file(case: dict[str, Any]) -> None:
    """The generator gives the file's text, and the compiler a covered protocol."""
    text = charter(case["seed"])
    assert text.splitlines() == case["protocol"]["charter"]
    assert Charters().compile(text)["G"] == _protocol(case["seed"])
    assert isinstance(coverage(_protocol(case["seed"])), Covered)


@pytest.mark.parametrize("case", CASES, ids=[str(c["seed"]) for c in CASES])
def test_verdict(case: dict[str, Any]) -> None:
    """The pinned verdict, and the run it reports replays."""
    safety = _safety(case["seed"])
    assert {"verdict": str(safety.verdict), "by": str(safety.by)} == case["safety"]
    assert set(case) == {"seed", "protocol", "safety"}
    protocol = _protocol(case["seed"])
    if safety.conflict is not None:
        conflict_replays(protocol, safety.conflict)


@cache
def _safety_against_the_search(seed: int) -> bool:
    """At each round limit of the safety series, up to the one the verdict
    stopped at and no further than :data:`ORACLE_LAST` pins: the search
    finishes within :data:`ORACLE_LIMIT`, and finds a conflict exactly when
    the constraints found one there; every conflict of the search replays.
    Whether the whole series was compared."""
    protocol = _protocol(seed)
    safety = _safety(seed)
    last = limits(safety.searches)[-1]
    reach = min(last, ORACLE_LAST.get(seed, last))
    for n in range(1, reach + 1):
        found = search(protocol, rounds=n, max_states=ORACLE_LIMIT, reduced=True)
        assert found.finished, f"{seed} at {n}"
        if found.conflict is not None:
            conflict_replays(protocol, found.conflict)
        assert (found.conflict is not None) == (safety.verdict is Verdict.UNSAFE and n == last), f"{seed} at {n}"
    return reach == last


@pytest.mark.parametrize("case", CASES, ids=[str(c["seed"]) for c in CASES])
def test_the_constraints_against_the_search(case: dict[str, Any]) -> None:
    """Safety, the search's, through the last round limit at which the search
    finishes within :data:`ORACLE_LIMIT` (:data:`ORACLE_LAST`)."""
    _safety_against_the_search(case["seed"])


OUTSIDE_VECTORS = json.loads(OUTSIDE_VECTOR.read_text())
OUTSIDE = OUTSIDE_VECTORS["cases"]


@cache
def _outside_protocol(seed: int) -> Protocol:
    case = next(c for c in OUTSIDE if c["seed"] == seed)
    return Charters().compile("\n".join(case["protocol"]["charter"]) + "\n")["G"]


@cache
def _outside_safety(seed: int) -> Safety:
    return safety_under_lost(_outside_protocol(seed), max_states=BUDGET)


def test_the_outside_seeds() -> None:
    """The file of record 0023's family holds its seeds, at the budget."""
    assert [c["seed"] for c in OUTSIDE] == list(OUTSIDE_SEEDS)
    assert OUTSIDE_VECTORS["budget"] == BUDGET


@pytest.mark.parametrize("case", OUTSIDE, ids=[str(c["seed"]) for c in OUTSIDE])
def test_the_outside_family(case: dict[str, Any]) -> None:
    """The generator gives the file's text, of record 0023's shape: proved,
    the count zero, covered with ``r`` as the round key; the pinned verdict,
    and the run it reports replays."""
    seed = case["seed"]
    text = outside(seed)
    assert text.splitlines() == case["protocol"]["charter"]
    protocol = _outside_protocol(seed)
    number = rounds(protocol)
    assert number.basis is Basis.PROVED and [c.count for c in number.keys] == [0]
    assert coverage(protocol) == Covered(("r",))
    safety = _outside_safety(seed)
    assert {"verdict": str(safety.verdict), "by": str(safety.by)} == case["safety"]
    assert set(case) == {"seed", "protocol", "safety"}
    assert [x.rounds for x in safety.searches] == [(1,)]
    if safety.conflict is not None:
        conflict_replays(protocol, safety.conflict)


@cache
def _outside_against_the_search(seed: int) -> tuple[int, ...]:
    """At round limits one and two (one only for a single-valued ``r``):
    safety by the constraints, a conflict at both or at neither, and the
    search's at each.  Every run replays.  The limits at which the search
    finished within :data:`ORACLE_LIMIT`."""
    protocol = _outside_protocol(seed)
    safety = _outside_safety(seed)
    size = domain_size(next(p.type for p in protocol.parameters if p.name == "r"))
    finished: list[int] = []
    for n in range(1, min(2, size or 2) + 1):
        found = by_constraints(protocol, "r", rounds=n, max_states=ORACLE_LIMIT)
        assert found.finished
        assert (found.conflict is None) == (safety.verdict is Verdict.SAFE), f"{seed} at {n}"
        if found.conflict is not None:
            conflict_replays(protocol, found.conflict)
        oracle = search(protocol, rounds=n, max_states=ORACLE_LIMIT, reduced=True)
        if not oracle.finished:
            continue
        if oracle.conflict is not None:
            conflict_replays(protocol, oracle.conflict)
        assert (oracle.conflict is None) == (found.conflict is None), f"{seed} at {n}"
        finished.append(n)
    return tuple(finished)


@pytest.mark.parametrize("case", OUTSIDE, ids=[str(c["seed"]) for c in OUTSIDE])
def test_the_outside_family_against_the_search(case: dict[str, Any]) -> None:
    """Record 0023: one round decides; the constraints and the search agree
    at one round and at two, wherever the search finishes."""
    _outside_against_the_search(case["seed"])


def test_the_outside_family_gives_every_outcome() -> None:
    """Safe and unsafe, each with an unlimited and with a finite round key;
    the search finishes at one round on every seed and at two on every seed
    whose ``r`` has two values or more."""
    outcomes = Counter((c["safety"]["verdict"], '"' in c["protocol"]["charter"][2]) for c in OUTSIDE)
    assert outcomes == {("safe", False): 12, ("safe", True): 18, ("unsafe", False): 6, ("unsafe", True): 6}
    one = [c["seed"] for c in OUTSIDE if _outside_against_the_search(c["seed"]) == (1,)]
    assert [c["seed"] for c in OUTSIDE if _outside_against_the_search(c["seed"]) != (1, 2)] == one
    assert one == [16, 17, 21, 97, 130, 136, 173, 177, 193]


def test_the_search_finishes_on_most() -> None:
    """The comparison is made on most seeds, not a handful: safety in full on
    all but two, stopped short by :data:`ORACLE_LAST` where a search it needs
    reaches :data:`ORACLE_LIMIT`."""
    seeds = [c["seed"] for c in CASES]
    assert [s for s in seeds if not _safety_against_the_search(s)] == [100, 830]
