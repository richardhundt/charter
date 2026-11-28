"""The liveness of a chain of keys, the certificate first (record 0024, issue
114 step 4; part 2, section 2.5 of ``docs/theory/key_shapes_proofs.md``,
"Autonomy and one child"), over ``vectors/one_child.json``.

The file gives the whole result of
:func:`flint.verifier.constraints.sets.one_child` for the named chains, the safe
chains drawn from ``vectors/chains.json``'s seeds, and every covered protocol
with a round key of the verdict vectors.  The Rust plane reads the same file
(``crates/flint-wire/tests/one_child.rs``).  Here also: every run reported
replays; where the certificate reduces, the answer against step 3's series
(:func:`~flint.verifier.constraints.sets.chain_liveness`) and against the rules
as code (:func:`tests.wire.checks.rules_graph`); and at depth one, the
certificate against :func:`~flint.verifier.constraints.autonomy.disturbance` and
the ground against today's verdict.
"""

from __future__ import annotations

import json
from functools import cache
from typing import Any

import pytest

from flint.verifier.constraints.autonomy import Disturbance, certificate, disturbance
from flint.verifier.constraints.machine import Covered, Position, coverage
from flint.verifier.constraints.sets import ChainBy, ChainLiveness, OneChild, chain_liveness, degrees, one_child
from flint.model.protocol import Protocol
from flint.verifier.rounds import rounds
from flint.verifier.search import Witness, verdicts
from flint.model.synthetic import domain_size, synthetic_value
from tests.wire.checks import (
    Named,
    certificate_result,
    depth_one,
    one_child_found,
    rules_graph,
    safe_drawn,
    vector_protocol,
    witness_replays,
)
from tests.wire.generated import (
    CHAIN_LIVENESS_VECTOR,
    ONE_CHILD_BUDGET,
    ONE_CHILD_CASES,
    ONE_CHILD_DRAWN_BUDGET,
    ONE_CHILD_PROTOCOLS,
    ONE_CHILD_VECTOR,
)

VECTORS = json.loads(ONE_CHILD_VECTOR.read_text())
CASES = VECTORS["cases"]
DRAWN = VECTORS["generated"]
DEPTH_ONE = VECTORS["depth_one"]
SERIES = json.loads(CHAIN_LIVENESS_VECTOR.read_text())
"""Step 3's series of the drawn chains, at the same budget."""


@cache
def _protocol(name: str) -> Protocol:
    return vector_protocol(name, ONE_CHILD_PROTOCOLS[name])


@cache
def _drawn() -> dict[int, Protocol]:
    return dict(safe_drawn())


@cache
def _depth_one() -> dict[str, tuple[Protocol, int]]:
    return {n: (p, b) for n, p, b in depth_one()}


def _resolve(name: str) -> Protocol:
    """The protocol *name*: a drawn chain ``seed n``, a protocol of
    :func:`~tests.wire.checks.depth_one` (``vector:case``), or a named one."""
    if name.startswith("seed "):
        return _drawn()[int(name[5:])]
    if name in _depth_one():
        return _depth_one()[name][0]
    return _protocol(name)


@cache
def _one_child(name: str, max_states: int) -> OneChild:
    """What :func:`one_child` gives the protocol *name*, computed once for
    every test of this file."""
    return one_child(_resolve(name), max_states=max_states)


def _found(name: str, max_states: int) -> ChainLiveness:
    """The liveness :func:`one_child` gives the protocol *name*."""
    return _one_child(name, max_states).liveness


def test_the_file_holds_the_cases() -> None:
    assert VECTORS["protocols"] == ONE_CHILD_PROTOCOLS
    assert (VECTORS["max_states"], VECTORS["depth_one_budget"]) == (ONE_CHILD_BUDGET, ONE_CHILD_BUDGET)
    assert VECTORS["generated_budget"] == ONE_CHILD_DRAWN_BUDGET
    assert [(c["name"], c["protocol"], c["max_states"], c["why"]) for c in CASES] == list(ONE_CHILD_CASES)
    assert [d["seed"] for d in DRAWN] == list(_drawn())
    assert [d["name"] for d in DEPTH_ONE] == list(_depth_one())
    # (140, 80) until 2026-11-26, when generated.json's seed 54 left: its protocol reads a value
    # that no message produces, which the model now refuses
    assert (len(DEPTH_ONE), sum(d["expect"] is not None for d in DEPTH_ONE)) == (139, 79)


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_a_case(case: dict[str, Any]) -> None:
    """The whole result: the certificate, the way, every walk with its count,
    the witness with its run, its ground and its deciding capacities."""
    assert one_child_found(_protocol(case["protocol"]), _one_child(case["protocol"], case["max_states"])) == case["expect"]


