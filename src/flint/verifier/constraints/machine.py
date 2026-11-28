"""Which protocols the constraints cover, the machine of one task, and the
replay of its runs (records 0021 and 0024; the proofs' A1 and A2).

Section numbers are those of ``docs/theory/verifying_by_constraints_proofs.md``
("the proofs"); rule numbers those of the 0.4 draft.  The Rust plane has the
same module (``flint_wire::constraints::machine``).

**Covered** (:func:`coverage`), read from the protocol alone: it passes
record 0013 (:func:`~flint.model.integrity.check_key_integrity` gives no
error), and either every message carries the whole key and none takes one key while
minting another (one key level), or :func:`~flint.verifier.rounds.rounds` gives
the basis *proved*: a task and its rounds, or (record 0023) one
``@external`` key, the only entry key, with one key minted under it, every
message carrying both, which ``rounds`` gives as *proved* with a count of
zero; or a chain of keys (record 0024), with the chain's keys below the
first as its round keys (:attr:`~flint.verifier.rounds.Rounds.chain`); or a
task with two kinds of round (record 0025), with the two as its round keys
(:attr:`~flint.verifier.rounds.Rounds.kinds`).  A task
with rounds whose entry key no message mints and is not ``@external`` is no
chain, and its round key is its one key minted under another, as before.
The model already refuses a message with no key, a key adorned ``nil``,
and an ``@external`` parameter adorned other than ``in`` (record 0026).  Everything else is not covered, and keeps the search.

**The machine** (A1; for a chain of keys, record 0024 and section 2.4 of
``docs/theory/key_shapes_proofs.md``; for two kinds of round, record 0025
and that section's sibling table) of one task, at a limit of ``L`` rounds of
the round key and either, under each round, the levels below it, if any: the
*chain* ``k1 .. km`` of round keys, each minted under the ones before it; or,
beside the rounds, a second *kind* of round under the task, the two
*kinds* in the protocol's order of keys.  Each round key has a *capacity*,
how many children every parent has of it (``L`` for ``k1``).  Kinds with
levels below them are refused (``ValueError``): the record does not decide
that shape.  A *position* is the path from the task, ``()``, down: each step
the round key it is of and the child's index under its parent, ``(k, c)``;
two positions are one only when their keys are.  The positions are laid
out each followed by the tree under it: the task, round 0 and every
position under it, round 1, and so on; with kinds, the task, the first
kind's children, then the second's.  A *slot* is a message at a position: a
message sits at each position whose steps are of the round keys it carries,
in order (``k1 .. ki`` at depth ``i``, one kind at that kind's children), one
that carries none at the task, the protocol's order at each position; a
message whose round keys are not a prefix of the chain, or that carries
both kinds, is refused (``ValueError``).  With one round key this is one
slot for each message that does not carry it (a task-level message), and for
each round ``0 .. L-1`` one for each message that carries it.  Slot ``i``
has two events, its send ``2i`` and its receipt ``2i + 1``; a set of events
is a mask of those bits.  Which observations at a sender count for a slot
(the proofs' scope table; section 2.4's observation tables, row by row): a
send by the slot's sender or a receipt by it, of a slot whose position
agrees with the slot's own on every round key both carry, the same child of
it; an observation that carries a key the slot mints counts for nothing,
since a fresh value disagrees with it.  In a chain two positions agree
exactly when one is on the path to the other, so a slot that mints nothing
at a position counts the path to it and everything under it, and a slot
that mints a child counts the path to its parent.  With kinds a slot counts
the task's observations and every child of the other kind, and of its own
kind only its own child.  From that table, for each slot:

* its *teachers*: for each ``in`` parameter the initial knowledge does not
  carry, the counting observations that carry it (M2);
* its *forbidden* observations: the counting observations that carry one of
  its ``out`` or ``nil`` parameters, its own send left out (M3);
* the slots at its position that mint a key it mints, of which at most one
  is sent (M4), and the observations of the key it mints, at its position or
  under it, which the second of two roles that mint one key must not have
  made (A3);
* *impossible*: an ``out`` or ``nil`` parameter the initial knowledge
  carries, or an input no observation teaches.

M1 (a receipt follows its send) is kept by every set of events built: a
receipt is never chosen without its send.

**Values**, the search's (:mod:`flint.model.synthetic`): the initial
knowledge is ``synthetic_value(type, p, 0)`` for every outside parameter; a
non-key ``out`` takes ``synthetic_value(type, p, i)``, ``i`` the place of
the message among the messages that bind ``p`` ``out``; a key not on the
chain takes its first value; a round key takes its ``n``-th, ``n`` its
child's number under its parent, children numbered in the order the run
first sends at them, each parent counting on its own for each kind.  A type with finitely
many values gives a parent no more children than it has values.

**The replay** (:meth:`Machine.replay`, :meth:`Machine.run`).  Every run is
replayed step by step through :mod:`flint.verifier.history` before it is
returned: each send enabled for its sender
(:func:`~flint.verifier.history.is_enabled`) and inserted into its history, each
receipt of an instance then in flight inserted into its receiver's.  At each
send, first the test of two roles that mint one key (R-17A-8), against every
earlier send in the order sent; then the second value (R-17A-1).  The first
conflict ends the run, also before the send the query aimed at.  A run of a
conflict that does not replay, or that ends with no conflict, raises
:class:`ReplayError`: a defect of the verifier, never a verdict.  So does a
run to a state that fails liveness (:mod:`.sets`) that does not replay,
meets a conflict, or leaves a message in flight.

**The run is reduced** before it is returned, so that no step can be left
out.  Going from the last step before the conflicting send back to the
first, each step is tried once: a receipt is left out (its message then
stays in flight), a send is left out with its receipt.  The two rival sends
are never left out.  A removal is kept when the shorter run still replays
and ends with the same conflicting send: the same parameter, home, first
and second, and the same sender.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from flint.verifier.history import History, Instance, Refused, insert, is_enabled
from flint.model.integrity import Severity, check_key_integrity
from flint.model.models import Designation, MessageDefinition
from flint.model.protocol import Protocol
from flint.verifier.rounds import Basis, rounds
from flint.verifier.runs import Conflict, Move, Step
from flint.model.synthetic import domain_size, synthetic_value


class Uncovered(StrEnum):
    """Why the constraints do not cover a protocol."""

    KEY_INTEGRITY = "key integrity"
    """Record 0013 is broken."""
    KEY_SHAPE = "a shape of keys not covered"
    """Neither one key level nor a proved shape: a message takes one key
    while minting another, or some message does not carry the whole key, and
    the basis is not proved (``EntryGrid``, ``TwoEntries``, ``PairPartial``)."""


@dataclass(frozen=True)
class Covered:
    """A covered protocol and its round keys, in the chain's order, the
    first under the task, each under the one before: none for one key level,
    one for a task with rounds, more for a chain; for two kinds of round,
    the two in the protocol's order of keys."""

    round_keys: tuple[str, ...]


