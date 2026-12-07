"""Sent-set liveness verification for single-level, one-round, chain, and two-kind protocols.

Implements sent-set liveness exploration, anchored completion queries, capacity
series, and certificate-guided chain verification (records 0021, 0024, and
0025). Proofs reside in ``docs/theory/verifying_by_constraints_proofs.md``
(A5–A8, "Persistent completion and the liveness searches", "When universal
liveness reduces to one round", "Implemented autonomy certificate and one-round
verdict grounds", "Preserving the original grounds on a negative answer",
"Symmetries and feasible continuations", "Sharing an anchored answer") and
``docs/theory/key_shapes_proofs.md`` (part 2: A1, A2 step 5, A8, A9, sections
2.3, 2.4, 2.5, and 4.1). Conformance vectors live in
``tests/wire/vectors/liveness.json``. Assumes the protocol has already been
proved safe.

Sent sets and transitions:
    A *set* is a bitmask of :class:`~.machine.Machine` slots where every sent
    message has also been received (idle state, nothing in flight). Because any
    failing state can be drained to an idle failing state (A5), sets suffice.
    Done status is evaluated via :func:`~charter.verifier.history.is_done`
    (R-9.10-4) using replay values (copy ``c`` receiving the ``c``-th synthetic
    value of its key).

    From a set ``S``, an unsent, non-impossible slot ``i`` is a *choice* iff it
    violates no M4 key exclusivity and every input has a teacher in ``S`` (M2).
    It is *immediate* if no forbidden observation is in ``S`` (M3, sendable and
    receivable at once); otherwise ``S | {i}`` is *admitted* from a base ``B``
    iff its events admit a greedy M1–M3 schedule after ``B`` (A6, A7).

Single-level and one-round liveness:
    * *One key level* (:func:`one_enactment`): walks from ``0`` with ``cut=True``
      (skipping extensions of done sets by "Persistent completion"). Every
      failing set reaches a stuck set, yielding either an exact failure or *live*.
    * *One round* (:func:`one_round`): used when :mod:`.autonomy` certifies
      rounds cannot disturb task enabling ("When universal liveness reduces to
      one round"). Runs without ``cut`` on a 1-round machine. Sets are judged
      in ascending ``(popcount, bitmask)`` order (excluding ``0``): the first
      non-done stuck set is an exact failure; otherwise the first non-done set
      that cannot be completed fails *by the bound* unless the round key has
      finite domain size ``n <= 1 + D``, in which case the set is drained on
      an ``n``-round machine to an exact terminal ("Preserving the original
      grounds on a negative answer").

Anchored completion queries (A8; :meth:`Sets.completes`):
    Used by :mod:`.histories` and :mod:`.answers` to test whether a base with
    multiple rounds can be completed. Copies sharing a base profile are
    partitioned into symmetry *groups* (permuting within a group fixes the base)
    and canonicalized in decreasing profile order. Excluded copies are frozen;
    shadow copies inherit their template's slots via :meth:`Sets.lift` when
    testing done status.

Chains and two kinds of round (records 0024, 0025; part 2):
    * *Renaming* (A2 step 5, A9): bottom-up by parent, permuting children
      (with their subtrees) within equal-base-subtree groups into decreasing
      bitmask order.
    * *Stuck* (A8 exact terminal): no immediate choice and no full-capacity
      parent whose key still has unused domain values can mint another child
      (evaluated via the first child's start guards: A1 fresh/sibling rows).
    * *Degrees* (:func:`degrees`; section 2.3 "Decision", section 4.1 liveness
      A/B): per-level report degree ``R = 1 + D`` (or ``1 + d_j``) and search
      degree ``L = 1 + 2*D`` (or ``1 + 2*d_j``), clamped to finite domain size
      ``n``. A base's own completion bound is ``min(n, max(1, c) + D)`` per
      level (``c`` being the widest child count in the base, 0 for absent
      parents; section 2.3 B, "taking it as zero for future parents").
    * *Series* (:func:`chain_liveness`; "use the oracle's priorities"): steps
      ``t = 1 .. max(L)`` at capacities ``min(t, L)``. Lazily checks terminals
      only within ``min(t, R)`` and bound failures first (sufficient for *live*
      by section 2.3 A); upon any failure, walks full-capacity points up to
      ``t`` that exceed ``R`` to preserve exact-failure priority.
    * *Certificate-first chain liveness* (:func:`one_child`; issue 114, steps 4–5;
      section 2.5, "Autonomy and one child at every level", "A certificate at
      the task alone", "The series' ground and deciding point from one-path
      states", "One-child theorem", "Which witness is displayed"):
        - All levels certified (``ONE_PATH``): judges one child per parent.
          If failing, computes ``b = max(min(n, 1 + D))`` and ``e = min e(P)``
          over quiet non-done sets ``P`` (where ``e(P)`` is the max domain size
          of any level that can still mint a fresh child from ``P``, or 1 if
          none). If ``e <= b``, lifts the first attaining quiet set by
          replicating events across all positions at its depth to obtain an
          exact terminal at point ``e``; otherwise reports a bound failure at
          point ``b``.
        - Task level certified only (``ONE_CHILD_OF_THE_TASK``): judges 1 child
          of the task with full degrees below; if live, finishes immediately,
          otherwise delegates to :func:`chain_liveness` for exact ground/point.
        - Uncertified (``SERIES``): runs :func:`chain_liveness` directly (also
          used for two sibling kinds, where the chain certificate does not apply).

Replay and budget:
    Every witness order is replayed and validated via :func:`witness` (raising
    :class:`~.machine.ReplayError` if done or if an exact witness still has a
    valid enactment send). A single deterministic :class:`Budget` counts unique
    sets examined across all walks and completion queries (excluding the
    ``n``-round drain in :func:`one_round`).
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from math import inf
from typing import Any

from charter.verifier.history import (
    History,
    Instance,
    enabled_candidates,
    enactments,
    is_done,
    unbound_parameters,
    unextended,
)
from charter.model.protocol import Protocol
from charter.verifier.rounds import rounds
from charter.verifier.runs import Unbound, Witness
from charter.verifier.synthetic import domain_size, synthetic_value
from charter.verifier.constraints.autonomy import Certificate, certificate
from charter.verifier.constraints.machine import Machine, Position, ReplayError, indices


@dataclass(frozen=True)
class Judgement:
    """Result of single-level or one-round sent-set liveness verification.

    Attributes:
        witness: Counterexample state and replayed trace, or ``None``.
        exact: ``True`` if ``witness`` is an exact terminal failure; ``False``
            for a bound-based failure or no witness.
        tried: Number of sent sets examined.
        finished: ``True`` if verification completed within budget.
    """

    witness: Witness | None
    """Counterexample state with its replayed trace, or ``None``."""
    exact: bool
    """Whether the failure is exact (``False`` if by the bound)."""
    tried: int
    """Sent sets examined."""
    finished: bool
    """Whether verification completed within budget."""


def one_enactment(protocol: Protocol, *, max_states: int) -> Judgement:
    """Decide liveness of a safe single-key-level protocol via sent-set search.

    Args:
        protocol: Safe, covered single-level protocol.
        max_states: Maximum sent sets to examine.

    Returns:
        A :class:`Judgement` with an exact witness if not live, or ``witness=None`` if live.
    """
    budget = Budget(max_states)
    sets = Sets(Machine(protocol, None, 1), cut=True, budget=budget)
    try:
        found = sets.judge(bound=False)
    except Spent:
        return Judgement(None, False, budget.tried, False)
    if found is None:
        return Judgement(None, False, budget.tried, True)
    return Judgement(witness(sets.machine, sets.order(found), exact=True), True, budget.tried, True)


def one_round(protocol: Protocol, inner: str, count: int, *, max_states: int) -> Judgement:
    """Decide liveness of a safe, autonomy-certified single-round-key protocol on one round.

    Args:
        protocol: Safe, covered protocol whose rounds cannot disturb task enabling.
        inner: Round key name.
        count: Round count ``D`` for ``inner`` from :func:`~charter.verifier.rounds.rounds`.
        max_states: Maximum sent sets to examine.

    Returns:
        A :class:`Judgement` reporting live, an exact or bound-based failure, or
        budget exhaustion.
    """
    machine = Machine(protocol, inner, 1)
    budget = Budget(max_states)
    sets = Sets(machine, cut=False, budget=budget)
    try:
        found = sets.judge(bound=True)
    except Spent:
        return Judgement(None, False, budget.tried, False)
    if found is None:
        return Judgement(None, False, budget.tried, True)
    exact = sets.stuck(found)
    size = domain_size(machine.types[inner])
    if exact or size is None or size > 1 + count:
        return Judgement(witness(machine, sets.order(found), exact=exact), exact, budget.tried, True)
    whole = Sets(Machine(protocol, inner, size), cut=False, budget=Budget(1))
    return Judgement(witness(whole.machine, whole.drain(found), exact=True), True, budget.tried, True)


@dataclass(frozen=True)
class Judged:
    """Result of fixed-capacity liveness judgement (:func:`chain_judgement`).

    Attributes:
        witness: Counterexample state and replayed trace, or ``None``.
        exact: ``True`` if ``witness`` is terminal; ``False`` if non-completable.
        tried: Number of sent sets examined.
        finished: ``True`` if judgement completed within budget.
    """

    witness: Witness | None
    """Counterexample state with its replayed trace, or ``None``."""
    exact: bool
    """Whether the failing state is terminal (``False`` if non-completable)."""
    tried: int
    """Sent sets examined."""
    finished: bool
    """Whether judgement completed within budget."""


def _levels(protocol: Protocol) -> tuple[tuple[str, ...], tuple[str, ...], tuple[int, ...], tuple[int | None, ...]]:
    """Return ``(chain, kinds, counts, domain_sizes)`` for a chain or two-kind protocol.

    Raises:
        ValueError: If the protocol's keys form neither a chain nor two kinds.
    """
    number = rounds(protocol)
    keys = number.chain or number.kinds
    if not keys:
        raise ValueError(f"the keys of protocol '{protocol.name}' form neither a chain nor two kinds of round")
    each = {c.key: c.count for c in number.keys}
    counts = tuple(each[k] for k in keys)
    sizes = tuple(domain_size(next(p.type for p in protocol.parameters if p.name == k)) for k in keys)
    return number.chain, number.kinds, counts, sizes


def _machine(protocol: Protocol, chain: tuple[str, ...], kinds: tuple[str, ...], capacities: Sequence[int]) -> Machine:
    """Construct a :class:`Machine` for ``chain`` or ``kinds`` at ``capacities``."""
    if kinds:
        return Machine(protocol, kinds[0], capacities[0], beside=(kinds[1], capacities[1]))
    inner, *below = chain
    return Machine(protocol, inner, capacities[0], tuple(zip(below, capacities[1:], strict=True)))


class _Bounds:
    """Memoized per-base completion oracle for chains and two-kind protocols (part 2, section 2.3 B; section 4.1 liveness B)."""

    protocol: Protocol
    chain: tuple[str, ...]
    kinds: tuple[str, ...]
    counts: tuple[int, ...]
    sizes: tuple[int | None, ...]
    budget: Budget
    machines: dict[tuple[int, ...], tuple[Sets, dict[tuple[str, Position], int]]]
    answers: dict[tuple[tuple[int, ...], int], bool]

    def __init__(self, protocol: Protocol, budget: Budget) -> None:
        self.protocol = protocol
        self.chain, self.kinds, self.counts, self.sizes = _levels(protocol)
        self.budget = budget
        self.machines = {}
        self.answers = {}

    def machine(self, capacities: Sequence[int]) -> Machine:
        """Instantiate the :class:`Machine` for ``capacities``."""
        return _machine(self.protocol, self.chain, self.kinds, capacities)

    def bound(self, sets: Sets, base: int) -> tuple[int, ...]:
        """Compute each level's own completion bound ``min(n, max(1, widest) + count)`` for ``base``."""
        return tuple(
            max(1, w) + d if n is None else min(n, max(1, w) + d)
            for w, d, n in zip(sets.widest(base), self.counts, self.sizes, strict=True)
        )

    def completes(self, sets: Sets, base: int, capacities: tuple[int, ...]) -> bool:
        """Return whether ``base`` can be completed within ``capacities``, caching machine and answer."""
        if capacities not in self.machines:
            small = Sets(self.machine(capacities), cut=False, budget=self.budget)
            index = {(s.message.name, s.position): i for i, s in enumerate(small.machine.slots)}
            self.machines[capacities] = small, index
        small, index = self.machines[capacities]
        slots = sets.machine.slots
        moved = sum(1 << index[(slots[i].message.name, slots[i].position)] for i in indices(base))
        key = (capacities, moved)
        if key not in self.answers:
            self.answers[key] = small.good(moved)
        return self.answers[key]


