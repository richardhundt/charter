"""The constraints against the search on generated covered protocols (record
0021, issue 109 step 5), over ``vectors/generated.json``.

The vector holds, for each seed of a fixed list, the protocol
:func:`tests.wire.generated.charter` draws and the verdicts
:func:`~flint.verifier.search.verdicts` gives it.  The Rust plane reads the same
file (``crates/flint-wire/tests/safety.rs`` and ``liveness.rs``).  For each
seed: the generator still draws the file's protocol; the verdicts are the
pinned ones, and every run they report replays with :mod:`flint.verifier.history`
alone; and the search, the oracle, gives the same verdicts, through the last
round limit at which it finishes within :data:`ORACLE_LIMIT` states
(:data:`ORACLE_LAST` pins it where that is short of the series).

``vectors/generated_outside.json`` holds the family of record 0023's shape
(:func:`tests.wire.generated.outside`), read alike by both planes; there the
constraints and the search are compared at one round and at two.
"""

from __future__ import annotations

import json
from collections import Counter
from functools import cache
from typing import Any

import pytest

from flint.ail import Charters
from flint.verifier.constraints.histories import liveness as by_histories
from flint.verifier.constraints.machine import Covered, coverage
from flint.verifier.constraints.safety import safety as by_constraints
from flint.model.protocol import Protocol
from flint.verifier.rounds import Basis, rounds
from flint.verifier.search import Life, Liveness, Rests, Safety, Verdict, search, verdicts
from flint.model.synthetic import domain_size
from tests.wire.checks import conflict_replays, limits, liveness_by_search, witness_replays
from tests.wire.generated import BUDGET, OUTSIDE_SEEDS, OUTSIDE_VECTOR, SEEDS, VECTOR, charter, outside

VECTORS = json.loads(VECTOR.read_text())
CASES = VECTORS["cases"]
ORACLE_LIMIT = 20_000
"""The states the search, the oracle, holds at each round limit."""
ORACLE_LAST: dict[int, int] = {2: 2, 7: 2, 37: 1, 68: 2, 100: 4, 830: 1}
"""For each seed on which the search does not finish within
:data:`ORACLE_LIMIT` at every round limit a comparison asks of it, the last
round limit at which it does (measured for issue 118; the same on the Rust
plane, ``tests/safety.rs`` and ``tests/liveness.rs``).  The comparisons run
through it and no further; within it the search must finish."""


@cache
def _protocol(seed: int) -> Protocol:
    case = next(c for c in CASES if c["seed"] == seed)
    return Charters().compile("\n".join(case["protocol"]["charter"]) + "\n")["G"]


@cache
def _verdicts(seed: int) -> tuple[Safety, Liveness]:
    return verdicts(_protocol(seed), max_states=BUDGET)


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
    """The pinned verdicts, and every run reported replays."""
    safety, liveness = _verdicts(case["seed"])
    assert {"verdict": str(safety.verdict), "by": str(safety.by)} == case["safety"]
    assert {
        "verdict": str(liveness.verdict),
        "rests": None if liveness.rests is None else str(liveness.rests),
        "reason": None if liveness.reason is None else str(liveness.reason),
        "by": str(liveness.by),
    } == case["liveness"]
    protocol = _protocol(case["seed"])
    if safety.conflict is not None:
        conflict_replays(protocol, safety.conflict)
    if liveness.witness is not None:
        witness_replays(protocol, liveness.witness)


@cache
def _safety_against_the_search(seed: int) -> bool:
    """At each round limit of the safety series, up to the one the verdict
    stopped at and no further than :data:`ORACLE_LAST` pins: the search
    finishes within :data:`ORACLE_LIMIT`, and finds a conflict exactly when
    the constraints found one there; every conflict of the search replays.
    Whether the whole series was compared."""
    protocol = _protocol(seed)
    safety = _verdicts(seed)[0]
    last = limits(safety.searches)[-1]
    reach = min(last, ORACLE_LAST.get(seed, last))
    for n in range(1, reach + 1):
        found = search(protocol, rounds=n, max_states=ORACLE_LIMIT, reduced=True)
        assert found.finished, f"{seed} at {n}"
        if found.conflict is not None:
            conflict_replays(protocol, found.conflict)
        assert (found.conflict is not None) == (safety.verdict is Verdict.UNSAFE and n == last), f"{seed} at {n}"
    return reach == last


@cache
def _liveness_against_the_search(seed: int) -> bool | None:
    """For a safe protocol, liveness and what it rests on, the search's,
    through the round limit :data:`ORACLE_LAST` pins (a failure found by then
    is compared, *live* only from the whole series); whether the search gave
    a verdict.  None for an unsafe one, whose liveness is not asked."""
    safety, liveness = _verdicts(seed)
    if safety.verdict is not Verdict.SAFE:
        return None
    oracle = liveness_by_search(_protocol(seed), ORACLE_LIMIT, last=ORACLE_LAST.get(seed))
    if oracle is None:
        return False
    assert (liveness.verdict, liveness.rests) == oracle, seed
    return True


@pytest.mark.parametrize("case", CASES, ids=[str(c["seed"]) for c in CASES])
def test_the_constraints_against_the_search(case: dict[str, Any]) -> None:
    """Safety, then for a safe protocol liveness and what it rests on, the
    search's, through the last round limit at which the search finishes
    within :data:`ORACLE_LIMIT` (:data:`ORACLE_LAST`)."""
    _safety_against_the_search(case["seed"])
    _liveness_against_the_search(case["seed"])


OUTSIDE_VECTORS = json.loads(OUTSIDE_VECTOR.read_text())
OUTSIDE = OUTSIDE_VECTORS["cases"]


