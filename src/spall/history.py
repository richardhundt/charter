"""LoST's rules over one role's history: agree, known, enabled, insert,
complete, done.

Records 0014, 0015 and 0016 state the language's rules over each role's own
messages, as LoST's adapter keeps them (LoST III-E, Algorithms 1 and 3).  This
module writes those rules once, as pure functions of a protocol and histories,
in the numbering of the 0.4 draft (``docs/agent-protocol-language-spec-v0.4-
draft.md``).  It holds no store, no transport, no signing and no clock
(record 0010).  The Rust plane has the same module (``flint_wire::history``),
and both read ``tests/wire/vectors/history.json``.

* An :class:`Instance` is a message with a value for each ``in`` and ``out``
  parameter; a ``nil`` parameter carries no value (R-4.4-2, R-10.4-1).
* A :class:`History` is one role's instances, sent and received, with its
  initial knowledge (R-4.8-1, R-13.2-1).  The initial knowledge counts as one
  instance that carries exactly those bindings; who supplies it is the
  caller's business.
* :func:`agrees` is R-11.2-1 and R-11.2-2; :func:`known_for` R-11.3-1;
  :func:`blockers` and :func:`is_enabled` R-14.3-1; :func:`enabled_candidates`
  R-14.3-1 and R-14.4-1; :func:`insert` R-13.4-2 items 1, 2 and 5 and
  R-13.4-3, and :func:`give` the same for a row of initial knowledge (record
  0041); :func:`unbound_parameters` and :func:`is_complete` R-9.10-1 and
  R-9.10-2 with ``@nilable`` (R-9.11-1); :func:`entry_keys`, :func:`tasks` R-4.7-3 and
  :func:`enactments` R-4.7-1, as record 0022 reads them; :func:`is_done` and
  :func:`unextended` R-9.10-4 over those; :func:`never_together` says when
  no task can exist (record 0022).
* The runtime's questions over one role's rows (record 0038), read by both
  planes from ``tests/wire/vectors/history_rows.json``: :class:`Rows`, the
  index; :func:`lookup_blockers`, the exact lookup, and
  :func:`enabled_by_keys`, the query by keys first, each the same answer as
  :func:`blockers` and :func:`enabled_candidates`; :func:`named_candidate`;
  :func:`select`; :func:`is_stuck` (R-9.10-3); :func:`view`; and
  :func:`refusal_words` (section 27).

A candidate (R-4.8-4) is an :class:`Instance` whose non-key ``out`` values may
be missing.  A key it mints may be missing too, and then stands for a value
new to its sender, which no instance the sender holds carries (the paragraph
after R-11.2-2).  Types, schemas, the version pin and the signed sender are
checked elsewhere (R-13.4-2 items 1, 3 and 4); permission is the deployment's
(R-14.3-2).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from itertools import product
from typing import Any

from .models import Designation, MessageDefinition, Protocol


@dataclass(frozen=True)
class Instance:
    """A message instance: the message's name and a value for each ``in``
    and ``out`` parameter it carries (R-4.4-2).  A ``nil`` parameter carries
    no value (R-10.4-1)."""

    message: str
    values: Mapping[str, Any]


@dataclass(frozen=True)
class History:
    """One role's instances, sent and received, in order (R-4.8-1), and its
    initial knowledge (R-13.2-1): bindings counted as carried by one
    instance."""

    instances: tuple[Instance, ...] = ()
    initial: Mapping[str, Any] = field(default_factory=dict)


class Block(StrEnum):
    """Why a parameter blocks a candidate (R-14.3-1; names from section 27)."""

    UNSATISFIED_INPUT = "UnsatisfiedInput"
    """An ``in`` parameter not known for the candidate."""
    UNEXPECTED_OUTPUT = "UnexpectedOutput"
    """An ``out`` parameter, key or not, known for the candidate."""
    UNEXPECTED_NIL = "UnexpectedNil"
    """A ``nil`` parameter known for the candidate."""


@dataclass(frozen=True)
class Blocker:
    """A parameter that keeps a candidate from being enabled, and why."""

    parameter: str
    reason: Block


@dataclass(frozen=True)
class Candidate:
    """An enabled message (R-14.3-1, R-14.4-1): its ``in`` values, and the
    ``out`` parameters (keys included) the sender must supply and the
    ``nil`` ones, each in the message's order."""

    message: str
    inputs: Mapping[str, Any]
    outputs: tuple[str, ...]
    nils: tuple[str, ...]


class Refusal(StrEnum):
    """Why a store refuses an instance (R-13.4-2; names from section 27)."""

    UNKNOWN_MESSAGE = "UnknownMessage"
    MISSING_VALUE = "MissingValue"
    INCONSISTENT = "Inconsistent"


