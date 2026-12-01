"""The forms of the engine, as typed dictionaries.

Each form is a JSON object.  :mod:`flint.engine` says what each one means;
this module describes its shape, for a reader and for a type checker.  It
checks nothing: the engine checks a record, a transaction and a sent message
that it is handed.

A value under ``seed``, ``keys``, ``in`` or ``out`` is a JSON value of the
type that the protocol declares for the parameter, by the parameter's name.

The words that the forms use are here too: the five outcomes, the five
reasons, the five problems.  Each is a closed set.
"""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from flint.model.check import MISSING, NOT_EXPECTED, WRONG_TYPE, Problem

# The five outcomes.  A closed set: ``OUTCOMES`` lists it.
ACCEPTED = "accepted"
DUPLICATE = "duplicate"
REFUSED = "refused"
MALFORMED = "malformed"
CONFLICT = "conflict"
OUTCOMES = (ACCEPTED, DUPLICATE, REFUSED, MALFORMED, CONFLICT)

# The five reasons a message is refused.  A closed set: ``REASONS`` lists it.
UNKNOWN = "unknown"
"""Why an ``in`` parameter refuses a message: the sender does not know it."""
ALREADY_KNOWN = "already known"
"""Why an ``out`` parameter refuses a message: the sender already knows it."""
MUST_BE_UNKNOWN = "must be unknown"
"""Why a ``nil`` parameter refuses a message: the sender knows it."""
ANOTHER_ENACTMENT = "another enactment"
"""Why an entry key refuses a message: the record holds another value of it."""
ANOTHER_SEED = "another seed"
"""Why an external parameter that is not a key refuses a sent message: the
seed has another value of it (``OUT-12``)."""
REASONS = (UNKNOWN, ALREADY_KNOWN, MUST_BE_UNKNOWN, ANOTHER_ENACTMENT, ANOTHER_SEED)

# The five problems of a ``malformed`` outcome.  A closed set:
# ``PROBLEMS`` lists it.  The first three are the model's, since the check
# of a value against its type reports them too.
ANOTHER_PROTOCOL = "another protocol"
"""A problem: the transaction names a protocol that is not this one."""
UNKNOWN_MESSAGE = "unknown message"
"""A problem: the transaction names a message the protocol does not have."""
PROBLEMS = (MISSING, NOT_EXPECTED, WRONG_TYPE, ANOTHER_PROTOCOL, UNKNOWN_MESSAGE)

Values = dict[str, Any]
"""JSON values, by the name of a parameter."""


# ``in`` is a word of Python, so the forms that have it are written in the
# other form of a typed dictionary.
Slot = TypedDict("Slot", {
    "message": str,
    "keys": Values,
    "in": Values,
    "out": Values,
})
"""A message that a record has, with each of its values: the keys it
carries, the non-key values it read and the non-key values it produced.  A
record does not hold a slot in this form: the engine reads it from the
cells (the specification's section 9.3, "row of a slot")."""


class Cell(TypedDict):
    """What a record has at one set of values of the keys that are not
    entry keys: the values that live there, each under the name of its
    parameter, and the names of the messages of the record there."""

    keys: Values
    values: Values
    messages: list[str]


class Record(TypedDict):
    """What one caller has of one enactment of a protocol: the seed, the
    values of the entry keys that are not external, and the cells."""

    protocol: str
    seed: Values
    entry: Values
    cells: list[Cell]


class RoleRefused(TypedDict):
    """The answer of an engine for the name of a role that the protocol
    does not have (the specification's ``TPL-1``)."""

    role: Literal["refused"]
    rules: list[str]


class RecordRefused(TypedDict):
    """The answer of an engine for a record whose form is wrong: the rules
    of the specification's section 9.1 that the record breaks, one or more
    of them and no other."""

    record: Literal["refused"]
    rules: list[str]


class Transaction(TypedDict):
    """What a sender hands in."""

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
"""What a sender passes on, and a receiver hands in: the message of an
accepted outcome with each of its values, and the hash of the protocol."""

Template = TypedDict("Template", {
    "protocol": str,
    "message": str,
    "keys": Values,
    "in": Values,
    "supply": list[str],
})
"""What a role may send now: a shape to fill in (``enabled``)."""


class Reason(TypedDict):
    """Why the sender may not send a message now: a parameter, and what is
    the matter with it."""

    parameter: str
    reason: str


class Collision(TypedDict):
    """A parameter of the message for which a slot of the record has another
    value, with the message and the keys of that slot.  The two values are
    not here."""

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
"""The message may be sent now: the completed message."""


class Duplicate(TypedDict):
    """The record already has a slot that is equal to this message."""

    outcome: Literal["duplicate"]


class Refused(TypedDict):
    """The sender may not send it now, or the message is not a message of
    this record, with every reason."""

    outcome: Literal["refused"]
    reasons: list[Reason]


class Malformed(TypedDict):
    """The form of the transaction, or of the sent message, is wrong, with
    every problem."""

    outcome: Literal["malformed"]
    problems: list[Problem]


class Conflict(TypedDict):
    """The record has another value for a parameter of the message."""

    outcome: Literal["conflict"]
    collisions: list[Collision]


Outcome = Accepted | Duplicate | Refused | Malformed | Conflict
"""What ``decide`` and ``receive`` give.  Its member ``outcome`` says which
one it is."""


class Step(TypedDict):
    """What ``step`` gives: the outcome, and the record after it."""

    outcome: Outcome
    record: Record


__all__ = [
    "ACCEPTED", "ALREADY_KNOWN", "ANOTHER_ENACTMENT", "ANOTHER_PROTOCOL", "ANOTHER_SEED", "CONFLICT", "DUPLICATE", "MALFORMED", "MISSING",
    "MUST_BE_UNKNOWN", "NOT_EXPECTED", "OUTCOMES", "PROBLEMS", "REASONS", "REFUSED", "UNKNOWN", "UNKNOWN_MESSAGE", "WRONG_TYPE",
    "Accepted", "Cell", "Collision", "Conflict", "Duplicate", "Malformed", "Outcome", "Problem", "Reason", "Record", "RecordRefused",
    "Refused", "RoleRefused",
    "SentMessage", "Slot", "Step", "Template", "Transaction", "Values",
]
