"""The safety verdict under LoST: the search to the number of rounds, rounds
treated as one state under renaming (issue 103, step 4), over the shared
vectors.

``vectors/safety.json`` holds one case per protocol: the state limit and the
whole verdict, with the states of each search and the run of a conflict.  The
Rust plane reads the same file (``crates/flint-wire/tests/safety.rs``).
Beside the vector, every reduced search of a protocol with an inner key (the
only kind on which ``reduced`` changes the search) is checked against the
plain search through the last round limit at which both finish
(:data:`PLAIN_LAST`), and every run reported is replayed with
:mod:`flint.verifier.history` alone.  For a
protocol the constraints cover (record 0021) the verdict is theirs, and on
every covered protocol of the vectors they are compared with the search,
round limit by round limit, through the last at which the search finishes
(:data:`~tests.wire.checks.ORACLE_LAST`).
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from flint.ail import compile_charter
from flint.verifier.constraints.machine import Covered, coverage
from flint.verifier.constraints.safety import safety
from flint.verifier.history import Instance
from flint.ail import load_protocol_file
from flint.model.protocol import Protocol
from flint.verifier.rounds import Basis, round_keys, rounds
from flint.verifier.search import Safety, Step, search, verdicts
from tests.wire.checks import ORACLE_LAST, SLOW_ORACLE, conflict_replays, limits, marked, points, safety_top

ROOT = Path(__file__).parents[2]
HERE = Path(__file__).parent / "vectors"
VECTORS = json.loads((HERE / "safety.json").read_text())
CASES = VECTORS["cases"]
PLAIN_LIMIT = 25_000
"""The plain search is compared where it finishes within this many states."""
PLAIN_LAST: dict[str, int] = {"Development": 2, "SlowA": 3, "SlowB": 2, "StopOther": 3}
"""For each case on which the plain search (within :data:`PLAIN_LIMIT`) or
the reduced one (within the case's limit) does not finish at every round
limit of the verdict, the last at which both do (measured for issue 118; the
same on the Rust plane, ``tests/safety.rs``).  The comparison runs through
it and no further; within it both must finish."""


@cache
def _protocol(name: str) -> Protocol:
    spec = VECTORS["protocols"][name]
    if "vector" in spec:
        spec = json.loads((HERE / spec["vector"]).read_text())["protocols"][name]
    if "fixture" in spec:
        return compile_charter((ROOT / spec["fixture"]).read_text())[spec["name"]]
    return compile_charter("\n".join(spec["charter"]) + "\n")[name]


@cache
def _safety(name: str) -> Safety:
    case = next(c for c in CASES if c["name"] == name)
    return verdicts(_protocol(case["protocol"]), max_states=case["max_states"])[0]


def _instance(t: Instance) -> list[Any]:
    return [t.message, dict(t.values)]


def _step(s: Step) -> list[Any]:
    return [str(s.move), s.message, dict(s.keys)]


def _verdict(s: Safety) -> dict[str, Any]:
    c = s.conflict
    return {
        "verdict": str(s.verdict),
        "reason": None if s.reason is None else str(s.reason),
        "basis": str(s.basis),
        "needed": None if s.needed is None else list(s.needed),
        "breaches": [[str(b.breach), b.subject, [list(g) for g in b.groups]] for b in s.breaches],
        "integrity": [v.message for v in s.integrity],
        "searches": [[list(x.rounds), x.states, x.finished] for x in s.searches],
        "searched": list(s.searched),
        "conflict": None if c is None else {
            "parameter": c.parameter,
            "home": dict(c.home),
            "first": _instance(c.first),
            "second": _instance(c.second),
            "run": [_step(x) for x in c.run],
            "sender": c.sender,
        },
        "by": str(s.by),
    }


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_verdict(case: dict[str, Any]) -> None:
    assert _verdict(_safety(case["name"])) == case["expect"]


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_a_count_for_each_round_key(case: dict[str, Any]) -> None:
    """Every number of rounds of the verdict is a count for each round key:
    the protocol's keys other than its entry keys, in its order of keys
    (issue 114, step 5); a search takes one number for every round key."""
    protocol = _protocol(case["protocol"])
    keys = round_keys(protocol)
    entry = rounds(protocol).entry
    assert keys == tuple(p.name for p in protocol.parameters if p.key and p.name not in entry)
    s = _safety(case["name"])
    for counts in (s.searched, *(x.rounds for x in s.searches), *([] if s.needed is None else [s.needed])):
        assert len(counts) == len(keys)
    if points(protocol):
        return
    for n, x in zip(limits(s.searches), s.searches, strict=True):
        assert x.rounds == tuple(n for _ in keys)


def _inner(case: dict[str, Any]) -> bool:
    """Whether the case's protocol has an inner key, one round key under a
    proved number (:func:`~flint.verifier.search.search`): without one,
    ``reduced`` changes nothing and the reduced search is the plain one.  A
    chain's series is compared with the rules in ``test_chain_safety.py``."""
    number = rounds(_protocol(case["protocol"]))
    return number.basis is Basis.PROVED and len(number.keys) == 1


REDUCED = [c for c in CASES if _inner(c) and c["expect"]["searches"]]
"""The cases whose verdict made a search with an inner key."""


@pytest.mark.parametrize("case", REDUCED, ids=[c["name"] for c in REDUCED])
def test_reduced_against_plain(case: dict[str, Any]) -> None:
    """For every search the verdict made, through the round limit of
    :data:`PLAIN_LAST` where it pins one: both searches finish, the same
    conflict or none, the same messages sent and held back, and as many
    classes of plain states under renaming as the reduced search holds
    states."""
    protocol = _protocol(case["protocol"])
    searches = _safety(case["name"]).searches
    last = PLAIN_LAST.get(case["name"])
    for n in limits(searches):
        if last is not None and n > last:
            break
        reduced = search(protocol, rounds=n, max_states=case["max_states"], reduced=True)
        plain = search(protocol, rounds=n, max_states=PLAIN_LIMIT, reduced=False)
        assert plain.finished and reduced.finished, f"{case['name']} at {n} rounds"
        assert (plain.conflict is None) == (reduced.conflict is None)
        assert (plain.sent, plain.held_back, plain.refusals) == (reduced.sent, reduced.held_back, reduced.refusals)
        assert plain.classes == reduced.states


def _chain(case: dict[str, Any]) -> bool:
    return points(_protocol(case["protocol"]))


@pytest.mark.parametrize("case", [c for c in CASES if c["expect"]["conflict"]], ids=lambda c: c["name"])
def test_the_run_replays(case: dict[str, Any]) -> None:
    conflict = _safety(case["name"]).conflict
    assert conflict is not None
    conflict_replays(_protocol(case["protocol"]), conflict)


@pytest.mark.parametrize(
    "case",
    [c for c in CASES if c["expect"]["conflict"] and c["expect"]["by"] == "constraints" and not _chain(c)],
    ids=lambda c: c["name"],
)
def test_every_round_count_replays(case: dict[str, Any]) -> None:
    """For a verdict of the constraints, the run of the search's conflict
    replays at every round limit up to the one the verdict stopped at,
    reduced and plain where it fits, reduced alone where there is no inner
    key and the two are one search.  A verdict of the search is its own
    search's, replayed by :func:`test_the_run_replays`, as is a chain's."""
    protocol = _protocol(case["protocol"])
    for n in limits(_safety(case["name"]).searches):
        for reduced in (True, False) if _inner(case) else (True,):
            found = search(protocol, rounds=n, max_states=PLAIN_LIMIT, reduced=reduced)
            if found.conflict is not None:
                conflict_replays(protocol, found.conflict)


@pytest.mark.parametrize(
    ("name", "rounds"),
    [(c["name"], c["first_conflict_at"]) for c in CASES if "first_conflict_at" in c],
)
def test_first_conflict_at(name: str, rounds: int) -> None:
    """The table of the brief: the round count at which the conflict first
    shows, and none below it."""
    s = _safety(name)
    assert s.conflict is not None
    assert limits(s.searches)[-1] == rounds


ORACLE_LIMIT = 50_000
"""The states the search, the oracle, holds at each round limit."""
SEARCHED = ("search.json", "safety.json", "liveness.json", "report.json", "rounds.json", "history.json")
"""The vectors whose covered protocols the constraints are compared on."""


def _covered() -> list[tuple[str, Protocol, Covered]]:
    """The covered protocols of the vectors with at most one round key, each
    once, under the first vector that spells it out: a chain's safety is its
    series of capacities, compared with the rules in
    ``test_chain_safety.py``."""
    found: list[tuple[str, Protocol, Covered]] = []
    for vector in SEARCHED:
        for name, spec in json.loads((HERE / vector).read_text())["protocols"].items():
            if "vector" in spec:
                continue
            if "fixture" in spec and not spec["fixture"].endswith(".charter"):
                protocol = load_protocol_file(ROOT / spec["fixture"])
            elif "fixture" in spec:
                protocol = compile_charter((ROOT / spec["fixture"]).read_text())[spec["name"]]
            else:
                protocol = compile_charter("\n".join(spec["charter"]) + "\n")[name]
            if any(protocol == p for _, p, _ in found):
                continue
            covered = coverage(protocol)
            if isinstance(covered, Covered) and len(covered.round_keys) <= 1:
                found.append((f"{vector}:{name}", protocol, covered))
    return found


COVERED = _covered()


def test_the_covered_protocols_of_the_vectors() -> None:
    """As many as the Rust plane finds (``tests/safety.rs``), as many
    cases with a search with an inner key too."""
    assert len(COVERED) == 78
    assert len(REDUCED) == 33
    assert set(ORACLE_LAST) <= {name for name, _, _ in COVERED}
    assert set(PLAIN_LAST) <= {c["name"] for c in CASES}


@pytest.mark.parametrize(("name", "protocol", "covered"), marked(COVERED, [c[0] for c in COVERED], SLOW_ORACLE))
def test_the_constraints_against_the_search(name: str, protocol: Protocol, covered: Covered) -> None:
    """At each round limit of the safety series, the constraints finish and
    every conflict of theirs replays; through the last round limit at which
    the search finishes within :data:`ORACLE_LIMIT` (all of them, or the one
    :data:`~tests.wire.checks.ORACLE_LAST` pins), the search finishes and
    finds a conflict exactly when the constraints do.  The series stops at
    the first conflict, as the verdict does."""
    last = ORACLE_LAST.get(name)
    for n in range(1, safety_top(protocol) + 1):
        inner = covered.round_keys[0] if covered.round_keys else None
        found = safety(protocol, inner, rounds=n, max_states=ORACLE_LIMIT)
        assert found.finished
        if found.conflict is not None:
            conflict_replays(protocol, found.conflict)
        if last is None or n <= last:
            oracle = search(protocol, rounds=n, max_states=ORACLE_LIMIT, reduced=True)
            assert oracle.finished, f"{name} at {n} rounds"
            assert (found.conflict is None) == (oracle.conflict is None), f"{name} at {n} rounds"
        if found.conflict is not None:
            return


def test_max_states_must_be_given() -> None:
    with pytest.raises(ValueError, match="at least 1"):
        verdicts(_protocol("Purchase"), max_states=0)
    with pytest.raises(TypeError):
        verdicts(_protocol("Purchase"))  # type: ignore[call-arg]
