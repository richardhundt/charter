"""Whether a protocol completes on one record (the specification's section 8.3).

**Not used by the verdict since 2026-12-01.**  The verdict is for agents
that each keep a record (:mod:`flint.verifier.verdict`).  This module is for
one record of a whole enactment, with the engine as it was until that day.
It is kept until it is removed, with its tests.

A protocol completes when each reached record can still reach a record that
is done.  This module decides that for three shapes of protocol, on the
compiled machine of the solver (:class:`flint.verifier.constraints.machine.Machine`),
with every message received at the moment it is sent.  It does not call the
engine while it searches.

What it rests on: the proof reader's answers of 2026-11-30.  The ninth
(``docs/theory/one_record_solver_proofs.md``) is for the first two shapes,
the tenth (``docs/theory/round_mint_solver_proofs.md``) for the third, and
the eighth (``docs/theory/one_line_walk_proofs.md``) for the numbers of
rounds.  The proofs are by hand; no machine checked them.
``tests/verdict/test_completion.py`` compares each step and each answer of
this module with the engine.

**The three shapes** (:func:`shape`), the first that fits.

* *One level*: each message has each key of the protocol, and no message
  has a key as an input and another key as an output.
* *A task and its rounds*: the keys are the entry keys and one more key,
  the *round key*; each message has each entry key; no message that has
  the round key mints an entry key.
* *One round key*: exactly one key is not an entry key, the round key.  A
  message can have some of the entry keys, and a message that has the
  round key can mint an entry key.

A protocol of another shape gets no answer here: it has two or more keys
that are not entry keys, or it has none and is not of one level.

**A cell** is a message of the task, or a message of a round at one round:
a slot of the machine.  A set of cells stands for a record.  Two sets that
differ by the names of the rounds are one set (:meth:`Cells.canonical`).

**A step** adds one cell to a set (:meth:`Cells.steps`).  The cell is not in
the set and is not impossible; no cell of the set excludes it (two mints of
one key at one place); each of its inputs has a teacher in the set; no cell
of the set gives a forbidden observation for it.  Those are the machine's
masks.  Two more tests are not in the machine.  No cell of the set at the
same place produces a non-key that the cell produces (the ninth answer,
section 1).  And no cell of the set, at any place, mints an entry key that
the cell mints: a record mints an entry key once (``OUT-11``; the tenth
answer, section 1).  With the two, a step is exactly a transaction that the
engine accepts, also for a protocol that is not safe.

A step is tested before the set that it leads to is recorded.  A set that
was recorded when a step to it failed could not be reached again by a step
that succeeds (``SeenTrap`` of the ninth answer).

**Done** (:meth:`Cells.done`) is DON-1 for the record of a set, read from
the set.  One level: the record has a task when a cell is in the set, or
when every key is external; each required parameter that is not external
has a cell that produces it.  With a round key (the tenth answer, section
2), all of these: a cell has each entry key, or each entry key is
external; one round or more has a cell; each required parameter of the
task has a cell of the task that produces it; for each round that has a
cell, the external keys, the keys of the cells of the task, and the keys
of the cells of that round that have an entry key are all the keys; and
each required parameter of a round has a cell that produces it in each
round that has a cell.

**The decision** (:func:`completion`), by the way that is named in the
verdict (:class:`By`).  *Least* is, for a set, the least count of rounds of
a done set that steps lead to from it.

* ``one level``: every reached set leads to a done set, the empty set
  included.
* ``one round``: the check that no round can change what the task may send
  (:func:`flint.verifier.constraints.autonomy.disturbance`) finds nothing.
  Then one round decides, whatever the type of the round key: every
  reached set of the machine with one round leads to a done set.
* ``rounds``: the round key has a type of infinitely many values.  With
  ``D`` the count of :func:`pairs`, every reached set with ``c`` rounds,
  ``c`` up to ``1 + D``, has a least of ``max(1, c) + D`` or less, in the
  machine with ``1 + 2·D`` rounds.
* ``round messages``, for the third shape: the round key has a type of
  infinitely many values.  With ``S`` the count of messages that have the
  round key (:func:`round_messages`), every reached set with ``c`` rounds,
  ``c`` up to ``S``, has a least of ``c + S - u`` or less, where ``u`` is
  how many of those messages have a cell in the set, in the machine with
  ``max(S, 2·S - 1)`` rounds (the tenth answer, section 4).
* ``every value``: the round key has a type of ``n`` values, ``n`` no more
  than :data:`ROUNDS_WALKED_IN_FULL`.  Every reached set of the machine
  with ``n`` rounds leads to a done set.

* ``chosen round``, for the third shape, whatever the type of the round
  key (the tenth answer, section 5 (c)).  One message starts a round, and
  it mints no entry key.  Each other message of a round mints an entry
  key, and each two of them mint one in common, so a record has at most one
  of them (``OUT-11``): one round is chosen.  And at each done set of the
  machine with one round, a second round that has only its start is whole
  and has each required parameter of a round (:func:`_a_bare_round_is_done`).
  Then one round decides: every reached set of the machine with one round
  leads to a done set.

The check behind ``one round`` is made for the second shape only.  For the
third it is wrong in the two directions (the tenth answer, section 5), and
``chosen round`` is the check that is made there.

A round key of finitely many values, more than that, with no certificate,
gets no answer: its values cannot all be walked, and no smaller number is
proved for it.

**The budget** is a count of sets (``max_states``).  A walk that would hold
more gets no answer.  No clock is read.

**A failing set** gives ``refuted`` with a run: the seed and the messages
that lead to the set, in an order in which each one is a step
(:class:`Witness`).  The run is replayed once with the engine before it is
returned: each transaction is accepted and the last record is not done, or
:class:`WitnessRefused` is raised, which is a defect of this module and
never a verdict.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from flint.document.verdict import NOT_ESTABLISHED, PROVED, REFUTED
from flint.engine import Engine
from flint.model.models import Adornment, MessageDefinition
from flint.model.normal_form import normalize_value
from flint.model.protocol import Protocol
from flint.verifier.constraints.autonomy import disturbance
from flint.verifier.constraints.machine import Machine, indices
from flint.verifier.domain import distinct_values, domain
from flint.verifier.synthetic import synthetic_value

ROUNDS_WALKED_IN_FULL = 32
"""The most values of a round key of finite type for which every value is walked."""

NEVER = 1 << 62
"""The least of a set from which no done set is reached."""


class Shape(StrEnum):
    """The three shapes that this module decides (the module's doc)."""

    ONE_LEVEL = "one level"
    ROUNDS = "rounds"
    ROUND_KEY = "one round key"


class By(StrEnum):
    """The way that decided, as a verdict names it (the module's doc)."""

    ONE_LEVEL = "one level"
    ONE_ROUND = "one round"
    ROUNDS = "rounds"
    ROUND_MESSAGES = "round messages"
    CHOSEN_ROUND = "chosen round"
    EVERY_VALUE = "every value"


class Spent(Exception):
    """A walk would hold more sets than its budget."""


class WitnessRefused(ValueError):
    """A run for a failing set did not replay with the engine: a defect of
    this module, never a verdict."""


@dataclass(frozen=True)
class Sent:
    """One message of a run: a transaction without the member ``protocol``."""

    message: str
    keys: dict[str, Any]
    out: dict[str, Any]


@dataclass(frozen=True)
class Run:
    """A first record and the messages that follow it."""

    seed: dict[str, Any]
    sent: tuple[Sent, ...]


@dataclass(frozen=True)
class Completion:
    """What :func:`completion` found."""

    verdict: str
    """``proved``, ``refuted`` or ``not established``."""
    by: By | None
    """The way that decided; none for ``not established``."""
    run: Run | None
    """For ``refuted``: a run to a record from which no done record is reached."""
    why: str | None
    """For ``not established``: the reason, in a sentence."""
    examined: int
    """The sets that the walk held."""


# -- the shape of a protocol -------------------------------------------------------------


def _carried(message: MessageDefinition, names: frozenset[str]) -> frozenset[str]:
    """Which of *names* the message has as an input or as an output."""
    return frozenset(mp.name for mp in message.parameters if mp.name in names and mp.adornment is not Adornment.NIL)


def _adorned(message: MessageDefinition, names: frozenset[str], adornment: Adornment) -> frozenset[str]:
    return frozenset(mp.name for mp in message.parameters if mp.name in names and mp.adornment is adornment)


def shape(protocol: Protocol) -> tuple[Shape, str | None] | None:
    """The shape of *protocol* and its round key, if it has one; none when
    it has none of the three shapes (the module's doc)."""
    keys = frozenset(p.name for p in protocol.key_parameters())
    entry = frozenset(protocol.entry_keys())
    messages = protocol.messages
    if all(_carried(m, keys) == keys for m in messages) and not any(
        _adorned(m, keys, Adornment.IN) and _adorned(m, keys, Adornment.OUT) for m in messages
    ):
        return Shape.ONE_LEVEL, None
    lower = keys - entry
    if len(lower) != 1:
        return None
    [inner] = lower
    for m in messages:
        carried = _carried(m, keys)
        if not entry <= carried:
            return Shape.ROUND_KEY, inner
        if inner in carried and _adorned(m, entry, Adornment.OUT):
            return Shape.ROUND_KEY, inner
    return Shape.ROUNDS, inner


def round_messages(protocol: Protocol, inner: str) -> int:
    """``S``: how many messages have the round key *inner*."""
    return sum(1 for m in protocol.messages if any(mp.name == inner for mp in m.parameters))


def pairs(protocol: Protocol, inner: str) -> int:
    """``D``: how many pairs of a parameter and a role there are such that
    a message with the round key *inner* has the parameter as an input and
    the role as its receiver, the parameter not external and of the task
    (an entry key, or a non-key whose home has only entry keys)."""
    keys = frozenset(p.name for p in protocol.key_parameters())
    entry = frozenset(protocol.entry_keys())
    external = frozenset(p.name for p in protocol.parameters if p.external)
    homes = protocol.key_integrity().homes
    found: set[tuple[str, str]] = set()
    for m in protocol.messages:
        if inner not in _carried(m, keys):
            continue
        for mp in m.parameters:
            name = mp.name
            if mp.adornment is not Adornment.IN or name in external:
                continue
            if name in entry or (name not in keys and set(homes[name]) <= entry):
                found.add((name, m.receiver))
    return len(found)


# -- the sets of cells ----------------------------------------------------------------------


class Cells:
    """The sets of cells of one protocol at a number of rounds, and the
    steps between them (the module's doc)."""

    machine: Machine
    inner: str | None
    """The round key; none for one level."""
    rounds: int
    """The rounds of the machine; zero for one level."""

    def __init__(self, protocol: Protocol, inner: str | None, rounds: int) -> None:
        self.inner = inner
        self.rounds = rounds if inner is not None else 0
        self.machine = Machine(protocol, inner, rounds if inner is not None else 1)
        self._every = (1 << len(self.machine.slots)) - 1
        self._rival = self._rivals()
        self._once = self._minted_once(frozenset(protocol.entry_keys()))
        self._seed_is_whole = all(p.external for p in protocol.key_parameters())
        self._set_keys(protocol)
        self._task_needs: list[int] = []
        self._round_needs: list[int] = []
        for p in protocol.parameters:
            if not (p.key or p.private or p.nilable or p.external):
                self._add_need(p.name)

    def _rivals(self) -> tuple[int, ...]:
        """For each cell, the other cells at its place that produce a
        non-key that it produces."""
        slots = self.machine.slots
        produced = [slot.outs - self.machine.keys for slot in slots]
        found = []
        for i, slot in enumerate(slots):
            mask = 0
            for j, other in enumerate(slots):
                if j != i and other.position == slot.position and produced[j] & produced[i]:
                    mask |= 1 << j
            found.append(mask)
        return tuple(found)

    def _minted_once(self, entry: frozenset[str]) -> tuple[int, ...]:
        """For each cell, the other cells, at any place, that mint an entry
        key that it mints."""
        minted = [slot.outs & entry for slot in self.machine.slots]
        found = []
        for i, mine in enumerate(minted):
            mask = 0
            for j, other in enumerate(minted):
                if j != i and other & mine:
                    mask |= 1 << j
            found.append(mask)
        return tuple(found)

    def _set_keys(self, protocol: Protocol) -> None:
        """What "done" reads of the keys: each key is one bit."""
        m = self.machine
        bit = {p.name: 1 << n for n, p in enumerate(protocol.key_parameters())}
        entry = sum(bit[name] for name in protocol.entry_keys())
        self._every_key = sum(bit.values())
        self._external_keys = sum(bit[p.name] for p in protocol.key_parameters() if p.external)
        self._carried = tuple(sum(bit[name] for name in (slot.ins | slot.outs) & m.keys) for slot in m.slots)
        self._has_an_entry_key = sum(1 << i for i, carried in enumerate(self._carried) if carried & entry)
        self._has_each_entry_key = sum(1 << i for i, carried in enumerate(self._carried) if carried & entry == entry)
        self._seed_has_each_entry_key = self._external_keys & entry == entry

    def _add_need(self, name: str) -> None:
        """The cells that produce the required parameter *name*: of the
        task, or of one round with the round's first cell as bit 0."""
        m = self.machine
        producers = sum(1 << i for i, slot in enumerate(m.slots) if name in slot.outs)
        if producers & m.task:
            self._task_needs.append(producers & m.task)
        else:
            self._round_needs.append(m.profile(producers, 0))

    # -- one set --------------------------------------------------------------------------

    def profiles(self, sent: int) -> list[int]:
        """The cells of each round in *sent*, the round's first cell as bit 0."""
        return [self.machine.profile(sent, c) for c in range(self.rounds)]

    def width(self, sent: int) -> int:
        """How many rounds have a cell in *sent*."""
        return sum(1 for profile in self.profiles(sent) if profile)

    def canonical(self, sent: int) -> int:
        """*sent* with its rounds renamed: the rounds in decreasing order
        of their cells."""
        m = self.machine
        found = sent & m.task
        for c, profile in enumerate(sorted(self.profiles(sent), reverse=True)):
            found |= profile << m.offset(c)
        return found

    def done(self, sent: int) -> bool:
        """DON-1 for the record of *sent* (the module's doc)."""
        if any(not need & sent for need in self._task_needs):
            return False
        if self.inner is None:
            return self._seed_is_whole or sent != 0
        if not (self._seed_has_each_entry_key or sent & self._has_each_entry_key):
            return False
        m = self.machine
        task_keys = self._keys_of(sent & m.task) | self._external_keys
        occupied = 0
        for c, profile in enumerate(self.profiles(sent)):
            if not profile:
                continue
            occupied += 1
            if task_keys | self._keys_of(sent & m.copy(c) & self._has_an_entry_key) != self._every_key:
                return False
            if any(not need & profile for need in self._round_needs):
                return False
        return occupied > 0

    def _keys_of(self, cells: int) -> int:
        """The keys that the cells of *cells* have, as bits."""
        found = 0
        for i in indices(cells):
            found |= self._carried[i]
        return found

    def present(self, sent: int) -> int:
        """How many messages of a round have a cell in *sent*, in whichever round."""
        union = 0
        for profile in self.profiles(sent):
            union |= profile
        return union.bit_count()

    # -- the steps ------------------------------------------------------------------------

    def _open(self, sent: int) -> int:
        """The cells of the task and of the first round of each kind: of
        two rounds with the same cells, a step in the second gives the set
        that the same step in the first gives."""
        m = self.machine
        found = m.task
        seen: set[int] = set()
        for c, profile in enumerate(self.profiles(sent)):
            if profile not in seen:
                seen.add(profile)
                found |= m.copy(c)
        return found

    def steps(self, sent: int, *, every_round: bool) -> list[int]:
        """Each cell that one step adds to *sent*; with *every_round*, in
        each round, and otherwise in the first round of each kind."""
        m = self.machine
        seen = sum(3 << (2 * i) for i in indices(sent))
        allowed = self._every if every_round or self.inner is None else self._open(sent)
        found = []
        for i in indices(allowed & ~sent & ~m.impossible):
            if (m.exclusive[i] | self._rival[i] | self._once[i]) & sent or m.forbid[i] & seen:
                continue
            if all(teachers & seen for teachers in m.need[i]):
                found.append(i)
        return found

    def walk(self, budget: int) -> dict[int, tuple[int, ...]]:
        """Each reached set, with the sets that one step leads to from it.
        Raises :class:`Spent` when there are more than *budget*."""
        after: dict[int, tuple[int, ...]] = {}
        met = {0}
        todo = [0]
        while todo:
            sent = todo.pop()
            targets = tuple(dict.fromkeys(self.canonical(sent | 1 << i) for i in self.steps(sent, every_round=False)))
            after[sent] = targets
            for target in targets:
                if target in met:
                    continue
                if len(met) >= budget:
                    raise Spent
                met.add(target)
                todo.append(target)
        return after

    def least(self, after: dict[int, tuple[int, ...]]) -> dict[int, int]:
        """For each reached set, the least count of rounds of a done set
        that steps lead to from it, itself included; :data:`NEVER` when
        there is none.  A step adds a cell, so the larger sets come first."""
        found: dict[int, int] = {}
        for sent in sorted(after, key=_cells_then_number, reverse=True):
            if self.done(sent):
                found[sent] = self.width(sent)
            else:
                found[sent] = min((found[target] for target in after[sent]), default=NEVER)
        return found


def _cells_then_number(sent: int) -> tuple[int, int]:
    return sent.bit_count(), sent


# -- a run for a failing set ---------------------------------------------------------------


class Witness:
    """The run to a failing set, and its replay with the engine (the
    module's doc)."""

    protocol: Protocol
    cells: Cells

    def __init__(self, protocol: Protocol, cells: Cells) -> None:
        self.protocol = protocol
        self.cells = cells

    def order(self, target: int) -> list[int]:
        """The cells of *target* in an order in which each one is a step."""
        path: list[int] = []
        if not self._extend(0, target, path, set()):
            raise WitnessRefused(f"'{self.protocol.name}': no order of steps gives the failing set {target:#x}")
        return path

    def _extend(self, sent: int, target: int, path: list[int], dead: set[int]) -> bool:
        if sent == target:
            return True
        if sent in dead:
            return False
        for i in self.cells.steps(sent, every_round=True):
            if not target >> i & 1:
                continue
            path.append(i)
            if self._extend(sent | 1 << i, target, path, dead):
                return True
            path.pop()
        dead.add(sent)
        return False

    def run(self, order: list[int]) -> Run:
        """The transactions of *order*, with one value for each entry key
        and each non-key, and a value of its own for each round."""
        machine = self.cells.machine
        values = {p.name: normalize_value(synthetic_value(p.type, p.name, 0), p.type) for p in self.protocol.parameters}
        seed = {p.name: values[p.name] for p in self.protocol.parameters if p.external}
        rounds = sorted({c for i in order if (c := machine.slots[i].copy) is not None})
        names = self._round_values(len(rounds))
        of_round = dict(zip(rounds, names, strict=True))
        sent = []
        for i in order:
            slot = machine.slots[i]
            here = dict(values)
            if slot.copy is not None and self.cells.inner is not None:
                here[self.cells.inner] = of_round[slot.copy]
            sent.append(Sent(
                slot.message.name,
                {name: here[name] for name in sorted(slot.ins & machine.keys)},
                {name: here[name] for name in sorted(slot.outs)},
            ))
        return Run(seed, tuple(sent))

    def _round_values(self, count: int) -> list[Any]:
        inner = self.cells.inner
        if inner is None or count == 0:
            return []
        return distinct_values(self.cells.machine.types[inner], inner, count)

    def replay(self, run: Run) -> None:
        """Each transaction of *run* is accepted by the engine, and the
        last record is not done; or :class:`WitnessRefused`."""
        engine = Engine(self.protocol)
        record = engine.initial_record(run.seed)
        for n, sent in enumerate(run.sent):
            transaction = {"protocol": record["protocol"], "message": sent.message, "keys": sent.keys, "out": sent.out}
            outcome = engine.decide(record, transaction)
            if outcome["outcome"] != "accepted":
                raise WitnessRefused(f"'{self.protocol.name}': step {n}, {sent.message}, is not accepted: {outcome}")
            record = Engine.apply(record, outcome)
        if engine.done(record):
            raise WitnessRefused(f"'{self.protocol.name}': the record of the failing set is done")


# -- the decision ------------------------------------------------------------------------------


def _failing(by: By, cells: Cells, after: dict[int, tuple[int, ...]], least: dict[int, int], count: int) -> list[int]:
    """The reached sets that fail the test of *by* (the module's doc)."""
    match by:
        case By.ROUNDS:
            return [s for s in after if cells.width(s) <= 1 + count and least[s] > max(1, cells.width(s)) + count]
        case By.ROUND_MESSAGES:
            return [s for s in after if cells.width(s) <= count and least[s] > cells.width(s) + count - cells.present(s)]
        case By.ONE_LEVEL | By.ONE_ROUND | By.CHOSEN_ROUND | By.EVERY_VALUE:
            return [s for s in after if least[s] == NEVER]
        case other:
            raise ValueError(f"{other!r} is not a way to decide")


def _past_the_budget(budget: int, rounds: int) -> Completion:
    return Completion(NOT_ESTABLISHED, None, None, f"more than the budget of {budget} sets, with {rounds} rounds", budget)


def _judged(protocol: Protocol, cells: Cells, after: dict[int, tuple[int, ...]], by: By, count: int) -> Completion:
    """``proved``, or ``refuted`` with the run to the least failing set,
    for the reached sets *after* of *cells*."""
    failing = _failing(by, cells, after, cells.least(after), count)
    if not failing:
        return Completion(PROVED, by, None, None, len(after))
    witness = Witness(protocol, cells)
    run = witness.run(witness.order(min(failing, key=_cells_then_number)))
    witness.replay(run)
    return Completion(REFUTED, by, run, None, len(after))


def _decide(protocol: Protocol, inner: str | None, rounds: int, by: By, count: int, budget: int) -> Completion:
    """The decision by *by* on the machine with *rounds* rounds; *count*
    is ``D`` for ``rounds`` and ``S`` for ``round messages``."""
    cells = Cells(protocol, inner, rounds)
    try:
        after = cells.walk(budget)
    except Spent:
        return _past_the_budget(budget, rounds)
    return _judged(protocol, cells, after, by, count)


def _with_rounds(protocol: Protocol, inner: str, budget: int) -> Completion:
    """The decision for a task and its rounds (the module's doc)."""
    if disturbance(protocol, inner) is None:
        return _decide(protocol, inner, 1, By.ONE_ROUND, 0, budget)
    [parameter] = [p for p in protocol.parameters if p.name == inner]
    values = domain(parameter.type, ROUNDS_WALKED_IN_FULL)
    if values.infinite:
        count = pairs(protocol, inner)
        return _decide(protocol, inner, 1 + 2 * count, By.ROUNDS, count, budget)
    if values.values is None:
        why = f"the key '{inner}' has finitely many values, more than {ROUNDS_WALKED_IN_FULL}, and one round does not decide"
        return Completion(NOT_ESTABLISHED, None, None, why, 0)
    return _decide(protocol, inner, len(values.values), By.EVERY_VALUE, 0, budget)


def _one_round_is_chosen(protocol: Protocol, inner: str) -> str | None:
    """The message that starts a round, when the declarations say that a
    record has at most one other message of a round (the module's doc,
    ``chosen round``); none when they do not."""
    entry = frozenset(protocol.entry_keys())
    keys = frozenset(p.name for p in protocol.key_parameters())
    of_a_round = [m for m in protocol.messages if inner in _carried(m, keys)]
    starts = [m for m in of_a_round if inner in _adorned(m, keys, Adornment.OUT)]
    if len(starts) != 1 or _adorned(starts[0], entry, Adornment.OUT):
        return None
    minted = [_adorned(m, entry, Adornment.OUT) for m in of_a_round if m is not starts[0]]
    if not minted or any(not first & second for first in minted for second in minted):
        return None
    return starts[0].name


def _a_bare_round_is_done(protocol: Protocol, inner: str, start: str, done: list[int]) -> bool:
    """Whether each set of *done*, which are done sets of the machine with
    one round, is still done with a second round that has only the cell of
    the message *start*.  The cells of the task and of the first round have
    the same numbers in the machine with two rounds."""
    two = Cells(protocol, inner, 2)
    [bare] = [1 << i for i, slot in enumerate(two.machine.slots) if slot.copy == 1 and slot.message.name == start]
    return all(two.done(sent | bare) for sent in done)


def _by_a_chosen_round(protocol: Protocol, inner: str, budget: int) -> Completion | None:
    """The decision by ``chosen round``; none when the check does not
    certify the protocol (the module's doc)."""
    start = _one_round_is_chosen(protocol, inner)
    if start is None:
        return None
    cells = Cells(protocol, inner, 1)
    try:
        after = cells.walk(budget)
    except Spent:
        return _past_the_budget(budget, 1)
    if not _a_bare_round_is_done(protocol, inner, start, [sent for sent in after if cells.done(sent)]):
        return None
    return _judged(protocol, cells, after, By.CHOSEN_ROUND, 0)


def _with_a_round_key(protocol: Protocol, inner: str, budget: int) -> Completion:
    """The decision for the third shape (the module's doc)."""
    [parameter] = [p for p in protocol.parameters if p.name == inner]
    values = domain(parameter.type, ROUNDS_WALKED_IN_FULL)
    if values.values is not None and len(values.values) == 1:
        return _decide(protocol, inner, 1, By.EVERY_VALUE, 0, budget)
    chosen = _by_a_chosen_round(protocol, inner, budget)
    if chosen is not None:
        return chosen
    if values.infinite:
        count = round_messages(protocol, inner)
        return _decide(protocol, inner, max(count, 2 * count - 1), By.ROUND_MESSAGES, count, budget)
    if values.values is None:
        why = f"the key '{inner}' has finitely many values, more than {ROUNDS_WALKED_IN_FULL}"
        return Completion(NOT_ESTABLISHED, None, None, why, 0)
    return _decide(protocol, inner, len(values.values), By.EVERY_VALUE, 0, budget)


def _why_no_shape(protocol: Protocol) -> str:
    """Why *protocol* has none of the three shapes, in a sentence."""
    lower = len(protocol.key_parameters()) - len(protocol.entry_keys())
    if lower > 1:
        return f"{lower} keys are not entry keys"
    return "each key is an entry key, and the messages do not all have each key"


def completion(protocol: Protocol, *, max_states: int) -> Completion:
    """Whether *protocol* completes on one record, holding at most
    *max_states* sets (the module's doc)."""
    match shape(protocol):
        case (Shape.ONE_LEVEL, _):
            return _decide(protocol, None, 0, By.ONE_LEVEL, 0, max_states)
        case (Shape.ROUNDS, str() as inner):
            return _with_rounds(protocol, inner, max_states)
        case (Shape.ROUND_KEY, str() as inner):
            return _with_a_round_key(protocol, inner, max_states)
        case None:
            return Completion(NOT_ESTABLISHED, None, None, _why_no_shape(protocol), 0)
        case other:
            raise ValueError(f"{other!r} is not a shape")


__all__ = [
    "By", "Cells", "Completion", "ROUNDS_WALKED_IN_FULL", "Run", "Sent", "Shape", "Spent", "Witness", "WitnessRefused",
    "completion", "pairs", "round_messages", "shape",
]
