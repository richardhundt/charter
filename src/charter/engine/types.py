"""TypedDict definitions and closed-set constants for engine data structures.

Each structure represents a JSON object exchanged with :class:`~charter.engine.Engine`.
See :mod:`charter.engine` for execution semantics; this module defines static shapes
only and performs no runtime validation.

Values under ``seed``, ``keys``, ``in``, and ``out`` are JSON values conforming to
the parameter types declared by the protocol.
"""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from charter.model.check import MISSING, NOT_EXPECTED, WRONG_TYPE, Problem

# Closed set of outcome discriminators (enumerated by OUTCOMES).
ACCEPTED = "accepted"
DUPLICATE = "duplicate"
REFUSED = "refused"
MALFORMED = "malformed"
CONFLICT = "conflict"
OUTCOMES = (ACCEPTED, DUPLICATE, REFUSED, MALFORMED, CONFLICT)

# Closed set of refusal reasons (enumerated by REASONS).
UNKNOWN = "unknown"
"""Refusal reason for an ``in`` parameter unknown to the sender."""
ALREADY_KNOWN = "already known"
"""Refusal reason for an ``out`` parameter already known to the sender."""
MUST_BE_UNKNOWN = "must be unknown"
"""Refusal reason for a ``nil`` parameter already known to the sender."""
ANOTHER_ENACTMENT = "another enactment"
"""Refusal reason for an entry key whose value conflicts with the record's enactment."""
ANOTHER_SEED = "another seed"
"""Refusal reason for a non-key external parameter whose value conflicts with the seed (``OUT-12``)."""
REASONS = (UNKNOWN, ALREADY_KNOWN, MUST_BE_UNKNOWN, ANOTHER_ENACTMENT, ANOTHER_SEED)

# Closed set of malformed-outcome problem codes (enumerated by PROBLEMS).
# MISSING, NOT_EXPECTED, and WRONG_TYPE are shared with model type checking.
ANOTHER_PROTOCOL = "another protocol"
"""Problem code: the protocol hash does not match this engine's protocol."""
UNKNOWN_MESSAGE = "unknown message"
"""Problem code: the message name is not declared by this protocol."""
PROBLEMS = (MISSING, NOT_EXPECTED, WRONG_TYPE, ANOTHER_PROTOCOL, UNKNOWN_MESSAGE)

Values = dict[str, Any]
"""Mapping from parameter name to JSON value."""


# Functional TypedDict syntax is required because ``in`` is a Python keyword.
Slot = TypedDict("Slot", {
    "message": str,
    "keys": Values,
    "in": Values,
    "out": Values,
})
"""Materialized message in a record with its carried keys, read non-keys, and
produced non-keys. Reconstructed from cells rather than stored directly
(specification section 9.3, "row of a slot")."""


class Cell(TypedDict):
    """Record entries homed at one assignment of non-entry keys.

    Attributes:
        keys: Non-entry key assignment identifying this cell.
        values: Non-external parameter values homed at ``keys``.
        messages: Sorted names of messages recorded at ``keys``.
    """

    keys: Values
    values: Values
    messages: list[str]


class Record(TypedDict):
    """One caller's serialized state for a single protocol enactment.

    Attributes:
        protocol: Content hash of the enacted protocol.
        seed: External parameter values shared across all roles.
        entry: Non-external entry key values (empty until a message is recorded).
        cells: Canonically ordered cells storing values and message names.
    """

    protocol: str
    seed: Values
    entry: Values
    cells: list[Cell]


class RoleRefused(TypedDict):
    """Structured refusal for an undeclared role (specification ``TPL-1``)."""

    role: Literal["refused"]
    rules: list[str]


class RecordRefused(TypedDict):
    """Structured refusal for an invalid record, naming one or more violated
    specification section 9.1 rule IDs."""

    record: Literal["refused"]
    rules: list[str]


class Transaction(TypedDict):
    """Sender-submitted transaction containing read keys and produced outputs."""

    protocol: str
    message: str
    keys: Values
    out: Values


SentMessage = TypedDict("SentMessage", {
    "protocol": str,
    "message": str,
    "keys": Values,
    "in": Values,
    "out": Values,
})
"""Wire representation of an accepted message, carrying all parameter values
and the protocol content hash."""

Template = TypedDict("Template", {
    "protocol": str,
    "message": str,
    "keys": Values,
    "in": Values,
    "supply": list[str],
})
"""Enabled message template returned by ``Engine.enabled`` for a caller to fill."""


class Reason(TypedDict):
    """Single parameter-level reason a message was refused."""

    parameter: str
    reason: str


class Collision(TypedDict):
    """Parameter value collision between an incoming message and an existing slot.

    Identifies the conflicting parameter, slot message name, and slot keys
    without exposing either value.
    """

    parameter: str
    message: str
    keys: Values


Accepted = TypedDict("Accepted", {
    "outcome": Literal["accepted"],
    "message": str,
    "keys": Values,
    "in": Values,
    "out": Values,
})
"""Outcome indicating an accepted message with all resolved parameter values."""


class Duplicate(TypedDict):
    """Outcome indicating the record already contains an identical slot."""

    outcome: Literal["duplicate"]


class Refused(TypedDict):
    """Outcome indicating the message cannot be accepted, with all refusal reasons."""

    outcome: Literal["refused"]
    reasons: list[Reason]


class Malformed(TypedDict):
    """Outcome indicating structural or type errors in a transaction or sent message."""

    outcome: Literal["malformed"]
    problems: list[Problem]


class Conflict(TypedDict):
    """Outcome indicating a parameter value conflict with an existing slot."""

    outcome: Literal["conflict"]
    collisions: list[Collision]


Outcome = Accepted | Duplicate | Refused | Malformed | Conflict
"""Union of outcomes returned by ``decide`` and ``receive``, discriminated by ``outcome``."""


class Step(TypedDict):
    """Return value of ``Engine.step``: the decision outcome and resulting record."""

    outcome: Outcome
    record: Record


__all__ = [
    "ACCEPTED", "ALREADY_KNOWN", "ANOTHER_ENACTMENT", "ANOTHER_PROTOCOL", "ANOTHER_SEED", "CONFLICT", "DUPLICATE", "MALFORMED", "MISSING",
    "MUST_BE_UNKNOWN", "NOT_EXPECTED", "OUTCOMES", "PROBLEMS", "REASONS", "REFUSED", "UNKNOWN", "UNKNOWN_MESSAGE", "WRONG_TYPE",
    "Accepted", "Cell", "Collision", "Conflict", "Duplicate", "Malformed", "Outcome", "Problem", "Reason", "Record", "RecordRefused",
    "Refused", "RoleRefused",
    "SentMessage", "Slot", "Step", "Template", "Transaction", "Values",
]