@pytest.mark.parametrize("case", DRAWN, ids=[str(d["seed"]) for d in DRAWN])
def test_a_drawn_chain(case: dict[str, Any]) -> None:
    name = f"seed {case['seed']}"
    assert one_child_found(_resolve(name), _one_child(name, VECTORS["generated_budget"])) == case["expect"]


@pytest.mark.parametrize("case", DEPTH_ONE, ids=[d["name"] for d in DEPTH_ONE])
def test_a_protocol_with_a_round_key(case: dict[str, Any]) -> None:
    """The certificate, and the whole result where it certifies and the
    protocol is safe."""
    protocol, _ = _depth_one()[case["name"]]
    assert certificate_result(certificate(protocol, rounds(protocol).chain)) == case["certificate"]
    if case["expect"] is not None:
        assert one_child_found(protocol, _one_child(case["name"], VECTORS["depth_one_budget"])) == case["expect"]


def test_every_run_replays() -> None:
    """Every run reported replays with :mod:`flint.verifier.history` alone, to a
    state that is not done; an exact one to a state where no role can send."""
    found: list[tuple[Protocol, Witness]] = []
    for c in CASES:
        if (w := _found(c["protocol"], c["max_states"]).witness) is not None:
            found.append((_protocol(c["protocol"]), w))
    for d in DRAWN:
        if (w := _found(f"seed {d['seed']}", ONE_CHILD_DRAWN_BUDGET).witness) is not None:
            found.append((_drawn()[d["seed"]], w))
    for d in DEPTH_ONE:
        if d["expect"] is not None and d["expect"]["witness"] is not None:
            w = _found(d["name"], VECTORS["depth_one_budget"]).witness
            assert w is not None
            found.append((_resolve(d["name"]), w))
    assert len(found) == 46   # 47 with generated.json's seed 54, which left on 2026-11-26
    for protocol, w in found:
        witness_replays(protocol, w)


# -- the named chains -------------------------------------------------------------------


def _expect(name: str) -> dict[str, Any]:
    return next(c["expect"] for c in CASES if c["name"] == name)


def _sends(run: list[Any]) -> list[str]:
    return sorted(m for move, m, _ in run if move == "send")


def test_kill_deep_is_refused_at_kill() -> None:
    """``KillDeep`` is certified at its task and refused at ``Kill``, on its
    input ``r``, which ``c`` first learns from ``Last`` one level down."""
    found = certificate(_protocol("KillDeep"), ("r", "q"))
    assert (found.levels, found.certified, found.disturbance) == (2, 1, Disturbance("Kill", "r"))
    assert _expect("KillDeep")["by"] == str(ChainBy.SERIES)


def test_deep_stop_stops_at_the_task() -> None:
    """``DeepStop``'s inner level alone would be certified (no message there
    mints nothing), but its task is not: ``b`` first learns ``p1``, ``p2``
    and ``t`` from a round, and the certificate stops at the top.  It names
    the first of the three as ``Stop`` holds them, ``p1``."""
    found = certificate(_protocol("DeepStop"), ("r", "s"))
    assert (found.certified, found.disturbance) == (0, Disturbance("Stop", "p1"))
    assert _expect("DeepStop")["by"] == str(ChainBy.SERIES)


def test_the_author_grounds() -> None:
    """Her pair: ``Exact`` first fails exactly at (2, 2), ``ByBound`` by the
    bound at (2, 3); ``BothFinite`` exactly at (2, 2), with four leaves."""
    for name, exact, capacities in (("Exact", True, [2, 2]), ("ByBound", False, [2, 3]), ("BothFinite", True, [2, 2])):
        e = _expect(name)
        assert (e["by"], e["exact"], e["capacities"]) == (str(ChainBy.ONE_PATH), exact, capacities), name
    assert _sends(_expect("BothFinite")["witness"]["run"]) == ["Leaf"] * 4 + ["Open", "Row", "Row"]


