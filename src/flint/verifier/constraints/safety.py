"""Safety by constraints: the first conflict of one task at a limit of
rounds, or of a chain of keys or two kinds of round at their capacities, and
the series of limits that decides the safety of a chain or of two kinds
(records 0021, 0024 and 0025; the proofs' A3, "Safety search design and its
limits" and "Pruning a first-conflict query by its possible predecessors";
for a chain, sections 2.2 and 2.4 of ``docs/theory/key_shapes_proofs.md``,
"part 2"; for two kinds, its sections 2.4 and 4.1).

Section names are those of ``docs/theory/verifying_by_constraints_proofs.md``
("the proofs").  The Rust plane has the same module
(``flint_wire::constraints::safety``), and both read
``tests/wire/vectors/safety.json`` and ``tests/wire/vectors/chain_safety.json``.

The machine is :class:`~flint.verifier.constraints.machine.Machine`: a limit of
rounds of the round key and, for a chain, the capacity of each level below
it, how many children each parent has, or for two kinds, how many children
of the second kind the task has.  With no level below, everything here
is the machine of one round key, slot for slot and choice for choice.

**The pairs.**  A conflict (R-17A-1, R-17A-8) is the send of a second
producer: an ordered pair of slots at one position (both task-level, both in
one round, or both at one position of a chain or of one kind) whose messages
have different senders and bind a parameter ``out`` in common, the first
sent earlier, the second the last send of the run.  When the two mint a key
in common the second takes the first's value of it, and its sender must not
have observed that value.  The first of a pair is a task-level slot or a slot at the first
child of each parent on its path (round 0, step 0 of round 0, and so on):
any witness can be renamed so (A1; for a chain, part 2's A2, step 5: the
children of each parent can be permuted on their own, each with the tree
under it).  Pairs are tried in the order of their first slot, then of their
second.  A protocol whose parameters each have one sender has no pair and is
safe (A4, which needs no shape of keys).

**The filter** ("Pruning a first-conflict query by its possible
predecessors").  The *positive closure* of a set of events adds, until
nothing changes, the send of every slot not impossible whose teachers each
meet what was added, with its receipt when the receipt is in the set
(Lemma 1).  Starting from every event, the *possible* events are the
closure, less, while any is found, every slot whose send could not be
taught from the closure of the possible events without its send and its
forbidden observations (Lemma 2).  A pair is kept only when the closure of
the possible events, without the second's send, its forbidden observations
and, for a key, its sender's observations of that key, holds the first's
send and teaches the second (Lemma 3); the events it may use are that
closure and the second's send.

**The search for a support** (A3, "Solving the first-conflict question").
A *support* is a set of events closed under M1.  It begins with the two
sends of the pair, and is tried, depth first, the last one pushed first:

* it is refused when it holds an impossible slot, two slots that mint one
  key in one round (M4; the second of a pair on a key is exempt), or, for a
  pair on a key, an observation of that key at the second's sender;
* otherwise its events are ordered: the second's send last, a receipt after
  its send (M1), a send before every forbidden observation of it (M3), and
  a send once each of its inputs has a teacher placed (M2).  In each pass
  every event that can be placed is placed, least first;
* when every event is placed, the order is replayed
  (:meth:`~flint.verifier.constraints.machine.Machine.replay`) and its first
  conflict is the answer;
* when a pass places nothing, every teacher outside the support of a send
  that lacks one, among the events the pair may use, extends the support by
  itself and its send, least first; a teacher in a round no event of the
  support is in counts only for the first such round (A1, renaming).  In a
  chain this is read at each parent: going down the teacher's path, at the
  first position no event of the support is at or under, the teacher counts
  only if that position is the first such child of its parent and the
  teacher's path below it takes the first child at every level.

**At depth.**  The filter and the renaming are used for a chain as for one
round key, on these grounds.  The filter's Lemmas 1 and 2 use only the scope
table and M1 to M3, which part 2's A1 gives row by row for a chain; Lemma 3
uses that a rival mint's sender has observed nothing at or under the earlier
child and that its other guards are those of a fresh mint, which part 2's A3
proves at every depth ("Otherwise no local observation at or below that
child agrees and the other guards reduce to the fresh row").  The renaming,
the first of a pair at the first children and a teacher in the first unused
child, is "Copy symmetry and the last safety limit" read at one parent: part
2's A2, step 5, proves that permuting the children of each parent, each with
its tree, keeps every teacher set, and the pruning theorem's argument that
the first unused copy survives the filter is the same permutation.

**Two kinds** (section 2.4, "The sibling table: pruning, renaming and the
series").  The filter and the renaming hold for the sibling table, read as
that section requires of the code: a position names the kind of each step,
and two positions are one only when their kinds are; the first of a pair is
at copy index zero of its own kind, the test looking at the index alone, so
the first child of the second kind is eligible though it is laid out after
the first kind's; and the first unused child is taken for the task and each
kind on its own, never from a pool of both kinds' indices.  The two kinds
then need nothing here the chain does not: a kind is a level with the task
as its one parent.

**The series** (:func:`series`).  For a protocol whose keys form a chain
(:attr:`~flint.verifier.rounds.Rounds.chain`, the first round key under the task,
each under the one before), the bound of each level is ``min(n, 1 + D)``,
``n`` the number of values of its key's type and ``D`` its count
(:class:`~flint.verifier.rounds.KeyCount`), children of each parent (part 2,
section 2.2's safety theorem).  The series begins with one child at every
level and raises, one at a time, the deepest level below its bound, until
every level is at its bound: ``(1, 1), (1, 2), …, (1, b2), (2, b2), …``.
Each point is decided by :func:`safety`, with its own budget; the series
ends at the first conflict, which is the verdict's run, or at the first point
that does not finish; every point before a conflict was decided with none.
With one round key it is the series of :func:`flint.verifier.search.safety_under_lost`:
rounds 1 up to the number.  For two kinds of round
(:attr:`~flint.verifier.rounds.Rounds.kinds`) the bound of each kind is
``min(n_j, 1 + d_j)`` children of the task, ``d_j`` section 4.1's count
(:attr:`~flint.verifier.rounds.Rounds.keys`), senders included; both kinds are
raised together, at the ``t``-th point each has ``min(t, b_j)``.  The series
reports the first point that admits a conflict, not a shortest run.

**The budget** is ``max_states``, counted in *candidate supports*: each
support the search takes from its stack that it has not tried before for the
same pair counts one, refused or not, over all pairs of one limit.  When one
more would pass the budget, the search stops: not finished.  The count is
the same on both planes for the same protocol.  Nothing else is counted and
no clock is read.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from flint.model.protocol import Protocol
from flint.verifier.rounds import rounds as number_of_rounds
from flint.verifier.runs import Conflict
from flint.verifier.synthetic import domain_size
from flint.verifier.constraints.machine import Machine, Position, indices


@dataclass(frozen=True)
class Found:
    """What the safety search at one limit found."""

    conflict: Conflict | None
    """The first conflict of a run, replayed, or none."""
    tried: int
    """The candidate supports tried (the module's doc)."""
    finished: bool
    """Every pair was decided; false when the budget stopped the search."""


@dataclass(frozen=True)
class _Pair:
    first: int
    second: int
    key: bool
    """The two mint a key in common."""


@dataclass(frozen=True)
class Limit:
    """One point of a :func:`series`: the capacities of the chain's levels,
    or of the two kinds, the candidate supports tried there, and whether it
    finished."""

    capacities: tuple[int, ...]
    tried: int
    finished: bool


@dataclass(frozen=True)
class Series:
    """The safety of a chain, or of two kinds of round, through its series of
    capacities (the module's doc): unsafe when :attr:`conflict` is given,
    safe when every point finished with none, otherwise stopped by the
    budget at the last point."""

    chain: tuple[str, ...]
    """The round keys of a chain, the first under the task, each under the
    one before; none with kinds."""
    kinds: tuple[str, ...]
    """The two kinds of round under the task; none for a chain."""
    bounds: tuple[int, ...]
    """For each level, ``min(n, 1 + D)`` children of each parent; for each
    kind, ``min(n, 1 + d)`` children of the task."""
    limits: tuple[Limit, ...]
    """Each point decided, in order."""
    conflict: Conflict | None
    """The first conflict of a run at the last point, replayed and reduced."""

    @property
    def finished(self) -> bool:
        """Every point was decided; false when the budget stopped one."""
        return all(x.finished for x in self.limits)


Only = Callable[[str, str], bool]
"""Which pairs a query asks about: given the names of the two messages of a
pair, whether to ask.  With it a finished search with no conflict says only
that no pair asked about has a support that can be ordered; a conflict it
returns may be one of a pair not asked about, since a replay reports the
earliest conflict of its run (:mod:`flint.verifier.line_safety` reads it so)."""


def series(protocol: Protocol, *, max_states: int, only: Only | None = None) -> Series:
    """The safety of one task of *protocol*, whose keys form a chain or two
    kinds of round, each point of the series trying at most *max_states*
    candidate supports (the module's doc).  Raises ``ValueError`` when they
    form neither.  With *only*, the pairs asked about are those it accepts."""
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
            found = safety(protocol, inner, rounds=capacities[0], beside=levels[0], max_states=max_states, only=only)
        else:
            found = safety(protocol, inner, rounds=capacities[0], below=levels, max_states=max_states, only=only)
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
    only: Only | None = None,
) -> Found:
    """The first conflict of one task of *protocol* with at most *rounds*
    rounds of the round key *inner* (none for one key level) and either,
    under each round, the levels *below*, each a round key and how many
    children each parent has of it, or *beside* the rounds a second kind of
    round, its key and how many children the task has of it, trying at most
    *max_states* candidate supports (the module's doc).  With *only*, the
    pairs asked about are those it accepts (:data:`Only`)."""
    if max_states < 1:
        raise ValueError(f"max_states must be at least 1, not {max_states}")
    machine = Machine(protocol, inner, rounds, below, beside)
    pairs = _pairs(machine)
    if only is not None:
        pairs = [
            pair for pair in pairs
            if only(machine.slots[pair.first].message.name, machine.slots[pair.second].message.name)
        ]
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
    """The positive closure of *allowed* (the module's doc)."""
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
    """The events that can occur in a run up to its first conflict (Lemma 2)."""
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
    """The events a witness of *pair* may use, or none (Lemma 3)."""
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
    """An order of *support* with the second's send last, or none and the
    teachers outside it of the sends that lack one."""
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
    """Whether *v* is the representative of its class under renaming: at the
    first position on its path that is not *occupied*, the first child of its
    parent not occupied, and the first child at every level below it."""
    for d in range(1, len(v) + 1):
        if v[:d] in occupied:
            continue
        k, child = v[d - 1]
        fresh = next(c for c in range(child + 1) if (*v[: d - 1], (k, c)) not in occupied)
        return child == fresh and not any(c for _, c in v[d:])
    return True
