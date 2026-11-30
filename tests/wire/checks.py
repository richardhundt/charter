"""What the tests of the safety verdict share: the replay of a run with
:mod:`flint.verifier.history` alone, and the round limits of the series
(record 0021).  Read by ``test_safety.py`` and ``test_generated.py``; a
module with no tests of its own.

For a chain of keys (record 0024, issue 114 step 1), the graph of the
machine with nested rounds at fixed capacities (:func:`machine_graph`), and
the same graph by the rules as code (:func:`rules_graph`), read by
``test_chains.py``; the Rust plane keeps the machine's twin in
``crates/flint-wire/tests/chains.rs``.  ``python -m tests.wire.checks``
writes ``vectors/chains.json`` (:func:`write_chains`).

For the safety of a chain (issue 114 step 2), the whole result of
:func:`flint.verifier.constraints.safety.series` as ``vectors/chain_safety.json``
holds it (:func:`series_result`), read by ``test_chain_safety.py`` and
``crates/flint-wire/tests/chain_safety.rs``; ``python -m tests.wire.checks
safety`` writes the file (:func:`write_chain_safety`).  The same for two
kinds of round under one task (record 0025, issue 135 step 2), and the
result of :func:`flint.verifier.constraints.safety.safety` at fixed capacities of
two kinds (:func:`safety_result`).

Until 2026-11-30 this module also held what the tests of liveness under LoST
shared; they went with that code.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from flint.ail import Charters
from flint.verifier.constraints.machine import Machine, Position, indices
from flint.verifier.constraints.safety import Found, safety, series
from flint.verifier.constraints.machine import Covered, coverage
from flint.verifier.history import (
    INITIAL,
    History,
    Instance,
    Refused,
    enabled_candidates,
    insert,
    is_done,
    is_enabled,
)
from flint.model.models import Adornment
from flint.model.protocol import Protocol
from flint.verifier.rounds import Basis, rounds
from flint.verifier.search import Conflict, Move, Searched, Step
from flint.verifier.synthetic import domain_size, synthetic_value
from tests.wire.generated import (
    CHAIN_CAPACITIES,
    CHAIN_SAFETY_BUDGET,
    CHAIN_SAFETY_CASES,
    CHAIN_SAFETY_FIXED,
    CHAIN_SAFETY_PROTOCOLS,
    CHAIN_SAFETY_SPEC,
    CHAIN_SAFETY_VECTOR,
    CHAIN_LIMIT,
    CHAIN_PICK,
    CHAIN_SEEDS,
    CHAIN_SPEC,
    CHAIN_VECTOR,
    NAMED_CHAINS,
    SIBLING_CAPACITIES,
    SIBLING_SEEDS,
    chained,
    siblings,
)


def limits(searches: tuple[Searched, ...]) -> list[int]:
    """The round limit of each search of a verdict, as :func:`search` takes
    it: the one number every round key has, or for one key level, where the
    list is empty and the limit changes nothing, the search's place in the
    series."""
    found: list[int] = []
    for at, x in enumerate(searches, start=1):
        assert len(set(x.rounds)) <= 1, f"a search takes one number for every round key, not {x.rounds}"
        found.append(x.rounds[0] if x.rounds else at)
    return found


def points(protocol: Protocol) -> bool:
    """Whether the searches of *protocol*'s verdicts are the points of a
    chain's series (record 0024), each its capacities, a count for each round
    key: a covered protocol with more than one round key.  Otherwise each is
    a round limit (:func:`limits`)."""
    covered = coverage(protocol)
    return isinstance(covered, Covered) and len(covered.round_keys) > 1


def _replay(protocol: Protocol, run: tuple[Step, ...]) -> tuple[dict[str, History], Instance]:
    """Replay *run* with ``history`` alone: each send enabled for its sender,
    with the ``out`` values the search supplies, each receipt of an instance
    then in flight.  Returns the histories before the last step, a send, and
    the instance that step sends."""
    keys = {p.name for p in protocol.key_parameters()}
    initial = {p.name: synthetic_value(p.type, p.name, 0) for p in protocol.parameters if p.external}
    types = {p.name: p.type for p in protocol.parameters}
    histories = {r.name: History((), initial) for r in protocol.roles}
    flight: list[Instance] = []
    for i, step in enumerate(run):
        m = next(x for x in protocol.messages if x.name == step.message)
        if step.move is Move.RECEIVE:
            [t] = [t for t in flight if t.message == m.name and {k: t.values[k] for k in t.values if k in keys} == step.keys]
            flight.remove(t)
            histories[m.receiver] = insert(protocol, histories[m.receiver], t)
            continue
        found = [
            c for c in enabled_candidates(protocol, histories[m.sender], m.sender)
            if c.message == m.name and all(c.inputs[k] == v for k, v in step.keys.items() if k in c.inputs)
        ]
        assert len(found) == 1, f"step {i}: {step} is not one enabled candidate of {m.sender}: {found}"
        [c] = found
        values = dict(c.inputs)
        for p in c.outputs:
            producers = [x.name for x in protocol.messages if any(mp.name == p and mp.adornment is Adornment.OUT for mp in x.parameters)]
            if p in keys and p not in step.keys:
                continue  # a key the second of a mint conflict mints and has no value of
            values[p] = step.keys[p] if p in keys else synthetic_value(types[p], p, producers.index(m.name))
        t = Instance(m.name, values)
        assert {k: v for k, v in values.items() if k in keys} == step.keys
        if i == len(run) - 1:
            return histories, t
        histories[m.sender] = insert(protocol, histories[m.sender], t)
        flight.append(t)
    raise AssertionError("an empty run")


def conflict_replays(protocol: Protocol, conflict: Conflict) -> None:
    """The run replays, its first is held, and for a mint conflict
    (R-17A-8) the second is the sender's candidate with the first's values of
    the keys it mints, enabled for the sender."""
    histories, last = _replay(protocol, conflict.run)
    keys = {p.name for p in protocol.key_parameters()}
    assert conflict.run[-1].move is Move.SEND
    held = [
        s for h in histories.values()
        for s in ([Instance(INITIAL, h.initial)] if h.initial else []) + list(h.instances)
    ]
    assert conflict.first in held
    assert conflict.parameter in conflict.first.values
    assert all(conflict.first.values[k] == v for k, v in conflict.home.items() if k in conflict.first.values)
    if conflict.sender is None:
        assert last == conflict.second
        assert dict(conflict.home) == {k: v for k, v in last.values.items() if k in keys}
        return
    sender = {m.name: m.sender for m in protocol.messages}
    m = next(x for x in protocol.messages if x.name == conflict.second.message)
    minted = {mp.name for mp in m.parameters if mp.adornment is Adornment.OUT and mp.name in keys}
    assert sender[conflict.second.message] == conflict.sender != sender[conflict.first.message]
    assert last.message == conflict.second.message
    assert {p: last.values[p] for p in conflict.second.values} == dict(conflict.second.values)
    assert dict(conflict.home) == {p: x for p, x in conflict.second.values.items() if p in keys and p not in minted}
    assert all(conflict.first.values[p] == x for p, x in conflict.second.values.items() if p in minted)
    assert is_enabled(protocol, histories[conflict.sender], conflict.second)


def safety_top(protocol: Protocol) -> int:
    """The last round limit of the safety series (:func:`~flint.verifier.search.safety_under_lost`)."""
    number = rounds(protocol)
    if number.basis is Basis.NOT_NEEDED:
        return 1
    [c] = number.keys  # one round key: a chain's series is the constraints' own
    size = domain_size(next(p.type for p in protocol.parameters if p.name == c.key))
    return c.safety if size is None else min(size, c.safety)


SLOW_ORACLE = frozenset({"rounds.json:Development", "safety.json:SlowA"})
"""The protocols of the vectors whose comparison against the search takes
over ten seconds, in ``test_safety.py`` (measured for issue 118)."""


def marked(values: Sequence[Any], ids: Sequence[str], slow: Collection[str]) -> list[Any]:
    """*values* as parameters under *ids*, those whose id is in *slow* with
    the mark ``slow``: a comparison against the search that takes over ten
    seconds.  ``scripts/test_changed.py`` leaves the marked ones out unless
    given ``--slow``; CI runs them all."""
    return [
        pytest.param(*(v if isinstance(v, tuple) else (v,)), id=i, marks=[pytest.mark.slow] if i in slow else [])
        for v, i in zip(values, ids, strict=True)
    ]


ORACLE_LAST: dict[str, int] = {
    "liveness.json:Seed50": 3,
    "rounds.json:Development": 3,
    "rounds.json:StopOther": 4,
    "safety.json:SlowA": 6,
    "safety.json:SlowB": 2,
}
"""For each protocol of the vectors on which the search, the oracle, does not
finish within 50,000 states at every round limit a comparison asks of it,
the last round limit at which it does (measured for issue 118; the same on
the Rust plane, ``tests/safety.rs`` and ``tests/liveness.rs``).  The
comparisons against the search run through this limit and no further: the
search at the next one runs into its limit, and nothing is compared with a
search that does not finish.  Within it the search must finish."""


# -- chains: the machine with nested rounds and the rules as code ---------------------

Named = frozenset[tuple[str, Position, int]]
"""A state as both graphs name it: each event its message, its position (each
round key it carries with its child index, children numbered under each
parent in the order the run first sends at them) and 0 for its send, 1 for
its receipt."""


@dataclass(frozen=True)
class Graph:
    """The states reached at fixed capacities: all of them, those at which
    some enabled candidate is a conflict (that send is not taken), those
    done (:func:`~flint.verifier.history.is_done`), those from which a done
    state can be reached, and those with no successor."""

    states: frozenset[Named]
    conflicts: frozenset[Named]
    done: frozenset[Named]
    good: frozenset[Named]
    ends: frozenset[Named]

    def counts(self) -> dict[str, int]:
        """The numbers of each, as the vector pins them."""
        return {
            "states": len(self.states),
            "conflicts": len(self.conflicts),
            "done": len(self.done),
            "good": len(self.good),
        }


def _parents(protocol: Protocol) -> dict[str, frozenset[str]]:
    """For each key minted under another, the keys its mint takes."""
    keys = {p.name for p in protocol.key_parameters()}
    parent: dict[str, frozenset[str]] = {}
    for m in protocol.messages:
        taken = frozenset(mp.name for mp in m.parameters if mp.adornment is Adornment.IN and mp.name in keys)
        for mp in m.parameters:
            if mp.adornment is Adornment.OUT and mp.name in keys and taken:
                parent[mp.name] = taken
    return parent


def chain(protocol: Protocol) -> tuple[str, ...]:
    """The round keys of a chain, the first under the task, each minted
    under the ones before it; or of two kinds of round under the task
    (:func:`two_kinds`), in the protocol's order of keys."""
    parent = _parents(protocol)
    order = [p.name for p in protocol.key_parameters()]
    return tuple(sorted(parent, key=lambda k: (len(parent[k]), order.index(k))))


