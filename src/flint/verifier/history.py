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

A candidate (R-4.8-4) is an :class:`Instance` whose non-key ``out`` values may
be missing.  A key it mints may be missing too, and then stands for a value
new to its sender, which no instance the sender holds carries (the paragraph
after R-11.2-2).  Types, schemas, the version pin and the signed sender are
checked elsewhere (R-13.4-2 items 1, 3 and 4); permission is the deployment's
(R-14.3-2).
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from itertools import product
from typing import Any

from flint.model.models import Adornment, MessageDefinition
from flint.model.protocol import Protocol
from flint.model.values import among, same_value


@dataclass(frozen=True, eq=False)
class Instance:
    """A message instance: the message's name and a value for each ``in``
    and ``out`` parameter it carries (R-4.4-2).  A ``nil`` parameter carries
    no value (R-10.4-1).

    Two instances are equal when they are of the same message and carry
    equal values for the same parameters, by the one equality of values
    (:func:`flint.model.values.same_value`): ``true`` is not ``1``."""

    message: str
    values: Mapping[str, Any]

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Instance):
            return NotImplemented
        return self.message == other.message and same_value(self.values, other.values)

    def __hash__(self) -> int:
        return hash((self.message, frozenset(self.values)))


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

    code: Refusal
    detail: str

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
    return frozenset(p.name for p in protocol.key_parameters())


def _bound(m: MessageDefinition) -> frozenset[str]:
    """The parameters an instance of *m* carries a value of."""
    return frozenset(mp.name for mp in m.parameters if mp.adornment is not Adornment.NIL)


def _check_candidate(m: MessageDefinition, t: Instance) -> None:
    """Refuse what is not a candidate of *m* (R-4.8-4): a value for a
    parameter it does not bind, or no value for an ``in`` parameter."""
    extra = set(t.values) - _bound(m)
    if extra:
        raise ValueError(f"{m.name}: values for {sorted(extra)}, which the message does not carry")
    missing = [mp.name for mp in m.parameters if mp.adornment is Adornment.IN and mp.name not in t.values]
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
    producers = {
        _keys_carried(m, keys) for m in protocol.messages
        if any(mp.name == parameter and mp.adornment is Adornment.OUT for mp in m.parameters)
    }
    if len(producers) > 1:
        raise ValueError(f"'{parameter}' has two homes {sorted(sorted(h) for h in producers)} (R-11.5-1)")
    if producers:
        return next(iter(producers))
    carriers = [_keys_carried(m, keys) for m in protocol.messages if any(mp.name == parameter for mp in m.parameters)]
    return frozenset.intersection(*carriers) if carriers else frozenset()


def _keys_carried(message: MessageDefinition, keys: frozenset[str]) -> frozenset[str]:
    """The keys, of *keys*, that *message* carries (R-11.1-1)."""
    return frozenset(carried.name for carried in message.parameters if carried.name in keys)


# -- agree, known, enabled ----------------------------------------------------


def _agrees(protocol: Protocol, carried: Mapping[str, Any], t: Instance) -> bool:
    m = _message(protocol, t.message)
    keys = _keys(protocol)
    for mp in m.parameters:
        p = mp.name
        if p not in carried or mp.adornment is Adornment.NIL:
            continue  # carried by one only, or nil in either (R-11.2-1, reading 2)
        if mp.adornment is Adornment.OUT and p not in keys:
            continue  # a non-key out of t (R-11.2-1, reading 1)
        if p not in t.values:
            return False  # a key t mints, new to the sender (R-11.2-2)
        if not same_value(carried[p], t.values[p]):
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
        if mp.adornment is Adornment.IN and not known:
            found.append(Blocker(mp.name, Block.UNSATISFIED_INPUT))
        elif mp.adornment is Adornment.OUT and known:
            found.append(Blocker(mp.name, Block.UNEXPECTED_OUTPUT))
        elif mp.adornment is Adornment.NIL and known:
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
        ins = [mp.name for mp in m.parameters if mp.adornment is Adornment.IN]
        choices = [_distinct(c[p] for c in carried if p in c) for p in ins]
        outputs = tuple(mp.name for mp in m.parameters if mp.adornment is Adornment.OUT)
        nils = tuple(mp.name for mp in m.parameters if mp.adornment is Adornment.NIL)
        for values in product(*choices):
            candidate = Instance(m.name, dict(zip(ins, values, strict=True)))
            if is_enabled(protocol, history, candidate):
                found.append(Candidate(m.name, candidate.values, outputs, nils))
    return found


def _distinct(values: Iterable[Any]) -> list[Any]:
    out: list[Any] = []
    for v in values:
        if not among(v, out):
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
    external = {p.name for p in protocol.parameters if p.external}
    extra = set(initial) - external
    if extra:
        raise ValueError(f"{protocol.name}: initial knowledge of {sorted(extra)}, which are not @external")
    if same_value(history.initial, initial):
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
    return all(same_value(a[p], b[p]) for p in parameters)


# -- complete, done -----------------------------------------------------------


def unbound_parameters(
    protocol: Protocol, histories: Mapping[str, History], enactment: Mapping[str, Any]
) -> list[str]:
    """The required public parameters not bound in *enactment*, a binding of
    the protocol's whole key, in the protocol's order, which is the order
    of names (R-9.10-1, R-9.10-2).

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
            p.name in c and all(same_value(c[k], enactment[k]) for k in place if k in c) for c in carried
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
            if not any(_extends(e, b) for e in t.whole) and not among(b, out):
                out.append(b)
    return out


def never_together(protocol: Protocol) -> tuple[str, ...]:
    """The entry keys of *protocol*, in its order of keys, when no task can
    ever exist in it (record 0022): they are not all ``@external`` and no
    message carries them all.  Empty otherwise."""
    entry = entry_keys(protocol)
    external = {p.name for p in protocol.parameters if p.external}
    if entry <= external or any(entry <= _bound(m) for m in protocol.messages):
        return ()
    return tuple(p.name for p in protocol.key_parameters() if p.name in entry)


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
    by a message that takes no key.  One binding of them is one enactment
    (the platform's record 0041), so each binding of the ``@external`` keys is its
    own enactment.  How a caller names an enactment is not specified."""
    keys = _keys(protocol)
    external = {p.name for p in protocol.key_parameters() if p.external}
    minted = {
        mp.name
        for m in protocol.messages
        if not any(mp.name in keys and mp.adornment is Adornment.IN for mp in m.parameters)
        for mp in m.parameters
        if mp.name in keys and mp.adornment is Adornment.OUT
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
            if not among(t, bindings):
                bindings.append(t)
    found: list[_Task] = []
    for t in bindings:
        begun: list[dict[str, Any]] = []
        for c in carried:
            if entry & c.keys() and all(same_value(c[k], t[k]) for k in entry & c.keys()):
                b = {k: c[k] for k in keys if k in c}
                if not among(b, begun):
                    begun.append(b)
        found.append(_Task(t, begun, [g for g in _joins(begun) if g.keys() == keys]))
    return found


def _task(found: list[_Task], task: Mapping[str, Any]) -> _Task:
    for t in found:
        if same_value(t.binding, task):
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
            if all(same_value(a[k], b[k]) for k in a.keys() & b.keys()):
                joined = {**a, **b}
                if not among(joined, grown):
                    grown.append(joined)
        i += 1
    return grown


def _extends(e: Mapping[str, Any], b: Mapping[str, Any]) -> bool:
    return all(k in e and same_value(e[k], v) for k, v in b.items())