def test_mixed_shows_its_own_state() -> None:
    """``Mixed`` fails exactly at (2, 1), as the series does; the state shown
    is the bad path cloned at both values of ``r``, seven sends, where the
    series shows six."""
    e = _expect("Mixed")
    assert (e["by"], e["exact"], e["capacities"]) == (str(ChainBy.ONE_PATH), True, [2, 1])
    assert _sends(e["witness"]["run"]) == ["Bad", "Bad", "Cleanup", "Cleanup", "Leaf", "Leaf", "Open"]
    series = chain_liveness(_protocol("Mixed"), max_states=ONE_CHILD_BUDGET)
    assert series.witness is not None and series.exact and series.capacities == (2, 1)
    assert _sends([[str(s.move), s.message, s.keys] for s in series.witness.run]) == [
        "Bad", "Cleanup", "Good", "Leaf", "Leaf", "Open",
    ]


def test_first_only_and_the_live_chains() -> None:
    """``FirstOnly`` is certified at its task alone and live by one child of
    the task; the chains certified at every level that are live are live by
    one path."""
    assert _expect("FirstOnly")["by"] == str(ChainBy.ONE_CHILD_OF_THE_TASK)
    assert _expect("FirstOnly")["certificate"] == {"levels": 2, "certified": 1, "disturbance": ["Close", "r"]}
    for name in ("FirstOnly", "NewPrefix", "FiniteUnderTwo", "OutOfOrder"):
        e = _expect(name)
        assert e["witness"] is None and all(p[3] for p in e["points"]), name


def test_the_budget_stops_each_way() -> None:
    for name, way in (
        ("KillDeep at a small budget", ChainBy.ONE_CHILD_OF_THE_TASK), ("Mixed at a small budget", ChainBy.ONE_PATH)
    ):
        e = _expect(name)
        assert e["by"] == str(way) and e["witness"] is None and not all(p[3] for p in e["points"])


# -- against step 3's series ------------------------------------------------------------------


@cache
def _series(name: str) -> ChainLiveness | dict[str, Any]:
    """Step 3's series at :data:`ONE_CHILD_BUDGET`: what
    ``vectors/chain_liveness.json`` pins for a drawn chain or a named one it
    holds at that budget (``test_chain_liveness.py`` holds the function to
    it), otherwise computed."""
    if name.startswith("seed "):
        return next(d["expect"] for d in SERIES["generated"] if d["seed"] == int(name[5:]))
    for c in SERIES["cases"]:
        if (c["protocol"], c["max_states"]) == (name, ONE_CHILD_BUDGET) and _resolve_series(name) == _protocol(name):
            return c["expect"]
    return chain_liveness(_protocol(name), max_states=ONE_CHILD_BUDGET)


def _resolve_series(name: str) -> Protocol:
    return vector_protocol(name, SERIES["protocols"][name])


def _held(series: ChainLiveness | dict[str, Any]) -> dict[str, Any]:
    assert isinstance(series, dict), "a series the file pins"
    return series


def _compared() -> list[str]:
    named = [n for n in ONE_CHILD_PROTOCOLS]
    return named + [f"seed {d['seed']}" for d in DRAWN]


@pytest.mark.parametrize("name", _compared())
def test_against_the_series(name: str) -> None:
    """Where the certificate reduces and both finish: the verdict of step 3's
    series; where every level is certified, also its ground and deciding
    capacities, and by the bound a state with no more messages than the
    series'."""
    budget = ONE_CHILD_DRAWN_BUDGET if name.startswith("seed ") else ONE_CHILD_BUDGET
    reduced = _one_child(name, budget)
    found = reduced.liveness
    if not reduced.certificate.certified or not found.finished:
        return
    series = _series(name)
    if isinstance(series, ChainLiveness):
        if not series.finished:
            return
        witness = None if series.witness is None else [[str(s.move), s.message, s.keys] for s in series.witness.run]
        exact, capacities = series.exact, None if series.capacities is None else list(series.capacities)
    else:
        if not all(p[3] for p in series["points"]):
            return
        witness = None if series["witness"] is None else series["witness"]["run"]
        exact, capacities = series["exact"], series["capacities"]
    assert (found.witness is None) == (witness is None), name
    if reduced.certificate.disturbance is not None or found.witness is None or witness is None:
        return
    assert (found.exact, list(found.capacities or ())) == (exact, capacities), name
    if not found.exact:
        assert len(_sends([[str(s.move), s.message, s.keys] for s in found.witness.run])) <= len(_sends(witness))


