"""Liveness by the sets of sent messages, every one received (record 0021;
the proofs' A5 to A8, "Persistent completion and the liveness searches",
"When universal liveness reduces to one round" and "Implemented autonomy
certificate and one-round verdict grounds").

Section names are those of ``docs/theory/verifying_by_constraints_proofs.md``
("the proofs").  The Rust plane has the same module
(``flint_wire::constraints::sets``), and both read
``tests/wire/vectors/liveness.json``.  Liveness is asked only of a protocol
safety has shown safe: the rules below assume it.

**A set** is a set of slots of the :class:`~.machine.Machine`, each sent and
received: a state with nothing in flight.  A state that fails liveness can be
drained to such a set, which fails too (A5), so the sets are enough.  A set is
*done* when :func:`~flint.verifier.history.is_done` holds of its histories (R-9.10-4):
each role holds the instances it sent and received, with the values the
replay gives (the round of copy ``c`` taking the ``c``-th value of the round
key).

**One more message.**  From a set, a slot not in it is a *choice* when it is
not impossible, mints no key a slot of the set mints in its round (M4), and
each of its inputs has a teacher in the set (M2).  It is *immediate* when none
of its forbidden observations is in the set (M3): it can be sent and received
at once.  Otherwise the larger set is *admitted* from a base when its events
have an order with every event of the base first (A6, A7): in passes, every
event not yet placed whose send-before-receipt and send-before-forbidden
predecessors are placed, and whose inputs have a placed teacher, is placed,
least first; no pass placing anything means none.  The set of a base and
each set reached from it is fully received, so its own order is that order.

**The walk** begins with the empty set and takes, for each set it holds, each
choice, least first, that is immediate or admitted from the empty set.  For
one key level a done set is not extended: one complete stays complete
("Persistent completion": for one key level a done set stays done in every
larger set reachable).

**A question of completion** from a base: the same walk from the base, each
larger set admitted from the base; the base can be completed when it is done
or the walk meets a done set.

**Stuck**: a set with no immediate choice, and, with one round, no fresh round
that could start past the limit: a slot that starts round 0 whose inputs
have a teacher in the set and none of whose forbidden observations is (the
round key's type then has a value left).

**The judgement.**  The sets the walk holds, by the number of messages, then
by their slots in the protocol's order (task-level messages first, then the
round's), the empty set left out (it has begun nothing): the first that is
stuck and not done is an *exact* failure; otherwise, with one round, the
first that is not done and cannot be completed is one.

**One key level** (:func:`one_enactment`): the walk with the cut; an exact
failure, or *live*.  A set that is not done reaches a stuck one, since
nothing is held back.

**One round** (:func:`one_round`), where no round can change what the task
may send (:mod:`.autonomy`): the machine of one round, no cut, and the
judgement's two questions.  Every state with at most one round is judged,
so a failure is one with any number of rounds, and none is *live* with any
number ("When universal liveness reduces to one round").  The ground is the
search's ("Preserving the original grounds on a negative answer"): an exact
failure is exact; a set that cannot be completed is a failure *by the bound*,
unless the round key has ``n <= 1 + D`` values, ``D`` the count of
:func:`~flint.verifier.rounds.rounds`: then the search would find an exact one
first, at ``n`` rounds, and so the run goes on, in the machine of ``n``
rounds, by the least immediate choice, sent and received, until there is none:
that set is stuck and not done, an exact failure.

**The run** to a failure is its set's order, replayed through
:mod:`flint.verifier.history` (:meth:`~.machine.Machine.run`): every send enabled,
every receipt of an instance in flight, no conflict and nothing in flight at
the end.  The state it reaches must not be done, and for an exact failure no
role may have anything to send in this enactment: each enabled candidate is
already in its sender's history, starts another entry enactment, or mints a
key of a finite type with every value used under its parent.  Otherwise
:class:`~.machine.ReplayError`: a defect of the verifier, never a verdict.

**A question of completion from a fixed history** (A8; "Symmetries and
feasible continuations", "Sharing an anchored answer"), as
:mod:`.histories` asks it of a base with rounds: the walk from the base,
each larger set admitted from the base, where only the first of the copies
with the same base profile is extended (the copies are taken in *groups*, by
their profile in the base: renaming within a group fixes the base) and a
larger set is renamed within each group, its profiles in decreasing order.
Copies the shared answer leaves out (:mod:`.answers`) are *frozen*: they keep
their events of the base and take no more.  A set is done when its *lift* is:
each frozen copy that follows a template given the template's slots, every
other frozen copy left as it is in the base.

**The budget** is ``max_states``, counted in *sets examined*: the empty set,
and each larger set met for the first time, admitted or not, by the walk and
by each question of completion.  When one more would pass the budget, the
judgement stops: not finished.  The run at ``n`` rounds is not counted: it
adds at most one set per slot.  The count is the same on both planes for the
same protocol.  Nothing else is counted and no clock is read.  One
:class:`Budget` may be shared by several machines (:mod:`.histories`).

**A chain of keys** (record 0024; part 2 of ``docs/theory/key_shapes_proofs.md``,
"part 2").  :func:`flint.verifier.search.verdicts` decides the liveness of a
covered chain by :func:`one_child` (issue 114, step 5).  The machine is the one with nested rounds
(:class:`~.machine.Machine`), a capacity of children for each parent at
each level.  What changes in the sets, each the same as above for one round:

* *Renaming* (part 2, A2 step 5 and A9): a set taken by the walk is renamed,
  deepest parents first, the children of each parent each with the tree under
  it, so that among the children whose trees hold the same slots of the base
  the trees are in decreasing order; from the empty set every child of a
  parent may be renamed, in a question of completion only those that keep the
  base.  A walk can be held to the sets *within* given capacities.
* *Stuck* reads every parent (A8's exact terminal): no immediate choice, and
  no parent that has every child the machine gives it can mint one more while
  its key's type has a value left.
* *Done* reads each non-key value at the nearest position on the slot's path
  that produced it, its home.

**The degrees** (:func:`degrees`; section 2.3, "Decision"): for level ``i``,
report ``R = 1 + D`` and search ``L = 1 + 2·D`` children of each parent, ``D``
the level's count (:func:`~flint.verifier.rounds.rounds`), both ``n`` for a type
of ``n`` values.  A base's *own bound* is, for each level,
``min(n, max(1, c) + D)``, ``c`` the most children a parent has in it, zero
where it holds none (section 2.3, B, "taking it as zero for future parents"):
a base that can be completed at all can be completed within it, and within
anything that holds it, B's deletion only removing children.  A question of
completion is asked of the machine at the base's own bound, no larger than
the capacities asked; each answer is kept and counted once.

**The series** (:func:`chain_liveness`), the convention of today's search and
of :mod:`.histories`, which record 0021 keeps ("Preserving the original grounds
on a negative answer"; the proofs' A8, "use the oracle's priorities" at each
limit), read at each parent: points ``t = 1, 2, …`` up to the largest ``L``,
the capacities at ``t`` being ``min(t, L)`` children of each parent at each
level.  At a point, first *exact*: the first set, in the judgement's order,
that can be reached within the point's capacities, has begun, is not done and
is stuck; then *by the bound*: the first base, in that order, whose own bound
fits the point's capacities, that is not done and cannot be completed.  The
first point with either decides; none through the last is *live*.  At one
round key it is today's series of round limits.  It is made lazily, since
looking for a stuck set beyond the report degrees is the costly part and
never needed for *live*: each point first looks for a stuck set only within
``min(t, R)``, then by the bound (every base whose bound fits is within the
report degrees).  No failure through the last point is *live* (section 2.3,
A: a stuck set that is not done is a bad state, so there would be one within
the report degrees that the bound fails).  At the first failure, each point
up to it whose capacities pass the report degrees is walked whole for a stuck
set, in order; the first found is the failure, exact.  Otherwise the cheap
pass's failure stands.  The run is the failing set's order in the machine of
its point, replayed as above (:func:`witness`); ``Witness.rounds`` is none
below one round key and the point is carried beside the witness.  The budget
is one count over the whole series; when it stops a walk, the series is not
finished.

**Two kinds of round** (record 0025; sections 2.4 and 4.1 of
``docs/theory/key_shapes_proofs.md``): the machine with a second kind beside
the rounds under the task (:attr:`~flint.verifier.rounds.Rounds.kinds`), each
kind a level whose one parent is the task, so the series, the judgement and
the degrees above read it as they read a chain, for each kind:

* the report box and the parents are for each parent and each key of its
  children, so the task has one group of children for each kind, renamed on
  its own (A2 step 5: the names of each kind permute independently);
* *stuck* reads a fresh mint of each kind: when the task has every child of
  a kind the machine gives it and the kind's type has a value left, the
  guards of a start at its first child, which count the task's observations
  and every child of the other kind and none of its own (A1's sibling rows),
  are those of a fresh child outside the palette (A8's exact terminal);
* a base's own bound is ``min(n_j, max(1, k_j) + d_j)``, ``k_j`` its
  children of the kind and ``d_j`` the count of section 4.1, senders
  included (:attr:`~flint.verifier.rounds.Rounds.keys`; liveness B); the report
  degree ``1 + d_j`` and the search degree ``1 + 2·d_j``, both ``n_j`` for a
  finite type (liveness A);
* done is :func:`~flint.verifier.history.is_done`, record 0022's: every round of
  one kind with every round of the other, at least one of each.

The certificate (:func:`one_child`) is for chains only (section 2.5); the
series (:func:`chain_liveness`) decides two kinds, in
:func:`flint.verifier.search.verdicts` too.

**The judgement at given capacities** (:func:`chain_judgement`), compared in
the tests with the rules as code: the first set within the report capacities
that has begun and is stuck and not done, or else the first that cannot be
completed within the search capacities.  It decides whether a failing state
exists there, not what a failure rests on.  None of the reductions of part 2,
section 2.5 is used.

**The certificate first** (:func:`one_child`; issue 114, step 4; part 2,
section 2.5, "Autonomy and one child at every level", "A certificate at the
task alone" and "The series' ground and deciding point from one-path
states").  The liveness of a safe chain is asked of
:func:`.autonomy.certificate` first, and decided one of three ways
(:class:`ChainBy`), one budget counted over whatever is run, a walk it stops
giving *not finished*:

* *every level certified*, **one path**: the judgement at given capacities
  at one child of every level ("One-child theorem").  No failure is *live*.
  A failure is *not live*, its ground and deciding point by the rule: ``b``
  the largest over the levels of ``min(n, 1 + D)``; for every set the walk
  holds that has begun, is not done and has no immediate choice (a *quiet*
  set ``P``), ``e(P)`` the most values of a level whose parent on the path,
  with its one child, could mint a fresh one (:meth:`Sets.minting`), and 1
  where none could, an unlimited level counting as infinite; ``e`` the least
  ``e(P)``.  ``e <= b`` is *exact* at point ``e``, otherwise *by the bound* at
  ``b``; the deciding capacities ``min(point, L)`` at each level, as in the
  series.  The state shown by the bound is the judgement's: the first set
  that cannot be completed.  The state shown exact is built by copies: the
  first quiet set with ``e(P) = e``, in the machine with ``n`` children of
  each parent at the levels where its fresh mint could be made and one
  elsewhere, its order replayed with each event repeated, in order, at every
  position of its depth, receipts included; the replay must end terminal
  (:func:`witness`).  It may differ from the series' state ("Which witness
  is displayed").
* *the first level certified, not all*, **one child of the task**: the
  judgement at one child of the task and the report and search degrees
  below.  No failure is *live*; a failure is *not live*, and since the rule
  for the ground assumes every level certified, the series then decides, as
  if there were no certificate, its walks counted after the judgement's.
* *no level certified*: the **series**.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from math import inf
from typing import Any

from flint.verifier.history import (
    History,
    Instance,
    enabled_candidates,
    enactments,
    is_done,
    unbound_parameters,
    unextended,
)
from flint.model.protocol import Protocol
from flint.verifier.rounds import rounds
from flint.verifier.runs import Unbound, Witness
from flint.model.synthetic import domain_size, synthetic_value
from flint.verifier.constraints.autonomy import Certificate, certificate
from flint.verifier.constraints.machine import Machine, Position, ReplayError, indices


@dataclass(frozen=True)
class Judgement:
    """What the liveness by sets found."""

    witness: Witness | None
    """A state that fails liveness, with its replayed run, or none."""
    exact: bool
    """The failure is exact; false for one by the bound."""
    tried: int
    """The sets examined (the module's doc)."""
    finished: bool
    """Every question was answered; false when the budget stopped them."""


def one_enactment(protocol: Protocol, *, max_states: int) -> Judgement:
    """Liveness of *protocol*, of one key level, examining at most
    *max_states* sets (the module's doc)."""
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
    """Liveness of *protocol*, whose rounds of *inner* cannot change what the
    task may send, from one round, *count* the ``D`` of its round key,
    examining at most *max_states* sets (the module's doc)."""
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
    """What the judgement of a chain at given capacities found."""

    witness: Witness | None
    """A state that fails liveness, with its replayed run, or none."""
    exact: bool
    """The state is terminal; false for one that cannot be completed."""
    tried: int
    """The sets examined (the module's doc)."""
    finished: bool
    """Every question was answered; false when the budget stopped them."""


def _levels(protocol: Protocol) -> tuple[tuple[str, ...], tuple[str, ...], tuple[int, ...], tuple[int | None, ...]]:
    """The chain of *protocol* or its two kinds of round, the other empty,
    and the count and the number of values of each level: a chain's ``D``, a
    kind's ``d_j`` (the module's doc).  Raises ``ValueError`` when the keys
    form neither."""
    number = rounds(protocol)
    keys = number.chain or number.kinds
    if not keys:
        raise ValueError(f"the keys of protocol '{protocol.name}' form neither a chain nor two kinds of round")
    each = {c.key: c.count for c in number.keys}
    counts = tuple(each[k] for k in keys)
    sizes = tuple(domain_size(next(p.datatype for p in protocol.parameters if p.name == k)) for k in keys)
    return number.chain, number.kinds, counts, sizes


def _machine(protocol: Protocol, chain: tuple[str, ...], kinds: tuple[str, ...], capacities: Sequence[int]) -> Machine:
    """The machine of the *chain*, or of the two *kinds*, at *capacities*."""
    if kinds:
        return Machine(protocol, kinds[0], capacities[0], beside=(kinds[1], capacities[1]))
    inner, *below = chain
    return Machine(protocol, inner, capacities[0], tuple(zip(below, capacities[1:], strict=True)))


class _Bounds:
    """The questions of completion of the bases of a chain or of two kinds,
    each asked of the machine at the base's own bound (part 2, section 2.3,
    B; section 4.1, liveness B), and their answers, each counted once (the
    module's doc)."""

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
        """The machine at *capacities*."""
        return _machine(self.protocol, self.chain, self.kinds, capacities)

    def bound(self, sets: Sets, base: int) -> tuple[int, ...]:
        """For each level, ``min(n, max(1, c) + D)``, ``c`` the most children
        a parent has in *base*; a parent it does not hold counts zero.  For
        each kind, ``min(n_j, max(1, k_j) + d_j)``, ``k_j`` its children in
        *base*."""
        return tuple(
            max(1, w) + d if n is None else min(n, max(1, w) + d)
            for w, d, n in zip(sets.widest(base), self.counts, self.sizes, strict=True)
        )

    def completes(self, sets: Sets, base: int, capacities: tuple[int, ...]) -> bool:
        """Whether *base*, a set of *sets*, can be completed within
        *capacities*."""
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
    """Whether *protocol*, whose keys form a chain or two kinds of round, has
    a state within *report* children of each parent at each level, or of the
    task of each kind, that cannot be completed within *search*: the first
    terminal one, or else the first that cannot be completed, examining at
    most *max_states* sets (the module's doc).  Raises ``ValueError`` when the
    keys form neither or the capacities do not fit."""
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
    """The judgement of :func:`chain_judgement`, spending *bounds*' budget:
    the sets, those held, and the failing set or none.  Raises
    :class:`Spent`."""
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
    """One walk of :func:`chain_liveness`: the capacities of its machine, the
    capacities its sets were held within, the sets it examined, and whether
    it finished."""

    capacities: tuple[int, ...]
    within: tuple[int, ...]
    tried: int
    finished: bool


@dataclass(frozen=True)
class ChainLiveness:
    """The liveness of a chain, or of two kinds of round (the module's doc):
    *not live* when :attr:`witness` is given, *live* when every point
    finished with none, otherwise not finished, stopped by the budget at the
    last point."""

    chain: tuple[str, ...]
    """The round keys of a chain, the first under the task, each under the
    one before; none with kinds."""
    kinds: tuple[str, ...]
    """The two kinds of round under the task; none for a chain."""
    report: tuple[int, ...]
    """The report degree of each level or kind: ``1 + D``, or the number of
    values."""
    search: tuple[int, ...]
    """The search degree of each level or kind: ``1 + 2·D``, or the number of
    values."""
    points: tuple[Point, ...]
    """Each walk made, in order."""
    witness: Witness | None
    """The failing state with its replayed run, or none."""
    exact: bool
    """The failure is exact; false for one by the bound."""
    capacities: tuple[int, ...] | None
    """The capacities of the point that decided, the witness's run named in
    its machine."""

    @property
    def finished(self) -> bool:
        """Every walk finished; false when the budget stopped one."""
        return all(x.finished for x in self.points)


def degrees(protocol: Protocol) -> tuple[tuple[str, ...], tuple[int, ...], tuple[int, ...]]:
    """The chain of *protocol*, or its two kinds of round, and the report and
    search degrees of each level or kind (the module's doc).  Raises
    ``ValueError`` when the keys form neither."""
    chain, kinds, counts, sizes = _levels(protocol)
    report = tuple(1 + d if n is None else n for d, n in zip(counts, sizes, strict=True))
    search = tuple(1 + 2 * d if n is None else n for d, n in zip(counts, sizes, strict=True))
    return chain or kinds, report, search


def chain_liveness(protocol: Protocol, *, max_states: int) -> ChainLiveness:
    """The liveness of one task of *protocol*, whose keys form a chain or two
    kinds of round, by the series of points, examining at most *max_states*
    sets over the whole series (the module's doc).  Raises ``ValueError``
    when the keys form neither."""
    return _series(protocol, Budget(max_states))


def _series(protocol: Protocol, budget: Budget) -> ChainLiveness:
    """The series of :func:`chain_liveness`, spending *budget*."""
    return _Series(protocol, budget).run()


class _Stopped(Exception):
    """The series stopped at its budget, at a point it has recorded."""


class _Series:
    """The series of :func:`chain_liveness` for one protocol: the capacities
    walked so far, each a point, and the bounds of the bases."""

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
        """The sets of the machine at *capacities*, and those that the walk
        holds within *within*.  The walk is one more point of the series."""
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
        """The first capacities at which liveness fails: the step of the
        series, the sets, the set that fails, and whether it is a terminal
        set (exact) or a base that does not complete at its own bound."""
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
        """The failure *hit*, after the capacities up to it that go past the
        report capacities were walked whole: a terminal set found there is
        the witness, and is exact."""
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
    """The judgement's order of sets: the smaller first, and of two of one
    size the one with the smaller number."""
    return (a_set.bit_count(), a_set)


class ChainBy(StrEnum):
    """Which way decided the liveness of a chain in :func:`one_child`."""

    ONE_PATH = "one path"
    """Every level certified: one child of each parent."""
    ONE_CHILD_OF_THE_TASK = "one child of the task"
    """The first level certified, not all: one child of the task, the
    degrees below."""
    SERIES = "series"
    """The series of :func:`chain_liveness`."""


@dataclass(frozen=True)
class OneChild:
    """The liveness of a chain, the certificate first (the module's doc)."""

    certificate: Certificate
    """The certificate of the chain (:func:`.autonomy.certificate`)."""
    by: ChainBy
    """The way that decided."""
    liveness: ChainLiveness
    """What it found, in the series' form; :attr:`ChainLiveness.capacities`
    the deciding capacities, the run named by the order it first sends at
    each parent."""


def one_child(protocol: Protocol, *, max_states: int) -> OneChild:
    """The liveness of one task of *protocol*, whose keys form a chain and
    which is safe, the certificate first, examining at most *max_states* sets
    over whatever is run (the module's doc).  Raises ``ValueError`` when the
    keys do not form a chain: the certificate is not applied to two kinds of
    round."""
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
    """The judgement of one child of each parent, and what a failure rests on
    (the module's doc)."""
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
    """What the judgement of one path gives: one point, at one child of each
    parent, and the witness *found* with the capacities it is decided at."""
    chain = bounds.chain
    ones = (1,) * len(chain)
    decided = tuple(min(point, x) for x in search) if found is not None else None
    return ChainLiveness(chain, (), report, search, (Point(ones, ones, bounds.budget.tried, finished),), found, exact, decided)


def _first_point(levels: tuple[int, ...], sizes: tuple[int | None, ...]) -> float:
    """The capacity at which the keys of *levels* have no value left: the
    most of their numbers of values, without limit when one has no limit;
    1 for no level."""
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
    """The budget is spent."""


class Budget:
    """What a judgement has examined, and at most how much (the module's
    doc)."""

    max_states: int
    tried: int

    def __init__(self, max_states: int) -> None:
        if max_states < 1:
            raise ValueError(f"max_states must be at least 1, not {max_states}")
        self.max_states = max_states
        self.tried = 0

    def spend(self) -> None:
        """Count one more, or raise :class:`Spent` when it would pass the
        budget."""
        if self.tried == self.max_states:
            raise Spent
        self.tried += 1


Groups = tuple[tuple[int, ...], ...]
"""Copies taken together in a question from a fixed history: each group the
copies with one profile in the base, in the order of the copies."""


class Sets:
    """The sets of one machine (the module's doc)."""

    machine: Machine
    cut: bool
    budget: Budget
    before: list[int]
    """For each event, the sends it must follow: a receipt its own, a
    forbidden observation the send it is forbidden to (M1, M3)."""
    box: int
    """The slots at positions within the report capacities: the walk from
    the empty set holds no set with a slot outside."""
    parents: list[tuple[int, tuple[int, ...], int, int]]
    """For each parent and each key of its children, deepest first, the
    first slot of those children, the slots under each child, and the
    slots that start its first child when the key's type has a value past
    the capacity (0 when it has none), and the key's level: its depth in a
    chain, or its place among the two kinds, whose one parent is the task."""
    dones: dict[int, bool]
    """Whether each set asked is done."""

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
        """Each choice from *sent*, least first, and whether it is immediate;
        with *groups*, of the task and of the first copy of each profile in
        each group (the module's doc)."""
        m = self.machine
        seen = self.events(sent)
        open_ = (1 << len(m.slots)) - 1 if groups is None else self._open(sent, groups)
        for i in indices(open_ & ~sent & ~m.impossible):
            if m.exclusive[i] & sent:
                continue
            if all(t & seen for t in m.need[i]):
                yield i, not m.forbid[i] & seen

    def _open(self, sent: int, groups: Groups) -> int:
        """The slots a choice may take with *groups*: the task's, and of the
        first copy of each profile in a group its starts when it has begun
        nothing, its other slots when it has."""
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
        """*sent* with the copies of each group renamed, their profiles in
        decreasing order."""
        m = self.machine
        for group in groups:
            profiles = sorted((m.profile(sent, c) for c in group), reverse=True)
            for c, profile in zip(group, profiles, strict=True):
                sent = sent & ~m.copy(c) | profile << m.offset(c)
        return sent

    def schedule(self, sent: int, base: int) -> list[int] | None:
        """The order of the events of *sent* after those of *base*, or none."""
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
        """Whether a parent with every child the machine gives it could mint
        one more, its key's type having a value left (the module's doc)."""
        return next(self.minting(sent), None) is not None

    def minting(self, sent: int) -> Iterator[int]:
        """The level of each parent and key of its children, deepest first,
        where the parent has every child of the key the machine gives it and
        could mint one more, the key's type having a value left: a fresh mint
        of each kind at the task, its guards those of its first child's start
        (A1's fresh row; section 2.4, A8's exact terminal)."""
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
        """*sent* with the children of each parent renamed, each with the tree
        under it, deepest parents first: among the children whose trees hold
        the same slots of *base*, the trees of *sent* in decreasing order (the
        module's doc)."""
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
        """Each set reached from *base*, admitted from it, in the order met,
        renamed (with *groups*, within them), and with *within*, only those
        that hold no slot outside it (the module's doc)."""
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
        """Whether *base*, a set reached from the empty one, can be completed,
        the copies of *groups* taking more and each copy of *shadows* following
        its template (the module's doc)."""
        return self.done(self.lift(base, shadows)) or any(
            self.done(self.lift(s, shadows)) for s in self.walk(base, cut=False, groups=groups)
        )

    def lift(self, sent: int, shadows: tuple[tuple[int, int], ...]) -> int:
        """*sent* with each copy of *shadows*, a pair of a copy and its
        template, given its template's slots."""
        m = self.machine
        for c, template in shadows:
            sent = sent & ~m.copy(c) | m.profile(sent, template) << m.offset(c)
        return sent

    def widest(self, sent: int) -> tuple[int, ...]:
        """For each level, the most children a parent has in *sent*; for each
        kind, the task's children of it."""
        found = [0] * len(self.machine.capacities)
        for _, kids, _, level in self.parents:
            found[level] = max(found[level], sum(1 for k in kids if k & sent))
        return tuple(found)

    def held(self) -> list[int]:
        """The sets the walk from the empty one holds within the report
        capacities, the empty one first, in the judgement's order."""
        self.budget.spend()
        return sorted([0, *self.walk(0, cut=self.cut, within=self.box)], key=_by_size_then_number)

    def terminal(self, held: list[int]) -> int | None:
        """The first of *held* that has begun, is not done and is stuck."""
        return next((s for s in held if s and not self.done(s) and self.stuck(s)), None)

    def judge(self, *, bound: bool) -> int | None:
        """The failing set of the judgement, or none (the module's doc); with
        *bound*, a set that cannot be completed is one too."""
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
        """The order of a set the walk holds."""
        order = self.schedule(sent, 0)
        if order is None:
            raise AssertionError(f"the set {sent:#x} of '{self.machine.protocol.name}' has no order")
        return order

    def drain(self, sent: int) -> list[int]:
        """The order of *sent*, then the least immediate choice, sent and
        received, until there is none."""
        order = self.order(sent)
        while (i := next((i for i, immediate in self.choices(sent) if immediate), None)) is not None:
            order += [2 * i, 2 * i + 1]
            sent |= 1 << i
        return order


def histories(machine: Machine, sent: int) -> dict[str, History]:
    """Every role's history at the set *sent*, by role name in sorted order:
    the instances it sent and received, child ``c`` of each parent named by
    the ``c``-th value of its key, a non-key value the one produced at the
    nearest position on the slot's path."""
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
    """The witness at the end of *order*, replayed and checked (the module's
    doc)."""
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
    """An enabled candidate that is no send of this enactment (the module's
    doc)."""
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