def coverage(protocol: Protocol) -> Covered | Uncovered:
    """Whether the constraints cover *protocol*, and why not (the module's
    doc)."""
    if any(v.severity is Severity.ERROR for v in check_key_integrity(protocol)):
        return Uncovered.KEY_INTEGRITY
    keys = {p.name for p in protocol.key_parameters()}
    flat = True
    for m in protocol.messages:
        carried = {mp.name: mp.is_ for mp in m.parameters if mp.name in keys}
        nested = Designation.IN in carried.values() and Designation.OUT in carried.values()
        flat = flat and carried.keys() == keys and not nested
    if flat:
        return Covered(())
    number = rounds(protocol)
    if number.basis is not Basis.PROVED:
        return Uncovered.KEY_SHAPE
    return Covered(number.chain or tuple(c.key for c in number.keys))


class ReplayError(ValueError):
    """A run of the constraints that does not replay through
    :mod:`flint.verifier.history`: a defect of the verifier, never a verdict.
    It names the protocol and the step.  A ``ValueError``, as
    :class:`~flint.verifier.search.NoVerdict` is, so a protocol being applied is
    refused with its text.  Rust:
    ``flint_wire::constraints::machine::ReplayError``, with the same text."""

    def __init__(self, protocol: str, step: int, why: str) -> None:
        super().__init__(f"The verifier's run on protocol '{protocol}' does not replay: at step {step}, {why}")
        self.protocol = protocol


