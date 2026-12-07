"""Pure functional LoST history semantics: agreement, knowledge, enabling, insertion, completion, and done.

Implements the per-role message-history rules from records 0014, 0015, and 0016
(LoST III-E, Algorithms 1 and 3) using the rule numbering of the 0.4 draft
(``docs/agent-protocol-language-spec-v0.4-draft.md``). This module is strictly
pure and holds no storage, transport, signing, or clock state (record 0010).
Conformance vectors live in ``tests/wire/vectors/history.json``.

Summary of symbols and specification rules:
    * :class:`Instance`: message with bindings for all ``in`` and ``out``
      parameters and none for ``nil`` parameters (R-4.4-2, R-10.4-1).
    * :class:`History`: one role's sent/received instances plus its initial
      knowledge (R-4.8-1, R-13.2-1), treated as a single virtual instance whose
      supply is the caller's responsibility.
    * :func:`agrees`: R-11.2-1, R-11.2-2.
    * :func:`known_for`: R-11.3-1.
    * :func:`blockers`, :func:`is_enabled`: R-14.3-1.
    * :func:`enabled_candidates`: R-14.3-1, R-14.4-1.
    * :func:`insert`: R-13.4-2 (items 1, 2, 5), R-13.4-3.
    * :func:`give`: initial-knowledge insertion under Algorithm 1 (record 0041).
    * :func:`unbound_parameters`, :func:`is_complete`: R-9.10-1, R-9.10-2,
      and ``@nilable`` (R-9.11-1).
    * :func:`tasks`: R-4.7-3 over ``Protocol.entry_keys``.
    * :func:`enactments`: R-4.7-1 as interpreted in record 0022.
    * :func:`is_done`, :func:`unextended`: R-9.10-4.
    * :func:`never_together`: detects protocols where no task can exist (record 0022).

A candidate (R-4.8-4) is an :class:`Instance` that may omit non-key ``out``
parameters as well as any key it mints; an omitted minted key denotes a fresh
value absent from the sender's history (paragraph after R-11.2-2). Type/schema
validation, version pinning, and sender signatures are checked elsewhere
(R-13.4-2 items 1, 3, 4); authorization is deployment-defined (R-14.3-2).
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from itertools import product
from typing import Any

from charter.model.models import Adornment, MessageDefinition
from charter.model.protocol import Protocol
from charter.model.values import among, same_value


@dataclass(frozen=True, eq=False)
class Instance:
    """Concrete message instance with bindings for its ``in`` and ``out`` parameters.

    ``nil`` parameters carry no binding (R-4.4-2, R-10.4-1). Two instances are
    equal iff they have the same message name and equal parameter bindings
    under :func:`charter.model.values.same_value` (so ``True != 1``).

    Attributes:
        message: Protocol message name.
        values: Mapping from bound parameter names to values.
    """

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
    """Single role's ordered message history and initial knowledge (R-4.8-1, R-13.2-1).

    Attributes:
        instances: Sent and received message instances in insertion order.
        initial: Initial knowledge bindings, treated as a single virtual instance.
    """

    instances: tuple[Instance, ...] = ()
    initial: Mapping[str, Any] = field(default_factory=dict)


class Block(StrEnum):
    """Reason a parameter prevents a candidate from being enabled (R-14.3-1; section 27)."""

    UNSATISFIED_INPUT = "UnsatisfiedInput"
    """An ``in`` parameter is not known for the candidate."""
    UNEXPECTED_OUTPUT = "UnexpectedOutput"
    """An ``out`` parameter (key or non-key) is already known for the candidate."""
    UNEXPECTED_NIL = "UnexpectedNil"
    """A ``nil`` parameter is already known for the candidate."""


@dataclass(frozen=True)
class Blocker:
    """Parameter preventing a candidate from being enabled, paired with its reason."""

    parameter: str
    reason: Block


@dataclass(frozen=True)
class Candidate:
    """Enabled send candidate for a role (R-14.3-1, R-14.4-1).

    Attributes:
        message: Protocol message name.
        inputs: Bound ``in`` parameter values.
        outputs: ``out`` parameter names (including minted keys) the sender must
            supply, in message parameter order.
        nils: ``nil`` parameter names, in message parameter order.
    """

    message: str
    inputs: Mapping[str, Any]
    outputs: tuple[str, ...]
    nils: tuple[str, ...]


class Refusal(StrEnum):
    """Reason a history store refuses an instance insertion (R-13.4-2; section 27)."""

    UNKNOWN_MESSAGE = "UnknownMessage"
    MISSING_VALUE = "MissingValue"
    INCONSISTENT = "Inconsistent"


class Refused(Exception):
    """Raised when :func:`insert` or :func:`give` rejects an insertion (R-13.4-2).

    Attributes:
        code: Refusal reason code.
        detail: Message name for ``UnknownMessage``, parameter name for
            ``MissingValue``, or conflicting relation name for ``Inconsistent``
            (:data:`INITIAL` for initial knowledge).
    """

    code: Refusal
    detail: str

    def __init__(self, code: Refusal, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


INITIAL = "initial knowledge"
"""Relation name reported by :class:`Refused` for conflicts with initial knowledge."""


# -- protocol inspection ------------------------------------------------------


def _message(protocol: Protocol, name: str) -> MessageDefinition:
    for m in protocol.messages:
        if m.name == name:
            return m
    raise KeyError(f"protocol '{protocol.name}' has no message '{name}'")


def _keys(protocol: Protocol) -> frozenset[str]:
    return frozenset(p.name for p in protocol.key_parameters())


def _bound(m: MessageDefinition) -> frozenset[str]:
    """Return the parameter names carried by an instance of ``m`` (all non-``nil`` parameters)."""
    return frozenset(mp.name for mp in m.parameters if mp.adornment is not Adornment.NIL)


def _check_candidate(m: MessageDefinition, t: Instance) -> None:
    """Validate that ``t`` is a well-formed candidate of ``m`` (R-4.8-4)."""
    extra = set(t.values) - _bound(m)
    if extra:
        raise ValueError(f"{m.name}: values for {sorted(extra)}, which the message does not carry")
    missing = [mp.name for mp in m.parameters if mp.adornment is Adornment.IN and mp.name not in t.values]
    if missing:
        raise ValueError(f"{m.name}: no value for the in parameters {missing}")


def _carried(history: History) -> Iterator[Mapping[str, Any]]:
    """Yield parameter mappings carried by ``history``, starting with initial knowledge (R-4.8-2, R-13.2-1)."""
    if history.initial:
        yield history.initial
    for s in history.instances:
        yield s.values


def _keys_carried(message: MessageDefinition, keys: frozenset[str]) -> frozenset[str]:
    """Return the subset of ``keys`` carried by ``message`` (R-11.1-1)."""
    return frozenset(carried.name for carried in message.parameters if carried.name in keys)


# -- agreement, knowledge, and enabling ---------------------------------------


def _agrees(protocol: Protocol, carried: Mapping[str, Any], t: Instance) -> bool:
    m = _message(protocol, t.message)
    keys = _keys(protocol)
    for mp in m.parameters:
        p = mp.name
        if p not in carried or mp.adornment is Adornment.NIL:
            continue  # Present in only one side, or nil in either (R-11.2-1, reading 2).
        if mp.adornment is Adornment.OUT and p not in keys:
            continue  # Non-key out parameter of t (R-11.2-1, reading 1).
        if p not in t.values:
            return False  # Key minted by t, assumed fresh to the sender (R-11.2-2).
        if not same_value(carried[p], t.values[p]):
            return False
    return True


def agrees(protocol: Protocol, s: Instance, t: Instance) -> bool:
    """Return whether stored instance ``s`` agrees with candidate ``t`` (R-11.2-1, R-11.2-2).

    Instances agree iff they carry equal values for every shared parameter,
    excluding parameters adorned ``nil`` in either and non-key ``out``
    parameters of ``t``. Keys minted by ``t`` are compared like any other
    shared parameter (reading 4).

    Args:
        protocol: Governing protocol definition.
        s: Existing stored instance.
        t: Candidate instance to compare against.

    Returns:
        ``True`` if ``s`` agrees with ``t``.

    Raises:
        KeyError: If ``t.message`` is not defined in ``protocol``.
        ValueError: If ``t`` is not a valid candidate for its message.
    """
    _check_candidate(_message(protocol, t.message), t)
    return _agrees(protocol, s.values, t)


def known_for(protocol: Protocol, history: History, candidate: Instance, parameter: str) -> bool:
    """Return whether ``parameter`` is known for ``candidate`` in ``history`` (R-11.3-1).

    A parameter is known iff ``history`` (including initial knowledge) contains
    an instance that carries ``parameter`` and agrees with ``candidate``.

    Args:
        protocol: Governing protocol definition.
        history: Sender's local history.
        candidate: Candidate instance being evaluated.
        parameter: Parameter name to test.

    Returns:
        ``True`` if an agreeing binding for ``parameter`` exists in ``history``.
    """
    _check_candidate(_message(protocol, candidate.message), candidate)
    return any(parameter in c and _agrees(protocol, c, candidate) for c in _carried(history))


def blockers(protocol: Protocol, history: History, candidate: Instance) -> list[Blocker]:
    """Return all parameters blocking ``candidate`` from being enabled (R-14.3-1).

    Checks each parameter in message order: an unknown ``in`` yields
    ``UNSATISFIED_INPUT``, a known ``out`` yields ``UNEXPECTED_OUTPUT``, and a
    known ``nil`` yields ``UNEXPECTED_NIL``.

    Args:
        protocol: Governing protocol definition.
        history: Sender's local history.
        candidate: Candidate instance to evaluate.

    Returns:
        List of :class:`Blocker` records in message parameter order; empty iff
        the candidate is enabled.
    """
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
    """Return whether ``candidate`` is enabled for its sender in ``history`` (R-14.3-1)."""
    return not blockers(protocol, history, candidate)


def enabled_candidates(protocol: Protocol, history: History, role: str) -> list[Candidate]:
    """Enumerate all enabled send candidates for ``role`` given ``history`` (R-14.1-1, R-14.3-1, R-14.4-1).

    Evaluates every message sent by ``role`` over all assignments of its ``in``
    parameters drawn from values present in ``history`` (minted keys are
    treated as fresh to the sender). Results are ordered by protocol message
    order, then by first-appearance order of values in ``history``.

    Args:
        protocol: Governing protocol definition.
        history: Local history of ``role``.
        role: Role name to query.

    Returns:
        List of enabled :class:`Candidate` records.
    """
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


# -- insertion ----------------------------------------------------------------


def insert(protocol: Protocol, history: History, instance: Instance) -> History:
    """Insert ``instance`` into ``history`` under LoST Algorithm 1 (R-13.4-2, R-13.4-3).

    Duplicate instances are no-ops and return ``history`` unchanged (R-10.7-1).

    Args:
        protocol: Governing protocol definition.
        history: Target role's current history.
        instance: Sent or received message instance to insert.

    Returns:
        Updated :class:`History` containing ``instance``.

    Raises:
        Refused: With ``UnknownMessage`` if the message is not in ``protocol``,
            ``MissingValue`` if any bound parameter is missing, or
            ``Inconsistent`` if ``instance`` conflicts with an existing
            relation (R-13.4-3).
        ValueError: If ``instance`` carries values for parameters not bound by
            its message.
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
        # Check consistency per relation as in LoST Algorithm 1 line 11
        # (R-13.4-3, reading 17): all rows of a relation share the same schema.
        shared = [p for p in rows[0] if p in instance.values]
        on_keys = [p for p in shared if p in keys]
        if any(_same(r, instance.values, on_keys) for r in rows) and not any(
            _same(r, instance.values, shared) for r in rows
        ):
            raise Refused(Refusal.INCONSISTENT, name)
    return History((*history.instances, instance), history.initial)