def test_how_many_are_compared() -> None:
    """Of the 14 named chains and 21 drawn, the certificate reduces on 28;
    the series finishes on 16 of those, 14 with every level certified."""
    reduces = finishes = whole = 0
    for name in _compared():
        protocol = _drawn()[int(name[5:])] if name.startswith("seed ") else _protocol(name)
        found = certificate(protocol, rounds(protocol).chain)
        if not found.certified:
            continue
        reduces += 1
        series = _series(name)
        done = series.finished if isinstance(series, ChainLiveness) else all(p[3] for p in series["points"])
        finishes += done
        whole += done and found.disturbance is None
    assert (len(_compared()), reduces, finishes, whole) == (36, 29, 17, 15)


# -- against the rules as code ---------------------------------------------------------------

GRAPH_LIMIT = 4_000
"""The states the graph of the rules as code may hold."""

RULES: dict[str, tuple[int, ...]] = {
    "DoneStuck": (3, 1),
    "NewPrefix": (2, 2),
    "HiddenBad": (2, 2),
    "FiniteUnderTwo": (2, 2),
    "OutOfOrder": (2, 2),
    "KillDeep": (1, 3),
    "Mixed": (2, 1),
    "Exact": (2, 5),
    "ByBound": (2, 2),
    "BothFinite": (2, 2),
    "FirstOnly": (1, 3),
    "seed 30": (2, 2),
    "seed 57": (3, 2),
    "seed 91": (2, 2),
    "seed 98": (1, 1),
}
"""For each chain the certificate reduces on whose graph fits within
:data:`GRAPH_LIMIT` at its search degrees or else at two children of each
parent (a finite type at its values), those capacities: the search degrees
where they fit (``DoneStuck``, ``KillDeep``, ``Mixed``, ``Exact``,
``BothFinite``, ``FirstOnly``, seed 98).  Of the 28 chains it reduces on,
the other 13 fit at neither within the limit."""


def _named(protocol: Protocol, w: Witness) -> Named:
    chain = rounds(protocol).chain
    types = {p.name: p.datatype for p in protocol.parameters}
    index: dict[str, dict[str, int]] = {k: {} for k in chain}
    for k in chain:
        for n in range(32):
            index[k].setdefault(json.dumps(synthetic_value(types[k], k, n)), n)
    return frozenset(
        (s.message, tuple((k, index[k][json.dumps(s.keys[k])]) for k in chain if k in s.keys), int(str(s.move) == "receive"))
        for s in w.run
    )


def _widths(state: Named) -> dict[Position, int]:
    kids: dict[Position, set[int]] = {}
    for _, v, _ in state:
        for d in range(1, len(v) + 1):
            kids.setdefault(v[: d - 1], set()).add(v[d - 1][1])
    return {u: len(c) for u, c in kids.items()}


def test_the_rules_capacities() -> None:
    """The capacities pinned are the search degrees, or two children of each
    parent (a finite type at its values), and every chain pinned reduces."""
    for name, capacities in RULES.items():
        protocol = _drawn()[int(name[5:])] if name.startswith("seed ") else _protocol(name)
        chain, _, search = degrees(protocol)
        sizes = [domain_size(next(p.datatype for p in protocol.parameters if p.name == k)) for k in chain]
        assert capacities in (search, tuple(2 if n is None else n for n in sizes)), name
        assert certificate(protocol, chain).certified, name


@pytest.mark.parametrize(("name", "capacities"), list(RULES.items()), ids=list(RULES))
def test_against_the_rules(name: str, capacities: tuple[int, ...]) -> None:
    """Where the graph of the rules as code at *capacities* finishes within
    :data:`GRAPH_LIMIT` states: *live* exactly when the graph holds no state
    that has begun, has at most the report degree of children at every
    parent, can be completed within the graph (its own bound, section 2.3, B,
    fits) and is not good; *not live* only if it holds such a state, asked
    where the graph holds the report degrees (section 2.3, A).  At the search
    degrees both read as "no begun state within the report degrees that is
    not good"."""
    protocol = _resolve(name)
    budget = ONE_CHILD_DRAWN_BUDGET if name.startswith("seed ") else ONE_CHILD_BUDGET
    found = _found(name, budget)
    assert found.finished
    chain, report, _ = degrees(protocol)
    sizes = [domain_size(next(p.datatype for p in protocol.parameters if p.name == k)) for k in chain]
    counts = {c.key: c.count for c in rounds(protocol).keys}
    graph = rules_graph(protocol, list(zip(chain, capacities, strict=True)), GRAPH_LIMIT)
    assert graph is not None, name

    def level_widths(state: Named) -> list[int]:
        wide = [0] * len(chain)
        for u, n in _widths(state).items():
            wide[len(u)] = max(wide[len(u)], n)
        return wide

    def within(state: Named) -> bool:
        return all(n <= report[len(u)] for u, n in _widths(state).items())

    def fits(state: Named) -> bool:
        own = [
            max(1, w) + counts[k] if n is None else min(n, max(1, w) + counts[k])
            for w, k, n in zip(level_widths(state), chain, sizes, strict=True)
        ]
        return all(b <= c for b, c in zip(own, capacities, strict=True))

    bad = [s for s in graph.states if s and within(s) and s not in graph.good]
    if found.witness is None:
        assert not [s for s in bad if fits(s)], name
    elif all(c >= r for c, r in zip(capacities, report, strict=True)):
        assert bad, name