def chain_judgement(
    protocol: Protocol, report: Sequence[int], search: Sequence[int], *, max_states: int
) -> Judged:
    """Test whether a chain or two-kind protocol has a failing state within ``report`` under ``search`` capacities.

    Checks for a terminal state first, then a non-completable state. Does not
    apply the section 2.5 autonomy reductions.

    Args:
        protocol: Safe protocol whose keys form a chain or two sibling kinds.
        report: Per-level or per-kind capacities bounding reported states.
        search: Per-level or per-kind capacities bounding completion search.
        max_states: Maximum sent sets to examine.

    Returns:
        A :class:`Judged` outcome with any replayed witness.

    Raises:
        ValueError: If ``protocol`` is neither a chain nor two kinds, or if
            ``report`` capacities do not fit within ``search``.
    """
    budget = Budget(max_states)
    try:
        sets, _, found = _judge(_Bounds(protocol, budget), tuple(report), tuple(search))
    except Spent:
        return Judged(None, False, budget.tried, False)
    if found is None:
        return Judged(None, False, budget.tried, True)
    exact = sets.stuck(found)
    return Judged(witness(sets.machine, sets.order(found), exact=exact), exact, budget.tried, True)


def _judge(bounds: _Bounds, report: tuple[int, ...], search: tuple[int, ...]) -> tuple[Sets, list[int], int | None]:
    """Run :func:`chain_judgement` using ``bounds.budget``, returning ``(sets, held, failing_set)``."""
    sets = Sets(bounds.machine(search), cut=False, budget=bounds.budget, report=report)
    held = sets.held()
    found = sets.terminal(held)
    if found is None:
        found = next((
            s for s in held
            if s and not sets.done(s) and not bounds.completes(
                sets, s, tuple(min(c, b) for c, b in zip(search, bounds.bound(sets, s), strict=True))
            )
        ), None)
    return sets, held, found


