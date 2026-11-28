"""The driver: it runs the transducer and calls the mappers (the package's
doc)."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from typing import Any

from flint.engine import Engine
from flint.engine.types import Step, Template
from flint.model.protocol import Protocol

Mapper = Callable[[list[Template]], Any]
"""A mapper: the message templates its role may fill, in; a transaction, or
``None`` for no move, out.  What it returns is the engine's to judge."""

Registration = tuple[Protocol, str, Mapper]
"""A mapper as it is registered: the protocol, the role, the function."""


class Driver:
    """What stands between the engine and the mappers.  It is made from the
    mappers, which it checks, and it keeps nothing else: every record is
    handed in and handed back."""

    mappers: list[Registration]
    """The mappers, in the order they are asked."""
    engines: dict[str, Engine]
    """The engine of each protocol that a mapper is registered for, by the
    protocol's hash."""

    def __init__(self, mappers: Sequence[Registration]) -> None:
        if isinstance(mappers, (str, bytes, Mapping)) or not isinstance(mappers, Sequence):
            raise ValueError("the mappers: a list of (protocol, role, function) is expected")
        engines: dict[str, Engine] = {}
        for registration in mappers:
            protocol = self._checked(registration)
            if protocol.content_hash not in engines:
                engines[protocol.content_hash] = Engine(protocol)
        self.mappers = list(mappers)
        self.engines = engines

    @staticmethod
    def _checked(registration: object) -> Protocol:
        """The protocol of *registration*, having checked that it is
        ``(protocol, role, function)`` and that the role is one of the
        protocol's."""
        if not isinstance(registration, tuple) or len(registration) != 3:
            raise ValueError("a mapper is registered as (protocol, role, function)")
        protocol, role, function = registration
        if not isinstance(protocol, Protocol):
            raise ValueError(f"a mapper is registered for a protocol, not {protocol!r}")
        if role not in {declared.name for declared in protocol.roles}:
            raise ValueError(f"a mapper is registered for {role!r}, which is not a role of protocol '{protocol.name}'")
        if not callable(function):
            raise ValueError(f"the mapper for '{role}' of protocol '{protocol.name}' is not a function")
        return protocol

    def hop(self, record: Any) -> Step | None:
        """One step from *record*, or ``None`` when no mapper moves.  The
        mappers registered for the record's protocol are asked in order,
        each with the templates of its role, and the first to return a
        transaction has it handed to ``step``.  A record of a protocol that
        no mapper is registered for, and a mapper that returns another
        role's message, are each a ``ValueError``."""
        engine = self._engine_of(record)
        protocol = engine.protocol
        for registered, role, mapper in self.mappers:
            if registered.content_hash != protocol.content_hash:
                continue
            templates = engine.enabled(record, role)
            if len(templates) == 0:
                continue
            transaction = mapper(templates)
            if transaction is None:
                continue
            self._check_it_fills_its_own_role(protocol, role, transaction)
            return engine.step(record, transaction)
        return None

    def drive(self, records: Iterable[Any]) -> Iterator[Step]:
        """``hop`` over *records*: for each one, in order, what ``step``
        returned for the step taken from it; nothing for a record that no
        mapper moves on."""
        for record in records:
            result = self.hop(record)
            if result is not None:
                yield result

    def run(self, record: Any, *, limit: int) -> Iterator[Step]:
        """From *record*, step after step, each accepted record fed back in:
        what ``step`` returned each time.  It ends when no mapper moves, and
        after the first outcome that is not ``accepted`` (the same mapper
        would only be asked the same again).  An enactment still moving
        after *limit* steps is a ``RuntimeError``."""
        for _ in range(limit):
            result = self.hop(record)
            if result is None:
                return
            yield result
            if result["outcome"]["outcome"] != "accepted":
                return
            record = result["record"]
        if self.hop(record) is not None:
            raise RuntimeError(f"the enactment has not stopped after {limit} steps")

    def _engine_of(self, record: Any) -> Engine:
        """The engine of the protocol that *record* names, which is one a
        mapper is registered for."""
        if not isinstance(record, Mapping) or "protocol" not in record:
            raise ValueError("a record: an object that names its 'protocol' is expected")
        engine = self.engines.get(record["protocol"])
        if engine is None:
            raise ValueError(f"a record of protocol {record['protocol']!r}: no mapper is registered for that protocol")
        return engine

    @staticmethod
    def _check_it_fills_its_own_role(protocol: Protocol, role: str, transaction: Any) -> None:
        """A mapper fills its own role.  Anything else that it returns is
        the engine's to judge."""
        if not isinstance(transaction, Mapping):
            return
        message = transaction.get("message")
        for declared in protocol.messages:
            if declared.name == message and declared.sender != role:
                raise ValueError(
                    f"the mapper for '{role}' of protocol '{protocol.name}' returned '{message}', which '{declared.sender}' sends"
                )


__all__ = ["Driver", "Mapper", "Registration"]