def two_kinds(protocol: Protocol) -> bool:
    """Whether the round keys are two kinds of round under the task (record
    0025): two keys, each minted taking the same one key, which is neither."""
    parent = _parents(protocol)
    parents = set(parent.values())
    return len(parent) == 2 and len(parents) == 1 and all(len(t) == 1 and not t & parent.keys() for t in parents)


def kind_counts(protocol: Protocol) -> tuple[int, ...]:
    """The count ``d_j`` of each of the two kinds of round of *protocol*, as
    :func:`~flint.verifier.rounds.rounds` gives it in ``keys``; empty when it has
    none (record 0025)."""
    number = rounds(protocol)
    return tuple(c.count for c in number.keys) if number.kinds else ()


def machine(protocol: Protocol, levels: Sequence[tuple[str, int]]) -> Machine:
    """The machine of *protocol* at *levels*: of two kinds of round, beside
    each other, when :func:`two_kinds`; otherwise of a chain, each level
    under the one before."""
    (inner, n), *rest = levels
    if two_kinds(protocol):
        [beside] = rest
        return Machine(protocol, inner, n, beside=beside)
    return Machine(protocol, inner, n, rest)


def _judged(edges: Mapping[Named, list[Named]], done: set[Named], conflicts: set[Named]) -> Graph:
    before: dict[Named, list[Named]] = {s: [] for s in edges}
    for s, targets in edges.items():
        for t in targets:
            before[t].append(s)
    good = set(done)
    todo = list(done)
    while todo:
        for s in before[todo.pop()]:
            if s not in good:
                good.add(s)
                todo.append(s)
    ends = frozenset(s for s, targets in edges.items() if not targets)
    return Graph(frozenset(edges), frozenset(conflicts), frozenset(done), frozenset(good), ends)