@dataclass(frozen=True)
class Point:
    """Statistics for a single walk pass in :func:`chain_liveness`."""

    capacities: tuple[int, ...]
    within: tuple[int, ...]
    tried: int
    finished: bool


@dataclass(frozen=True)
class ChainLiveness:
    """Aggregate liveness result for a chain or two-kind protocol.

    Not live if ``witness`` is present, live if all points finished with no
    witness, and budget-bounded otherwise.

    Attributes:
        chain: Chain round keys in depth order, or ``()`` for two kinds.
        kinds: Sibling round keys in protocol order, or ``()`` for a chain.
        report: Report degree ``1 + D`` (or domain size) per level or kind.
        search: Search degree ``1 + 2*D`` (or domain size) per level or kind.
        points: Walk passes executed in order.
        witness: Counterexample state and replayed trace, or ``None``.
        exact: ``True`` if the failure is exact; ``False`` if by the bound.
        capacities: Deciding point's capacities, or ``None`` if live/unfinished.
    """

    chain: tuple[str, ...]
    """Chain round keys in depth order; empty for two kinds."""
    kinds: tuple[str, ...]
    """Sibling round keys in protocol order; empty for a chain."""
    report: tuple[int, ...]
    """Report degrees per level or kind."""
    search: tuple[int, ...]
    """Search degrees per level or kind."""
    points: tuple[Point, ...]
    """Executed walk passes in order."""
    witness: Witness | None
    """Counterexample state with its replayed trace, or ``None``."""
    exact: bool
    """Whether the failure is exact (``False`` if by the bound)."""
    capacities: tuple[int, ...] | None
    """Capacities of the deciding point in which ``witness`` was replayed."""

    @property
    def finished(self) -> bool:
        """Return ``True`` if every executed walk pass completed within budget."""
        return all(x.finished for x in self.points)


