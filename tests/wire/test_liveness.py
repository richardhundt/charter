"""The liveness verdict under LoST (issue 103, step 5), over the shared
vectors.

``vectors/liveness.json`` holds one case per protocol: the state limit and the
whole verdict, with the states of each search and the witness.  The Rust plane
reads the same file (``crates/flint-wire/tests/liveness.rs``).  Beside the
vector, every witness is replayed with :mod:`flint.verifier.history` alone.  The
reduced search is not compared with the plain one here: every protocol whose
verdict the search decides has no inner key, where the two are one search
(``test_safety.py`` compares them where there is one).
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from flint.ail import compile_charter
from flint.verifier.constraints.autonomy import disturbance
from flint.verifier.constraints.machine import Covered, coverage
from flint.verifier.constraints.sets import chain_liveness, one_child
from flint.ail import load_protocol_file
from flint.model.protocol import Protocol
from flint.verifier.rounds import round_keys, rounds
from flint.verifier.search import Life, Liveness, LivenessBy, Reason, Verdict, search, verdicts
from tests.wire.checks import ORACLE_LAST, SLOW_ORACLE, limits, liveness_by_search, marked, points, witness_replays

ROOT = Path(__file__).parents[2]
HERE = Path(__file__).parent / "vectors"
VECTORS = json.loads((HERE / "liveness.json").read_text())
CASES = VECTORS["cases"]


@cache
def _protocol(name: str) -> Protocol:
    spec = VECTORS["protocols"][name]
    if "vector" in spec:
        spec = json.loads((HERE / spec["vector"]).read_text())["protocols"][name]
    if "fixture" in spec:
        return compile_charter((ROOT / spec["fixture"]).read_text())[spec["name"]]
    return compile_charter("\n".join(spec["charter"]) + "\n")[name]


@cache
def _liveness(name: str) -> Liveness:
    case = next(c for c in CASES if c["name"] == name)
    return verdicts(_protocol(case["protocol"]), max_states=case["max_states"])[1]


def _list(counts: tuple[int, ...] | None) -> list[int] | None:
    return None if counts is None else list(counts)


def _verdict(v: Liveness) -> dict[str, Any]:
    w = v.witness
    return {
        "verdict": str(v.verdict),
        "rests": None if v.rests is None else str(v.rests),
        "reason": None if v.reason is None else str(v.reason),
        "basis": str(v.basis),
        "count": _list(v.count),
        "search_to": _list(v.search_to),
        "report_to": _list(v.report_to),
        "searches": [[list(x.rounds), x.states, x.finished] for x in v.searches],
        "searched": list(v.searched),
        "judged": _list(v.judged),
        "witness": None if w is None else {
            "run": [[str(s.move), s.message, dict(s.keys)] for s in w.run],
            "stuck": w.stuck,
            "rounds": _list(w.rounds),
            "unbound": [[dict(u.enactment), list(u.parameters)] for u in w.unbound],
            "unextended": [dict(b) for b in w.unextended],
        },
        "by": str(v.by),
    }


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_verdict(case: dict[str, Any]) -> None:
    assert _verdict(_liveness(case["name"])) == case["expect"]


@pytest.mark.parametrize("case", [c for c in CASES if c["expect"]["witness"]], ids=lambda c: c["name"])
def test_the_witness_replays(case: dict[str, Any]) -> None:
    witness = _liveness(case["name"]).witness
    assert witness is not None
    witness_replays(_protocol(case["protocol"]), witness)


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_a_count_for_each_round_key(case: dict[str, Any]) -> None:
    """Every number of rounds of the verdict is a count for each round key,
    in the protocol's order of keys (issue 114, step 5)."""
    protocol = _protocol(case["protocol"])
    keys = round_keys(protocol)
    v = _liveness(case["name"])
    lists = [v.searched, *(x.rounds for x in v.searches), v.count, v.search_to, v.report_to, v.judged]
    if v.witness is not None:
        lists.append(v.witness.rounds)
    for counts in lists:
        assert counts is None or len(counts) == len(keys)
    if not points(protocol):
        for n, x in zip(limits(v.searches), v.searches, strict=True):
            assert x.rounds == tuple(n for _ in keys)
    if v.count is not None:
        assert v.count == tuple(c.count for c in rounds(protocol).keys)


@pytest.mark.parametrize(
    "case", [c for c in CASES if (c["expect"]["by"], c["expect"]["rests"]) == ("series", "by the bound")],
    ids=lambda c: c["name"],
)
def test_a_chain_not_live_by_the_series_searched_its_deciding_capacities(case: dict[str, Any]) -> None:
    """A chain not live by the bound, decided by the series (record 0024): the
    counts searched to the end are the capacities that decided, as
    :func:`~flint.verifier.constraints.sets.one_child` gives them in the chain's
    order, each in the protocol's order of keys (issue 114, step 5); two
    kinds of round, by :func:`~flint.verifier.constraints.sets.chain_liveness`
    alone (record 0025)."""
    protocol = _protocol(case["protocol"])
    if rounds(protocol).kinds:
        found = chain_liveness(protocol, max_states=case["max_states"])
    else:
        found = one_child(protocol, max_states=case["max_states"]).liveness
    assert found.capacities is not None
    by_key = dict(zip(found.chain or found.kinds, found.capacities, strict=True))
    assert _liveness(case["name"]).searched == tuple(by_key[k] for k in round_keys(protocol))


