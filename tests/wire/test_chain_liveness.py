"""The liveness of a chain of keys by the sets (record 0024, issue 114 step 3),
and of two kinds of round under one task (record 0025, issue 135 step 3), over
``vectors/chain_liveness.json``.

The file gives, for the named chains and protocols of two kinds and the safe
ones drawn from ``vectors/chains.json``'s seeds, the whole result of
:func:`flint.verifier.constraints.sets.chain_liveness`, and for named ones
:func:`~flint.verifier.constraints.sets.chain_judgement` at explicit capacities.
The Rust plane reads the same file (``crates/flint-wire/tests/chain_liveness.rs``).
Here also: every run reported replays; the judgement against the rules as code
(:func:`tests.wire.checks.rules_graph`); the answer at the degrees against one
more child of each parent; for two kinds, the judgement against the rules at
the degrees and at one more of each kind; and, for a task with rounds, the
series against today's verdict.
"""

from __future__ import annotations

import json
from functools import cache
from typing import Any

import pytest

from flint.ail import compile_charter
from flint.verifier.constraints.machine import Position
from flint.verifier.constraints.sets import _machine, chain_judgement, chain_liveness, degrees, one_child
from flint.model.protocol import Protocol
from flint.verifier.rounds import rounds
from flint.verifier.search import LivenessBy, Witness, verdicts
from flint.model.synthetic import domain_size, synthetic_value
from tests.wire.checks import (
    Named,
    chain_judgement_result,
    chain_liveness_result,
    kind_counts,
    rules_graph,
    safe_drawn,
    safe_siblings,
    vector_protocol,
    witness_replays,
)
from tests.wire.generated import (
    CHAIN_LIVENESS_BUDGET,
    CHAIN_LIVENESS_CASES,
    CHAIN_LIVENESS_DRAWN_BUDGET,
    CHAIN_LIVENESS_JUDGEMENTS,
    CHAIN_LIVENESS_PROTOCOLS,
    CHAIN_LIVENESS_VECTOR,
    CHAIN_PICK,
    CHAIN_VECTOR,
)

VECTORS = json.loads(CHAIN_LIVENESS_VECTOR.read_text())
CASES = VECTORS["cases"]
JUDGEMENTS = VECTORS["judgements"]
DRAWN = VECTORS["generated"]
SIBLINGS = VECTORS["siblings"]
HERE = CHAIN_LIVENESS_VECTOR.parent


@cache
def _protocol(name: str) -> Protocol:
    return vector_protocol(name, CHAIN_LIVENESS_PROTOCOLS[name])


@cache
def _drawn() -> dict[int, Protocol]:
    return dict(safe_drawn())


@cache
def _siblings() -> dict[int, Protocol]:
    return dict(safe_siblings())


def test_the_file_holds_the_cases() -> None:
    assert VECTORS["protocols"] == CHAIN_LIVENESS_PROTOCOLS
    assert VECTORS["max_states"] == CHAIN_LIVENESS_BUDGET
    assert VECTORS["generated_budget"] == CHAIN_LIVENESS_DRAWN_BUDGET
    assert [(c["name"], c["protocol"], c["max_states"], c["why"]) for c in CASES] == list(CHAIN_LIVENESS_CASES)
    assert [(j["protocol"], tuple(j["report"]), tuple(j["search"])) for j in JUDGEMENTS] == list(
        CHAIN_LIVENESS_JUDGEMENTS
    )
    assert [d["seed"] for d in DRAWN] == list(_drawn())
    assert [d["seed"] for d in SIBLINGS] == list(_siblings())


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_a_case(case: dict[str, Any]) -> None:
    """The whole result: the chain, the counts, the degrees, every point with
    its count, the witness with its run, its ground and its point."""
    assert chain_liveness_result(_protocol(case["protocol"]), case["max_states"]) == case["expect"]


@pytest.mark.parametrize("case", JUDGEMENTS, ids=[f"{j['protocol']}-{j['report']}-{j['search']}" for j in JUDGEMENTS])
def test_a_judgement(case: dict[str, Any]) -> None:
    found = chain_judgement_result(_protocol(case["protocol"]), case["report"], case["search"], CHAIN_LIVENESS_BUDGET)
    assert found == case["expect"]


@pytest.mark.parametrize("case", DRAWN, ids=[str(d["seed"]) for d in DRAWN])
def test_a_drawn_chain(case: dict[str, Any]) -> None:
    assert chain_liveness_result(_drawn()[case["seed"]], VECTORS["generated_budget"]) == case["expect"]