def degrees(protocol: Protocol) -> tuple[tuple[str, ...], tuple[int, ...], tuple[int, ...]]:
    """Compute ``(keys, report_degrees, search_degrees)`` for a chain or two-kind protocol.

    Raises:
        ValueError: If the protocol's keys form neither a chain nor two kinds.
    """
    chain, kinds, counts, sizes = _levels(protocol)
    report = tuple(1 + d if n is None else n for d, n in zip(counts, sizes, strict=True))
    search = tuple(1 + 2 * d if n is None else n for d, n in zip(counts, sizes, strict=True))
    return chain or kinds, report, search


def chain_liveness(protocol: Protocol, *, max_states: int) -> ChainLiveness:
    """Decide liveness of a safe chain or two-kind protocol via the lazy capacity series.

    Args:
        protocol: Safe protocol whose keys form a chain or two sibling kinds.
        max_states: Shared budget of sent sets examined across the entire series.

    Returns:
        A :class:`ChainLiveness` verdict with walk statistics and any witness.

    Raises:
        ValueError: If the protocol's keys form neither a chain nor two kinds.
    """
    return _series(protocol, Budget(max_states))


def _series(protocol: Protocol, budget: Budget) -> ChainLiveness:
    """Run :func:`chain_liveness` against a shared ``budget``."""
    return _Series(protocol, budget).run()


class _Stopped(Exception):
    """Internal control-flow signal raised after recording an unfinished budget-exhausted point."""


class _Series:
    """Stateful runner for the lazy capacity-series liveness algorithm."""

    budget: Budget
    report: tuple[int, ...]
    search: tuple[int, ...]
    bounds: _Bounds
    points: list[Point]

    def __init__(self, protocol: Protocol, budget: Budget) -> None:
        _, self.report, self.search = degrees(protocol)
        self.bounds = _Bounds(protocol, budget)
        self.budget = budget
        self.points = []

    def run(self) -> ChainLiveness:
        try:
            hit = self._first_failure()
            if hit is None:
                return self._ended(None, False, None)
            return self._confirmed(hit)
        except _Stopped:
            return self._ended(None, False, None)

    def _ended(self, found: Witness | None, exact: bool, capacities: tuple[int, ...] | None) -> ChainLiveness:
        bounds = self.bounds
        return ChainLiveness(bounds.chain, bounds.kinds, self.report, self.search, tuple(self.points), found, exact, capacities)

    def _walk(self, capacities: tuple[int, ...], within: tuple[int, ...]) -> tuple[Sets, list[int]]:
        """Explore reachable sets within ``within`` on the ``capacities`` machine and record a :class:`Point`."""
        before = self.budget.tried
        sets = Sets(self.bounds.machine(capacities), cut=False, budget=self.budget, report=within)
        try:
            held = sets.held()
        except Spent:
            self.points.append(Point(capacities, within, self.budget.tried - before, False))
            raise _Stopped from None
        self.points.append(Point(capacities, within, self.budget.tried - before, True))
        return sets, held

    def _first_failure(self) -> tuple[int, Sets, int, bool] | None:
        """Find the first series step ``t`` with a terminal within ``R`` or a bound-based failure."""
        bounds, budget, points = self.bounds, self.budget, self.points
        for t in range(1, max(self.search) + 1):
            capacities = tuple(min(t, x) for x in self.search)
            within = tuple(min(c, r) for c, r in zip(capacities, self.report, strict=True))
            sets, held = self._walk(capacities, within)
            found = sets.terminal(held)
            if found is not None:
                return t, sets, found, True
            before = budget.tried - points[-1].tried
            hit: tuple[int, Sets, int, bool] | None = None
            try:
                for base in held:
                    if not base or sets.done(base):
                        continue
                    own = bounds.bound(sets, base)
                    if all(b <= c for b, c in zip(own, capacities, strict=True)) and not bounds.completes(sets, base, own):
                        hit = t, sets, base, False
                        break
            except Spent:
                points[-1] = Point(capacities, within, budget.tried - before, False)
                raise _Stopped from None
            points[-1] = Point(capacities, within, budget.tried - before, True)
            if hit is not None:
                return hit
        return None

    def _confirmed(self, hit: tuple[int, Sets, int, bool]) -> ChainLiveness:
        """Confirm ``hit`` by checking full-capacity terminals at earlier points that exceeded ``report``."""
        decided, sets, found, exact = hit
        for t in range(1, decided + 1):
            capacities = tuple(min(t, x) for x in self.search)
            if all(c <= r for c, r in zip(capacities, self.report, strict=True)):
                continue
            whole, held = self._walk(capacities, capacities)
            terminal = whole.terminal(held)
            if terminal is not None:
                return self._ended(witness(whole.machine, whole.order(terminal), exact=True), True, capacities)
        return self._ended(witness(sets.machine, sets.order(found), exact=exact), exact, sets.machine.capacities)