def give(protocol: Protocol, history: History, initial: Mapping[str, Any]) -> History:
    """Attach initial knowledge ``initial`` to ``history`` via Algorithm 1 (record 0041, R-13.2-1).

    Checks ``initial`` against every existing relation in ``history`` (including
    any prior initial-knowledge row). Supplying an identical row is a no-op and
    returns ``history`` unchanged.

    Args:
        protocol: Governing protocol definition.
        history: Target role's current history.
        initial: Mapping of ``@external`` parameter bindings.

    Returns:
        Updated :class:`History` with ``initial`` attached.

    Raises:
        Refused: With ``Inconsistent`` if an existing relation agrees on shared
            keys while disagreeing on another shared parameter.
        ValueError: If ``initial`` includes non-``@external`` parameters or if
            ``history`` already holds a different initial-knowledge row.
    """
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


# -- completion and done ------------------------------------------------------


def unbound_parameters(
    protocol: Protocol, histories: Mapping[str, History], enactment: Mapping[str, Any]
) -> list[str]:
    """Return required public parameters still unbound in ``enactment`` (R-9.10-1, R-9.10-2).

    A parameter is bound if some role's history (including initial knowledge)
    carries it under ``enactment``'s values for its place keys
    (:class:`~charter.model.integrity.KeyIntegrity`: its home per R-11.5-1 and
    R-11.5-3, or for an ``@external`` parameter the keys common to all carrying
    messages). Private and ``@nilable`` parameters are never required
    (R-9.11-1). Initial knowledge carries no minted keys and is matched on the
    home keys it carries.

    Args:
        protocol: Governing protocol definition.
        histories: Mapping from role name to local :class:`History`.
        enactment: Total binding of all protocol key parameters.

    Returns:
        Missing required parameter names in protocol parameter order.

    Raises:
        ValueError: If ``enactment`` does not bind exactly the protocol's keys.
    """
    keys = _keys(protocol)
    if set(enactment) != keys:
        raise ValueError(f"an enactment binds the whole key {sorted(keys)}, not {sorted(enactment)}")
    carried = [c for h in histories.values() for c in _carried(h)]
    integrity = protocol.key_integrity()
    missing: list[str] = []
    for p in protocol.parameters:
        if p.key or p.private or p.nilable:
            continue
        place = integrity.places[p.name]
        if not any(
            p.name in c and all(same_value(c[k], enactment[k]) for k in place if k in c) for c in carried
        ):
            missing.append(p.name)
    return missing