@pytest.mark.parametrize("case", SIBLINGS, ids=[str(d["seed"]) for d in SIBLINGS])
def test_a_drawn_protocol_of_two_kinds(case: dict[str, Any]) -> None:
    assert chain_liveness_result(_siblings()[case["seed"]], VECTORS["generated_budget"]) == case["expect"]


def _witnesses() -> list[tuple[str, Protocol, Witness]]:
    """Every witness the file pins, computed again (one with none pinned is
    not: :func:`test_a_case` and the others hold it to none)."""
    found: list[tuple[str, Protocol, Witness]] = []
    for c in CASES:
        if c["expect"]["witness"] is not None:
            w = chain_liveness(_protocol(c["protocol"]), max_states=c["max_states"]).witness
            assert w is not None
            found.append((c["name"], _protocol(c["protocol"]), w))
    for j in JUDGEMENTS:
        if j["expect"]["witness"] is not None:
            w = chain_judgement(_protocol(j["protocol"]), j["report"], j["search"], max_states=CHAIN_LIVENESS_BUDGET).witness
            assert w is not None
            found.append((f"{j['protocol']} {j['report']} {j['search']}", _protocol(j["protocol"]), w))
    for d in DRAWN:
        if d["expect"]["witness"] is not None:
            w = chain_liveness(_drawn()[d["seed"]], max_states=VECTORS["generated_budget"]).witness
            assert w is not None
            found.append((f"seed {d['seed']}", _drawn()[d["seed"]], w))
    for d in SIBLINGS:
        if d["expect"]["witness"] is not None:
            w = chain_liveness(_siblings()[d["seed"]], max_states=VECTORS["generated_budget"]).witness
            assert w is not None
            found.append((f"sibling seed {d['seed']}", _siblings()[d["seed"]], w))
    return found


def test_every_run_replays() -> None:
    """Every run reported replays with :mod:`flint.verifier.history` alone, to a
    state that is not done; an exact one to a state where no role can send."""
    found = _witnesses()
    assert len(found) == 26
    for _, protocol, w in found:
        witness_replays(protocol, w)


# -- the named chains -------------------------------------------------------------------


def _expect(name: str) -> dict[str, Any]:
    return next(c["expect"] for c in CASES if c["name"] == name)


def _children(run: list[Any], key: str, under: str) -> dict[Any, set[Any]]:
    found: dict[Any, set[Any]] = {}
    for _, _, keys in run:
        if key in keys:
            found.setdefault(keys[under], set()).add(keys[key])
    return found


def test_done_stuck() -> None:
    """Not live, exact, found at the first point, one child at each level."""
    e = _expect("DoneStuck")
    assert e["witness"]["stuck"] and e["exact"] and e["capacities"] == [1, 1] and len(e["points"]) == 1


def test_new_prefix_and_hidden_bad() -> None:
    """``NewPrefix`` is live (no done set is cut); ``HiddenBad`` is not, by
    the bound: its leaf ``Bad`` can never be completed."""
    assert _expect("NewPrefix")["witness"] is None and all(p[3] for p in _expect("NewPrefix")["points"])
    hidden = _expect("HiddenBad")
    assert hidden["witness"] is not None and not hidden["exact"]
    assert "Bad" in [m for _, m, _ in hidden["witness"]["run"]]


def test_finite_under_two_and_out_of_order() -> None:
    """``FiniteUnderTwo``, a finite key under two parents, and ``OutOfOrder``,
    with counts of 1 and 2, are live."""
    for name in ("FiniteUnderTwo", "OutOfOrder"):
        e = _expect(name)
        assert e["witness"] is None and all(p[3] for p in e["points"])
    assert _expect("OutOfOrder")["counts"] == [1, 2]


def test_kill_deep_needs_two_steps() -> None:
    """``KillDeep``'s failing state needs two steps under one round: no
    failure with one step of each round, one with two, by the bound."""
    kill = _protocol("KillDeep")
    assert chain_judgement(kill, (1, 1), (1, 3), max_states=CHAIN_LIVENESS_BUDGET).witness is None
    assert chain_judgement(kill, (1, 2), (1, 3), max_states=CHAIN_LIVENESS_BUDGET).witness is not None
    e = _expect("KillDeep")
    assert not e["exact"] and [len(qs) for qs in _children(e["witness"]["run"], "q", "r").values()] == [2]


