"""Constraint-based first-conflict safety verification for covered protocols.

Implements single-limit safety queries (:func:`safety`) and multi-level capacity
series (:func:`series`) for single-level, single-round-key, chain, and two-kind
protocols (records 0021, 0024, and 0025). Proofs reside in
``docs/theory/verifying_by_constraints_proofs.md`` (A3, "Safety search design
and its limits", "Pruning a first-conflict query by its possible predecessors",
"Solving the first-conflict question", "Copy symmetry and the last safety
limit") and ``docs/theory/key_shapes_proofs.md`` (part 2, sections 2.2, 2.4,
and 4.1). Conformance vectors live in ``tests/wire/vectors/safety.json`` and
``tests/wire/vectors/chain_safety.json``.

Rival pairs:
    A safety conflict (R-17A-1, R-17A-8) corresponds to an ordered pair of
    same-position slots with distinct senders that share an ``out`` parameter,
    where the first is sent earlier and the second is the final send of the
    run. For a shared minted key, the second takes the first's key value and
    its sender must not have observed that value. By copy symmetry (A1; part 2,
    A2 step 5), the first slot is canonicalized to child index 0 at every step
    of its path. Pairs are evaluated in ``(first, second)`` slot order. If no
    parameter has multiple senders, there are no pairs and the protocol is
    immediately safe (A4, independent of key shape).

Possible-predecessor pruning ("Pruning a first-conflict query by its possible
predecessors"):
    * Positive closure (:func:`closure`, Lemma 1): least fixed point adding
      every non-impossible slot send whose inputs all have reached teachers
      (plus its receipt if allowed).
    * Possible events (Lemma 2): iteratively prunes any slot whose send cannot
      be taught in the closure obtained after removing its own send and
      forbidden observations.
    * Per-pair prefix (Lemma 3): removes the second slot's send, forbidden
      observations, and (for key pairs) sender observations of the contested
      key; retains the pair iff the resulting closure contains the first send
      and teaches all inputs of the second.

Support search (A3, "Solving the first-conflict question"):
    Searches M1-closed event supports depth-first (LIFO) starting from
    ``{send(first), send(second)}``. Each support is checked for admissibility
    (no impossible slots, no M4 dual-mint violations except the rival key pair
    itself, and no forbidden key observation for key pairs) and greedily
    scheduled with ``send(second)`` last under M1–M3. A complete schedule is
    replayed via :meth:`~charter.verifier.constraints.machine.Machine.replay`; an
    incomplete schedule branches on allowed teachers outside the support,
    symmetry-broken to the first unoccupied child at the first unoccupied
    ancestor position and child 0 below it (A1; part 2, A2 step 5).

Chains and two kinds at depth (part 2, section 2.4):
    Lemmas 1–3 and parent-wise copy symmetry carry over unchanged to chains
    (part 2 A1, A2 step 5, A3: "Otherwise no local observation at or below that
    child agrees and the other guards reduce to the fresh row") and to two
    sibling kinds (section 2.4, "The sibling table: pruning, renaming and the
    series"), where positions tag each step with its kind so child-0
    canonicalization and first-unused-child selection operate independently per
    kind.

Capacity series (:func:`series`):
    * Chain (:attr:`~charter.verifier.rounds.Rounds.chain`): per-parent bound is
      ``min(n, 1 + D)`` (part 2, section 2.2). Starts at ``(1, ..., 1)`` and
      increments the deepest level still below its bound until all bounds are
      reached (``(1, 1), (1, 2), ..., (1, b2), (2, b2), ...``).
    * Two kinds (:attr:`~charter.verifier.rounds.Rounds.kinds`): per-task bound
      is ``min(n_j, 1 + d_j)`` (section 4.1). Both kinds advance together as
      ``min(t, b_j)``.

    Each point runs :func:`safety` with its own ``max_states`` budget. The
    series stops at the first conflict (not necessarily the shortest run) or
    the first unfinished point.

Budget:
    ``max_states`` counts unique candidate supports popped from the DFS stack
    across all pairs at a single limit, whether admissible or not. Exceeding
    the budget terminates with ``finished=False``. Deterministic across runs.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from charter.model.protocol import Protocol
from charter.verifier.rounds import rounds as number_of_rounds
from charter.verifier.runs import Conflict
from charter.verifier.synthetic import domain_size
from charter.verifier.constraints.machine import Machine, Position, indices


@dataclass(frozen=True)
class Found:
    """Result of a single-limit constraint safety query.

    Attributes:
        conflict: Replayed and minimized first conflict, or ``None``.
        tried: Number of unique candidate supports evaluated.
        finished: ``True`` if all rival pairs were decided within budget.
    """

    conflict: Conflict | None
    """Replayed conflict witness, or ``None``."""
    tried: int
    """Candidate supports evaluated."""
    finished: bool
    """Whether all pairs completed within budget."""


@dataclass(frozen=True)
class _Pair:
    first: int
    second: int
    key: bool
    """Whether the two rival slots mint a common key parameter."""


@dataclass(frozen=True)
class Limit:
    """Result for a single capacity point in :func:`series`."""

    capacities: tuple[int, ...]
    tried: int
    finished: bool


@dataclass(frozen=True)
class Series:
    """Aggregate result of multi-level safety verification (:func:`series`).

    Unsafe if ``conflict`` is not ``None``, safe if every point finished with
    no conflict, and budget-bounded otherwise.

    Attributes:
        chain: Chain round keys in depth order, or ``()`` for two kinds.
        kinds: Sibling round keys in protocol order, or ``()`` for a chain.
        bounds: Theoretical per-parent safety bounds ``min(n, 1 + D)`` or ``min(n, 1 + d)``.
        limits: Per-point safety search records in evaluation order.
        conflict: Minimized conflict witness from the final point, or ``None``.
    """

    chain: tuple[str, ...]
    """Chain round keys in depth order; empty for two kinds."""
    kinds: tuple[str, ...]
    """Sibling round keys in protocol order; empty for a chain."""
    bounds: tuple[int, ...]
    """Per-parent safety bounds for each chain level or sibling kind."""
    limits: tuple[Limit, ...]
    """Evaluated capacity points in order."""
    conflict: Conflict | None
    """Minimized conflict witness from the terminating point, or ``None``."""

    @property
    def finished(self) -> bool:
        """Return ``True`` if every evaluated point completed within budget."""
        return all(x.finished for x in self.limits)


def series(protocol: Protocol, *, max_states: int) -> Series:
    """Decide safety of a chain or two-kind protocol across its capacity series.

    Args:
        protocol: Protocol whose keys form a chain or two sibling kinds.
        max_states: Per-point candidate-support budget.

    Returns:
        A :class:`Series` summarizing bounds, evaluated points, and any conflict.

    Raises:
        ValueError: If the protocol's keys form neither a chain nor two kinds.
    """
    number = number_of_rounds(protocol)
    keys = number.chain or number.kinds
    if not keys:
        raise ValueError(f"the keys of protocol '{protocol.name}' form neither a chain nor two kinds of round")
    counts = {c.key: c.safety for c in number.keys}
    types = {p.name: p.type for p in protocol.parameters}
    bounds = tuple(
        counts[k] if (size := domain_size(types[k])) is None else min(size, counts[k]) for k in keys
    )
    inner, *rest = keys
    capacities = [1] * len(bounds)
    limits: list[Limit] = []
    while True:
        levels = tuple(zip(rest, capacities[1:], strict=True))
        if number.kinds:
            found = safety(protocol, inner, rounds=capacities[0], beside=levels[0], max_states=max_states)
        else:
            found = safety(protocol, inner, rounds=capacities[0], below=levels, max_states=max_states)
        limits.append(Limit(tuple(capacities), found.tried, found.finished))
        level = next((d for d in reversed(range(len(bounds))) if capacities[d] < bounds[d]), None)
        if found.conflict is not None or not found.finished or level is None:
            return Series(number.chain, number.kinds, bounds, tuple(limits), found.conflict)
        if number.kinds:
            capacities = [min(c + 1, b) for c, b in zip(capacities, bounds, strict=True)]
        else:
            capacities[level] += 1


def safety(
    protocol: Protocol,
    inner: str | None,
    *,
    rounds: int,
    max_states: int,
    below: Sequence[tuple[str, int]] = (),
    beside: tuple[str, int] | None = None,
) -> Found:
    """Search for a first safety conflict at a fixed machine capacity configuration.

    Args:
        protocol: Covered protocol definition.
        inner: First-level round key name, or ``None`` for a single-level protocol.
        rounds: Capacity of ``inner``.
        max_states: Maximum candidate supports to evaluate across all rival pairs.
        below: Nested ``(key, capacity)`` levels for a chain.
        beside: Optional sibling ``(key, capacity)`` for two kinds of round.

    Returns:
        A :class:`Found` object with any replayed conflict, support count, and
        completion flag.

    Raises:
        ValueError: If ``max_states < 1`` or machine capacities are invalid.
    """
    if max_states < 1:
        raise ValueError(f"max_states must be at least 1, not {max_states}")
    machine = Machine(protocol, inner, rounds, below, beside)
    pairs = _pairs(machine)
    if not pairs:
        return Found(None, 0, True)
    possible = _possible(machine)
    tried = 0
    for pair in pairs:
        allowed = _prefix(machine, possible, pair)
        if not allowed:
            continue
        pending = [(1 << (2 * pair.first)) | (1 << (2 * pair.second))]
        visited: set[int] = set()
        while pending:
            support = pending.pop()
            if support in visited:
                continue
            if tried == max_states:
                return Found(None, tried, False)
            tried += 1
            visited.add(support)
            if not _admissible(machine, support, pair):
                continue
            order, teachers = _schedule(machine, support, pair)
            if order is None:
                pending.extend(reversed(_extensions(machine, support, teachers & allowed)))
                continue
            return Found(machine.replay(order), tried, True)
    return Found(None, tried, True)


def _pairs(machine: Machine) -> list[_Pair]:
    pairs: list[_Pair] = []
    for i, first in enumerate(machine.slots):
        if any(c for _, c in first.position):
            continue
        for j, second in enumerate(machine.slots):
            if first.position != second.position or first.message.sender == second.message.sender:
                continue
            common = first.outs & second.outs
            if common:
                pairs.append(_Pair(i, j, bool(common & machine.keys)))
    return pairs


def closure(machine: Machine, allowed: int) -> int:
    """Compute the positive event closure of ``allowed`` (Lemma 1)."""
    pending = [i for i in range(len(machine.slots)) if allowed >> (2 * i) & 1 and not machine.impossible >> i & 1]
    reached = 0
    while pending:
        deferred: list[int] = []
        for i in pending:
            if all(t & reached for t in machine.need[i]):
                reached |= allowed & (3 << (2 * i))
            else:
                deferred.append(i)
        if len(deferred) == len(pending):
            break
        pending = deferred
    return reached


def _possible(machine: Machine) -> int:
    """Compute the bitmask of events reachable prior to a first conflict (Lemma 2)."""
    possible = (1 << (2 * len(machine.slots))) - 1
    while True:
        possible = closure(machine, possible)
        removed = 0
        for i, need in enumerate(machine.need):
            send = 1 << (2 * i)
            if not possible & send or not need or not machine.forbid[i] & possible:
                continue
            before = closure(machine, possible & ~(send | machine.forbid[i]))
            if any(not t & before for t in need):
                removed |= 3 << (2 * i)
        if not removed:
            return possible
        possible &= ~removed


def _prefix(machine: Machine, possible: int, pair: _Pair) -> int:
    """Compute the bitmask of events usable in a conflict witness for ``pair``, or ``0`` if pruned (Lemma 3)."""
    first = 1 << (2 * pair.first)
    second = 1 << (2 * pair.second)
    if not possible & first or not possible & second:
        return 0
    blocked = machine.forbid[pair.second] | second
    if pair.key:
        blocked |= machine.key_observed[pair.second]
    before = closure(machine, possible & ~blocked)
    if not before & first or any(not t & before for t in machine.need[pair.second]):
        return 0
    return before | second


def _admissible(machine: Machine, support: int, pair: _Pair) -> bool:
    chosen = sum(1 << (e // 2) for e in indices(support) if e % 2 == 0)
    if machine.impossible & chosen:
        return False
    if pair.key:
        if machine.key_observed[pair.second] & support:
            return False
        chosen ^= 1 << pair.second
    return all(not machine.exclusive[i] & chosen for i in indices(chosen))


def _schedule(machine: Machine, support: int, pair: _Pair) -> tuple[list[int] | None, int]:
    """Schedule ``support`` with ``send(pair.second)`` last, or return ``(None, missing_teachers)``."""
    last = 2 * pair.second
    before = dict.fromkeys(indices(support), 0)
    before[last] = support ^ (1 << last)
    for event in indices(support):
        if event % 2:
            before[event] |= 1 << (event - 1)
            continue
        for later in indices(machine.forbid[event // 2] & support):
            before[later] |= 1 << event
    placed = 0
    order: list[int] = []
    while placed != support:
        was = placed
        teachers = 0
        for event in indices(support ^ placed):
            if before[event] & ~placed:
                continue
            if event % 2 == 0:
                missing = [t for t in machine.need[event // 2] if not t & placed]
                if missing:
                    for t in missing:
                        teachers |= t & ~support
                    continue
            order.append(event)
            placed |= 1 << event
        if placed == was:
            return None, teachers
    return order, 0


def _extensions(machine: Machine, support: int, teachers: int) -> list[int]:
    occupied = {v[:d] for e in indices(support) for v in [machine.slots[e // 2].position] for d in range(1, len(v) + 1)}
    return [
        support | (1 << e) | (1 << (e & ~1))
        for e in indices(teachers)
        if _first_unused(occupied, machine.slots[e // 2].position)
    ]


def _first_unused(occupied: set[Position], v: Position) -> bool:
    """Return whether ``v`` is canonical under child renaming relative to ``occupied`` positions."""
    for d in range(1, len(v) + 1):
        if v[:d] in occupied:
            continue
        k, child = v[d - 1]
        fresh = next(c for c in range(child + 1) if (*v[: d - 1], (k, c)) not in occupied)
        return child == fresh and not any(c for _, c in v[d:])
    return True