def indices(mask: int) -> Iterator[int]:
    """The bits of *mask*, least first."""
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


Position = tuple[tuple[str, int], ...]
"""A position in the tree of one task: the path from the task (``()``)
down, each step the round key it is of and the child's index under its
parent."""


@dataclass(frozen=True)
class Slot:
    """A message and its key binding: the message at *position*, at the task
    when it carries no round key."""

    message: MessageDefinition
    position: Position
    ins: frozenset[str]
    outs: frozenset[str]
    nils: frozenset[str]

    @property
    def copy(self) -> int | None:
        """The child index of the position's first step: the round of the
        first round key, or of its kind, the slot is in; none at the task."""
        return self.position[0][1] if self.position else None


def _slot(m: MessageDefinition, position: Position) -> Slot:
    def named(d: Designation) -> frozenset[str]:
        return frozenset(mp.name for mp in m.parameters if mp.is_ is d)

    return Slot(m, position, named(Designation.IN), named(Designation.OUT), named(Designation.NIL))


class Machine:
    """The machine of one task of *protocol* at *limit* rounds of the round
    key *inner*, none for one key level, and either under each round the
    levels *below*, each a round key and how many children each parent has
    of it, or *beside* the rounds a second kind of round under the task, its
    key and how many children the task has of it (the module's doc)."""

    def __init__(
        self,
        protocol: Protocol,
        inner: str | None,
        limit: int,
        below: Sequence[tuple[str, int]] = (),
        beside: tuple[str, int] | None = None,
    ) -> None:
        if limit < 1:
            raise ValueError(f"the limit of rounds must be at least 1, not {limit}")
        if inner is None and (below or beside is not None):
            raise ValueError("levels below the rounds need a round key")
        if below and beside is not None:
            raise ValueError("two kinds of round with levels below them: record 0025 does not decide that shape")
        self.protocol = protocol
        self.inner = inner
        self.limit = limit
        self.keys = frozenset(p.name for p in protocol.key_parameters())
        self.types = {p.name: p.datatype for p in protocol.parameters}
        levels: tuple[tuple[str, int], ...] = ()
        if inner is not None:
            levels = ((inner, limit), *below) if beside is None else ((inner, limit), beside)
            order = [p.name for p in protocol.key_parameters()]
            if beside is not None and order.index(beside[0]) <= order.index(inner):
                raise ValueError(f"'{inner}' and '{beside[0]}' are not two kinds in the protocol's order of keys")
        self.chain: tuple[str, ...] = tuple(k for k, _ in levels) if beside is None else ()
        """The round keys of a chain, the first under the task, each under the
        one before; none with kinds."""
        self.kinds: tuple[str, ...] = tuple(k for k, _ in levels) if beside is not None else ()
        """The two kinds of round under the task, in the protocol's order of
        keys; none for a chain."""
        self.capacities: tuple[int, ...] = tuple(n for _, n in levels)
        """How many children each parent has at each level of the chain, or
        the task of each kind."""
        for k, n in levels:
            if n < 1:
                raise ValueError(f"the limit of rounds must be at least 1, not {n}")
            size = domain_size(self.types[k])
            if size is not None and n > size:
                raise ValueError(f"'{k}' has {size} values, fewer than {n} rounds")
        self.initial: dict[str, Any] = {
            p.name: synthetic_value(p.datatype, p.name, 0) for p in protocol.parameters if p.is_ is Designation.IN
        }
        at: dict[tuple[str, ...], list[MessageDefinition]] = {}
        for m in protocol.messages:
            carried = tuple(k for k in self.chain + self.kinds if any(mp.name == k for mp in m.parameters))
            if len(carried) > 1 and self.kinds:
                raise ValueError(f"{m.name} carries {', '.join(carried)}, both kinds of round")
            if carried != self.chain[: len(carried)] and not self.kinds:
                raise ValueError(f"{m.name} carries {', '.join(carried)}, not a prefix of the round keys")
            at.setdefault(carried, []).append(m)
        self.positions: tuple[Position, ...] = tuple(self._tree(()))
        """Every position, the task first, each followed by the tree under it."""
        self.slots: tuple[Slot, ...] = tuple(
            _slot(m, v) for v in self.positions for m in at.get(tuple(k for k, _ in v), ())
        )
        task = len(at.get((), ()))
        self._width = None if self.kinds else (len(self.slots) - task) // limit
        self.task = (1 << task) - 1
        """The task-level slots (a mask of slots)."""
        self.starting = sum(
            1 << i for i, s in enumerate(self.slots) if s.position and s.position[-1][0] in s.outs
        )
        """The slots that start a position, at every depth (a mask of slots)."""
        self.place: dict[tuple[str, str], int] = {}
        for p in protocol.parameters:
            producers = [m.name for m in protocol.messages if any(
                mp.name == p.name and mp.is_ is Designation.OUT for mp in m.parameters
            )]
            for n, name in enumerate(producers):
                self.place[(p.name, name)] = n
        self.need: list[tuple[int, ...]] = []
        """For each slot, the teachers of each input the initial knowledge
        does not carry, inputs by name."""
        self.forbid: list[int] = []
        self.exclusive: list[int] = []
        """For each slot, the other slots of its round, or of the task, that
        mint a key it mints (a mask of slots, not of events)."""
        self.key_observed: list[int] = []
        self.impossible = 0
        """The slots that can never be sent (a mask of slots)."""
        for i, target in enumerate(self.slots):
            self._compile(i, target)

    def _tree(self, v: Position) -> Iterator[Position]:
        """*v* and every position under it, each followed by its own: under
        the task each kind's children in turn, under a position of a chain
        its next round key's."""
        yield v
        if self.kinds and not v:
            under = tuple(zip(self.kinds, self.capacities, strict=True))
        elif len(v) < len(self.chain):
            under = ((self.chain[len(v)], self.capacities[len(v)]),)
        else:
            under = ()
        for k, n in under:
            for c in range(n):
                yield from self._tree((*v, (k, c)))

    def _compile(self, i: int, target: Slot) -> None:
        inputs = sorted(target.ins - self.initial.keys())
        teachers = dict.fromkeys(inputs, 0)
        forbidden = observed = exclusive = 0
        minted = target.outs & self.keys
        child = dict(target.position)
        for j, source in enumerate(self.slots):
            carries = source.ins | source.outs
            if j != i and source.position == target.position and source.outs & minted:
                exclusive |= 1 << j
            local = 0
            if source.message.sender == target.message.sender:
                local |= 1 << (2 * j)
            if source.message.receiver == target.message.sender:
                local |= 1 << (2 * j + 1)
            if not local or j == i or any(child.get(k, c) != c for k, c in source.position):
                continue  # an observation at another child of a key both carry disagrees on it
            if minted & carries:
                observed |= local
                continue  # a fresh value of the key disagrees with it
            for p in inputs:
                if p in carries:
                    teachers[p] |= local
            if (target.outs | target.nils) & carries:
                forbidden |= local
        self.need.append(tuple(teachers[p] for p in inputs))
        self.forbid.append(forbidden)
        self.exclusive.append(exclusive)
        self.key_observed.append(observed)
        if (target.outs | target.nils) & self.initial.keys() or 0 in teachers.values():
            self.impossible |= 1 << i

    @property
    def width(self) -> int:
        """The slots of one round with every position under it; round ``c``'s
        are ``offset(c)`` on.  Defined for one first-level key, not for two
        kinds; so are :meth:`offset`, :meth:`copy` and :meth:`profile`."""
        if self._width is None:
            raise ValueError(f"the rounds of '{self.protocol.name}' are two kinds, not one key's")
        return self._width

    def offset(self, c: int) -> int:
        """The first slot of round *c*."""
        return self.task.bit_length() + c * self.width

    def copy(self, c: int) -> int:
        """The slots of round *c* (a mask of slots)."""
        return ((1 << self.width) - 1) << self.offset(c)

    def profile(self, sent: int, c: int) -> int:
        """Which slots of round *c* the mask of slots *sent* holds, the
        round's first slot as bit 0."""
        return sent >> self.offset(c) & (1 << self.width) - 1

    # -- the replay -------------------------------------------------------------

    def key_values(self, slot: Slot, names: Mapping[Position, int]) -> dict[str, Any]:
        """The values of the keys *slot* carries, each position on its path
        named by *names*: the round key of the ``d``-th step takes the value
        ``names[position[:d]]``, every other key its first."""
        v = slot.position
        child = {k: names[v[:d]] for d, (k, _) in enumerate(v, 1)}
        return {
            k: synthetic_value(self.types[k], k, child.get(k, 0))
            for mp in slot.message.parameters
            if (k := mp.name) in self.keys
        }

    def replay(self, order: Sequence[int]) -> Conflict:
        """Replay *order*, a sequence of events, through the rules, cut it at
        the first conflict it reaches, reduce it, and return that conflict
        with the reduced run (the module's doc).  Raises
        :class:`ReplayError`."""
        reached = self._play(order)
        if isinstance(reached, _Ended):
            raise ReplayError(self.protocol.name, len(order), "the run ends with no conflict")
        if isinstance(reached, _Failed):
            raise ReplayError(self.protocol.name, reached.step, reached.why)
        events = list(order[:reached.used])
        keep = {events[-1], reached.first}
        for at in range(len(events) - 2, -1, -1):
            event = events[at]
            if event in keep:
                continue
            left_out = {event} if event % 2 else {event, event + 1}
            shorter = [e for e in events if e not in left_out]
            again = self._play(shorter)
            if isinstance(again, _Reached) and again.used == len(shorter) and again.conflict.parameter == (
                reached.conflict.parameter
            ) and (again.conflict.home, again.conflict.first, again.conflict.second, again.conflict.sender) == (
                reached.conflict.home, reached.conflict.first, reached.conflict.second, reached.conflict.sender
            ):
                events, reached = shorter, again
        return reached.conflict

    def run(self, order: Sequence[int]) -> tuple[tuple[Step, ...], dict[str, History]]:
        """Replay *order*, which reaches no conflict and leaves nothing in
        flight, through the rules: its run, and every role's history at its
        end, by role name in sorted order.  Raises :class:`ReplayError`."""
        reached = self._play(order)
        if isinstance(reached, _Failed):
            raise ReplayError(self.protocol.name, reached.step, reached.why)
        if isinstance(reached, _Reached):
            raise ReplayError(self.protocol.name, reached.used, f"the run meets a conflict on '{reached.conflict.parameter}'")
        if reached.flight:
            raise ReplayError(self.protocol.name, len(order), "a message is still in flight at its end")
        return reached.run, dict(sorted(reached.histories.items()))

    def _play(self, order: Sequence[int]) -> _Reached | _Failed | _Ended:
        """Replay *order* up to its first conflict, or say where it fails."""
        name = self.protocol.name
        histories = {r.name: History((), self.initial) for r in self.protocol.roles}
        sent: list[tuple[int, Slot, Instance]] = []
        flight: dict[int, Instance] = {}
        run: list[Step] = []
        names: dict[Position, int] = {}
        children: dict[tuple[Position, str], int] = {}  # for each parent and kind, its children named so far
        for n, event in enumerate(order, 1):
            i = event // 2
            slot = self.slots[i]
            m = slot.message
            for d in range(1, len(slot.position) + 1):
                v = slot.position[:d]
                if v not in names:
                    names[v] = children.get((v[:-1], v[-1][0]), 0)
                    children[(v[:-1], v[-1][0])] = names[v] + 1
            keys = self.key_values(slot, names)
            if event % 2:
                t = flight.pop(i, None)
                if t is None:
                    return _Failed(n, f"the receipt of {m.name}, which is not in flight")
                try:
                    histories[m.receiver] = insert(self.protocol, histories[m.receiver], t)
                except Refused as refused:
                    return _Failed(n, f"{m.receiver} refuses {m.name}: {refused}")
                run.append(Step(Move.RECEIVE, m.name, keys))
                continue
            mine = histories[m.sender]
            inputs: dict[str, Any] = {}
            for mp in m.parameters:
                p = mp.name
                if mp.is_ is not Designation.IN:
                    continue
                if p in keys:
                    inputs[p] = keys[p]
                elif p in self.initial:
                    inputs[p] = self.initial[p]
                else:
                    teacher = next((
                        s for s in mine.instances
                        if p in s.values and all(s.values[k] == v for k, v in keys.items() if k in s.values)
                    ), None)
                    if teacher is None:
                        return _Failed(n, f"{m.sender} sends {m.name} and knows no value of '{p}'")
                    inputs[p] = teacher.values[p]  # null is a value a nullable type carries
            minted = [mp.name for mp in m.parameters if mp.is_ is Designation.OUT and mp.name in self.keys]
            for k in minted:
                for at, earlier, prior in sent:
                    if earlier.message.sender == m.sender or k not in earlier.outs:
                        continue
                    if any(prior.values[x] != v for x, v in inputs.items() if x in self.keys and x in prior.values):
                        continue
                    picked = {o: prior.values[o] for o in minted if o in prior.values}
                    second = Instance(m.name, {**inputs, **picked})
                    if is_enabled(self.protocol, mine, second):
                        run.append(Step(Move.SEND, m.name, {x: v for x, v in second.values.items() if x in self.keys}))
                        home = {x: v for x, v in inputs.items() if x in self.keys}
                        return _Reached(Conflict(k, home, prior, second, tuple(run), m.sender), n, at)
            values = {**inputs, **{k: keys[k] for k in minted}}
            for p in m.parameters:
                if p.is_ is Designation.OUT and p.name not in self.keys:
                    values[p.name] = synthetic_value(self.types[p.name], p.name, self.place[(p.name, m.name)])
            t = Instance(m.name, values)
            if not is_enabled(self.protocol, mine, t):
                return _Failed(n, f"{m.name} is not enabled for {m.sender}")
            run.append(Step(Move.SEND, m.name, keys))
            for p in m.parameters:
                if p.is_ is not Designation.OUT or p.name in self.keys:
                    continue
                for at, _, prior in sent:
                    if p.name in prior.values and all(
                        prior.values[k] == v for k, v in keys.items() if k in prior.values
                    ):
                        return _Reached(Conflict(p.name, keys, prior, t, tuple(run), None), n, at)
            try:
                histories[m.sender] = insert(self.protocol, mine, t)
            except Refused as refused:
                return _Failed(n, f"{m.sender} refuses its own {m.name}: {refused}")
            sent.append((event, slot, t))
            flight[i] = t
        return _Ended(tuple(run), histories, bool(flight))


@dataclass(frozen=True)
class _Reached:
    """A replay that reached *conflict* at its *used*-th event; *first* is
    the event of the conflict's first send."""

    conflict: Conflict
    used: int
    first: int


@dataclass(frozen=True)
class _Ended:
    """A replay that reached its end with no conflict: the run, every
    role's history, and whether anything is in flight."""

    run: tuple[Step, ...]
    histories: dict[str, History]
    flight: bool


@dataclass(frozen=True)
class _Failed:
    """A replay that fails at its *step*-th event, and why."""

    step: int
    why: str