def test_the_budget_stops_the_series() -> None:
    e = _expect("HiddenBad at a small budget")
    assert e["witness"] is None and not e["points"][-1][3] and sum(p[2] for p in e["points"]) == 100


# -- two kinds of round -------------------------------------------------------------------


def _messages_of(e: dict[str, Any]) -> list[str]:
    return [m for move, m, _ in e["witness"]["run"] if move == "send"]


def test_sibling_keys_and_listing14_are_live() -> None:
    """``SiblingKeys`` (counts 2 and 2) is live through its search degrees
    (5, 5), every point finished; Listing 14 with its ``id`` supplied (counts
    of zero) at its one point (1, 1) (record 0025's confirmation)."""
    keys = _expect("SiblingKeys")
    assert (keys["kinds"], keys["counts"], keys["report"], keys["search"]) == (["aID", "qID"], [2, 2], [3, 3], [5, 5])
    assert keys["witness"] is None and [p[0] for p in keys["points"]] == [[t, t] for t in range(1, 6)]
    assert all(p[3] for p in keys["points"])
    listing = _expect("Listing14")
    assert (listing["counts"], listing["report"], listing["search"]) == ([0, 0], [1, 1], [1, 1])
    assert listing["witness"] is None and [p[:2] for p in listing["points"]] == [[[1, 1], [1, 1]]] and listing["points"][0][3]


def test_sibling_gate() -> None:
    """``SiblingGate``: not live by the bound at (3, 3), where the own bound
    of the task with no round, (1 + 2, 1 + 2), first fits; the run sends
    ``Open`` and ``Close``, after which ``a`` can never mint a column."""
    e = _expect("SiblingGate")
    assert not e["exact"] and e["capacities"] == [3, 3] and _messages_of(e) == ["Open", "Close"]


def test_one_kind_blocks_the_other_for_good() -> None:
    """``RowBlocks``: once the row's ``Quote`` brings ``lock`` to ``b``, its
    column mint ``Accept`` (``nil lock``) can never be sent, and the task,
    which needs a row and a column, never completes.  Not live by the bound
    at (5, 5), where the own bound of one row and no column, (1 + 4, 1 + 2),
    first fits; rows stay unlimited, so no state is terminal."""
    e = _expect("RowBlocks")
    assert (e["kinds"], e["counts"], e["report"], e["search"]) == (["r", "s"], [4, 2], [5, 3], [9, 5])
    assert not e["exact"] and e["capacities"] == [5, 5] and _messages_of(e) == ["Open", "Lock", "Quote"]


def test_relay_stop() -> None:
    """``RelayStop`` (section 4.1; counts 6 and 4): no failing state with one
    row, at (1, 2); with two, a state the bound fails, its run sending
    ``R1`` and ``R2`` in two rows before ``Stop`` binds ``k`` at a column,
    whose ``v`` then can never be bound."""
    assert kind_counts(_protocol("RelayStop")) == (6, 4)
    one, two = (next(j["expect"] for j in JUDGEMENTS if j["protocol"] == "RelayStop" and j["report"] == r) for r in ([1, 2], [2, 2]))
    assert one["finished"] and one["witness"] is None
    assert two["finished"] and not two["exact"]
    run = two["witness"]["run"]
    assert {k["r"] for move, m, k in run if move == "send" and m in ("R1", "R2")} == {"r_0", "r_1"}
    assert [m for move, m, _ in run if move == "send"][-1] == "Stop"
    assert all(missing == ["v"] for _, missing in two["witness"]["unbound"])


def test_the_certificate_is_not_applied_to_kinds() -> None:
    """Section 2.5 is for chains: :func:`~flint.verifier.constraints.sets.one_child`
    refuses two kinds; the series decides them."""
    with pytest.raises(ValueError, match="do not form a chain"):
        one_child(_protocol("SiblingKeys"), max_states=CHAIN_LIVENESS_BUDGET)


# -- against the rules as code ---------------------------------------------------------------

EXPLICIT: dict[str, list[tuple[int, ...]]] = {
    "KillDeep": [(1, 2), (1, 3)], "OutOfOrder": [(1, 2), (2, 1)], "GivenDeepValue": [(1, 2), (2, 1)],
}
"""Search capacities for the named chains ``vectors/chains.json`` does not hold."""


