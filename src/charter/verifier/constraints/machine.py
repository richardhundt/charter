"""Constraint-verifier coverage, event-constraint machine compilation, and run replay.

Implements axioms A1 and A2 from ``docs/theory/verifying_by_constraints_proofs.md``
(record 0021) and their extensions to chains (record 0024;
``docs/theory/key_shapes_proofs.md``, section 2.4) and two sibling round kinds
(record 0025; section 2.4 sibling table). Rule numbers refer to the 0.4 draft.

Protocol coverage (:func:`coverage`):
    All protocols satisfy key integrity (record 0013; model rule ``MSG-8``). A
    protocol is covered iff either:

    * every message carries the full key set and no message both takes and
      mints a key (single key level), or
    * :func:`~charter.verifier.rounds.rounds` returns :attr:`Basis.PROVED`: a
      task with rounds (including record 0023's ``@external`` entry key with a
      single minted child where every message carries both, count 0), a chain
      of keys (:attr:`~charter.verifier.rounds.Rounds.chain`, record 0024), or
      two kinds of round (:attr:`~charter.verifier.rounds.Rounds.kinds`, record
      0025). A task+round protocol whose entry key is neither ``@external`` nor
      minted is not a chain, so its round key is taken from ``number.keys``.

    The model already rejects keyless messages, ``nil``-adorned keys, and
    non-``in`` ``@external`` parameters (record 0026). Uncovered protocols fall
    back to state-space search.

Event-constraint machine (:class:`Machine`; A1, section 2.4):
    Instantiates one task with ``L`` children for the first round key plus
    either nested chain levels ``k1 .. km`` (each with per-parent capacity) or
    a second sibling kind under the task (in protocol key order). Kinds with
    deeper levels raise ``ValueError`` (undecided by record 0025).

    A :data:`Position` is the root-to-node path ``((k, c), ...)`` from the task
    ``()``; positions are laid out in pre-order (task, then each child and its
    subtree; for two kinds, task, first kind's children, then second kind's).
    A :class:`Slot` places a message at every position matching the round keys
    it carries; messages carrying a non-prefix of a chain or both sibling kinds
    raise ``ValueError``. Slot ``i`` owns send event ``2*i`` and receive event
    ``2*i + 1``, represented as bits in integer masks.

    Per the observation scope tables (proofs' scope table; section 2.4), an
    event by a slot's sender counts for that slot iff its position agrees with
    the slot's position on every shared round key and the source does not carry
    a key minted by the slot (a fresh key disagrees). Compiled per slot:

    * ``need`` (M2): teacher event bitmasks for each non-``@external`` ``in`` parameter.
    * ``forbid`` (M3): forbidden-observation bitmask for ``out``/``nil`` parameters
      (excluding the slot's own send).
    * ``exclusive`` (M4): rival same-position slots minting a common key.
    * ``key_observed`` (A3): sender observations of a key the slot mints at or
      below its position, which a rival minter must not have made.
    * ``impossible``: slots with an ``@external`` ``out``/``nil`` or an
      unteachable input.

    M1 (receive follows send) is maintained structurally by every caller.

Synthetic values (:mod:`charter.verifier.synthetic`):
    Initial knowledge uses ``synthetic_value(type, p, 0)`` for ``@external``
    parameters; non-key ``out`` parameters use the message's ordinal index
    among that parameter's producers; non-chain keys use index 0; round keys
    assign ordinal child indices per parent and kind in first-send order,
    capped by finite domain size.

Replay and minimization (:meth:`Machine.replay`, :meth:`Machine.run`):
    Every candidate event order is replayed step by step against
    :mod:`charter.verifier.history`, checking enabling, insertion, dual-minting
    conflicts (R-17A-8), and duplicate non-key productions (R-17A-1). Any
    replay discrepancy raises :class:`ReplayError` (a verifier defect, never a
    verdict). Conflict runs are greedily minimized backwards (removing
    individual receipts, or sends paired with their receipts, while keeping
    both rival sends) whenever the shortened trace still reproduces the exact
    same conflict.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from charter.verifier.history import History, Instance, Refused, insert, is_enabled
from charter.model.models import Adornment, MessageDefinition, ParamType
from charter.model.protocol import Protocol
from charter.verifier.rounds import Basis, rounds
from charter.verifier.runs import Conflict, Move, Step
from charter.verifier.synthetic import domain_size, synthetic_value


class Uncovered(StrEnum):
    """Reason a protocol is not covered by the constraint verifier."""

    KEY_SHAPE = "a shape of keys not covered"
    """Neither single-level nor a proved key shape (e.g., ``PingPongChain``, ``MintedAbove``, ``MiddleKeyLeftOut``)."""


@dataclass(frozen=True)
class Covered:
    """Metadata for a protocol covered by the constraint verifier.

    Attributes:
        round_keys: Round keys in depth order for a chain (empty for single key
            level), or in protocol key order for two sibling kinds.
    """

    round_keys: tuple[str, ...]


def coverage(protocol: Protocol) -> Covered | Uncovered:
    """Determine whether ``protocol`` is covered by the constraint verifier.

    Args:
        protocol: Protocol definition to inspect.

    Returns:
        :class:`Covered` with its ordered round keys, or :class:`Uncovered`.
    """
    keys = {p.name for p in protocol.key_parameters()}
    flat = True
    for m in protocol.messages:
        carried = {mp.name: mp.adornment for mp in m.parameters if mp.name in keys}
        nested = Adornment.IN in carried.values() and Adornment.OUT in carried.values()
        flat = flat and carried.keys() == keys and not nested
    if flat:
        return Covered(())
    number = rounds(protocol)
    if number.basis is not Basis.PROVED:
        return Uncovered.KEY_SHAPE
    return Covered(number.chain or tuple(c.key for c in number.keys))


class ReplayError(ValueError):
    """Raised when a constraint-generated trace fails replay against :mod:`charter.verifier.history`.

    Indicates an internal verifier defect rather than a protocol verdict. Subclasses
    ``ValueError`` (like :class:`~charter.verifier.search.NoVerdict`) so protocol
    application rejects it with the error message.

    Attributes:
        protocol: Name of the protocol whose trace failed replay.
    """

    protocol: str

    def __init__(self, protocol: str, step: int, why: str) -> None:
        super().__init__(f"The verifier's run on protocol '{protocol}' does not replay: at step {step}, {why}")
        self.protocol = protocol


def indices(mask: int) -> Iterator[int]:
    """Yield set bit indices of integer bitmask ``mask`` from least to most significant."""
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


Position = tuple[tuple[str, int], ...]
"""Tree path ``((round_key, child_index), ...)`` from the task root ``()``."""


@dataclass(frozen=True)
class Slot:
    """Message instantiated at a specific tree :data:`Position`.

    Attributes:
        message: Protocol message definition.
        position: Tree position (``()`` for task-level messages).
        ins: ``in``-adorned parameter names.
        outs: ``out``-adorned parameter names.
        nils: ``nil``-adorned parameter names.
    """

    message: MessageDefinition
    position: Position
    ins: frozenset[str]
    outs: frozenset[str]
    nils: frozenset[str]

    @property
    def copy(self) -> int | None:
        """Return the top-level child index for this slot, or ``None`` at the task level."""
        return self.position[0][1] if self.position else None


def _adorned(message: MessageDefinition, adornment: Adornment) -> frozenset[str]:
    """Return parameter names carried by ``message`` with ``adornment``."""
    return frozenset(carried.name for carried in message.parameters if carried.adornment is adornment)


def _slot(message: MessageDefinition, position: Position) -> Slot:
    return Slot(
        message, position,
        _adorned(message, Adornment.IN), _adorned(message, Adornment.OUT), _adorned(message, Adornment.NIL),
    )


class Machine:
    """Compiled event-constraint machine for one task at fixed per-level capacities.

    Args:
        protocol: Covered protocol definition.
        inner: First-level round key name, or ``None`` for a single-level protocol.
        limit: Number of children for ``inner`` (must be at least 1).
        below: Additional nested ``(key, capacity)`` levels for a chain.
        beside: Optional second sibling ``(key, capacity)`` for two kinds of round.

    Attributes:
        protocol: Source protocol definition.
        inner: First round key name, or ``None``.
        limit: Child capacity of ``inner``.
        keys: All protocol key parameter names.
        types: Mapping from parameter name to declared :class:`ParamType`.
        chain: Chain round keys in depth order, or ``()`` for two kinds.
        kinds: Sibling round keys in protocol order, or ``()`` for a chain.
        capacities: Per-level or per-kind child capacities.
        initial: Synthetic initial knowledge for ``@external`` parameters.
        positions: Pre-order tuple of all tree positions.
        slots: All instantiated :class:`Slot` objects in position order.
        task: Slot bitmask of task-level slots.
        starting: Slot bitmask of slots that mint their own position's leaf key.
        place: Mapping ``(parameter, message) -> producer_index`` for synthetic outputs.
        need: Per-slot tuple of teacher event bitmasks (one per non-external ``in``).
        forbid: Per-slot event bitmask of forbidden observations (M3).
        exclusive: Per-slot bitmask of rival same-position slots minting a common key (M4).
        key_observed: Per-slot event bitmask of sender observations of keys minted by the slot (A3).
        impossible: Slot bitmask of statically unsendable slots.
    """

    protocol: Protocol
    inner: str | None
    limit: int
    keys: frozenset[str]
    types: dict[str, ParamType]
    chain: tuple[str, ...]
    """Chain round keys in depth order; empty for two kinds."""
    kinds: tuple[str, ...]
    """Sibling round keys in protocol key order; empty for a chain."""
    capacities: tuple[int, ...]
    """Per-parent capacities for each chain level or sibling kind."""
    initial: dict[str, Any]
    positions: tuple[Position, ...]
    """All tree positions in pre-order starting from ``()``."""
    slots: tuple[Slot, ...]
    _width: int | None
    task: int
    """Slot bitmask of task-level slots."""
    starting: int
    """Slot bitmask of position-starting slots across all depths."""
    place: dict[tuple[str, str], int]
    need: list[tuple[int, ...]]
    """Per-slot tuple of teacher event bitmasks for non-``@external`` inputs in sorted name order."""
    forbid: list[int]
    exclusive: list[int]
    """Per-slot bitmask of same-position rival slots minting a shared key."""
    key_observed: list[int]
    impossible: int
    """Slot bitmask of statically unsendable slots."""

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
        self.types = {p.name: p.type for p in protocol.parameters}
        levels = self._levels(below, beside)
        self.chain = tuple(k for k, _ in levels) if beside is None else ()
        self.kinds = tuple(k for k, _ in levels) if beside is not None else ()
        self.capacities = tuple(n for _, n in levels)
        self._check_capacities(levels)
        self.initial = {
            p.name: synthetic_value(p.type, p.name, 0) for p in protocol.parameters if p.external
        }
        at = self._messages_by_round_keys()
        self.positions = tuple(self._tree(()))
        self.slots = tuple(
            _slot(m, v) for v in self.positions for m in at.get(tuple(k for k, _ in v), ())
        )
        task = len(at.get((), ()))
        self._width = None if self.kinds else (len(self.slots) - task) // limit
        self.task = (1 << task) - 1
        self.starting = sum(
            1 << i for i, s in enumerate(self.slots) if s.position and s.position[-1][0] in s.outs
        )
        self.place = self._places()
        self.need = []
        self.forbid = []
        self.exclusive = []
        self.key_observed = []
        self.impossible = 0
        for i, target in enumerate(self.slots):
            self._compile(i, target)

    def _levels(self, below: Sequence[tuple[str, int]], beside: tuple[str, int] | None) -> tuple[tuple[str, int], ...]:
        """Assemble ``(round_key, capacity)`` pairs for the chain or two sibling kinds."""
        inner, limit = self.inner, self.limit
        if inner is None:
            return ()
        if beside is None:
            return ((inner, limit), *below)
        order = [p.name for p in self.protocol.key_parameters()]
        if order.index(beside[0]) <= order.index(inner):
            raise ValueError(f"'{inner}' and '{beside[0]}' are not two kinds in the protocol's order of keys")
        return ((inner, limit), beside)

    def _check_capacities(self, levels: tuple[tuple[str, int], ...]) -> None:
        """Validate that every level capacity is at least 1 and does not exceed its key's finite domain."""
        for k, n in levels:
            if n < 1:
                raise ValueError(f"the limit of rounds must be at least 1, not {n}")
            size = domain_size(self.types[k])
            if size is not None and n > size:
                raise ValueError(f"'{k}' has {size} values, fewer than {n} rounds")

    def _messages_by_round_keys(self) -> dict[tuple[str, ...], list[MessageDefinition]]:
        """Group protocol messages by the tuple of round keys they carry, validating shape conformance."""
        at: dict[tuple[str, ...], list[MessageDefinition]] = {}
        for m in self.protocol.messages:
            carried = tuple(k for k in self.chain + self.kinds if any(mp.name == k for mp in m.parameters))
            if len(carried) > 1 and self.kinds:
                raise ValueError(f"{m.name} carries {', '.join(carried)}, both kinds of round")
            if carried != self.chain[: len(carried)] and not self.kinds:
                raise ValueError(f"{m.name} carries {', '.join(carried)}, not a prefix of the round keys")
            at.setdefault(carried, []).append(m)
        return at

    def _places(self) -> dict[tuple[str, str], int]:
        """Map each ``(parameter, message)`` pair to the message's ordinal index among producers of that parameter."""
        place: dict[tuple[str, str], int] = {}
        for p in self.protocol.parameters:
            producers = [m.name for m in self.protocol.messages if any(
                mp.name == p.name and mp.adornment is Adornment.OUT for mp in m.parameters
            )]
            for n, name in enumerate(producers):
                place[(p.name, name)] = n
        return place

    def _tree(self, v: Position) -> Iterator[Position]:
        """Yield ``v`` followed by its descendant positions in pre-order."""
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
                continue  # Source disagrees on a shared round key.
            if minted & carries:
                observed |= local
                continue  # Freshly minted key disagrees with any prior observation of that key.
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
        """Number of slots per top-level round (including its subtree).

        Defined only for single-level and chain machines (not two sibling kinds);
        the same restriction applies to :meth:`offset`, :meth:`copy`, and :meth:`profile`.
        """
        if self._width is None:
            raise ValueError(f"the rounds of '{self.protocol.name}' are two kinds, not one key's")
        return self._width

    def offset(self, c: int) -> int:
        """Return the starting slot index for top-level round ``c``."""
        return self.task.bit_length() + c * self.width

    def copy(self, c: int) -> int:
        """Return the slot bitmask covering top-level round ``c``."""
        return ((1 << self.width) - 1) << self.offset(c)

    def profile(self, sent: int, c: int) -> int:
        """Extract the zero-shifted slot bitmask of round ``c`` from ``sent``."""
        return sent >> self.offset(c) & (1 << self.width) - 1

    # -- replay -----------------------------------------------------------------

    def key_values(self, slot: Slot, names: Mapping[Position, int]) -> dict[str, Any]:
        """Compute synthetic key bindings for ``slot`` using ordinal ``names`` for each prefix position."""
        v = slot.position
        child = {k: names[v[:d]] for d, (k, _) in enumerate(v, 1)}
        return {
            k: synthetic_value(self.types[k], k, child.get(k, 0))
            for mp in slot.message.parameters
            if (k := mp.name) in self.keys
        }

    def replay(self, order: Sequence[int]) -> Conflict:
        """Replay ``order`` to its first conflict, minimize the trace, and return the :class:`Conflict`.

        Args:
            order: Sequence of machine event IDs (``2*i`` send, ``2*i + 1`` receive).

        Returns:
            Minimized :class:`Conflict` witness verified against :mod:`charter.verifier.history`.

        Raises:
            ReplayError: If ``order`` fails replay or produces no conflict.
        """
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
        """Replay a conflict-free, fully drained event sequence ``order`` through reference history rules.

        Args:
            order: Sequence of machine event IDs expected to finish with no
                conflict and no messages left in flight.

        Returns:
            Tuple ``(steps, histories)`` where ``histories`` maps sorted role
            names to their final :class:`History`.

        Raises:
            ReplayError: If any step fails replay, encounters a conflict, or
                leaves a message in flight.
        """
        reached = self._play(order)
        if isinstance(reached, _Failed):
            raise ReplayError(self.protocol.name, reached.step, reached.why)
        if isinstance(reached, _Reached):
            raise ReplayError(self.protocol.name, reached.used, f"the run meets a conflict on '{reached.conflict.parameter}'")
        if reached.flight:
            raise ReplayError(self.protocol.name, len(order), "a message is still in flight at its end")
        return reached.run, dict(sorted(reached.histories.items()))

    def _play(self, order: Sequence[int]) -> _Reached | _Failed | _Ended:
        """Execute a single replay pass of ``order`` up to its first conflict, failure, or completion."""
        return _Replay(self).play(order)


