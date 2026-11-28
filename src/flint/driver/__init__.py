"""A first driver: it runs the transducer and calls the mappers.

The words are Richard's (2026-11-25, ``docs/founding.md``, "Direction").
The **transducer** is the engine's ``step``: a record and a transaction in,
an outcome and the next record out.  A **mapper** is the user's code for one
role of one protocol: a pure function from the message templates the role
may fill to a transaction, or to ``None`` when it makes no move.  The
**driver** is what stands between them: it holds the record, asks the engine
what the mapper's role may send, calls the mapper, hands what the mapper
returns to ``step``, and passes on the record the engine built.

    record 0 -> [driver: enabled, mapper, step] -> record 1 -> [...] -> record 2

So a mapper writes values and no structure, and it never holds a record: a
record is the whole enactment, and a role may know only part of it.  What a
mapper sees is its templates, which carry what its role may know.

A mapper is registered as ``(protocol, role, function)``.  The protocols a
driver can read are the ones its mappers are registered for; a record says
which it is of, by hash, so one stream may carry records of several.

**hop(mappers, record)** takes one step from one record, or none: the
mappers registered for the record's protocol are asked in the order given,
each with the templates of its role, and the first to return a transaction
has it handed to ``step``.  The answer is what ``step`` returns, ``{"outcome":
..., "record": ...}``, or ``None`` when no mapper moves.

**drive(mappers, records)** is ``hop`` over a stream: one step, or none, for
each record that comes in.  **run(mappers, record, limit=...)** feeds each
accepted record back in, from one record until no mapper moves, and stops at
the first outcome that is not ``accepted``.

Nothing here does I/O or keeps anything between calls.  One driver takes
one step at a time, so the record it extends has one succession; two drivers
extending the same record are the caller's to prevent, as before.

Not part of the core: nothing in the engine, the verifier or the package's
top level imports this.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from typing import Any

from flint.engine import enabled, step
from flint.model.protocol import Protocol

Mapper = Callable[[list[dict[str, Any]]], Any]
"""A mapper: the message templates its role may fill, in; a transaction, or
``None`` for no move, out."""

Registration = tuple[Protocol, str, Mapper]


def _registered(mappers: Any) -> tuple[dict[str, Protocol], list[Registration]]:
    """The protocols by hash, and the registrations, having checked each."""
    if isinstance(mappers, (str, bytes, Mapping)) or not isinstance(mappers, Sequence):
        raise ValueError("the mappers: a list of (protocol, role, function) is expected")
    protocols: dict[str, Protocol] = {}
    for registration in mappers:
        if not isinstance(registration, tuple) or len(registration) != 3:
            raise ValueError("a mapper is registered as (protocol, role, function)")
        protocol, role, function = registration
        if not isinstance(protocol, Protocol):
            raise ValueError(f"a mapper is registered for a protocol, not {protocol!r}")
        if role not in {r.name for r in protocol.roles}:
            raise ValueError(f"a mapper is registered for {role!r}, which is not a role of protocol '{protocol.name}'")
        if not callable(function):
            raise ValueError(f"the mapper for '{role}' of protocol '{protocol.name}' is not a function")
        protocols[protocol.content_hash] = protocol
    return protocols, list(mappers)


def _hop(protocols: Mapping[str, Protocol], mappers: Sequence[Registration], record: Any) -> dict[str, Any] | None:
    if not isinstance(record, Mapping) or "protocol" not in record:
        raise ValueError("a record: an object that names its 'protocol' is expected")
    protocol = protocols.get(record["protocol"])
    if protocol is None:
        raise ValueError(f"a record of protocol {record['protocol']!r}: no mapper is registered for that protocol")
    senders = {m.name: m.sender for m in protocol.messages}
    for registered, role, mapper in mappers:
        if registered.content_hash != protocol.content_hash:
            continue
        templates = enabled(protocol, record, role)
        if not templates:
            continue
        transaction = mapper(templates)
        if transaction is None:
            continue
        # A mapper fills its own role.  Anything else it returns is the engine's to judge.
        message = transaction.get("message") if isinstance(transaction, Mapping) else None
        if isinstance(message, str) and message in senders and senders[message] != role:
            raise ValueError(
                f"the mapper for '{role}' of protocol '{protocol.name}' returned '{message}', which '{senders[message]}' sends"
            )
        return step(protocol, record, transaction)
    return None


def hop(mappers: Sequence[Registration], record: Any) -> dict[str, Any] | None:
    """One step from *record*, or ``None`` when no mapper moves (the
    module's doc).  A record of a protocol no mapper is registered for, a
    registration that is not ``(protocol, role, function)``, and a mapper
    that returns another role's message are each a ``ValueError``."""
    protocols, registered = _registered(mappers)
    return _hop(protocols, registered, record)


def drive(mappers: Sequence[Registration], records: Iterable[Any]) -> Iterator[dict[str, Any]]:
    """``hop`` over *records*: for each one, in order, what ``step`` returned
    for the step taken from it; nothing for a record no mapper moves on.
    The mappers are checked when this is called, not when the first item is
    asked for."""
    protocols, registered = _registered(mappers)
    return _drive(protocols, registered, records)


def _drive(protocols: Any, registered: Any, records: Iterable[Any]) -> Iterator[dict[str, Any]]:
    for record in records:
        result = _hop(protocols, registered, record)
        if result is not None:
            yield result


def run(mappers: Sequence[Registration], record: Any, *, limit: int) -> Iterator[dict[str, Any]]:
    """From *record*, step after step, each accepted record fed back in:
    what ``step`` returned each time.  It ends when no mapper moves, and
    after the first outcome that is not ``accepted`` (the same mapper would
    only be asked the same again).  An enactment still moving after *limit* steps
    is a ``RuntimeError``.  The mappers are checked when this is called."""
    protocols, registered = _registered(mappers)
    return _run(protocols, registered, record, limit)


def _run(protocols: Any, registered: Any, record: Any, limit: int) -> Iterator[dict[str, Any]]:
    for _ in range(limit):
        result = _hop(protocols, registered, record)
        if result is None:
            return
        yield result
        if result["outcome"]["outcome"] != "accepted":
            return
        record = result["record"]
    if _hop(protocols, registered, record) is not None:
        raise RuntimeError(f"the enactment has not stopped after {limit} steps")


__all__ = ["Mapper", "drive", "hop", "run"]
