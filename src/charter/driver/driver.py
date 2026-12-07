"""Stateless protocol driver implementation (see :mod:`charter.driver`)."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from typing import Any

from charter.engine import Engine
from charter.engine.types import Step, Template
from charter.model.protocol import Protocol

Mapper = Callable[[list[Template]], Any]
"""Role handler mapping enabled message templates to a transaction or ``None``.

Returned transactions are validated by the engine.
"""

Registration = tuple[Protocol, str, Mapper]
"""Mapper registration tuple: ``(protocol, role_name, mapper_callable)``."""


class Driver:
    """Stateless mediator between protocol engines and registered role mappers.

    Validates registrations at construction time and retains no enactment state
    across calls; callers pass records in and receive step results out.

    Attributes:
        mappers: Registered ``(protocol, role, mapper)`` tuples in poll order.
        engines: Mapping from protocol content hash to its :class:`Engine`.
    """

    mappers: list[Registration]
    """Registered mappers in poll order."""
    engines: dict[str, Engine]
    """Engine instances keyed by protocol content hash."""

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
        """Validate ``registration`` as ``(protocol, role, callable)`` with a
        declared role and return its :class:`Protocol`."""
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
        """Execute at most one enactment step from ``record``.

        Polls mappers registered for ``record``'s protocol in registration
        order, passing each its enabled templates. The first non-``None``
        transaction is submitted to ``Engine.step``.

        Args:
            record: Current enactment record.

        Returns:
            The :class:`Step` returned by ``Engine.step``, or ``None`` if no
            mapper produces a transaction.

        Raises:
            ValueError: If ``record`` is malformed or references an
                unregistered protocol, or if a mapper returns a message whose
                declared sender is another role.
        """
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
        """Yield ``hop(record)`` for each record in ``records`` where a mapper moves.

        Args:
            records: Iterable of enactment records.

        Yields:
            Non-``None`` :class:`Step` results in input order.
        """
        for record in records:
            result = self.hop(record)
            if result is not None:
                yield result

    def run(self, record: Any, *, limit: int) -> Iterator[Step]:
        """Step ``record`` repeatedly until quiescence or a non-accepted outcome.

        Feeds each accepted step's resulting record back into :meth:`hop`.
        Stops immediately after yielding the first non-``accepted`` outcome
        (because retrying would re-invoke the same mapper with identical input).

        Args:
            record: Initial enactment record.
            limit: Maximum number of steps before aborting.

        Yields:
            Each :class:`Step` returned by :meth:`hop`.

        Raises:
            RuntimeError: If a mapper can still move after ``limit`` steps.
        """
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
        """Look up the :class:`Engine` registered for ``record["protocol"]``."""
        if not isinstance(record, Mapping) or "protocol" not in record:
            raise ValueError("a record: an object that names its 'protocol' is expected")
        engine = self.engines.get(record["protocol"])
        if engine is None:
            raise ValueError(f"a record of protocol {record['protocol']!r}: no mapper is registered for that protocol")
        return engine

    @staticmethod
    def _check_it_fills_its_own_role(protocol: Protocol, role: str, transaction: Any) -> None:
        """Reject transactions naming a message sent by a role other than ``role``.

        All other transaction validation is delegated to the engine.
        """
        if not isinstance(transaction, Mapping):
            return
        message = transaction.get("message")
        for declared in protocol.messages:
            if declared.name == message and declared.sender != role:
                raise ValueError(
                    f"the mapper for '{role}' of protocol '{protocol.name}' returned '{message}', which '{declared.sender}' sends"
                )


__all__ = ["Driver", "Mapper", "Registration"]