def _exact() -> list[str]:
    """The named and drawn chains every level of which is certified and which
    fail exactly."""
    named = [c["protocol"] for c in CASES if c["max_states"] == ONE_CHILD_BUDGET]
    found = [n for n in named if (e := _expect(n))["by"] == str(ChainBy.ONE_PATH) and e["witness"] and e["exact"]]
    return found + [
        f"seed {d['seed']}" for d in DRAWN
        if d["expect"]["by"] == str(ChainBy.ONE_PATH) and d["expect"]["witness"] and d["expect"]["exact"]
    ]


@pytest.mark.parametrize("name", _exact())
def test_an_exact_failure_against_the_rules(name: str) -> None:
    """Where an exact failure is shown and the graph of the rules as code at
    its deciding capacities finishes within :data:`GRAPH_LIMIT` (all but seed
    27, at (2, 3)): its state is in the graph, is not good, and has no
    successor."""
    protocol = _resolve(name)
    budget = ONE_CHILD_DRAWN_BUDGET if name.startswith("seed ") else ONE_CHILD_BUDGET
    found = _found(name, budget)
    assert found.witness is not None and found.exact and found.capacities is not None
    graph = rules_graph(protocol, list(zip(rounds(protocol).chain, found.capacities, strict=True)), GRAPH_LIMIT)
    assert (graph is None) == (name == "seed 27"), name
    if graph is not None:
        state = _named(protocol, found.witness)
        assert state in graph.states and state not in graph.good and state in graph.ends, name


def test_the_exact_failures() -> None:
    assert _exact() == ["DoneStuck", "Mixed", "Exact", "BothFinite", "seed 27", "seed 172"]


# -- depth one: today's certificate and today's grounds ---------------------------------------------


@pytest.mark.parametrize("name", [d["name"] for d in DEPTH_ONE])
def test_depth_one_is_todays(name: str) -> None:
    """At depth one the certificate certifies exactly where today's
    :func:`~flint.verifier.constraints.autonomy.disturbance` does, and names the
    same message and parameter where it does not.  Where it certifies and the
    protocol is safe, the verdict and the ground are today's, and the
    deciding limit by the rule for the ground is today's: one for an exact
    failure in one round, the number of values for one at a finite key's
    exhaustion, ``min(n, 1 + D)`` by the bound."""
    protocol, budget = _depth_one()[name]
    covered = coverage(protocol)
    assert isinstance(covered, Covered) and len(covered.round_keys) == 1
    found = certificate(protocol, rounds(protocol).chain)
    assert (found.levels, found.disturbance) == (1, disturbance(protocol, covered.round_keys[0]))
    assert found.certified == (found.disturbance is None)
    safety, today = verdicts(protocol, max_states=budget)
    if found.disturbance is not None or str(safety.verdict) != "safe" or str(today.verdict) == "bounded":
        return
    reduced = _found(name, budget)
    assert reduced.finished
    assert ("live" if reduced.witness is None else "not live") == str(today.verdict)
    if reduced.witness is None:
        return
    assert today.witness is not None and reduced.capacities is not None
    assert ("exact" if reduced.exact else "by the bound") == str(today.rests)
    [k] = rounds(protocol).keys
    size = domain_size(next(p.datatype for p in protocol.parameters if p.name == k.key))
    bound = 1 + k.count if size is None else min(size, 1 + k.count)
    if not reduced.exact:
        limit = bound
    elif today.witness.rounds is not None and today.witness.rounds <= (1,):
        limit = 1
    else:
        assert size is not None and size <= bound
        limit = size
    assert reduced.capacities == (min(limit, reduced.search[0]),)
