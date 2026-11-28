"""Liveness by the walk over send and receive histories, for a covered
protocol with a round key whose rounds the check of :mod:`.autonomy` does not
certify (record 0021; the proofs' A5 to A8, "Persistent completion and the
liveness searches", "Skipping work in completed and independent rounds" and
"Implemented reduction at physical history cuts").

Section names are those of ``docs/theory/verifying_by_constraints_proofs.md``
("the proofs").  The Rust plane has the same module
(``flint_wire::constraints::histories``), and both read
``tests/wire/vectors/liveness.json``.  Liveness is asked only of a protocol
safety has shown safe: the rules below assume it.

**The series of limits** (:func:`liveness`): round limits ``L`` from 1 up to
the number :func:`~flint.verifier.rounds.rounds` gives the liveness search, a
finite round key no further than its values, as the search goes
(:func:`flint.verifier.search.verdicts`).  At each limit, on the
:class:`~.machine.Machine` of ``L`` rounds, the walk below looks first for an
*exact* failure, and failing one, for a failure *by the bound*: a reached
base with ``k`` rounds, eligible when ``max(1, k) + D <= L`` (``D`` the
count of the round key), that cannot be completed within ``L`` rounds.  The
first limit with a failure ends the series; none through the last is
*live*.  At the last limit of a finite round key every value is used and
nothing is kept back, so every failure there has an exact one after it,
which the walk reaches first.

**A cut** is a history the walk has reached: the events so far (each slot's
send and receipt), which slots are sent, which are in flight, and the path
from the initial cut, one event per step.  From the initial cut, each cut
taken from the stack, last pushed first, gives its *key*; a key met before
ends that branch.  Otherwise:

* when *persistent* (below) and the cut is done
  (:func:`~flint.verifier.history.is_done` of the sent slots, each as if
  received), the branch ends: no larger cut can fail;
* a cut with something sent and nothing in flight that is not done is
  *judged*: a terminal is an exact failure, and the walk ends; else, while
  none has been found and it is eligible, a base that cannot be completed
  (:meth:`.answers.Answers.good`) is kept as the failure by the bound;
* its *moves* are taken, each followed by every receipt that can be taken
  at once, and pushed in the order of the moves.

**The key of a cut** ("The retirement test and the outer equivalence"): the
task's events; when a round is set aside, the true guard facts
(:mod:`.answers`); and for each of the ``L`` rounds, as a multiset, vacant,
set aside, or its events.  A round is set aside when it has begun, has
nothing in flight, is complete and can teach nothing more
(:meth:`.answers.Answers.retirable`).  Two cuts with one key have the same
futures up to steps of rounds set aside, which change nothing the task or
another round reads.

**The moves** of a cut, receipts first, then sends, each least first: the
task's slots, and of the rounds not set aside, the first round of each
profile of events (renaming rounds with one profile changes nothing): its
slots when it has begun, its starts when it is vacant and fewer than the
*radius* rounds have begun.  A receipt of an instance in flight; a send of a
slot not sent and not impossible whose inputs each have a teacher among the
events, none of whose forbidden observations is among them, and that no
sent slot excludes.

**A receipt taken at once** ("Moving a reception earlier"): when it cannot
disable a send that is still possible.  Only a forbidden observation is lost
by receiving: every slot whose forbidden observations hold this receipt must
be sent, impossible, blocked already by another, or excluded.  A receipt of
the task waits whenever it could disable a slot of any round, begun or not.

**The radius** ("Limiting the outer walk without reducing the continuation
palette"): when every start that is not impossible has no ``out`` or ``nil``
parameter of the task (the task key, or one a message of the task carries),
a begun round can always be followed by a fresh one, so below the last value
of a finite round key no cut with a round is a terminal, and the walk begins
at most ``max(0, L - D)`` rounds; the question of completion still has all
``L``.  At the last value of a finite round key, or with another start, the
radius is ``L``.  A cut with a round is then tested for a terminal only when
the radius is ``L`` or every value of the round key is used.

**Persistent** ("A sufficient syntactic condition"): every message that
starts a round binds ``out`` every required parameter that a message
carrying the round key binds ``out``; required: neither a key, private,
nilable nor ``@external``.  Then a done set stays done in every larger set
reached.

**A terminal**: no fresh round could start past the limit (as
:meth:`.sets.Sets.limited`), and the cut has no move with the radius ``L``.
The rounds set aside may still have sends: the least enabled one is sent and
received, until there is none; nothing of them can enable a move.

**The run** is the path, replayed through :mod:`flint.verifier.history` and
checked as :func:`.sets.witness` checks it: the state it reaches is not done,
and for an exact failure no role has anything to send in this enactment.
Otherwise :class:`~.machine.ReplayError`.

**The budget** is ``max_states`` over the whole series, counted in *cuts
visited* (each new key) and *sets examined* by the questions of completion
(:mod:`.sets`); a shared answer is not counted again.  When one more would
pass the budget, the series stops: not finished.  The count is the same on
both planes for the same protocol.  Nothing else is counted and no clock is
read.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

from flint.model.models import Designation
from flint.model.protocol import Protocol
from flint.verifier.runs import Witness
from flint.model.synthetic import domain_size
from flint.verifier.constraints.answers import Answers
from flint.verifier.constraints.machine import Machine, indices
from flint.verifier.constraints.sets import Budget, Sets, Spent, witness


@dataclass(frozen=True)
class Limit:
    """The walk at one round limit: what it counted, and whether it
    finished."""

    rounds: int
    tried: int
    finished: bool


@dataclass(frozen=True)
class Walked:
    """What the walk over the series of limits found."""

    witness: Witness | None
    """A state that fails liveness, with its replayed run, or none."""
    exact: bool
    """The failure is exact; false for one by the bound."""
    limits: tuple[Limit, ...]
    """Each limit walked, in order."""

    @property
    def finished(self) -> bool:
        """Every limit walked finished."""
        return all(x.finished for x in self.limits)


def liveness(protocol: Protocol, inner: str, count: int, top: int, *, max_states: int) -> Walked:
    """Liveness of *protocol*, safe, with the round key *inner* of count
    ``D`` *count*, by the walk at limits 1 to *top*, counting at most
    *max_states* over the series (the module's doc)."""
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
    """Whether a done set stays done in every larger set reached (the
    module's doc)."""
    required = {
        p.name for p in protocol.parameters
        if not (p.key or p.private or p.nilable) and p.is_ is not Designation.IN
    }
    local: set[str] = set()
    starts: list[set[str]] = []
    for m in protocol.messages:
        if not any(mp.name == inner for mp in m.parameters):
            continue
        outs = {mp.name for mp in m.parameters if mp.is_ is Designation.OUT}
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
    """The walk at one limit (the module's doc)."""

    machine: Machine
    count: int
    lasting: bool
    budget: Budget
    sets: Sets
    answers: Answers
    size: int | None
    lasting_start: bool
    """Every start can always be followed by a fresh one (the module's
    doc, the radius)."""
    task_events: int
    receipt_blocks: list[int]
    """For each slot, the slots its receipt is a forbidden observation of."""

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
        """The path to the failure of this limit, and whether it is exact, or
        none (the module's doc)."""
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
        """The cut's key, the slots of its rounds set aside, and how many
        rounds have begun."""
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
        """The cut's moves, receipts first, then sends, least first (the
        module's doc)."""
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
        """The cut with every receipt that can be taken at once taken, least
        first, until none can (the module's doc)."""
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
        """Whether the receipt of slot *i*, in flight, can be taken at once:
        it cannot disable a send that is still possible (the module's doc)."""
        m = self.machine
        blocks = self.receipt_blocks[i]
        if m.slots[i].copy is None and blocks & ~m.task:
            return False
        return all(m.forbid[j] & events or m.exclusive[j] & sent for j in indices(blocks & ~sent))

    def _terminal(self, cut: _Cut, retired: int, begun: int) -> tuple[int, ...] | None:
        """The path to the terminal at *cut*, the rounds set aside drained,
        or none when the cut is not one (the module's doc)."""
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
    """The cut after *event*."""
    bit = 1 << (event // 2)
    return _Cut(
        cut.events | 1 << event,
        cut.sent if event % 2 else cut.sent | bit,
        cut.flight ^ bit,
        (*cut.path, event),
    )