def _by_size_then_number(a_set: int) -> tuple[int, int]:
    """Sort key for judgement order: ascending slot cardinality, then ascending bitmask value."""
    return (a_set.bit_count(), a_set)


class ChainBy(StrEnum):
    """Decision strategy selected by :func:`one_child` for a chain protocol."""

    ONE_PATH = "one path"
    """All chain levels certified: decided on one child per parent."""
    ONE_CHILD_OF_THE_TASK = "one child of the task"
    """Task level certified only: decided with one child of the task and full degrees below."""
    SERIES = "series"
    """Decided via the full capacity series (:func:`chain_liveness`)."""


@dataclass(frozen=True)
class OneChild:
    """Result of certificate-guided chain liveness verification (:func:`one_child`).

    Attributes:
        certificate: Top-down autonomy :class:`Certificate` for the chain.
        by: Strategy that produced the final verdict.
        liveness: Resulting :class:`ChainLiveness` payload.
    """

    certificate: Certificate
    """Top-down autonomy certificate from :func:`.autonomy.certificate`."""
    by: ChainBy
    """Decision strategy that produced the verdict."""
    liveness: ChainLiveness
    """Liveness result in :class:`ChainLiveness` format."""


def one_child(protocol: Protocol, *, max_states: int) -> OneChild:
    """Decide liveness of a safe chain protocol using autonomy certification before falling back to the series.

    Args:
        protocol: Safe protocol whose keys form a chain.
        max_states: Shared sent-set budget across all walks executed.

    Returns:
        An :class:`OneChild` result combining the autonomy certificate,
        selected strategy, and :class:`ChainLiveness` outcome.

    Raises:
        ValueError: If the protocol's keys do not form a chain (not applicable
            to two sibling kinds).
    """
    bounds = _Bounds(protocol, Budget(max_states))
    if not bounds.chain:
        raise ValueError(f"the keys of protocol '{protocol.name}' do not form a chain")
    chain, report, search = degrees(protocol)
    found = certificate(protocol, chain)
    if found.disturbance is None:
        return OneChild(found, ChainBy.ONE_PATH, _one_path(bounds, report, search))
    if not found.certified:
        return OneChild(found, ChainBy.SERIES, _series(protocol, bounds.budget))
    within, capacities = (1, *report[1:]), (1, *search[1:])
    try:
        _, _, failed = _judge(bounds, within, capacities)
    except Spent:
        point = Point(capacities, within, bounds.budget.tried, False)
        return OneChild(found, ChainBy.ONE_CHILD_OF_THE_TASK, ChainLiveness(chain, (), report, search, (point,), None, False, None))
    point = Point(capacities, within, bounds.budget.tried, True)
    if failed is None:
        return OneChild(found, ChainBy.ONE_CHILD_OF_THE_TASK, ChainLiveness(chain, (), report, search, (point,), None, False, None))
    series = _series(protocol, bounds.budget)
    if series.finished and series.witness is None:
        raise AssertionError(f"the series finds '{protocol.name}' live, one child of its task not")
    return OneChild(found, ChainBy.SERIES, replace(series, points=(point, *series.points)))


