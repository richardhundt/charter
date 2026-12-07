"""History-cut liveness verification for uncertified single-round-key protocols.

Implements the outer history walk and reductions proved in
``docs/theory/verifying_by_constraints_proofs.md`` (record 0021; A5–A8,
"Persistent completion and the liveness searches", "Skipping work in completed
and independent rounds", and "Implemented reduction at physical history cuts").
Conformance vectors live in ``tests/wire/vectors/liveness.json``. Assumes the
protocol has already been proved safe.

Limit series (:func:`liveness`):
    Iterates round limits ``L = 1 .. top`` (bounded by
    :func:`~charter.verifier.rounds.rounds` and any finite round-key domain size,
    matching :func:`charter.verifier.search.verdicts`). At each limit ``L`` on a
    :class:`~.machine.Machine` of ``L`` rounds, the walk searches first for an
    *exact* terminal failure and, failing that, retains a failure *by the bound*:
    a reached base with ``k`` begun rounds satisfying ``max(1, k) + D <= L``
    that cannot be completed within ``L`` rounds. The first limit finding a
    failure terminates the series; surviving through ``top`` establishes
    *live*. At the domain-size limit of a finite round key, nothing is held
    back, so any failure has a reachable exact terminal.

Cut exploration:
    Each cut tracks the event bitmask (sends and receipts), sent-slot bitmask,
    in-flight slot bitmask, and event path from the initial cut. Exploration is
    depth-first (LIFO) with deduplication on the canonical cut key:

    * If *persistent* (below) and :func:`~charter.verifier.history.is_done` holds
      for the sent slots, the branch terminates because no extension can fail.
    * A non-empty, idle (nothing in flight), non-done cut is judged: if
      terminal, it immediately returns an exact failure; otherwise, if no bound
      failure has been recorded yet and ``max(1, begun) + D <= L``, it queries
      :meth:`.answers.Answers.good` and records a bound failure if false.
    * Enabled moves are applied, eagerly closing each successor under safe
      immediate receipts, and pushed in move order.

Cut key ("The retirement test and the outer equivalence"):
    Consists of the task-level event mask, the known guard-fact mask (included
    iff at least one round is retired; :mod:`.answers`), and the sorted multiset
    of per-round states (vacant, retired sentinel ``-1``, or round event mask).
    A begun, idle round is retired once :meth:`.answers.Answers.retirable`
    holds. Cuts with equal keys share identical futures modulo retired-round
    steps.

Move generation:
    Receipts first, then sends, each in ascending slot order, covering task
    slots plus the first unretired round of each distinct event profile (by
    round symmetry): all slots for a begun round, or only start slots for a
    vacant round when fewer than ``radius`` rounds have begun.

Eager receipts ("Moving a reception earlier"):
    An in-flight receipt is taken immediately if it cannot disable any still
    viable send (every slot for which the receipt is a forbidden observation is
    already sent, impossible, blocked by another event, or excluded). Task-level
    receipts wait if they could disable any round slot (begun or vacant).

Radius reduction ("Limiting the outer walk without reducing the continuation
palette"):
    If no viable start slot has an ``out`` or ``nil`` task-level parameter, a
    fresh round can always follow any begun round; below a finite key's domain
    size, no cut with a begun round can be terminal, so the outer walk caps
    begun rounds at ``max(0, L - D)`` while completion queries still use all
    ``L`` rounds. Otherwise ``radius = L``.

Persistence ("A sufficient syntactic condition"):
    If every round-starting message binds ``out`` every required (non-key,
    non-private, non-``@nilable``, non-``@external``) parameter produced by any
    round message, then once done, every reachable extension remains done.

Terminality and replay:
    A cut is terminal iff :meth:`.sets.Sets.limited` is false and no move exists
    at radius ``L``; any remaining enabled sends in retired rounds are drained
    (sent and received) before returning the path. The resulting witness is
    replayed and validated via :func:`.sets.witness` (raising
    :class:`~.machine.ReplayError` on mismatch).

Budget:
    A single ``max_states`` :class:`~.sets.Budget` spans the entire series,
    counting newly visited cut keys and sent sets examined by completion
    queries (cache hits in :mod:`.answers` are free). Deterministic across runs
    with no wall-clock dependence.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

from charter.model.models import Adornment
from charter.model.protocol import Protocol
from charter.verifier.runs import Witness
from charter.verifier.synthetic import domain_size
from charter.verifier.constraints.answers import Answers
from charter.verifier.constraints.machine import Machine, indices
from charter.verifier.constraints.sets import Budget, Sets, Spent, witness


@dataclass(frozen=True)
class Limit:
    """Statistics for a single round-limit pass of :func:`liveness`.

    Attributes:
        rounds: Round limit ``L`` evaluated in this pass.
        tried: Budget units consumed during this pass.
        finished: ``True`` if the pass completed within budget.
    """

    rounds: int
    tried: int
    finished: bool


@dataclass(frozen=True)
class Walked:
    """Aggregate result of the history-cut liveness series.

    Attributes:
        witness: Counterexample state and replayed trace, or ``None`` if live
            or budget-exhausted.
        exact: ``True`` if ``witness`` is an exact terminal failure; ``False``
            for a bound-based failure or no witness.
        limits: Per-limit pass records in ascending order.
    """

    witness: Witness | None
    """Failing state with its replayed trace, or ``None``."""
    exact: bool
    """Whether the failure is exact (``False`` if by the bound)."""
    limits: tuple[Limit, ...]
    """Passes executed in ascending round-limit order."""

    @property
    def finished(self) -> bool:
        """Return ``True`` if every executed limit pass completed within budget."""
        return all(x.finished for x in self.limits)


def liveness(protocol: Protocol, inner: str, count: int, top: int, *, max_states: int) -> Walked:
    """Decide liveness of a safe single-round-key protocol via history-cut search.

    Args:
        protocol: Safe, covered protocol with one round key.
        inner: Round key name.
        count: Round count ``D`` for ``inner`` from :func:`~charter.verifier.rounds.rounds`.
        top: Maximum round limit to evaluate.
        max_states: Shared budget of visited cuts and examined sets across the series.

    Returns:
        A :class:`Walked` result recording any counterexample witness and
        per-limit statistics.
    """
    budget = Budget(max_states)
    lasting = persistent(protocol, inner)
    limits: list[Limit] = []
    for n in range(1, top + 1):
        walk = Walk(Machine(protocol, inner, n), count, lasting, budget)
        before = budget.tried
        try:
            found = walk.judge()
        except Spent:
            limits.append(Limit(n, budget.tried - before, False))
            return Walked(None, False, tuple(limits))
        limits.append(Limit(n, budget.tried - before, True))
        if found is not None:
            path, exact = found
            return Walked(witness(walk.machine, list(path), exact=exact), exact, tuple(limits))
    return Walked(None, False, tuple(limits))


def persistent(protocol: Protocol, inner: str) -> bool:
    """Return whether done status is syntactically persistent under round additions."""
    required = {
        p.name for p in protocol.parameters
        if not (p.key or p.private or p.nilable) and not p.external
    }
    local: set[str] = set()
    starts: list[set[str]] = []
    for m in protocol.messages:
        if not any(mp.name == inner for mp in m.parameters):
            continue
        outs = {mp.name for mp in m.parameters if mp.adornment is Adornment.OUT}
        local |= required & outs
        if inner in outs:
            starts.append(outs)
    return all(local <= outs for outs in starts)


@dataclass(frozen=True)
class _Cut:
    events: int
    sent: int
    flight: int
    path: tuple[int, ...]


_Key = tuple[int, int, tuple[int, ...]]


class Walk:
    """History-cut liveness search at a single round limit.

    Attributes:
        machine: Single-round-key machine for the current round limit.
        count: Round count ``D`` for the round key.
        lasting: Whether done status is persistent (:func:`persistent`).
        budget: Shared state/set budget tracker.
        sets: Sent-set engine backing completion queries.
        answers: Guard-fact and shared completion-query oracle.
        size: Finite domain cardinality of the round key, or ``None``.
        lasting_start: Whether every viable round start is free of task-level
            ``out``/``nil`` parameters, enabling the radius reduction.
        task_events: Event bitmask covering all task-level sends and receipts.
        receipt_blocks: Per-slot bitmask of slots whose forbidden observations
            include that slot's receipt.
    """

    machine: Machine
    count: int
    lasting: bool
    budget: Budget
    sets: Sets
    answers: Answers
    size: int | None
    lasting_start: bool
    """Whether fresh round starts are never blocked by task-level observations (radius reduction)."""
    task_events: int
    receipt_blocks: list[int]
    """Per-slot bitmask of slots for which this slot's receipt is a forbidden observation."""

    def __init__(self, machine: Machine, count: int, lasting: bool, budget: Budget) -> None:
        m = self.machine = machine
        self.count = count
        self.lasting = lasting
        self.budget = budget
        self.sets = Sets(machine, cut=False, budget=budget)
        self.answers = Answers(machine, self.sets)
        assert machine.inner is not None
        self.size = domain_size(machine.types[machine.inner])
        task = {*(m.keys - {machine.inner}), *(
            p for i in indices(m.task) for p in m.slots[i].ins | m.slots[i].outs | m.slots[i].nils
        )}
        self.lasting_start = all(
            not (m.slots[i].outs | m.slots[i].nils) & task
            for i in indices(m.starting & m.copy(0) & ~m.impossible)
        )
        self.task_events = sum(3 << (2 * i) for i in indices(m.task))
        self.receipt_blocks = [0] * len(m.slots)
        for i, forbidden in enumerate(m.forbid):
            if m.impossible >> i & 1:
                continue
            for e in indices(forbidden):
                if e % 2:
                    self.receipt_blocks[e // 2] |= 1 << i

    def events_of(self, events: int, c: int) -> int:
        m = self.machine
        return events >> (2 * m.offset(c)) & (1 << (2 * m.width)) - 1

    def judge(self) -> tuple[tuple[int, ...], bool] | None:
        """Explore reachable cuts and return ``(path, is_exact)`` for the first failure, or ``None``."""
        m = self.machine
        radius = m.limit
        if self.lasting_start and self.size != m.limit:
            radius = max(0, m.limit - self.count)
        stack = [_Cut(0, 0, 0, ())]
        seen: set[_Key] = set()
        bad: tuple[int, ...] | None = None
        while stack:
            cut = stack.pop()
            key, retired, begun = self._key(cut)
            if key in seen:
                continue
            seen.add(key)
            self.budget.spend()
            done = self.sets.done(cut.sent)
            if done and self.lasting:
                continue
            if cut.sent and not cut.flight and not done:
                if not begun or not self.lasting_start or begun == self.size:
                    path = self._terminal(cut, retired, begun)
                    if path is not None:
                        return path, True
                if bad is None and max(1, begun) + self.count <= m.limit and not self.answers.good(cut.sent):
                    bad = cut.path
            for event in self._moves(cut, retired, begun, radius):
                stack.append(self._at_once(_step(cut, event)))
        return None if bad is None else (bad, False)

    def _key(self, cut: _Cut) -> tuple[_Key, int, int]:
        """Compute ``(canonical_key, retired_slot_mask, begun_round_count)`` for ``cut``."""
        m = self.machine
        shapes: list[int] = []
        retired = begun = 0
        missing: int | None = None
        known = 0
        for c in range(m.limit):
            profile = self.events_of(cut.events, c)
            if profile:
                begun += 1
                if not cut.flight & m.copy(c):
                    if missing is None:
                        known, missing = self.answers.facts(cut.sent, cut.events)
                    if self.answers.retirable(cut.sent, cut.events, c, missing):
                        retired |= m.copy(c)
                        profile = -1
            shapes.append(profile)
        return (cut.events & self.task_events, known if retired else 0, tuple(sorted(shapes))), retired, begun

    def _enabled(self, i: int, sent: int, events: int) -> bool:
        m = self.machine
        return not m.exclusive[i] & sent and not m.forbid[i] & events and all(t & events for t in m.need[i])

    def _moves(self, cut: _Cut, retired: int, begun: int, radius: int) -> Iterator[int]:
        """Yield enabled events from ``cut``: receipts first, then sends, in ascending slot order."""
        m = self.machine
        slots = m.task
        profiles: set[int] = set()
        for c in range(m.limit):
            if m.copy(c) & retired:
                continue
            profile = self.events_of(cut.events, c)
            if profile in profiles:
                continue
            profiles.add(profile)
            if profile:
                slots |= m.copy(c)
            elif begun < radius:
                slots |= m.copy(c) & m.starting
        for i in indices(slots & cut.flight):
            yield 2 * i + 1
        for i in indices(slots & ~cut.sent & ~m.impossible):
            if self._enabled(i, cut.sent, cut.events):
                yield 2 * i

    def _at_once(self, cut: _Cut) -> _Cut:
        """Close ``cut`` under all safe immediate receipts in ascending slot order."""
        events, flight, path = cut.events, cut.flight, cut.path
        while flight:
            was = flight
            for i in indices(flight):
                if not self.receivable(i, cut.sent, events):
                    continue
                events |= 1 << (2 * i + 1)
                flight ^= 1 << i
                path += (2 * i + 1,)
            if flight == was:
                break
        return _Cut(events, cut.sent, flight, path)

    def receivable(self, i: int, sent: int, events: int) -> bool:
        """Return whether receiving in-flight slot ``i`` cannot disable any still-viable send."""
        m = self.machine
        blocks = self.receipt_blocks[i]
        if m.slots[i].copy is None and blocks & ~m.task:
            return False
        return all(m.forbid[j] & events or m.exclusive[j] & sent for j in indices(blocks & ~sent))

    def _terminal(self, cut: _Cut, retired: int, begun: int) -> tuple[int, ...] | None:
        """Return the drained terminal event path if ``cut`` is terminal at full radius ``L``, else ``None``."""
        m = self.machine
        if self.sets.limited(cut.sent):
            return None
        if next(self._moves(cut, retired, begun, m.limit), None) is not None:
            return None
        while True:
            i = next((i for i in indices(retired & ~cut.sent & ~m.impossible) if self._enabled(i, cut.sent, cut.events)), None)
            if i is None:
                return cut.path
            cut = _step(_step(cut, 2 * i), 2 * i + 1)


def _step(cut: _Cut, event: int) -> _Cut:
    """Return the successor :class:`_Cut` after applying ``event``."""
    bit = 1 << (event // 2)
    return _Cut(
        cut.events | 1 << event,
        cut.sent if event % 2 else cut.sent | bit,
        cut.flight ^ bit,
        (*cut.path, event),
    )