class _Replay:
    """Stateful reference-semantics replay runner for a :class:`Machine` event sequence."""

    machine: Machine
    histories: dict[str, History]
    sent: list[tuple[int, Slot, Instance]]
    """Chronological list of ``(send_event, slot, instance)`` tuples."""
    flight: dict[int, Instance]
    """In-flight instances keyed by slot index."""
    run: list[Step]
    names: dict[Position, int]
    children: dict[tuple[Position, str], int]
    """Next fresh ordinal index per ``(parent_position, child_key)``."""

    def __init__(self, machine: Machine) -> None:
        self.machine = machine
        self.histories = {r.name: History((), machine.initial) for r in machine.protocol.roles}
        self.sent = []
        self.flight = {}
        self.run = []
        self.names = {}
        self.children = {}

    def play(self, order: Sequence[int]) -> _Reached | _Failed | _Ended:
        for n, event in enumerate(order, 1):
            slot = self.machine.slots[event // 2]
            self._name_the_positions_of(slot)
            keys = self.machine.key_values(slot, self.names)
            if event % 2:
                stopped: _Reached | _Failed | None = self._receive(n, event, slot, keys)
            else:
                stopped = self._send(n, event, slot, keys)
            if stopped is not None:
                return stopped
        return _Ended(tuple(self.run), self.histories, bool(self.flight))

    def _name_the_positions_of(self, slot: Slot) -> None:
        """Assign first-seen child ordinals to any unnamed ancestor positions of ``slot``."""
        for d in range(1, len(slot.position) + 1):
            v = slot.position[:d]
            if v not in self.names:
                self.names[v] = self.children.get((v[:-1], v[-1][0]), 0)
                self.children[(v[:-1], v[-1][0])] = self.names[v] + 1

    def _receive(self, n: int, event: int, slot: Slot, keys: dict[str, Any]) -> _Failed | None:
        m = slot.message
        t = self.flight.pop(event // 2, None)
        if t is None:
            return _Failed(n, f"the receipt of {m.name}, which is not in flight")
        try:
            self.histories[m.receiver] = insert(self.machine.protocol, self.histories[m.receiver], t)
        except Refused as refused:
            return _Failed(n, f"{m.receiver} refuses {m.name}: {refused}")
        self.run.append(Step(Move.RECEIVE, m.name, keys))
        return None

    def _send(self, n: int, event: int, slot: Slot, keys: dict[str, Any]) -> _Reached | _Failed | None:
        machine = self.machine
        m = slot.message
        mine = self.histories[m.sender]
        inputs = self._inputs(n, m, keys, mine)
        if isinstance(inputs, _Failed):
            return inputs
        minted = [mp.name for mp in m.parameters if mp.adornment is Adornment.OUT and mp.name in machine.keys]
        reached = self._second_minting(n, m, mine, inputs, minted)
        if reached is not None:
            return reached
        values = {**inputs, **{k: keys[k] for k in minted}}
        for p in m.parameters:
            if p.adornment is Adornment.OUT and p.name not in machine.keys:
                values[p.name] = synthetic_value(machine.types[p.name], p.name, machine.place[(p.name, m.name)])
        t = Instance(m.name, values)
        if not is_enabled(machine.protocol, mine, t):
            return _Failed(n, f"{m.name} is not enabled for {m.sender}")
        self.run.append(Step(Move.SEND, m.name, keys))
        reached = self._second_production(n, m, keys, t)
        if reached is not None:
            return reached
        try:
            self.histories[m.sender] = insert(machine.protocol, mine, t)
        except Refused as refused:
            return _Failed(n, f"{m.sender} refuses its own {m.name}: {refused}")
        self.sent.append((event, slot, t))
        self.flight[event // 2] = t
        return None

    def _inputs(self, n: int, m: MessageDefinition, keys: dict[str, Any], mine: History) -> dict[str, Any] | _Failed:
        """Resolve ``in`` parameter values for ``m`` from keys, initial knowledge, or ``mine``."""
        initial = self.machine.initial
        inputs: dict[str, Any] = {}
        for mp in m.parameters:
            p = mp.name
            if mp.adornment is not Adornment.IN:
                continue
            if p in keys:
                inputs[p] = keys[p]
            elif p in initial:
                inputs[p] = initial[p]
            else:
                teacher = next((
                    s for s in mine.instances
                    if p in s.values and all(s.values[k] == v for k, v in keys.items() if k in s.values)
                ), None)
                if teacher is None:
                    return _Failed(n, f"{m.sender} sends {m.name} and knows no value of '{p}'")
                inputs[p] = teacher.values[p]  # None is a valid value for nullable types.
        return inputs

    def _second_minting(
        self, n: int, m: MessageDefinition, mine: History, inputs: dict[str, Any], minted: list[str],
    ) -> _Reached | None:
        """Check for a dual-role key-minting conflict (R-17A-8) against previously sent instances."""
        machine = self.machine
        for k in minted:
            for at, earlier, prior in self.sent:
                if earlier.message.sender == m.sender or k not in earlier.outs:
                    continue
                if any(prior.values[x] != v for x, v in inputs.items() if x in machine.keys and x in prior.values):
                    continue
                picked = {o: prior.values[o] for o in minted if o in prior.values}
                second = Instance(m.name, {**inputs, **picked})
                if is_enabled(machine.protocol, mine, second):
                    self.run.append(Step(Move.SEND, m.name, {x: v for x, v in second.values.items() if x in machine.keys}))
                    home = {x: v for x, v in inputs.items() if x in machine.keys}
                    return _Reached(Conflict(k, home, prior, second, tuple(self.run), m.sender), n, at)
        return None

    def _second_production(self, n: int, m: MessageDefinition, keys: dict[str, Any], t: Instance) -> _Reached | None:
        """Check for a duplicate non-key parameter production (R-17A-1) against previously sent instances."""
        for p in m.parameters:
            if p.adornment is not Adornment.OUT or p.name in self.machine.keys:
                continue
            for at, _, prior in self.sent:
                if p.name in prior.values and all(
                    prior.values[k] == v for k, v in keys.items() if k in prior.values
                ):
                    return _Reached(Conflict(p.name, keys, prior, t, tuple(self.run), None), n, at)
        return None


@dataclass(frozen=True)
class _Reached:
    """Replay outcome when a conflict is reached at 1-based step ``used`` (with rival first send ``first``)."""

    conflict: Conflict
    used: int
    first: int


@dataclass(frozen=True)
class _Ended:
    """Replay outcome when the event sequence finishes without conflict."""

    run: tuple[Step, ...]
    histories: dict[str, History]
    flight: bool


@dataclass(frozen=True)
class _Failed:
    """Replay outcome when an invariant fails at 1-based event index ``step``."""

    step: int
    why: str