def _capacities(name: str) -> list[tuple[int, ...]]:
    """At most two search capacities of a chain, those ``vectors/chains.json``
    holds it at."""
    if name in EXPLICIT:
        return EXPLICIT[name]
    held = json.loads(CHAIN_VECTOR.read_text())
    if name.startswith("seed "):
        case = next(g for g in held["generated"] if g["seed"] == int(name[5:]))
        found = [tuple(n for _, n in c["levels"]) for c in case["cases"]]
    else:
        found = [tuple(n for _, n in c["levels"]) for c in held["cases"] if c["protocol"] == name]
    return found[-2:]


def _chains() -> list[tuple[str, Protocol]]:
    named = [(n, _protocol(n)) for n in CHAIN_LIVENESS_PROTOCOLS if len(rounds(_protocol(n)).chain) >= 2]
    return named + [(f"seed {s}", p) for s, p in _drawn().items()]


def _levels(protocol: Protocol) -> tuple[str, ...]:
    """The chain of *protocol*, or its two kinds of round."""
    return rounds(protocol).chain or rounds(protocol).kinds


def _fits(state: Named, report: tuple[int, ...], levels: tuple[str, ...]) -> bool:
    """Whether every parent of *state* has at most its level's, or its
    kind's, report capacity of children of each key."""
    kids: dict[tuple[Position, str], set[int]] = {}
    for _, v, _ in state:
        for d in range(1, len(v) + 1):
            kids.setdefault((v[: d - 1], v[d - 1][0]), set()).add(v[d - 1][1])
    return all(len(c) <= report[levels.index(k)] for (_, k), c in kids.items())


def _named(protocol: Protocol, w: Witness) -> Named:
    """The state *w* reaches, as the graphs name it: each child by the first
    number whose value it takes (a finite type's values repeat past its
    size)."""
    levels = _levels(protocol)
    types = {p.name: p.datatype for p in protocol.parameters}
    index = {k: {json.dumps(synthetic_value(types[k], k, n)): n for n in reversed(range(32))} for k in levels}
    return frozenset(
        (s.message, tuple((k, index[k][json.dumps(s.keys[k])]) for k in levels if k in s.keys), int(str(s.move) == "receive"))
        for s in w.run
    )


def _judged_by_the_rules(protocol: Protocol, report: tuple[int, ...], search: tuple[int, ...], graph: Any) -> bool:
    """The judgement at *report* and *search* against *graph*, the rules'
    at *search*: a failure exactly when the graph holds a state that has
    begun, fits *report* and is not good, its state one of them.  Whether it
    found a failure."""
    found = chain_judgement(protocol, report, search, max_states=CHAIN_LIVENESS_BUDGET)
    assert found.finished
    bad = [s for s in graph.states if s and s not in graph.good and _fits(s, report, _levels(protocol))]
    assert (found.witness is not None) == bool(bad), (report, search)
    if found.witness is not None:
        state = _named(protocol, found.witness)
        assert state in graph.states and state not in graph.good
    return found.witness is not None


@pytest.mark.parametrize(("name", "protocol"), _chains(), ids=[n for n, _ in _chains()])
def test_against_the_rules(name: str, protocol: Protocol) -> None:
    """At each search capacity where the graph of the rules as code holds at
    most :data:`~tests.wire.generated.CHAIN_PICK` states, and at report
    capacities of one child and of the search's: the judgement reports a
    failure exactly when the graph holds a state that has begun, has at most
    the report capacity of children at every parent and is not good; its state
    is in the graph and not good."""
    chain = rounds(protocol).chain
    walked = 0
    for search in _capacities(name):
        graph = rules_graph(protocol, list(zip(chain, search, strict=True)), CHAIN_PICK)
        if graph is None:
            continue
        walked += 1
        for report in sorted({tuple(1 for _ in chain), search}):
            _judged_by_the_rules(protocol, report, search, graph)
    assert walked >= 1


# -- two kinds of round against the rules as code --------------------------------------------

KINDS_AT: dict[str, list[tuple[int, int]]] = {
    "RowBlocks": [(1, 1), (2, 1), (1, 2), (2, 2), (3, 3), (5, 3)],
    "RelayStop": [(1, 1), (2, 1), (1, 2)],
}
"""Search capacities for the named protocols of two kinds ``vectors/chains.json``
does not hold: ``RowBlocks``'s up to its report degrees, and ``RelayStop``'s
where the rules' graph may hold few enough states."""