def test_the_brief_table() -> None:
    """What the study and the brief state, beside the vector: Finite has no
    failure at one to three rounds and an exact one at four, with every value
    used; StopOther has no exact failure at one round, and from a limit of two
    states of two rounds that are not good."""
    finite = _protocol("Finite")
    for n in (1, 2, 3):
        g = search(finite, rounds=n, max_states=20_000, reduced=True, graph=True).graph
        assert g is not None and g.exact is None and g.bound is None
    g = search(finite, rounds=4, max_states=20_000, reduced=True, graph=True).graph
    assert g is not None and g.exact is not None and g.exact.rounds == (4,) and g.limited == 0
    stop = _protocol("StopOther")
    g = search(stop, rounds=1, max_states=20_000, reduced=True, graph=True).graph
    assert g is not None and g.exact is None and g.not_good == ()
    g = search(stop, rounds=2, max_states=20_000, reduced=True, graph=True).graph
    assert g is not None and g.exact is None and g.not_good == (0, 0, 7)


def test_safety_does_not_keep_the_graph() -> None:
    assert search(_protocol("Refund"), rounds=1, max_states=100, reduced=True).graph is None


def test_max_states_must_be_given() -> None:
    with pytest.raises(ValueError, match="at least 1"):
        verdicts(_protocol("Purchase"), max_states=0)
    with pytest.raises(TypeError):
        verdicts(_protocol("Purchase"))  # type: ignore[call-arg]


ORACLE_LIMIT = 50_000
"""The states the search, the oracle, holds at each round limit."""
SEARCHED = ("search.json", "safety.json", "liveness.json", "report.json", "rounds.json", "history.json")
"""The vectors whose covered protocols the sets are compared on."""


def _covered(*, sets: bool) -> list[tuple[str, Protocol]]:
    """Every protocol of the vectors that the constraints cover (record
    0021), each once, under the first vector that spells it out: with
    *sets*, those whose liveness the sets decide, of one key level or with
    rounds that cannot change what the task may send; without, those the
    walk over histories decides."""
    found: list[tuple[str, Protocol]] = []
    seen: list[Protocol] = []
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
            if protocol in seen:
                continue
            seen.append(protocol)
            covered = coverage(protocol)
            if not isinstance(covered, Covered) or len(covered.round_keys) > 1:
                continue  # a chain: compared with the rules in test_chain_liveness.py and test_one_child.py
            by_sets = not covered.round_keys or disturbance(protocol, covered.round_keys[0]) is None
            if by_sets == sets:
                found.append((f"{vector}:{name}", protocol))
    return found


SLOW_WALK = SLOW_ORACLE | {"liveness.json:Seed50"}
"""The protocols whose walk against the search takes over ten seconds:
Seed50's does, its comparison of safety does not (measured for issue 118)."""
DECIDED = _covered(sets=True)
WALKED = _covered(sets=False)


def test_the_protocols_the_sets_decide() -> None:
    """As many as the Rust plane finds (``tests/liveness.rs``)."""
    assert len(DECIDED) == 58
    assert len(WALKED) == 20
    assert set(ORACLE_LAST) <= {n for n, _ in DECIDED + WALKED}


@pytest.mark.parametrize(("name", "protocol"), marked(DECIDED, [d[0] for d in DECIDED], SLOW_ORACLE))
def test_the_sets_against_the_search(name: str, protocol: Protocol) -> None:
    """For a safe protocol, the verdict of the sets and what it rests on are
    the search's, through the last round limit at which the search finishes
    within :data:`ORACLE_LIMIT` (all of them, or the one
    :data:`~tests.wire.checks.ORACLE_LAST` pins; a failure found by then is
    compared, *live* only from the whole series); the witness of a *not live*
    replays.  An unsafe one is not asked."""
    safety, liveness = verdicts(protocol, max_states=ORACLE_LIMIT)
    assert liveness.by is not LivenessBy.SEARCH
    if safety.verdict is not Verdict.SAFE:
        assert (liveness.verdict, liveness.reason, liveness.searches) == (Life.BOUNDED, Reason.NOT_SAFE, ())
        return
    assert liveness.searches[-1].finished
    if liveness.witness is not None:
        witness_replays(protocol, liveness.witness)
    oracle = liveness_by_search(protocol, ORACLE_LIMIT, last=ORACLE_LAST.get(name))
    if oracle is not None:
        assert (liveness.verdict, liveness.rests) == oracle, name


@pytest.mark.parametrize(("name", "protocol"), marked(WALKED, [d[0] for d in WALKED], SLOW_WALK))
def test_the_walk_against_the_search(name: str, protocol: Protocol) -> None:
    """For a safe protocol, the verdict of the walk over histories and what it
    rests on are the search's, through the last round limit at which the
    search finishes within :data:`ORACLE_LIMIT` (all of them, or the one
    :data:`~tests.wire.checks.ORACLE_LAST` pins; a failure found by then is
    compared, *live* only from the whole series); the witness of a *not live*
    replays.  An unsafe one is not asked, nor one whose walk stops at the
    budget: nothing it decided is left to compare."""
    safety, liveness = verdicts(protocol, max_states=ORACLE_LIMIT)
    assert liveness.by is LivenessBy.HISTORIES
    if safety.verdict is not Verdict.SAFE:
        assert (liveness.verdict, liveness.reason, liveness.searches) == (Life.BOUNDED, Reason.NOT_SAFE, ())
        return
    if liveness.reason is Reason.BUDGET:
        assert liveness.verdict is Life.BOUNDED and not liveness.searches[-1].finished
        return
    assert liveness.searches[-1].finished
    if liveness.witness is not None:
        witness_replays(protocol, liveness.witness)
    oracle = liveness_by_search(protocol, ORACLE_LIMIT, last=ORACLE_LAST.get(name))
    if oracle is not None:
        assert (liveness.verdict, liveness.rests) == oracle, name