def _walk(
    start: Any, successors: Callable[[Any], tuple[list[Any], bool]], named: Callable[[Any], Named],
    done: Callable[[Any], bool], limit: int,
) -> Graph | None:
    """Every state reached from *start*, breadth first, or none past *limit*."""
    seen = {start}
    queue = [start]
    edges: dict[Named, list[Named]] = {}
    finished: set[Named] = set()
    conflicts: set[Named] = set()
    at = 0
    while at < len(queue):
        state = queue[at]
        at += 1
        name = named(state)
        assert name not in edges, f"two states named {sorted(name)}"
        after, conflict = successors(state)
        edges[name] = [named(s) for s in after]
        if conflict:
            conflicts.add(name)
        if done(state):
            finished.add(name)
        for s in after:
            if s not in seen:
                if len(seen) == limit:
                    return None
                seen.add(s)
                queue.append(s)
    return _judged(edges, finished, conflicts)


def machine_graph(protocol: Protocol, levels: Sequence[tuple[str, int]], limit: int) -> Graph | None:
    """The graph of the machine at *levels* (:func:`machine`: each round key
    of a chain, or of two kinds, with its capacity at every parent), or none
    when it holds more than
    *limit* states.  A state is a set of events.  From it: each receipt of a
    slot sent; each slot that mints nothing, not sent, whose teachers and
    forbidden observations allow it (M2, M3); and for each message that mints
    a key under each parent, when its first slot there is allowed, a
    conflict if some other role's mint of the key at an occupied child has a
    slot of the message whose sender has not observed the key there (A3,
    C2), and otherwise its slot at the next child not yet occupied, within
    the capacity (M4, A2 step 5), or at the task, when no slot there mints
    the key.  A send is a conflict instead when another slot at its position
    sent a non-key parameter it binds ``out`` (C1).  Values are the
    machine's: each child's index names it."""
    m = machine(protocol, levels)
    slots = m.slots
    width = len(slots)
    under = dict.fromkeys(m.positions, 0)
    """For each position, the sends at it and under it."""
    for i, s in enumerate(slots):
        for d in range(len(s.position) + 1):
            under[s.position[:d]] |= 1 << (2 * i)
    rivals = [0] * width
    clash = [0] * width
    excluded = [sum(1 << (2 * j) for j in indices(m.exclusive[i])) for i in range(width)]
    groups: dict[tuple[str, Position | None], list[int]] = {}
    single: list[int] = []
    for i, s in enumerate(slots):
        for j, o in enumerate(slots):
            if j == i or o.position != s.position:
                continue
            if s.outs & o.outs & m.keys and o.message.sender != s.message.sender:
                rivals[i] |= 1 << (2 * j)
            if (s.outs - m.keys) & o.outs:
                clash[i] |= 1 << (2 * j)
        if s.outs & m.keys:
            groups.setdefault((s.message.name, s.position[:-1] if s.position else None), []).append(i)
        else:
            single.append(i)
    names = {v: v[-1][1] for v in m.positions if v}

    def allowed(i: int, events: int) -> bool:
        return not m.impossible >> i & 1 and not m.forbid[i] & events and all(t & events for t in m.need[i])

    def successors(events: int) -> tuple[list[int], bool]:
        after = [events | 1 << (2 * i + 1) for i in range(width) if events >> (2 * i) & 1 and not events >> (2 * i + 1) & 1]
        conflict = False
        candidates: list[int] = []
        for group in groups.values():
            if not allowed(group[0], events):
                continue
            if any(rivals[i] & events and not m.key_observed[i] & events for i in group):
                conflict = True
                continue
            if not slots[group[0]].position:
                if not (events >> (2 * group[0]) & 1 or excluded[group[0]] & events):
                    candidates.append(group[0])
                continue
            occupied = sum(1 for i in group if under[slots[i].position] & events)
            if occupied < len(group):
                candidates.append(group[occupied])
        candidates += [i for i in single if not events >> (2 * i) & 1 and allowed(i, events)]
        for i in sorted(candidates):
            if clash[i] & events:
                conflict = True
            else:
                after.append(events | 1 << (2 * i))
        return after, conflict

    def named(events: int) -> Named:
        return frozenset((slots[e // 2].message.name, slots[e // 2].position, e % 2) for e in indices(events))

    def done(events: int) -> bool:
        held: dict[str, list[Instance]] = {r.name: [] for r in protocol.roles}
        for e in indices(events):
            s = slots[e // 2]
            values = m.key_values(s, names)
            for p in sorted((s.ins | s.outs) - m.keys):
                if p in m.initial:
                    values[p] = m.initial[p]
                    continue
                [home] = [
                    o for j, o in enumerate(slots)
                    if events >> (2 * j) & 1 and p in o.outs and o.position == s.position[: len(o.position)]
                ]
                values[p] = synthetic_value(m.types[p], p, m.place[(p, home.message.name)])
            held[s.message.receiver if e % 2 else s.message.sender].append(Instance(s.message.name, values))
        return is_done(protocol, {r: History(tuple(h), m.initial) for r, h in held.items()})

    return _walk(0, successors, named, done, limit)


_State = tuple[tuple[frozenset[int], ...], frozenset[int]]


def rules_graph(protocol: Protocol, levels: Sequence[tuple[str, int]], limit: int) -> Graph | None:
    """The same graph by the rules as code, or none when it holds more than
    *limit* states: :func:`flint.verifier.search.search`'s steps, values and
    conflicts, made with :mod:`flint.verifier.history` alone, each round key
    taking at most its capacity of values under each binding of its parent
    (the task, for two kinds), an entry key one.  A state is every role's history and the instances in
    flight; an insertion refused fails the walk."""
    capacity = dict(levels)
    assert chain(protocol) == tuple(capacity), chain(protocol)
    keys = frozenset(p.name for p in protocol.key_parameters())
    types = {p.name: p.type for p in protocol.parameters}
    roles = [r.name for r in protocol.roles]
    sender = {m.name: m.sender for m in protocol.messages}
    receiver = {m.name: roles.index(m.receiver) for m in protocol.messages}
    taken = {
        m.name: [mp.name for mp in m.parameters if mp.adornment is Adornment.IN and mp.name in keys]
        for m in protocol.messages
    }
    place: dict[tuple[str, str], int] = {}
    minters: dict[str, frozenset[str]] = {}
    for p in protocol.parameters:
        producers = [
            m.name for m in protocol.messages
            if any(mp.name == p.name and mp.adornment is Adornment.OUT for mp in m.parameters)
        ]
        for i, name in enumerate(producers):
            place[(p.name, name)] = i
        if p.name in keys and len({sender[m] for m in producers}) > 1:
            minters[p.name] = frozenset(producers)
    initial = {p.name: synthetic_value(p.type, p.name, 0) for p in protocol.parameters if p.external}
    index = {k: {json.dumps(synthetic_value(types[k], k, n), sort_keys=True): n for n in range(c)} for k, c in levels}
    instances: list[Instance] = []
    ids: dict[str, int] = {}

    def intern(t: Instance) -> int:
        code = json.dumps([t.message, t.values], sort_keys=True)
        if code not in ids:
            ids[code] = len(instances)
            instances.append(t)
        return ids[code]

    def histories(held: tuple[frozenset[int], ...]) -> list[History]:
        return [History(tuple(instances[j] for j in sorted(h)), initial) for h in held]

    def values(c: Any, held: tuple[frozenset[int], ...]) -> dict[str, Any] | None:
        out = dict(c.inputs)
        parent = {k: c.inputs[k] for k in taken[c.message]}
        for p in c.outputs:
            if p not in keys:
                out[p] = synthetic_value(types[p], p, place[(p, c.message)])
                continue
            seen: list[Any] = []
            for j in frozenset().union(*held):
                v = instances[j].values
                if p in v and all(v[k] == x for k, x in parent.items() if k in v) and v[p] not in seen:
                    seen.append(v[p])
            size = domain_size(types[p])
            if len(seen) >= (capacity[p] if parent else 1) or size is not None and len(seen) >= size:
                return None
            out[p] = next(v for n in range(len(seen) + 1) if (v := synthetic_value(types[p], p, n)) not in seen)
        return out

    def minted(c: Any, role: str, hs: list[History]) -> bool:
        mine = hs[roles.index(role)]
        for k in c.outputs:
            for h in hs:
                for s in h.instances:
                    if s.message not in minters.get(k, ()) or sender[s.message] == role:
                        continue
                    if not all(s.values[x] == v for x, v in c.inputs.items() if x in keys and x in s.values):
                        continue
                    picked = {o: s.values[o] for o in c.outputs if o in keys and o in s.values}
                    if is_enabled(protocol, mine, Instance(c.message, {**c.inputs, **picked})):
                        return True
        return False

    def second(t: Instance, hs: list[History]) -> bool:
        m = next(x for x in protocol.messages if x.name == t.message)
        home = {k: v for k, v in t.values.items() if k in keys}
        for mp in m.parameters:
            if mp.adornment is not Adornment.OUT or mp.name in keys:
                continue
            for h in hs:
                carried = [Instance(INITIAL, h.initial), *h.instances] if h.initial else list(h.instances)
                if any(
                    mp.name in s.values and s != t and all(s.values[k] == v for k, v in home.items() if k in s.values)
                    for s in carried
                ):
                    return True
        return False

    def successors(state: _State) -> tuple[list[_State], bool]:
        held, flight = state
        hs = histories(held)
        after: list[_State] = []
        conflict = False
        for r, role in enumerate(roles):
            for c in enabled_candidates(protocol, hs[r], role):
                if minted(c, role, hs):
                    conflict = True
                    continue
                made = values(c, held)
                if made is None:
                    continue
                t = Instance(c.message, made)
                if t in hs[r].instances:
                    continue
                if second(t, hs):
                    conflict = True
                    continue
                try:
                    insert(protocol, hs[r], t)
                except Refused as refused:
                    raise AssertionError(f"{role} refuses its own {t}: {refused}") from refused
                n = intern(t)
                after.append((tuple(h | {n} if k == r else h for k, h in enumerate(held)), flight | {n}))
        for n in sorted(flight):
            t = instances[n]
            r = receiver[t.message]
            try:
                insert(protocol, hs[r], t)
            except Refused as refused:
                raise AssertionError(f"{roles[r]} refuses {t}: {refused}") from refused
            after.append((tuple(h | {n} if k == r else h for k, h in enumerate(held)), flight - {n}))
        return after, conflict

    def position(t: Instance) -> Position:
        return tuple((k, index[k][json.dumps(t.values[k], sort_keys=True)]) for k, _ in levels if k in t.values)

    def named(state: _State) -> Named:
        held, _ = state
        return frozenset(
            (instances[n].message, position(instances[n]), int(roles[r] != sender[instances[n].message]))
            for r, h in enumerate(held) for n in h
        )

    def done(state: _State) -> bool:
        return is_done(protocol, dict(zip(roles, histories(state[0]), strict=True)))

    start: _State = (tuple(frozenset() for _ in roles), frozenset())
    return _walk(start, successors, named, done, limit)


def _shape(protocol: Protocol) -> str:
    """The name a case of ``vectors/chains.json`` gives its round keys:
    ``kinds`` for two kinds of round under the task, ``levels`` for a
    chain."""
    return "kinds" if two_kinds(protocol) else "levels"


def _chain_case(protocol: Protocol, capacities: tuple[int, ...]) -> dict[str, Any] | None:
    """The case of *protocol* at *capacities*, or none past :data:`~tests.wire.generated.CHAIN_PICK`."""
    levels = list(zip(chain(protocol), capacities, strict=True))
    graph = machine_graph(protocol, levels, CHAIN_PICK)
    if graph is None:
        return None
    return {"levels": [[k, n] for k, n in levels], "expect": graph.counts()}


def write_chains() -> None:
    """Write ``vectors/chains.json``: the named chains and protocols of two
    kinds of :data:`~tests.wire.generated.NAMED_CHAINS`, the family of
    :data:`~tests.wire.generated.CHAIN_SEEDS` and that of
    :data:`~tests.wire.generated.SIBLING_SEEDS`."""
    cases: list[dict[str, Any]] = []
    protocols: dict[str, Any] = {}
    for name, (spec, vectors) in NAMED_CHAINS.items():
        protocols[name] = spec
        held = spec
        if "vector" in spec:
            held = json.loads((CHAIN_VECTOR.parent / spec["vector"]).read_text())["protocols"][name]
        protocol = Charters().compile("\n".join(held["charter"]) + "\n")[name]
        for capacities in vectors:
            levels = list(zip(chain(protocol), capacities, strict=True))
            graph = machine_graph(protocol, levels, CHAIN_LIMIT)
            assert graph is not None, (name, capacities)
            cases.append({"protocol": name, _shape(protocol): [[k, n] for k, n in levels], "expect": graph.counts()})
    generated: list[dict[str, Any]] = []
    for seed in CHAIN_SEEDS:
        text = chained(seed)
        protocol = Charters().compile(text)["G"]
        sizes = [domain_size(next(p.type for p in protocol.parameters if p.name == k)) for k in chain(protocol)]
        found: list[dict[str, Any]] = []
        for capacities in CHAIN_CAPACITIES[len(sizes)]:
            if any(size is not None and n > size for n, size in zip(capacities, sizes, strict=True)):
                continue
            if (case := _chain_case(protocol, capacities)) is not None:
                found.append(case)
            if len(found) == 3:
                break
        assert len(found) >= 2, seed
        generated.append({"seed": seed, "protocol": {"charter": text.splitlines()}, "cases": found})
    drawn: list[dict[str, Any]] = []
    for seed in range(1, 201):
        text = siblings(seed)
        protocol = Charters().compile(text)["G"]
        sizes = [domain_size(next(p.type for p in protocol.parameters if p.name == k)) for k in chain(protocol)]
        fits = [c for c in SIBLING_CAPACITIES if all(size is None or n <= size for n, size in zip(c, sizes, strict=True))]
        levels = [list(zip(chain(protocol), c, strict=True)) for c in fits]
        graphs = [machine_graph(protocol, lv, CHAIN_LIMIT) for lv in levels]
        if len(fits) < 2 or any(g is None for g in graphs) or any(rules_graph(protocol, lv, CHAIN_LIMIT) is None for lv in levels):
            continue
        found = [{"kinds": [[k, n] for k, n in lv], "expect": g.counts()} for lv, g in zip(levels, graphs, strict=True) if g]
        drawn.append({"seed": seed, "protocol": {"charter": text.splitlines()}, "cases": found})
        if len(drawn) == len(SIBLING_SEEDS):
            break
    assert [c["seed"] for c in drawn] == list(SIBLING_SEEDS)
    out = {
        "spec": CHAIN_SPEC, "limit": CHAIN_LIMIT, "protocols": protocols, "cases": cases, "generated": generated,
        "siblings": drawn,
    }
    CHAIN_VECTOR.write_text(json.dumps(out, indent=1) + "\n")


ROOT = Path(__file__).resolve().parents[2]


def vector_protocol(name: str, spec: Mapping[str, Any]) -> Protocol:
    """The protocol *name* as a vector's ``protocols`` gives it: inline, by a
    charter fixture, or by the vector that holds it."""
    if "vector" in spec:
        return vector_protocol(name, json.loads((ROOT / "tests/wire/vectors" / spec["vector"]).read_text())["protocols"][name])
    if "fixture" in spec:
        return Charters().compile((ROOT / spec["fixture"]).read_text())[spec["name"]]
    return Charters().compile("\n".join(spec["charter"]) + "\n")[name]


def series_result(protocol: Protocol, max_states: int) -> dict[str, Any]:
    """The whole result of :func:`~flint.verifier.constraints.safety.series`, as
    ``vectors/chain_safety.json`` holds it: of two kinds, ``kinds`` in place
    of ``chain``."""
    found = series(protocol, max_states=max_states)
    if found.kinds:
        shape: dict[str, Any] = {"kinds": list(found.kinds), "counts": list(kind_counts(protocol))}
    else:
        counts = {c.key: c.count for c in rounds(protocol).keys}
        shape = {"chain": list(found.chain), "counts": [counts[k] for k in found.chain]}
    return {
        **shape,
        "bounds": list(found.bounds),
        "limits": [[list(x.capacities), x.tried, x.finished] for x in found.limits],
        "conflict": _conflict_result(protocol, found.conflict),
    }


def safety_result(protocol: Protocol, kinds: Sequence[tuple[str, int]], max_states: int) -> dict[str, Any]:
    """The result of :func:`~flint.verifier.constraints.safety.safety` at the
    capacities *kinds* of two kinds of round, as ``vectors/chain_safety.json``
    holds it."""
    (inner, n), beside = kinds
    found: Found = safety(protocol, inner, rounds=n, beside=beside, max_states=max_states)
    return {"tried": found.tried, "finished": found.finished, "conflict": _conflict_result(protocol, found.conflict)}


def _conflict_result(protocol: Protocol, c: Conflict | None) -> dict[str, Any] | None:
    return None if c is None else {
        "parameter": c.parameter,
        "home": in_order(protocol, c.home),
        "first": [c.first.message, in_order(protocol, c.first.values)],
        "second": [c.second.message, in_order(protocol, c.second.values)],
        "run": [[str(x.move), x.message, in_order(protocol, x.keys)] for x in c.run],
        "sender": c.sender,
    }


def write_chain_safety() -> None:
    """Write ``vectors/chain_safety.json``: the chain and the kinds of every
    protocol of :data:`~tests.wire.generated.CHAIN_SAFETY_PROTOCOLS`, the
    cases of :data:`~tests.wire.generated.CHAIN_SAFETY_CASES` and of
    :data:`~tests.wire.generated.CHAIN_SAFETY_FIXED`, and the chains and the
    protocols of two kinds drawn from ``vectors/chains.json``'s seeds."""
    compiled = {name: vector_protocol(name, spec) for name, spec in CHAIN_SAFETY_PROTOCOLS.items()}
    cases = [
        {"name": name, "protocol": protocol, "max_states": budget, "why": why,
         "expect": series_result(compiled[protocol], budget)}
        for name, protocol, budget, why in CHAIN_SAFETY_CASES
    ]
    generated = [
        {"seed": case["seed"],
         "expect": series_result(Charters().compile("\n".join(case["protocol"]["charter"]) + "\n")["G"], CHAIN_SAFETY_BUDGET)}
        for case in json.loads(CHAIN_VECTOR.read_text())["generated"]
    ]
    fixed: list[dict[str, Any]] = []
    for protocol, capacities, budget, why in CHAIN_SAFETY_FIXED:
        kinds = tuple(zip(rounds(compiled[protocol]).kinds, capacities, strict=True))
        fixed.append({
            "protocol": protocol, "kinds": [[k, n] for k, n in kinds], "max_states": budget, "why": why,
            "expect": safety_result(compiled[protocol], kinds, budget),
        })
    drawn = [
        {"seed": case["seed"],
         "expect": series_result(Charters().compile("\n".join(case["protocol"]["charter"]) + "\n")["G"], CHAIN_SAFETY_BUDGET)}
        for case in json.loads(CHAIN_VECTOR.read_text())["siblings"]
    ]
    out = {
        "spec": CHAIN_SAFETY_SPEC,
        "max_states": CHAIN_SAFETY_BUDGET,
        "protocols": CHAIN_SAFETY_PROTOCOLS,
        "chains": {name: list(rounds(p).chain) for name, p in compiled.items()},
        "kinds": {name: list(rounds(p).kinds) for name, p in compiled.items()},
        "kind_counts": {name: list(kind_counts(p)) for name, p in compiled.items()},
        "cases": cases,
        "generated": generated,
        "fixed": fixed,
        "siblings": drawn,
    }
    CHAIN_SAFETY_VECTOR.write_text(json.dumps(out, indent=1) + "\n")


def in_order(protocol: Protocol, values: Mapping[str, Any]) -> dict[str, Any]:
    """*values* with its keys in the order in which *protocol* holds its
    parameters, the order of names. A mapping the verifier builds may follow a set's iteration,
    which varies between runs; a vector written from it is in this fixed
    order, so a vector made anew is byte-identical (issue 117)."""
    order = [p.name for p in protocol.parameters]
    assert set(values) <= set(order), f"{sorted(set(values) - set(order))} are not parameters of {protocol.name}"
    return {k: values[k] for k in order if k in values}


if __name__ == "__main__":
    if sys.argv[1:] == ["safety"]:
        write_chain_safety()
    else:
        write_chains()