def _one_path(bounds: _Bounds, report: tuple[int, ...], search: tuple[int, ...]) -> ChainLiveness:
    """Decide liveness on the single-path machine (one child per parent) and classify any failure's ground."""
    ones = (1,) * len(bounds.chain)
    try:
        sets, held, failed = _judge(bounds, ones, ones)
    except Spent:
        return _one_path_ended(bounds, report, search, False)
    sizes = bounds.sizes
    quiet = [
        (s, tuple(sets.minting(s))) for s in held
        if s and not sets.done(s) and not any(immediate for _, immediate in sets.choices(s))
    ]
    if (failed is None) != (not quiet):
        raise AssertionError(f"the judgement of one path of '{sets.machine.protocol.name}' and its quiet sets disagree")
    if failed is None:
        return _one_path_ended(bounds, report, search, True)
    bound = max(1 + d if n is None else min(n, 1 + d) for d, n in zip(bounds.counts, sizes, strict=True))
    least = min(_first_point(levels, sizes) for _, levels in quiet)
    if least > bound:
        found = witness(sets.machine, sets.order(failed), exact=False)
        return _one_path_ended(bounds, report, search, True, found, False, bound)
    state, levels = next((s, levels) for s, levels in quiet if _first_point(levels, sizes) == least)
    machine = bounds.machine(tuple(n if d in levels and n is not None else 1 for d, n in enumerate(sizes)))
    index = {(s.message.name, s.position): i for i, s in enumerate(machine.slots)}
    order: list[int] = []
    for e in sets.order(state):
        slot = sets.machine.slots[e // 2]
        order += [2 * index[(slot.message.name, v)] + e % 2 for v in machine.positions if len(v) == len(slot.position)]
    return _one_path_ended(bounds, report, search, True, witness(machine, order, exact=True), True, int(least))


def _one_path_ended(
    bounds: _Bounds,
    report: tuple[int, ...],
    search: tuple[int, ...],
    finished: bool,
    found: Witness | None = None,
    exact: bool = False,
    point: int = 0,
) -> ChainLiveness:
    """Assemble the :class:`ChainLiveness` result for a single-path judgement."""
    chain = bounds.chain
    ones = (1,) * len(chain)
    decided = tuple(min(point, x) for x in search) if found is not None else None
    return ChainLiveness(chain, (), report, search, (Point(ones, ones, bounds.budget.tried, finished),), found, exact, decided)


def _first_point(levels: tuple[int, ...], sizes: tuple[int | None, ...]) -> float:
    """Return the first capacity point where all keys in ``levels`` exhaust their domains (``inf`` if any is unbounded, ``1`` if empty)."""
    most: float = 1
    first = True
    for level in levels:
        size = sizes[level]
        here = inf if size is None else size
        if first or here > most:
            most = here
            first = False
    return most


class Spent(Exception):
    """Raised when a :class:`Budget` reaches its ``max_states`` limit."""


class Budget:
    """Deterministic counter capping the number of sets or cuts examined across one or more machines.

    Attributes:
        max_states: Maximum allowed increments before raising :class:`Spent`.
        tried: Number of increments recorded so far.
    """

    max_states: int
    tried: int

    def __init__(self, max_states: int) -> None:
        if max_states < 1:
            raise ValueError(f"max_states must be at least 1, not {max_states}")
        self.max_states = max_states
        self.tried = 0

    def spend(self) -> None:
        """Increment ``tried`` by one, or raise :class:`Spent` if already at ``max_states``."""
        if self.tried == self.max_states:
            raise Spent
        self.tried += 1


Groups = tuple[tuple[int, ...], ...]
"""Partition of top-level round copy indices sharing identical base profiles."""


class Sets:
    """Sent-set state-space explorer and completion oracle for a single :class:`Machine`.

    Attributes:
        machine: Underlying event-constraint machine.
        cut: If ``True``, prune extensions of already-done sets.
        budget: Shared budget counter.
        before: Per-event bitmask of sends that must precede that event (M1, M3).
        box: Slot bitmask of positions within the configured report capacities.
        parents: Bottom-up list of ``(first_slot, child_masks, fresh_start_mask, level)``
            tuples for each ``(parent_position, child_key)``.
        dones: Memoized :func:`~charter.verifier.history.is_done` results per slot bitmask.
    """

    machine: Machine
    cut: bool
    budget: Budget
    before: list[int]
    """Per-event bitmask of prerequisite send events (M1 receipt-after-send, M3 forbidden-after-send)."""
    box: int
    """Slot bitmask of positions lying within the configured report capacities."""
    parents: list[tuple[int, tuple[int, ...], int, int]]
    """Bottom-up tuples ``(first_slot, child_subtree_masks, fresh_start_mask, level)`` per parent and child key."""
    dones: dict[int, bool]
    """Cached done predicate per slot bitmask."""

    def __init__(
        self, machine: Machine, *, cut: bool, budget: Budget, report: Sequence[int] | None = None
    ) -> None:
        self.machine = machine
        self.cut = cut
        self.budget = budget
        n = len(machine.slots)
        self.before = [0] * (2 * n)
        for i, forbidden in enumerate(machine.forbid):
            self.before[2 * i + 1] |= 1 << (2 * i)
            for e in indices(forbidden):
                self.before[e] |= 1 << (2 * i)
        under = dict.fromkeys(machine.positions, 0)
        at = dict.fromkeys(machine.positions, 0)
        for i, s in enumerate(machine.slots):
            at[s.position] |= 1 << i
            for d in range(len(s.position) + 1):
                under[s.position[:d]] |= 1 << i
        caps = machine.capacities
        report = caps if report is None else tuple(report)
        if len(report) != len(caps) or any(not 1 <= r <= c for r, c in zip(report, caps, strict=True)):
            raise ValueError(f"the report capacities {tuple(report)} do not fit the machine's {caps}")
        level = {k: d for d, k in enumerate(machine.chain or machine.kinds)}
        self.box = sum(
            1 << i for i, s in enumerate(machine.slots) if all(c < report[level[k]] for k, c in s.position)
        )
        self.parents = []
        for v in reversed(machine.positions):
            if machine.kinds:
                below = machine.kinds if not v else ()
            else:
                below = machine.chain[len(v): len(v) + 1]
            for k in below:
                d = level[k]
                kids = tuple(under[(*v, (k, c))] for c in range(caps[d]))
                size = domain_size(machine.types[k])
                fresh = at[(*v, (k, 0))] & machine.starting if size is None or caps[d] < size else 0
                self.parents.append(((kids[0] & -kids[0]).bit_length() - 1, kids, fresh, d))
        self.dones = {}

    def events(self, sent: int) -> int:
        return sum(3 << (2 * i) for i in indices(sent))

    def choices(self, sent: int, groups: Groups | None = None) -> Iterator[tuple[int, bool]]:
        """Yield ``(slot_index, is_immediate)`` for each valid next slot from ``sent`` in ascending order.

        If ``groups`` is provided, restricts choices to task slots and the first
        representative of each distinct profile within each symmetry group.
        """
        m = self.machine
        seen = self.events(sent)
        open_ = (1 << len(m.slots)) - 1 if groups is None else self._open(sent, groups)
        for i in indices(open_ & ~sent & ~m.impossible):
            if m.exclusive[i] & sent:
                continue
            if all(t & seen for t in m.need[i]):
                yield i, not m.forbid[i] & seen

    def _open(self, sent: int, groups: Groups) -> int:
        """Compute the candidate slot bitmask restricted by symmetry ``groups``."""
        m = self.machine
        found = m.task
        for group in groups:
            profiles: set[int] = set()
            for c in group:
                profile = m.profile(sent, c)
                if profile in profiles:
                    continue
                profiles.add(profile)
                found |= m.copy(c) & (~m.starting if profile else m.starting)
        return found

    def canonical(self, sent: int, groups: Groups) -> int:
        """Canonicalize ``sent`` by sorting round profiles in descending order within each group."""
        m = self.machine
        for group in groups:
            profiles = sorted((m.profile(sent, c) for c in group), reverse=True)
            for c, profile in zip(group, profiles, strict=True):
                sent = sent & ~m.copy(c) | profile << m.offset(c)
        return sent

    def schedule(self, sent: int, base: int) -> list[int] | None:
        """Compute a valid M1–M3 event schedule extending ``base`` to ``sent``, or ``None`` if inadmissible."""
        m = self.machine
        past = self.events(base)
        todo = self.events(sent) ^ past
        for i in indices(sent ^ base):
            if m.exclusive[i] & sent or m.forbid[i] & past:
                return None
        order: list[int] = []
        while todo:
            was = todo
            for e in indices(was):
                if self.before[e] & todo:
                    continue
                if e % 2 == 0 and any(not t & past for t in m.need[e // 2]):
                    continue
                todo ^= 1 << e
                past |= 1 << e
                order.append(e)
            if todo == was:
                return None
        return order

    def done(self, sent: int) -> bool:
        found = self.dones.get(sent)
        if found is None:
            found = self.dones[sent] = is_done(self.machine.protocol, histories(self.machine, sent))
        return found

    def limited(self, sent: int) -> bool:
        """Return whether any full-capacity parent can still mint a fresh child beyond machine capacity."""
        return next(self.minting(sent), None) is not None

    def minting(self, sent: int) -> Iterator[int]:
        """Yield levels (deepest first) where a full-capacity parent can mint a fresh child (A1 fresh row; section 2.4, A8)."""
        m = self.machine
        seen: int | None = None
        for _, kids, fresh, depth in self.parents:
            if not fresh or not all(k & sent for k in kids):
                continue
            seen = self.events(sent) if seen is None else seen
            if any(
                not m.impossible >> i & 1 and not m.forbid[i] & seen and all(t & seen for t in m.need[i])
                for i in indices(fresh)
            ):
                yield depth

    def stuck(self, sent: int) -> bool:
        return not self.limited(sent) and not any(immediate for _, immediate in self.choices(sent))

    def renamed(self, sent: int, base: int) -> int:
        """Canonicalize ``sent`` bottom-up by sorting child subtrees descending within equal-``base`` groups."""
        for low, kids, _, _ in self.parents:
            if len(kids) == 1:
                continue
            width = kids[0].bit_count()
            full = (1 << width) - 1
            groups: dict[int, list[int]] = {}
            for c in range(len(kids)):
                groups.setdefault(base >> (low + c * width) & full, []).append(c)
            for group in groups.values():
                if len(group) == 1:
                    continue
                trees = sorted((sent >> (low + c * width) & full for c in group), reverse=True)
                for c, tree in zip(group, trees, strict=True):
                    sent = sent & ~(full << (low + c * width)) | tree << (low + c * width)
        return sent

    def walk(self, base: int, *, cut: bool, groups: Groups | None = None, within: int | None = None) -> Iterator[int]:
        """Yield canonical reachable sent sets admitted from ``base`` (optionally bounded to ``within``)."""
        seen = {base}
        stack = [base]
        while stack:
            sent = stack.pop()
            if cut and self.done(sent):
                continue
            for i, immediate in self.choices(sent, groups):
                target = self.renamed(sent | 1 << i, base) if groups is None else self.canonical(sent | 1 << i, groups)
                if within is not None and target & ~within or target in seen:
                    continue
                self.budget.spend()
                seen.add(target)
                if immediate or self.schedule(target, base) is not None:
                    yield target
                    stack.append(target)

    def good(self, base: int) -> bool:
        return self.done(base) or any(self.done(s) for s in self.walk(base, cut=False))

    def completes(self, base: int, groups: Groups, shadows: tuple[tuple[int, int], ...]) -> bool:
        """Return whether ``base`` can reach a done state under symmetry ``groups`` and shadow templates."""
        return self.done(self.lift(base, shadows)) or any(
            self.done(self.lift(s, shadows)) for s in self.walk(base, cut=False, groups=groups)
        )

    def lift(self, sent: int, shadows: tuple[tuple[int, int], ...]) -> int:
        """Copy each template round's profile onto its paired shadow copy in ``sent``."""
        m = self.machine
        for c, template in shadows:
            sent = sent & ~m.copy(c) | m.profile(sent, template) << m.offset(c)
        return sent

    def widest(self, sent: int) -> tuple[int, ...]:
        """Return the maximum number of active children under any parent for each level or kind in ``sent``."""
        found = [0] * len(self.machine.capacities)
        for _, kids, _, level in self.parents:
            found[level] = max(found[level], sum(1 for k in kids if k & sent))
        return tuple(found)

    def held(self) -> list[int]:
        """Explore all reachable sets within :attr:`box` from ``0`` and return them in judgement order."""
        self.budget.spend()
        return sorted([0, *self.walk(0, cut=self.cut, within=self.box)], key=_by_size_then_number)

    def terminal(self, held: list[int]) -> int | None:
        """Return the first non-empty, non-done, stuck set in ``held``, or ``None``."""
        return next((s for s in held if s and not self.done(s) and self.stuck(s)), None)

    def judge(self, *, bound: bool) -> int | None:
        """Return the first failing set in judgement order (terminal, or non-completable if ``bound`` is ``True``)."""
        held = self.held()
        found = self.terminal(held)
        if found is not None:
            return found
        if bound:
            for sent in held:
                if sent and not self.good(sent):
                    return sent
        return None

    def order(self, sent: int) -> list[int]:
        """Return a valid event schedule constructing reachable set ``sent`` from ``0``."""
        order = self.schedule(sent, 0)
        if order is None:
            raise AssertionError(f"the set {sent:#x} of '{self.machine.protocol.name}' has no order")
        return order

    def drain(self, sent: int) -> list[int]:
        """Extend ``order(sent)`` by greedily sending and receiving the least immediate choice until none remains."""
        order = self.order(sent)
        while (i := next((i for i, immediate in self.choices(sent) if immediate), None)) is not None:
            order += [2 * i, 2 * i + 1]
            sent |= 1 << i
        return order


def histories(machine: Machine, sent: int) -> dict[str, History]:
    """Build per-role :class:`History` objects (sorted by role name) for fully received slot set ``sent``.

    Each child position ``c`` receives the ``c``-th synthetic value of its key,
    and each non-key value is resolved from the nearest ancestor position that
    produced it.
    """
    names = {v: v[-1][1] for v in machine.positions if v}
    produced: dict[tuple[str, Position], Any] = {}
    for i in indices(sent):
        slot = machine.slots[i]
        for p in slot.outs - machine.keys:
            produced[(p, slot.position)] = synthetic_value(machine.types[p], p, machine.place[(p, slot.message.name)])
    held: dict[str, list[Instance]] = {r.name: [] for r in machine.protocol.roles}
    for i in indices(sent):
        slot = machine.slots[i]
        values = dict(machine.key_values(slot, names))
        for p in (slot.ins | slot.outs) - machine.keys:
            if p in machine.initial:
                values[p] = machine.initial[p]
            else:
                v = slot.position
                values[p] = next(produced[(p, v[:d])] for d in range(len(v), -1, -1) if (p, v[:d]) in produced)
        t = Instance(slot.message.name, values)
        held[slot.message.sender].append(t)
        held[slot.message.receiver].append(t)
    return {role: History(tuple(held[role]), machine.initial) for role in sorted(held)}


def witness(machine: Machine, order: list[int], *, exact: bool) -> Witness:
    """Replay ``order`` via :meth:`Machine.run`, verify non-done (and terminality if ``exact``), and build a :class:`Witness`.

    Raises:
        ReplayError: If replay fails, reaches a done state, or leaves an active
            enactment send enabled when ``exact=True``.
    """
    protocol = machine.protocol
    run, histories = machine.run(order)
    if is_done(protocol, histories):
        raise ReplayError(protocol.name, len(order), "the state it reaches is done")
    if exact:
        for role, h in histories.items():
            for c in enabled_candidates(protocol, h, role):
                if not _no_send(machine, c.message, c.inputs, c.outputs, h, histories):
                    raise ReplayError(protocol.name, len(order), f"{role} can still send {c.message}")
    return Witness(
        run=run,
        stuck=exact,
        rounds=None if len(machine.chain) != 1 else (len({machine.slots[e // 2].copy for e in order} - {None}),),
        unbound=tuple(
            Unbound(e, tuple(missing))
            for e in enactments(protocol, histories)
            if (missing := unbound_parameters(protocol, histories, e))
        ),
        unextended=tuple(unextended(protocol, histories)),
    )


def _no_send(
    machine: Machine,
    message: str,
    inputs: Mapping[str, Any],
    outputs: tuple[str, ...],
    mine: History,
    histories: Mapping[str, History],
) -> bool:
    """Return whether an enabled candidate is non-executable in this enactment (duplicate, new entry, or exhausted finite key)."""
    minted = [o for o in outputs if o in machine.keys]
    if not minted:
        return not outputs and Instance(message, dict(inputs)) in mine.instances
    taken = {k: v for k, v in inputs.items() if k in machine.keys}
    if not taken:
        return True
    for k in minted:
        size = domain_size(machine.types[k])
        used: list[Any] = []
        for h in histories.values():
            for s in h.instances:
                if k in s.values and s.values[k] not in used and all(
                    s.values.get(x) == y for x, y in taken.items()
                ):
                    used.append(s.values[k])
        if size is not None and len(used) >= size:
            return True
    return False