def _two_kinds() -> list[tuple[str, Protocol]]:
    named = [(n, _protocol(n)) for n in CHAIN_LIVENESS_PROTOCOLS if rounds(_protocol(n)).kinds]
    return named + [(f"seed {s}", p) for s, p in _siblings().items()]


@cache
def _kinds_graph(name: str, search: tuple[int, ...]) -> Any:
    """The rules' graph of the protocol of two kinds *name* at *search*, or
    none past :data:`~tests.wire.generated.CHAIN_PICK` states."""
    protocol = dict(_two_kinds())[name]
    return rules_graph(protocol, list(zip(degrees(protocol)[0], search, strict=True)), CHAIN_PICK)


def _kinds_held(name: str) -> list[tuple[int, ...]]:
    """The capacities ``vectors/chains.json`` holds a protocol of two kinds at,
    or :data:`KINDS_AT`'s."""
    if name in KINDS_AT:
        return list(KINDS_AT[name])
    held = json.loads(CHAIN_VECTOR.read_text())
    if name.startswith("seed "):
        case = next(g for g in held["siblings"] if g["seed"] == int(name[5:]))
        return [tuple(n for _, n in c["kinds"]) for c in case["cases"]]
    return [tuple(n for _, n in c["kinds"]) for c in held["cases"] if c["protocol"] == name]


@pytest.mark.parametrize(("name", "protocol"), _two_kinds(), ids=[n for n, _ in _two_kinds()])
def test_two_kinds_against_the_rules(name: str, protocol: Protocol) -> None:
    """The judgement against the graph of the rules as code, wherever it holds
    at most :data:`~tests.wire.generated.CHAIN_PICK` states: at the report and
    search degrees of each kind (section 4.1), at one more of each kind (a
    finite type kept at its values), and at the capacities the machine was
    compared at (``vectors/chains.json``), with report capacities of one of
    each kind and of the search's.  At least one is walked."""
    kinds, report, search = degrees(protocol)
    sizes = [domain_size(next(p.datatype for p in protocol.parameters if p.name == k)) for k in kinds]
    more = tuple(r if n is not None else r + 1 for r, n in zip(report, sizes, strict=True))
    further = tuple(s if n is not None else s + 1 for s, n in zip(search, sizes, strict=True))
    asked = {(report, search), (more, further)}
    for held in _kinds_held(name):
        asked |= {((1, 1), held), (held, held)}
    walked = 0
    for r, s in sorted(asked):
        graph = _kinds_graph(name, s)
        if graph is None:
            continue
        walked += 1
        _judged_by_the_rules(protocol, r, s, graph)
    assert walked >= 1


def test_how_far_the_rules_reach_for_two_kinds() -> None:
    """Of the 36 protocols of two kinds, 22 are compared with the rules at
    their degrees, and 7 of those also at one more of some unlimited kind."""
    at: list[str] = []
    more: list[str] = []
    for name, protocol in _two_kinds():
        kinds, _, search = degrees(protocol)
        sizes = [domain_size(next(p.datatype for p in protocol.parameters if p.name == k)) for k in kinds]
        if _kinds_graph(name, search) is None:
            continue
        at.append(name)
        further = tuple(s if n is not None else s + 1 for s, n in zip(search, sizes, strict=True))
        if further != search and _kinds_graph(name, further) is not None:
            more.append(name)
    assert (len(_two_kinds()), len(at), len(more)) == (36, 22, 7), (at, more)


# -- the bound ---------------------------------------------------------------------------

BOUND_BUDGET = 10_000
"""The sets each judgement of the bound test may examine."""
BOUND_SLOTS = 120
"""The bound test is made where the machine at one more child of each parent
has at most this many slots; above it Python takes minutes to spend the budget."""


@cache
def _bound(name: str) -> tuple[bool | None, bool | None, list[int]]:
    """Whether a failure is found at the degrees and at one more child of each
    parent (a finite type kept at its values), none where the judgement does
    not finish, and the counts."""
    protocol = dict(_chains())[name]
    chain, report, search = degrees(protocol)
    sizes = [domain_size(next(p.datatype for p in protocol.parameters if p.name == k)) for k in chain]
    counts = {c.key: c.count for c in rounds(protocol).keys}

    def failed(r: tuple[int, ...], s: tuple[int, ...]) -> bool | None:
        found = chain_judgement(protocol, r, s, max_states=BOUND_BUDGET)
        return None if not found.finished else found.witness is not None

    plus = [(r, s) if n is not None else (r + 1, s + 1) for r, s, n in zip(report, search, sizes, strict=True)]
    if len(_machine(protocol, chain, (), [s for _, s in plus]).slots) > BOUND_SLOTS:
        return None, None, [counts[k] for k in chain]
    at = failed(report, search)
    more = None if at is None else failed(tuple(r for r, _ in plus), tuple(s for _, s in plus))
    return at, more, [counts[k] for k in chain]