class Refused(Exception):
    """An insertion refused (R-13.4-2).  ``detail`` names the message for
    ``UnknownMessage``, the parameter for ``MissingValue``, and for
    ``Inconsistent`` the message whose instances the new one is inconsistent
    with (``initial knowledge`` for the role's initial knowledge)."""

    def __init__(self, code: Refusal, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


INITIAL = "initial knowledge"
"""The name :class:`Refused` gives the relation of a role's initial knowledge."""


# -- the protocol, read -------------------------------------------------------


def _message(protocol: Protocol, name: str) -> MessageDefinition:
    for m in protocol.messages:
        if m.name == name:
            return m
    raise KeyError(f"protocol '{protocol.name}' has no message '{name}'")


def _keys(protocol: Protocol) -> frozenset[str]:
    return frozenset(p.name for p in protocol.key_params)


def _bound(m: MessageDefinition) -> frozenset[str]:
    """The parameters an instance of *m* carries a value of."""
    return frozenset(mp.name for mp in m.parameters if mp.is_ is not Designation.NIL)


def _check_candidate(m: MessageDefinition, t: Instance) -> None:
    """Refuse what is not a candidate of *m* (R-4.8-4): a value for a
    parameter it does not bind, or no value for an ``in`` parameter."""
    extra = set(t.values) - _bound(m)
    if extra:
        raise ValueError(f"{m.name}: values for {sorted(extra)}, which the message does not carry")
    missing = [mp.name for mp in m.parameters if mp.is_ is Designation.IN and mp.name not in t.values]
    if missing:
        raise ValueError(f"{m.name}: no value for the in parameters {missing}")


def _carried(history: History) -> Iterator[Mapping[str, Any]]:
    """The values each instance of *history* carries, its initial knowledge
    first (R-4.8-2, R-13.2-1)."""
    if history.initial:
        yield history.initial
    for s in history.instances:
        yield s.values


def _home(protocol: Protocol, parameter: str) -> frozenset[str]:
    """The keys of a non-key parameter's home (R-11.5-1, R-11.5-3): the key
    of the messages that bind it ``out``, or for one no message binds
    ``out`` (an ``@external`` one) the keys common to every message that
    carries it.  Two homes are refused when a protocol is applied (record
    0013); here they fail."""
    keys = _keys(protocol)

    def key_of(m: MessageDefinition) -> frozenset[str]:
        return frozenset(mp.name for mp in m.parameters if mp.name in keys)  # R-11.1-1

    producers = {
        key_of(m) for m in protocol.messages
        if any(mp.name == parameter and mp.is_ is Designation.OUT for mp in m.parameters)
    }
    if len(producers) > 1:
        raise ValueError(f"'{parameter}' has two homes {sorted(sorted(h) for h in producers)} (R-11.5-1)")
    if producers:
        return next(iter(producers))
    carriers = [key_of(m) for m in protocol.messages if any(mp.name == parameter for mp in m.parameters)]
    return frozenset.intersection(*carriers) if carriers else frozenset()


# -- agree, known, enabled ----------------------------------------------------


def _agrees(protocol: Protocol, carried: Mapping[str, Any], t: Instance) -> bool:
    m = _message(protocol, t.message)
    keys = _keys(protocol)
    for mp in m.parameters:
        p = mp.name
        if p not in carried or mp.is_ is Designation.NIL:
            continue  # carried by one only, or nil in either (R-11.2-1, reading 2)
        if mp.is_ is Designation.OUT and p not in keys:
            continue  # a non-key out of t (R-11.2-1, reading 1)
        if p not in t.values:
            return False  # a key t mints, new to the sender (R-11.2-2)
        if carried[p] != t.values[p]:
            return False
    return True


def agrees(protocol: Protocol, s: Instance, t: Instance) -> bool:
    """Does *s* agree with *t* (R-11.2-1, R-11.2-2)?  They have the same
    value for every parameter both carry, leaving out every parameter
    adorned ``nil`` in either and every non-key parameter adorned ``out`` in
    *t*.  The keys *t* mints are compared like any other (reading 4)."""
    _check_candidate(_message(protocol, t.message), t)
    return _agrees(protocol, s.values, t)


def known_for(protocol: Protocol, history: History, candidate: Instance, parameter: str) -> bool:
    """Is *parameter* known for *candidate* (R-11.3-1)?  The sender's
    history, with its initial knowledge, holds an instance that carries a
    value of it and agrees with the candidate."""
    _check_candidate(_message(protocol, candidate.message), candidate)
    return any(parameter in c and _agrees(protocol, c, candidate) for c in _carried(history))


def blockers(protocol: Protocol, history: History, candidate: Instance) -> list[Blocker]:
    """Every parameter that keeps *candidate* from being enabled for the
    role whose *history* this is (R-14.3-1), in the message's order: an
    ``in`` parameter not known for it, an ``out`` or ``nil`` parameter
    known for it."""
    m = _message(protocol, candidate.message)
    found: list[Blocker] = []
    for mp in m.parameters:
        known = known_for(protocol, history, candidate, mp.name)
        if mp.is_ is Designation.IN and not known:
            found.append(Blocker(mp.name, Block.UNSATISFIED_INPUT))
        elif mp.is_ is Designation.OUT and known:
            found.append(Blocker(mp.name, Block.UNEXPECTED_OUTPUT))
        elif mp.is_ is Designation.NIL and known:
            found.append(Blocker(mp.name, Block.UNEXPECTED_NIL))
    return found


def is_enabled(protocol: Protocol, history: History, candidate: Instance) -> bool:
    """Is *candidate* enabled for its sender, whose *history* this is
    (R-14.3-1)?"""
    return not blockers(protocol, history, candidate)


def enabled_candidates(protocol: Protocol, history: History, role: str) -> list[Candidate]:
    """The enabled-message query for *role*, whose *history* this is
    (R-14.1-1, R-14.3-1, R-14.4-1): every message the role sends, with every
    assignment of its ``in`` parameters, from the values the history
    carries, under which it is enabled.  The keys it mints are new to the
    sender.  In protocol order, then in the order the history carries the
    values."""
    carried = list(_carried(history))
    found: list[Candidate] = []
    for m in protocol.messages:
        if m.sender != role:
            continue
        ins = [mp.name for mp in m.parameters if mp.is_ is Designation.IN]
        choices = [_distinct(c[p] for c in carried if p in c) for p in ins]
        outputs = tuple(mp.name for mp in m.parameters if mp.is_ is Designation.OUT)
        nils = tuple(mp.name for mp in m.parameters if mp.is_ is Designation.NIL)
        for values in product(*choices):
            candidate = Instance(m.name, dict(zip(ins, values, strict=True)))
            if is_enabled(protocol, history, candidate):
                found.append(Candidate(m.name, candidate.values, outputs, nils))
    return found


def _distinct(values: Iterable[Any]) -> list[Any]:
    out: list[Any] = []
    for v in values:
        if v not in out:
            out.append(v)
    return out


# -- insert -------------------------------------------------------------------


def insert(protocol: Protocol, history: History, instance: Instance) -> History:
    """*history* with *instance* inserted (R-13.4-2, LoST Algorithm 1), for
    the role that sent or received it.

    Refused (:class:`Refused`) when the message is not the protocol's, when
    a key, ``in`` or ``out`` parameter has no value, or when the instance is
    inconsistent with the store (R-13.4-3).  A duplicate changes nothing
    (R-10.7-1): *history* is returned as it is.
    """
    m = next((x for x in protocol.messages if x.name == instance.message), None)
    if m is None:
        raise Refused(Refusal.UNKNOWN_MESSAGE, instance.message)
    bound = _bound(m)
    for mp in m.parameters:
        if mp.name in bound and mp.name not in instance.values:
            raise Refused(Refusal.MISSING_VALUE, mp.name)
    extra = set(instance.values) - bound
    if extra:
        raise ValueError(f"{m.name}: values for {sorted(extra)}, which the message does not carry")
    if instance in history.instances:
        return history
    keys = _keys(protocol)
    relations: dict[str, list[Mapping[str, Any]]] = {}
    if history.initial:
        relations[INITIAL] = [history.initial]
    for s in history.instances:
        relations.setdefault(s.message, []).append(s.values)
    for name, rows in relations.items():
        # One relation at a time, as Algorithm 1 line 11 is written
        # (R-13.4-3, reading 17): every row of a relation carries the same
        # parameters, so U and K are the relation's.
        shared = [p for p in rows[0] if p in instance.values]
        on_keys = [p for p in shared if p in keys]
        if any(_same(r, instance.values, on_keys) for r in rows) and not any(
            _same(r, instance.values, shared) for r in rows
        ):
            raise Refused(Refusal.INCONSISTENT, name)
    return History((*history.instances, instance), history.initial)


def give(protocol: Protocol, history: History, initial: Mapping[str, Any]) -> History:
    """*history* given the row of initial knowledge *initial* (record 0041,
    R-13.2-1): the row inserted by Algorithm 1 as :func:`insert` inserts an
    instance, every relation of the history checked against it, the
    relation of a row given earlier included.

    Refused (:class:`Refused`, ``Inconsistent``) when a relation holds a
    row with the same values of the keys they share and none with the same
    values of every parameter they share: an earlier row of initial
    knowledge that differs, or a message the role holds that carries
    another value of an ``@external`` parameter.  The same row again
    changes nothing: *history* is returned as it is.  *initial* names
    ``@external`` parameters only, or it fails (``ValueError``)."""
    external = {p.name for p in protocol.parameters if p.is_ is Designation.IN}
    extra = set(initial) - external
    if extra:
        raise ValueError(f"{protocol.name}: initial knowledge of {sorted(extra)}, which are not @external")
    if dict(history.initial) == dict(initial):
        return history
    keys = _keys(protocol)
    relations: dict[str, list[Mapping[str, Any]]] = {}
    if history.initial:
        relations[INITIAL] = [history.initial]
    for s in history.instances:
        relations.setdefault(s.message, []).append(s.values)
    for name, rows in relations.items():
        shared = [p for p in rows[0] if p in initial]
        on_keys = [p for p in shared if p in keys]
        if any(_same(r, initial, on_keys) for r in rows) and not any(_same(r, initial, shared) for r in rows):
            raise Refused(Refusal.INCONSISTENT, name)
    if history.initial:
        raise ValueError(f"{protocol.name}: a role holds one row of initial knowledge; it holds {dict(history.initial)}")
    return History(history.instances, dict(initial))


def _same(a: Mapping[str, Any], b: Mapping[str, Any], parameters: Sequence[str]) -> bool:
    return all(a[p] == b[p] for p in parameters)


# -- complete, done -----------------------------------------------------------


def unbound_parameters(
    protocol: Protocol, histories: Mapping[str, History], enactment: Mapping[str, Any]
) -> list[str]:
    """The required public parameters not bound in *enactment*, a binding of
    the protocol's whole key, in declaration order (R-9.10-1, R-9.10-2).

    A parameter is bound in it when some role's history (its initial
    knowledge included) carries a value of it under the enactment's values of
    its home keys.  Private and nilable parameters are never required
    (R-9.11-1).  Initial knowledge carries no key a message mints, so it is
    compared on the home keys it carries.
    """
    keys = _keys(protocol)
    if set(enactment) != keys:
        raise ValueError(f"an enactment binds the whole key {sorted(keys)}, not {sorted(enactment)}")
    carried = [c for h in histories.values() for c in _carried(h)]
    missing: list[str] = []
    for p in protocol.parameters:
        if p.key or p.private or p.nilable:
            continue
        place = _home(protocol, p.name)
        if not any(
            p.name in c and all(c[k] == enactment[k] for k in place if k in c) for c in carried
        ):
            missing.append(p.name)
    return missing


def is_complete(protocol: Protocol, histories: Mapping[str, History], enactment: Mapping[str, Any]) -> bool:
    """Is *enactment* complete in the history vector *histories* (R-9.10-1)?"""
    return not unbound_parameters(protocol, histories, enactment)


def tasks(protocol: Protocol, histories: Mapping[str, History]) -> list[dict[str, Any]]:
    """The bindings of the entry keys for which a task exists in the history
    vector *histories*, in the order the vector first carries them (record
    0022).

    A task (the entry enactment, R-4.7-3) exists for a binding of the entry
    keys when one instance some role holds carries all of it.  A role's
    initial knowledge counts as one instance (R-13.2-1), so when every entry
    key is ``@external`` the task exists from the start.
    """
    return [t.binding for t in _tasks(protocol, histories)]


def is_done(
    protocol: Protocol, histories: Mapping[str, History], task: Mapping[str, Any] | None = None
) -> bool:
    """Is *task* done in the history vector *histories* (R-9.10-4, record
    0022)?

    It holds at least one enactment (:func:`enactments`), every enactment in
    it is complete (R-9.10-1), and every key binding begun in it is extended
    to at least one of its enactments (:func:`unextended`).  Without *task*,
    for the whole vector: there is at least one task and every task is done.
    Fails when *task* is not a task of the vector.
    """
    found = _tasks(protocol, histories)
    chosen = found if task is None else [_task(found, task)]
    return bool(chosen) and all(
        bool(t.whole)
        and all(is_complete(protocol, histories, e) for e in t.whole)
        and all(any(_extends(e, b) for e in t.whole) for b in t.begun)
        for t in chosen
    )


def enactments(
    protocol: Protocol, histories: Mapping[str, History], task: Mapping[str, Any] | None = None
) -> list[dict[str, Any]]:
    """The enactments of *task* in the history vector *histories* (R-4.7-1,
    record 0022): every binding of the whole key formed by uniting the key
    bindings of instances of the task that agree on every key they share.
    A binding one instance carries whole is the case of one instance.

    An instance is the task's when it carries at least one entry key and
    agrees with the task's binding on every entry key it carries; an
    instance that agrees with no task is no task's.  Those one instance
    carries come first, in the order the vector first carries them, then
    those formed by joining, in the order they are formed.  Without *task*,
    the enactments of every task, task by task.  Fails when *task* is not a
    task of the vector.
    """
    found = _tasks(protocol, histories)
    chosen = found if task is None else [_task(found, task)]
    return [e for t in chosen for e in t.whole]


def unextended(
    protocol: Protocol, histories: Mapping[str, History], task: Mapping[str, Any] | None = None
) -> list[dict[str, Any]]:
    """Every key binding begun in *task* (the key binding of one of its
    instances, R-11.4, record 0022) that none of its enactments extends, in
    the order the vector first carries them (R-9.10-4).  Without *task*,
    those of every task, each binding once.  Fails when *task* is not a task
    of the vector."""
    found = _tasks(protocol, histories)
    chosen = found if task is None else [_task(found, task)]
    out: list[dict[str, Any]] = []
    for t in chosen:
        for b in t.begun:
            if not any(_extends(e, b) for e in t.whole) and b not in out:
                out.append(b)
    return out


def never_together(protocol: Protocol) -> tuple[str, ...]:
    """The entry keys of *protocol*, in its order of keys, when no task can
    ever exist in it (record 0022): they are not all ``@external`` and no
    message carries them all.  Empty otherwise."""
    entry = entry_keys(protocol)
    external = {p.name for p in protocol.parameters if p.is_ is Designation.IN}
    if entry <= external or any(entry <= _bound(m) for m in protocol.messages):
        return ()
    return tuple(p.name for p in protocol.key_params if p.name in entry)


@dataclass(frozen=True)
class _Task:
    binding: dict[str, Any]
    """The binding of the entry keys."""
    begun: list[dict[str, Any]]
    """The key bindings of its instances, each once, in the vector's order."""
    whole: list[dict[str, Any]]
    """Its enactments."""


def entry_keys(protocol: Protocol) -> frozenset[str]:
    """The entry keys (R-4.7-3): the ``@external`` keys and the keys minted
    by a message that takes no key.  An enactment id is written over them
    (:func:`spall.enactment_id.enactment_id_for`, record 0041), so each
    binding of the ``@external`` keys is its own enactment.  Rust:
    ``history::entry_keys``."""
    keys = _keys(protocol)
    external = {p.name for p in protocol.key_params if p.is_ is Designation.IN}
    minted = {
        mp.name
        for m in protocol.messages
        if not any(mp.name in keys and mp.is_ is Designation.IN for mp in m.parameters)
        for mp in m.parameters
        if mp.name in keys and mp.is_ is Designation.OUT
    }
    return frozenset(external | minted)


def _tasks(protocol: Protocol, histories: Mapping[str, History]) -> list[_Task]:
    """Every task of the vector, with what is begun in it and its
    enactments (record 0022).  Roles are read in the order of their names,
    as the Rust plane keeps them."""
    keys, entry = _keys(protocol), entry_keys(protocol)
    carried = [c for role in sorted(histories) for c in _carried(histories[role])]
    bindings: list[dict[str, Any]] = []
    for c in carried:
        if entry <= c.keys():
            t = {k: c[k] for k in entry}
            if t not in bindings:
                bindings.append(t)
    found: list[_Task] = []
    for t in bindings:
        begun: list[dict[str, Any]] = []
        for c in carried:
            if entry & c.keys() and all(c[k] == t[k] for k in entry & c.keys()):
                b = {k: c[k] for k in keys if k in c}
                if b not in begun:
                    begun.append(b)
        found.append(_Task(t, begun, [g for g in _joins(begun) if g.keys() == keys]))
    return found


def _task(found: list[_Task], task: Mapping[str, Any]) -> _Task:
    for t in found:
        if t.binding == task:
            return t
    raise ValueError(f"{dict(task)} is not a task of the vector: its tasks are {[t.binding for t in found]}")


def _joins(begun: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """*begun*, then every union of two of what is listed that agree on
    every key both bind, in the order formed, each once: every union of
    bindings of *begun* that agree pairwise."""
    grown = list(begun)
    i = 0
    while i < len(grown):
        for j in range(i):
            a, b = grown[i], grown[j]
            if all(a[k] == b[k] for k in a.keys() & b.keys()):
                joined = {**a, **b}
                if joined not in grown:
                    grown.append(joined)
        i += 1
    return grown


def _extends(e: Mapping[str, Any], b: Mapping[str, Any]) -> bool:
    return all(k in e and e[k] == v for k, v in b.items())


# -- the runtime's questions over a role's rows (record 0038) -----------------
#
# The same rules as above, in the shape the runtime asks them: over an index
# of one role's rows, built once and extended one instance at a time.  The
# exact lookup and the query by keys first are the proof reader's
# (``docs/theory/history_lookups_proofs.md``, sections 1, 3 and 5); a test
# holds them equal to :func:`blockers` and :func:`enabled_candidates`, which
# the verifier's search calls.


def _frozen(value: Any) -> Any:
    """*value* in a hashable form equal where *value* is equal (lists and
    objects tagged, so that neither is taken for the other)."""
    if isinstance(value, Mapping):
        return ("object", tuple(sorted((k, _frozen(v)) for k, v in value.items())))
    if isinstance(value, list | tuple):
        return ("array", tuple(_frozen(v) for v in value))
    return value


class Rows:
    """An index over one role's rows (record 0038): each instance of its
    history is a row, and its initial knowledge is one row more, with an
    identity of its own.  Row ``0`` is the initial knowledge (absent when
    there is none); instance ``i`` of the history is row ``i + 1``.

    It holds the rows by key tuple (the keys a row carries, with their
    values), the rows that carry a parameter, and the rows that carry a
    parameter with a value, each in the order the rows were added; values
    in the order the rows first carry them.  :meth:`add` extends it with one
    instance, as :func:`insert` extends a history: the caller adds what the
    role's store accepted.
    """

    def __init__(self, protocol: Protocol) -> None:
        self.keys: frozenset[str] = _keys(protocol)
        self.rows: dict[int, Mapping[str, Any]] = {}
        self.by_keys: dict[Any, tuple[dict[str, Any], list[int]]] = {}
        self.carrying: dict[str, list[int]] = {}
        self.with_value: dict[str, dict[Any, tuple[Any, list[int]]]] = {}
        self._next = 1

    @classmethod
    def of(cls, protocol: Protocol, history: History) -> Rows:
        """The index of *history*'s rows."""
        rows = cls(protocol)
        if history.initial:
            rows._row(0, history.initial)
        for s in history.instances:
            rows.add(s)
        return rows

    def add(self, instance: Instance) -> None:
        """Extend the index with *instance*, the next row of the history."""
        self._row(self._next, instance.values)
        self._next += 1

    def _row(self, i: int, values: Mapping[str, Any]) -> None:
        self.rows[i] = values
        binding = {k: values[k] for k in sorted(values) if k in self.keys}
        self.by_keys.setdefault(_frozen(binding), (binding, []))[1].append(i)
        for p, v in values.items():
            self.carrying.setdefault(p, []).append(i)
            self.with_value.setdefault(p, {}).setdefault(_frozen(v), (v, []))[1].append(i)

    def values_of(self, parameter: str) -> list[Any]:
        """The values of *parameter* the rows carry, each once, in the order
        the rows first carry them."""
        return [v for v, _ in self.with_value.get(parameter, {}).values()]

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Rows):
            return NotImplemented
        return (self.keys, self.rows, self.by_keys, self.carrying, self.with_value) == (
            other.keys, other.rows, other.by_keys, other.carrying, other.with_value
        )

    __hash__ = None  # type: ignore[assignment]


def _fitting(m: MessageDefinition, rows: Rows, values: Mapping[str, Any]) -> set[int]:
    """``W``: the rows whose keys fit a candidate of *m* with *values*.
    Every key of *m* that is not ``nil`` and that a row carries is carried
    by the candidate with the same value; a key the candidate leaves out (a
    key it mints, new to its sender) fits no row that carries it."""
    taken = [mp.name for mp in m.parameters if mp.name in rows.keys and mp.is_ is not Designation.NIL]
    found: set[int] = set()
    for binding, ids in rows.by_keys.values():
        if all(k not in binding or (k in values and binding[k] == values[k]) for k in taken):
            found.update(ids)
    return found


def _agreeing(m: MessageDefinition, rows: Rows, values: Mapping[str, Any], fitting: set[int]) -> set[int]:
    """``G``: *fitting* less the rows that carry another value of one of the
    candidate's non-key ``in`` parameters; a row that does not carry it
    stays."""
    left = set(fitting)
    for mp in m.parameters:
        if mp.is_ is not Designation.IN or mp.name in rows.keys:
            continue
        same = rows.with_value.get(mp.name, {}).get(_frozen(values[mp.name]))
        left -= set(rows.carrying.get(mp.name, ())) - set(same[1] if same else ())
    return left


def _blocked(m: MessageDefinition, rows: Rows, agreeing: set[int]) -> list[Blocker]:
    found: list[Blocker] = []
    for mp in m.parameters:
        known = not agreeing.isdisjoint(rows.carrying.get(mp.name, ()))
        if mp.is_ is Designation.IN and not known:
            found.append(Blocker(mp.name, Block.UNSATISFIED_INPUT))
        elif mp.is_ is Designation.OUT and known:
            found.append(Blocker(mp.name, Block.UNEXPECTED_OUTPUT))
        elif mp.is_ is Designation.NIL and known:
            found.append(Blocker(mp.name, Block.UNEXPECTED_NIL))
    return found


def lookup_blockers(protocol: Protocol, rows: Rows, candidate: Instance) -> list[Blocker]:
    """:func:`blockers` by the exact lookup (the proofs, sections 1 and 3):
    the rows whose keys fit *candidate*, less those that carry another value
    of one of its non-key ``in`` parameters; a parameter is known when a row
    that is left carries it.  The same list, in the same order."""
    m = _message(protocol, candidate.message)
    _check_candidate(m, candidate)
    return _blocked(m, rows, _agreeing(m, rows, candidate.values, _fitting(m, rows, candidate.values)))


def _assignments(m: MessageDefinition, rows: Rows, scope: Mapping[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
    """Every assignment of *m*'s non-key ``in`` parameters from the values
    the rows that fit *scope* carry (the proofs, section 5), in the order
    :func:`enabled_candidates` gives them; and the non-key ``in``
    parameters no such row carries."""
    fitting = _fitting(m, rows, scope)
    others = [mp.name for mp in m.parameters if mp.is_ is Designation.IN and mp.name not in rows.keys]
    choices: list[list[Any]] = []
    unknown: list[str] = []
    for q in others:
        local = [v for v, ids in rows.with_value.get(q, {}).values() if not fitting.isdisjoint(ids)]
        if not local:
            unknown.append(q)
        choices.append(local)
    return [dict(zip(others, vs, strict=True)) for vs in product(*choices)], unknown


def _order(rows: Rows, parameters: Sequence[str]) -> Callable[[Mapping[str, Any]], tuple[int, ...]]:
    """The order of :func:`enabled_candidates`: the place of each value of
    *parameters* among the values the rows carry of it, in turn."""
    places = {p: {f: i for i, f in enumerate(rows.with_value.get(p, {}))} for p in parameters}
    return lambda inputs: tuple(places[p][_frozen(inputs[p])] for p in parameters)


def _outcome(m: MessageDefinition) -> tuple[tuple[str, ...], tuple[str, ...]]:
    return (
        tuple(mp.name for mp in m.parameters if mp.is_ is Designation.OUT),
        tuple(mp.name for mp in m.parameters if mp.is_ is Designation.NIL),
    )


def enabled_by_keys(protocol: Protocol, rows: Rows, role: str) -> list[Candidate]:
    """:func:`enabled_candidates` by keys first (the proofs, section 5): for
    each message *role* sends, fix the keys it takes ``in`` from the values
    the rows carry of each, which may come from different rows; then take
    the product of the values the rows that fit those keys carry of each
    non-key ``in`` parameter; keep the candidates the exact lookup enables.
    The same list, in the same order."""
    found: list[Candidate] = []
    for m in protocol.messages:
        if m.sender != role:
            continue
        taken = [mp.name for mp in m.parameters if mp.is_ is Designation.IN and mp.name in rows.keys]
        outputs, nils = _outcome(m)
        mine: list[dict[str, Any]] = []
        for coordinates in product(*(rows.values_of(k) for k in taken)):
            scope = dict(zip(taken, coordinates, strict=True))
            fitting = _fitting(m, rows, scope)
            if any(fitting.isdisjoint(rows.carrying.get(k, ())) for k in taken):
                continue  # a key no fitting row carries is not known
            for rest in _assignments(m, rows, scope)[0]:
                inputs = scope | rest
                if not _blocked(m, rows, _agreeing(m, rows, inputs, fitting)):
                    mine.append(inputs)
        mine.sort(key=_order(rows, [mp.name for mp in m.parameters if mp.is_ is Designation.IN]))
        found.extend(Candidate(m.name, inputs, outputs, nils) for inputs in mine)
    return found


def _scope_of(m: MessageDefinition, keys: frozenset[str], inputs: Mapping[str, Any]) -> dict[str, Any]:
    """The key scope of a candidate: its values of the keys *m* takes ``in``."""
    return {mp.name: inputs[mp.name] for mp in m.parameters if mp.is_ is Designation.IN and mp.name in keys}


@dataclass(frozen=True)
class Fits:
    """The one candidate a submission names that is enabled: the instance
    to record, its ``in`` values looked up."""

    instance: Instance


@dataclass(frozen=True)
class ManyFit:
    """Two or more enabled candidates fit a submission: refused, all
    named, in the order :func:`enabled_candidates` gives them."""

    instances: tuple[Instance, ...]


@dataclass(frozen=True)
class NoneFits:
    """No enabled candidate fits a submission: refused.  Each candidate
    that fits its scope, with what blocks it; and the non-key ``in``
    parameters no row that fits the scope carries (then there is no
    candidate)."""

    tried: tuple[tuple[Instance, tuple[Blocker, ...]], ...]
    unknown: tuple[str, ...]


Named = Fits | ManyFit | NoneFits
"""What :func:`named_candidate` answers."""


def named_candidate(
    protocol: Protocol, rows: Rows, message: str, key_scope: Mapping[str, Any], outputs: Mapping[str, Any]
) -> Named:
    """The candidate a submission names: *message*, at *key_scope* (its
    values of the keys the message takes ``in``, all of them), with
    *outputs* (values of its ``out`` parameters, the keys it mints
    included).  Its non-key ``in`` values are looked up in the rows that fit
    the candidate's keys; of the candidates so formed, the one the exact
    lookup enables :class:`Fits`.  Fails on a scope that does not bind
    exactly the keys the message takes ``in``, or on outputs it does not
    bind ``out``."""
    m = _message(protocol, message)
    keys = _keys(protocol)
    taken = {mp.name for mp in m.parameters if mp.is_ is Designation.IN and mp.name in keys}
    if set(key_scope) != taken:
        raise ValueError(f"{message} takes the keys {sorted(taken)} in, not {sorted(key_scope)}")
    outs = {mp.name for mp in m.parameters if mp.is_ is Designation.OUT}
    if not set(outputs) <= outs:
        raise ValueError(f"{message}: values for {sorted(set(outputs) - outs)}, which it does not bind out")
    given = {**key_scope, **outputs}
    assignments, unknown = _assignments(m, rows, given)
    others = [mp.name for mp in m.parameters if mp.is_ is Designation.IN and mp.name not in keys]
    assignments.sort(key=_order(rows, others))
    tried: list[tuple[Instance, tuple[Blocker, ...]]] = []
    for rest in assignments:
        merged = given | rest
        instance = Instance(message, {mp.name: merged[mp.name] for mp in m.parameters if mp.name in merged})
        tried.append((instance, tuple(lookup_blockers(protocol, rows, instance))))
    enabled = tuple(i for i, b in tried if not b)
    if len(enabled) == 1:
        return Fits(enabled[0])
    if enabled:
        return ManyFit(enabled)
    return NoneFits(tuple(tried), tuple(unknown))


@dataclass(frozen=True)
class Unmet:
    """Why one enabled candidate is not satisfied by the values."""

    message: str
    inputs: Mapping[str, Any]
    missing: tuple[str, ...]
    """``out`` parameters the values do not supply."""
    nil_present: tuple[str, ...]
    """``nil`` parameters the values supply."""


@dataclass(frozen=True)
class Unique:
    """Exactly one enabled candidate is satisfied: the one to submit, with
    the values it binds ``out``."""

    candidate: Candidate
    out_values: Mapping[str, Any]


@dataclass(frozen=True)
class Ambiguous:
    """Two or more enabled candidates are satisfied: refused, all named."""

    candidates: tuple[Candidate, ...]


@dataclass(frozen=True)
class NoneEnabled:
    """No enabled candidate is satisfied.  One entry per candidate (none at
    all when the role has no enabled message at the scope)."""

    unmet: tuple[Unmet, ...]


Selection = Unique | Ambiguous | NoneEnabled
"""What :func:`select` answers."""


def select(
    protocol: Protocol, rows: Rows, role: str, key_scope: Mapping[str, Any], values: Mapping[str, Any]
) -> Selection:
    """Which enabled message of *role* at *key_scope* do *values* imply,
    over the role's rows?

    The candidates are :func:`enabled_by_keys` whose values of the keys
    their message takes ``in`` are exactly *key_scope*, in its order.  A
    candidate is satisfied when *values* supply every one of its ``out``
    parameters (keys it mints included) and none of its ``nil`` ones.  One
    satisfied candidate is :class:`Unique`; two or more are
    :class:`Ambiguous`, and priority never picks one; none is
    :class:`NoneEnabled`, naming for each candidate what it lacks."""
    keys = _keys(protocol)
    satisfied: list[Candidate] = []
    unmet: list[Unmet] = []
    for c in enabled_by_keys(protocol, rows, role):
        if _scope_of(_message(protocol, c.message), keys, c.inputs) != dict(key_scope):
            continue
        missing = tuple(p for p in c.outputs if p not in values)
        nil_present = tuple(p for p in c.nils if p in values)
        if missing or nil_present:
            unmet.append(Unmet(c.message, c.inputs, missing, nil_present))
        else:
            satisfied.append(c)
    if len(satisfied) == 1:
        return Unique(satisfied[0], {p: values[p] for p in satisfied[0].outputs})
    if satisfied:
        return Ambiguous(tuple(satisfied))
    return NoneEnabled(tuple(unmet))


def _of_task(entry: frozenset[str], task: Mapping[str, Any], values: Mapping[str, Any]) -> bool:
    """Is an instance with *values* the task's (record 0022)?  It carries
    at least one entry key and agrees with the task on every one it
    carries."""
    shared = entry & values.keys()
    return bool(shared) and all(values[k] == task[k] for k in shared)


def is_stuck(protocol: Protocol, histories: Mapping[str, History], task: Mapping[str, Any]) -> bool:
    """Is *task* stuck in the history vector *histories* (R-9.10-3)?  It is
    not done (R-9.10-4); every message sent in it has been received; and no
    role of the vector has an enabled message in it.

    A message is sent in the task by a role of the vector that holds it as
    its sender; it is received when its receiver's history in the vector
    holds it.  One whose receiver has no history in the vector is not seen
    received, so a vector without the receiver never reports the task
    stuck: stuck is a report, and sufficient, never necessary.  An enabled
    candidate is in the task when its ``in`` values are the task's; one that
    takes no entry key starts a task of its own.  Fails when *task* is not a
    task of the vector."""
    if is_done(protocol, histories, task):
        return False
    entry = entry_keys(protocol)
    senders = {m.name: (m.sender, m.receiver) for m in protocol.messages}
    for role, history in histories.items():
        for s in history.instances:
            sender, receiver = senders[s.message]
            if sender != role or not _of_task(entry, task, s.values):
                continue
            if receiver not in histories or s not in histories[receiver].instances:
                return False
    for role, history in histories.items():
        rows = Rows.of(protocol, history)
        if any(_of_task(entry, task, c.inputs) for c in enabled_by_keys(protocol, rows, role)):
            return False
    return True


@dataclass(frozen=True)
class Seen:
    """One entry of a role's view: a value of a parameter, and the key tuple
    of the row that carries it."""

    keys: Mapping[str, Any]
    parameter: str
    value: Any


def view(protocol: Protocol, rows: Rows, key_scope: Mapping[str, Any]) -> list[Seen]:
    """A role's view at *key_scope* (record 0038): every value of a
    parameter that a candidate at that scope, taking the parameter ``in``
    with that value, would find known.  That is every value a row carries
    that agrees with *key_scope* on every key both carry, with the row's key
    tuple.  Where two rows give two values of one parameter, both are in
    the view.  In the order of the rows, then of the parameters' names;
    each entry once.  ``flint.team.role_scopes.known_values`` is what it
    replaces."""
    fits = {i for binding, ids in rows.by_keys.values()
            if all(binding[k] == key_scope[k] for k in binding.keys() & key_scope.keys()) for i in ids}
    found: list[Seen] = []
    seen: set[Any] = set()
    for i in sorted(fits):
        row = rows.rows[i]
        binding = {k: row[k] for k in sorted(row) if k in rows.keys}
        for p in sorted(row):
            mark = (_frozen(binding), p, _frozen(row[p]))
            if mark not in seen:
                seen.add(mark)
                found.append(Seen(binding, p, row[p]))
    return found


def _spelled(value: Any) -> str:
    """*value* as the refusal words spell it, the same on both planes: a
    string quoted, an object with its names in order."""
    if isinstance(value, str):
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return "null"
    if isinstance(value, Mapping):
        return "{" + ", ".join(f"{k}: {_spelled(value[k])}" for k in sorted(value)) + "}"
    if isinstance(value, list | tuple):
        return "[" + ", ".join(_spelled(v) for v in value) + "]"
    return repr(value)


def refusal_words(
    protocol: Protocol, message: str, key_scope: Mapping[str, Any], reason: Blocker | Refused
) -> str:
    """The words of a refusal of a submission of *message* at *key_scope*
    (section 27 of the 0.4 draft, R-27-1): the protocol, the message, its
    sender, the key binding, the error's name, and the parameter or the
    message the refusal names.  *reason* is a :class:`Blocker` (an
    unsatisfied input, an unexpected output, an unexpected ``nil``) or a
    :class:`Refused` insertion (inconsistent with a named message, a missing
    value, an unknown message).  The Rust plane gives the same words."""
    if isinstance(reason, Refused) and reason.code is Refusal.UNKNOWN_MESSAGE:
        return f"UnknownMessage: protocol {protocol.name} has no message {reason.detail} (R-13.4-2)"
    sender = _message(protocol, message).sender
    head = f"{message} from {sender} in {protocol.name} at {_spelled(dict(key_scope))}"
    if isinstance(reason, Blocker):
        what = {
            Block.UNSATISFIED_INPUT: f"the in parameter {reason.parameter} is not known for the message",
            Block.UNEXPECTED_OUTPUT: f"the out parameter {reason.parameter} is already known for the message",
            Block.UNEXPECTED_NIL: f"the nil parameter {reason.parameter} is known for the message",
        }[reason.reason]
        return f"{reason.reason}: {head}: {what} (R-14.3-1)"
    if reason.code is Refusal.MISSING_VALUE:
        return f"MissingValue: {head}: the parameter {reason.detail} has no value (R-13.4-2)"
    against = "the role's initial knowledge" if reason.detail == INITIAL else f"the role's {reason.detail} messages"
    return f"Inconsistent: {head}: the instance is inconsistent with {against} (R-13.4-3)"
