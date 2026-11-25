"""Schemas for filling a role: what an entry asks for, as JSON Schema.

The engine answers what a role may send now (``spall.engine.enabled``) as a
list of entries, each ``{"message", "keys", "in", "supply"}`` with ``supply``
the names the sender must give.  This adapter writes those entries as JSON
Schema, for a form, a constrained decoder or anything else that reads one.
Both functions are pure, and neither reads the state: the schemas follow
from the protocol and the entries alone.  That is why they are here and not
in the engine (Richard, 2026-11-25: a minimal core, and convenience around
it), and an engine need not write a schema.

**supply_schema(protocol, entry)** is the schema of the ``out`` of the
transaction the entry stands for: an object with a value of its declared
type for each name in the entry's ``supply``, and no other member.  It is the
message schema the front end publishes (``spall.schema.message_schema``).
What it accepts, put beside the entry's ``message`` and ``keys`` as ``out``,
is a transaction.  For a person at a form: the entry's fixed parts and its
``in`` values are shown and not edited; each member of the schema is an
input, typed by its schema; what is entered is validated against it.

**transaction_schema(protocol, entries)** is one schema for the entries
together, for a sender that chooses and fills in at once, such as a
constrained decoder: ``anyOf`` with, for each entry in order, the schema of
its whole transaction, ``message`` as a constant, ``keys`` as an object of
constants and ``out`` as its supply schema.  The constants say which entry a
document answers; two rounds of one message have the same supply schema and
nothing else tells them apart.  A document it accepts is a transaction, and
carries nothing the message only reads.

Neither schema can say that a key the message mints must be new: a value
already in use passes the schema and the engine refuses the transaction.
The schemas state the form; ``decide`` stays the judge.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..models import Designation, MessageDefinition, Protocol
from ..schema import JSON_SCHEMA_DIALECT, message_schema

_ENTRY = {"message", "keys", "in", "supply"}


def _message(protocol: Protocol, entry: Any) -> MessageDefinition:
    """The message *entry* is about, having checked that the entry has the
    form of one of ``enabled``'s and is an entry of *protocol*."""
    if not isinstance(entry, Mapping) or set(entry) != _ENTRY:
        raise ValueError("an entry: an object with exactly 'message', 'keys', 'in' and 'supply' is expected")
    message = next((m for m in protocol.messages if m.name == entry["message"]), None)
    if message is None:
        raise ValueError(f"an entry: {entry['message']!r} is not a message of protocol '{protocol.name}'")
    produced = [a.name for a in message.parameters if a.is_ is Designation.OUT]
    if list(entry["supply"]) != produced:
        raise ValueError(
            f"an entry: '{message.name}' of protocol '{protocol.name}' produces {produced}, and the entry's supply is {list(entry['supply'])}"
        )
    return message


def supply_schema(protocol: Protocol, entry: Any) -> dict[str, Any]:
    """The JSON Schema of what *entry* asks its sender to supply: the
    ``out`` of the transaction it stands for (the module's doc)."""
    return message_schema(_message(protocol, entry), protocol)


def transaction_schema(protocol: Protocol, entries: Any) -> dict[str, Any]:
    """One JSON Schema for the transactions *entries* stand for (the
    module's doc).  One entry gives an ``anyOf`` of one.  No entry gives no
    schema: nothing is enabled, so there is no transaction to describe, and
    that is a ``ValueError``."""
    if not isinstance(entries, (list, tuple)):
        raise ValueError("the entries: a list is expected")
    if not entries:
        raise ValueError("no entry: nothing is enabled, so there is no transaction to describe")
    alternatives = []
    for entry in entries:
        supply = supply_schema(protocol, entry)
        keys = entry["keys"]
        alternatives.append({
            "type": "object",
            "properties": {
                "message": {"const": entry["message"]},
                "keys": {
                    "type": "object",
                    "properties": {k: {"const": keys[k]} for k in keys},
                    "required": list(keys),
                    "additionalProperties": False,
                },
                "out": {member: value for member, value in supply.items() if member != "$schema"},
            },
            "required": ["message", "keys", "out"],
            "additionalProperties": False,
        })
    return {"$schema": JSON_SCHEMA_DIALECT, "anyOf": alternatives}


__all__ = ["supply_schema", "transaction_schema"]