def is_complete(protocol: Protocol, histories: Mapping[str, History], enactment: Mapping[str, Any]) -> bool:
    """Return whether ``enactment`` is complete in ``histories`` (R-9.10-1)."""
    return not unbound_parameters(protocol, histories, enactment)


def tasks(protocol: Protocol, histories: Mapping[str, History]) -> list[dict[str, Any]]:
    """Return entry-key bindings for all tasks present in ``histories`` (R-4.7-3, record 0022).

    A task exists for an entry-key binding iff at least one instance (including
    initial knowledge, R-13.2-1) carries all entry keys with those values.
    Returned in first-appearance order across roles sorted by name.

    Args:
        protocol: Governing protocol definition.
        histories: Mapping from role name to local :class:`History`.

    Returns:
        List of entry-key binding dicts.
    """
    return [t.binding for t in _tasks(protocol, histories)]


def is_done(
    protocol: Protocol, histories: Mapping[str, History], task: Mapping[str, Any] | None = None
) -> bool:
    """Return whether ``task`` (or the whole history vector) is done (R-9.10-4, record 0022).

    A task is done iff it has at least one enactment (:func:`enactments`),
    every enactment is complete (R-9.10-1), and every key binding begun in the
    task is extended by at least one enactment (:func:`unextended`). If
    ``task`` is ``None``, returns ``True`` iff at least one task exists and
    every task is done.

    Args:
        protocol: Governing protocol definition.
        histories: Mapping from role name to local :class:`History`.
        task: Optional entry-key binding identifying a single task.

    Returns:
        ``True`` if the task (or all tasks) satisfy the done condition.

    Raises:
        ValueError: If ``task`` is specified but not present in ``histories``.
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
    """Return all total key bindings (enactments) of ``task`` in ``histories`` (R-4.7-1, record 0022).

    An enactment is formed by joining pairwise-agreeing key bindings of
    instances belonging to ``task`` (instances carrying at least one entry key
    and agreeing with the task on all shared entry keys). Single-instance
    enactments appear first in first-appearance order, followed by joined
    enactments in formation order.

    Args:
        protocol: Governing protocol definition.
        histories: Mapping from role name to local :class:`History`.
        task: Optional entry-key binding; if ``None``, returns enactments for
            every task in task order.

    Returns:
        List of total key-binding dicts.

    Raises:
        ValueError: If ``task`` is specified but not present in ``histories``.
    """
    found = _tasks(protocol, histories)
    chosen = found if task is None else [_task(found, task)]
    return [e for t in chosen for e in t.whole]


def unextended(
    protocol: Protocol, histories: Mapping[str, History], task: Mapping[str, Any] | None = None
) -> list[dict[str, Any]]:
    """Return begun key bindings in ``task`` not extended by any enactment (R-11.4, R-9.10-4, record 0022).

    Args:
        protocol: Governing protocol definition.
        histories: Mapping from role name to local :class:`History`.
        task: Optional entry-key binding; if ``None``, aggregates deduplicated
            unextended bindings across all tasks in first-appearance order.

    Returns:
        List of unextended partial key-binding dicts.

    Raises:
        ValueError: If ``task`` is specified but not present in ``histories``.
    """
    found = _tasks(protocol, histories)
    chosen = found if task is None else [_task(found, task)]
    out: list[dict[str, Any]] = []
    for t in chosen:
        for b in t.begun:
            if not any(_extends(e, b) for e in t.whole) and not among(b, out):
                out.append(b)
    return out


def never_together(protocol: Protocol) -> tuple[str, ...]:
    """Return the entry keys if no task can ever exist in ``protocol``, else ``()`` (record 0022).

    A task is impossible iff the entry keys are not all ``@external`` and no
    message carries all of them together.
    """
    entry = frozenset(protocol.entry_keys())
    external = {p.name for p in protocol.parameters if p.external}
    if entry <= external or any(entry <= _bound(m) for m in protocol.messages):
        return ()
    return tuple(p.name for p in protocol.key_parameters() if p.name in entry)


@dataclass(frozen=True)
class _Task:
    binding: dict[str, Any]
    """Entry-key binding identifying the task."""
    begun: list[dict[str, Any]]
    """Distinct key bindings of the task's instances in first-appearance order."""
    whole: list[dict[str, Any]]
    """Total key bindings (enactments) formed from ``begun``."""


def _tasks(protocol: Protocol, histories: Mapping[str, History]) -> list[_Task]:
    """Extract all tasks, their begun key bindings, and their enactments (record 0022).

    Roles are scanned in sorted name order.
    """
    keys, entry = _keys(protocol), frozenset(protocol.entry_keys())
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
    """Compute the closure of ``begun`` under pairwise-consistent dict union."""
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