@pytest.mark.parametrize("name", [n for n, _ in _chains()])
def test_the_bound(name: str) -> None:
    """Wherever both finish, the answer at the degrees is the answer with one
    more child of each parent."""
    at, more, _ = _bound(name)
    assert more is None or at == more


def test_how_far_the_bound_reaches() -> None:
    """Of the 27 chains, 12 are compared at both points, every level finite
    on 3 of them; of the 12, 11 have a count of 1 or more on some level, 8 a
    count of 2 or more, and 3 a count of 2 or more on two levels."""
    found = [(_bound(n), dict(_chains())[n]) for n, _ in _chains()]
    both = [(b, p) for b, p in found if b[1] is not None]
    finite = [
        p for _, p in both
        if all(domain_size(next(q.datatype for q in p.parameters if q.name == k)) for k in rounds(p).chain)
    ]
    assert (len(found), len(both), len(finite)) == (28, 13, 3)
    assert sum(max(b[2]) >= 1 for b, _ in both) == 12
    assert sum(max(b[2]) >= 2 for b, _ in both) == 8
    assert sum(sum(c >= 2 for c in b[2]) >= 2 for b, _ in both) == 3


# -- depth one: today's verdict -------------------------------------------------------------------

SERIES_BUDGET = 20_000
"""The sets the series may examine for a task with rounds."""

WALKED_OTHERWISE = ("liveness.json:TwoCopies", "liveness.json:Seed14", "generated.json:207", "generated.json:830",
                    "generated.json:1297")
"""Where today's way is the walk over histories and the state shown differs:
the walk shows the first cut of its own depth-first order, with one round;
the series the first set in the sets' order, which has none."""


def _depth_one() -> list[tuple[str, Protocol, int]]:
    """Every protocol with a round key of the three vectors, with the budget
    its verdict was pinned at."""
    found: list[tuple[str, Protocol, int]] = []
    held = json.loads((HERE / "liveness.json").read_text())
    for c in held["cases"]:
        found.append((f"liveness.json:{c['name']}", vector_protocol(c["protocol"], held["protocols"][c["protocol"]]),
                      c["max_states"]))
    for vector in ("generated.json", "generated_outside.json"):
        held = json.loads((HERE / vector).read_text())
        for c in held["cases"]:
            found.append((f"{vector}:{c['seed']}", compile_charter("\n".join(c["protocol"]["charter"]) + "\n")["G"],
                          held["budget"]))
    return [(n, p, b) for n, p, b in found if len(rounds(p).chain) == 1]


def _messages(w: Witness) -> int:
    return sum(1 for s in w.run if str(s.move) == "send")


@pytest.mark.parametrize(("name", "protocol", "budget"), _depth_one(), ids=[n for n, _, _ in _depth_one()])
def test_depth_one_is_todays_liveness(name: str, protocol: Protocol, budget: int) -> None:
    """For a safe protocol with a round key, wherever both finish: the
    verdict, the ground and, where today's way has a series of limits, the
    limit that decided; where today's way is one round, the rounds of the
    state shown; where it is the walk over histories, a state shown with no
    more messages than the walk's."""
    safety, today = verdicts(protocol, max_states=budget)
    if str(safety.verdict) != "safe" or str(today.verdict) == "bounded":
        return
    found = chain_liveness(protocol, max_states=SERIES_BUDGET)
    if not found.finished:
        return
    assert ("live" if found.witness is None else "not live") == str(today.verdict)
    if found.witness is None:
        return
    assert today.witness is not None and today.rests is not None
    assert ("exact" if found.exact else "by the bound") == str(today.rests)
    assert found.capacities is not None
    if today.by is LivenessBy.ONE_ROUND:
        assert found.witness.rounds == today.witness.rounds
        return
    assert today.by is LivenessBy.HISTORIES
    assert (found.capacities[0],) == today.searches[-1].rounds
    assert _messages(found.witness) <= _messages(today.witness)
    assert (found.witness.rounds == today.witness.rounds) == (name not in WALKED_OTHERWISE)