@cache
def _outside_protocol(seed: int) -> Protocol:
    case = next(c for c in OUTSIDE if c["seed"] == seed)
    return Charters().compile("\n".join(case["protocol"]["charter"]) + "\n")["G"]


@cache
def _outside_verdicts(seed: int) -> tuple[Safety, Liveness]:
    return verdicts(_outside_protocol(seed), max_states=BUDGET)


def test_the_outside_seeds() -> None:
    """The file of record 0023's family holds its seeds, at the budget."""
    assert [c["seed"] for c in OUTSIDE] == list(OUTSIDE_SEEDS)
    assert OUTSIDE_VECTORS["budget"] == BUDGET


@pytest.mark.parametrize("case", OUTSIDE, ids=[str(c["seed"]) for c in OUTSIDE])
def test_the_outside_family(case: dict[str, Any]) -> None:
    """The generator gives the file's text, of record 0023's shape: proved,
    the count zero, covered with ``r`` as the round key; the pinned verdicts,
    and every run reported replays."""
    seed = case["seed"]
    text = outside(seed)
    assert text.splitlines() == case["protocol"]["charter"]
    protocol = _outside_protocol(seed)
    number = rounds(protocol)
    assert number.basis is Basis.PROVED and [c.count for c in number.keys] == [0]
    assert coverage(protocol) == Covered(("r",))
    safety, liveness = _outside_verdicts(seed)
    assert {"verdict": str(safety.verdict), "by": str(safety.by)} == case["safety"]
    assert {
        "verdict": str(liveness.verdict),
        "rests": None if liveness.rests is None else str(liveness.rests),
        "reason": None if liveness.reason is None else str(liveness.reason),
        "by": str(liveness.by),
    } == case["liveness"]
    assert [x.rounds for x in safety.searches] == [(1,)]
    if safety.conflict is not None:
        conflict_replays(protocol, safety.conflict)
    if liveness.witness is not None:
        assert not liveness.witness.stuck or liveness.rests is Rests.EXACT
        witness_replays(protocol, liveness.witness)


@cache
def _outside_against_the_search(seed: int) -> tuple[int, ...]:
    """At round limits one and two (one only for a single-valued ``r``):
    safety by the constraints, a conflict at both or at neither, and the
    search's at each; for a safe protocol, liveness by the walk over
    histories through the limit, and the search's through it, the verdict's
    both.  Every run replays.  The limits at which the search finished
    within :data:`ORACLE_LIMIT`."""
    protocol = _outside_protocol(seed)
    safety, liveness = _outside_verdicts(seed)
    size = domain_size(next(p.datatype for p in protocol.parameters if p.name == "r"))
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
        if safety.verdict is Verdict.SAFE:
            walked = by_histories(protocol, "r", 0, n, max_states=ORACLE_LIMIT)
            assert walked.finished
            if walked.witness is not None:
                witness_replays(protocol, walked.witness)
            rests = None if walked.witness is None else Rests.EXACT if walked.exact else Rests.BY_THE_BOUND
            walk = (Life.LIVE if walked.witness is None else Life.NOT_LIVE, rests)
            assert walk == (liveness.verdict, liveness.rests), f"{seed} at {n}"
            told = liveness_by_search(protocol, ORACLE_LIMIT, top=n)
            assert told == walk, f"{seed} at {n}"
        finished.append(n)
    return tuple(finished)


@pytest.mark.parametrize("case", OUTSIDE, ids=[str(c["seed"]) for c in OUTSIDE])
def test_the_outside_family_against_the_search(case: dict[str, Any]) -> None:
    """Record 0023: one round decides; the constraints and the search agree
    at one round and at two, wherever the search finishes."""
    _outside_against_the_search(case["seed"])


def test_the_outside_family_gives_every_outcome() -> None:
    """Six seeds of each outcome, with an unlimited and with a finite round
    key, not live exact only with a finite one; the search finishes at one
    round on every seed and at two on every seed whose ``r`` has two values
    or more; the same on the Rust plane (``tests/safety.rs``,
    ``tests/liveness.rs``)."""
    outcomes = Counter(
        (c["safety"]["verdict"], c["liveness"]["verdict"], c["liveness"]["rests"], '"' in c["protocol"]["charter"][2])
        for c in OUTSIDE
    )
    assert sorted(outcomes.values()) == [6] * 7
    assert {(s, life, rests) for s, life, rests, _ in outcomes} == {
        ("safe", "live", None),
        ("safe", "not live", "by the bound"),
        ("safe", "not live", "exact"),
        ("unsafe", "bounded", None),
    }
    one = [c["seed"] for c in OUTSIDE if _outside_against_the_search(c["seed"]) == (1,)]
    assert [c["seed"] for c in OUTSIDE if _outside_against_the_search(c["seed"]) != (1, 2)] == one
    assert one == [16, 17, 21, 97, 130, 136, 173, 177, 193]


def test_the_search_finishes_on_most() -> None:
    """The comparison is made on most seeds, not a handful: safety in full on
    all but two, liveness on all the safe ones but six, stopped short by
    :data:`ORACLE_LAST` where a search it needs reaches :data:`ORACLE_LIMIT`;
    the same seeds on the Rust plane (``tests/safety.rs``,
    ``tests/liveness.rs``)."""
    seeds = [c["seed"] for c in CASES]
    assert [s for s in seeds if not _safety_against_the_search(s)] == [100, 830]
    assert [s for s in seeds if _liveness_against_the_search(s) is False] == [2, 7, 37, 68, 100, 830]
    # 60 until 2026-11-26, when seed 54 left the vector: its protocol reads a value that no
    # message produces, which the model now refuses
    assert len([s for s in seeds if _liveness_against_the_search(s) is not None]) == 59
