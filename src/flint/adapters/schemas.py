"""Schemas for filling a role: what a message template asks for, as JSON Schema.

The engine answers what a role may send now (``flint.engine.enabled``) as a
list of message templates, each ``{"protocol", "message", "keys", "in",
"supply"}`` with ``supply`` the names the sender must give.  This adapter
writes those templates as JSON Schema, for a form, a constrained decoder or
anything else that reads one.  Both functions are pure, and neither reads
the record: the schemas follow from the protocol and the templates alone.
That is why they are here and not in the engine (Richard, 2026-11-25: a
minimal core, and convenience around it), and an engine need not write a
schema.

**supply_schema(protocol, template)** is the schema of the ``out`` of the
transaction the template stands for: an object with a value of its declared
type for each name in the template's ``supply``, and no other member.  It is
the message schema the front end publishes
(``flint.model.schema.message_schema``).  What it accepts, handed to
``flint.engine.fill`` with the template, is a transaction.  For a person at
a form: the template's fixed parts and its ``in`` values are shown and not
edited; each member of the schema is an input, typed by its schema; what is
entered is validated against it.

**transaction_schema(protocol, templates)** is one schema for the templates
together, for a sender that chooses and fills in at once, such as a
constrained decoder: ``anyOf`` with, for each template in order, the schema
of its whole transaction, ``protocol`` and ``message`` as constants,
``keys`` as an object of constants and ``out`` as its supply schema.  The
constants say which template a document answers; two rounds of one message
have the same supply schema and nothing else tells them apart.  A document
it accepts is a transaction, and carries nothing the message only reads.

Neither schema can say that a key the message mints must be new: a value
already in use passes the schema and the engine refuses the transaction.
The schemas state the form; ``decide`` stays the judge.

A template says which protocol it is of, by hash, and not the protocol
itself, so both functions are handed the protocol and refuse a template that
names another.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from flint.model.names import sorted_names
from flint.model.models import Designation, MessageDefinition
from flint.model.protocol import Protocol
from flint.model.schema import JSON_SCHEMA_DIALECT, message_schema

_TEMPLATE = {"protocol", "message", "keys", "in", "supply"}


def _message(protocol: Protocol, template: Any) -> MessageDefinition:
    """The message *template* is about, having checked that it has the form
    of one of ``enabled``'s and is a template of *protocol*."""
    if not isinstance(template, Mapping) or set(template) != _TEMPLATE:
        raise ValueError("a message template: an object with exactly 'protocol', 'message', 'keys', 'in' and 'supply' is expected")
    if template["protocol"] != protocol.content_hash:
        raise ValueError(
            f"a message template: it is of protocol {template['protocol']!r}, "
            f"and this is protocol '{protocol.name}' ({protocol.content_hash})"
        )
    message = next((m for m in protocol.messages if m.name == template["message"]), None)
    if message is None:
        raise ValueError(f"a message template: {template['message']!r} is not a message of protocol '{protocol.name}'")
    # by name, as the engine lists them in a template
    produced = sorted_names(a.name for a in message.parameters if a.is_ is Designation.OUT)
    if list(template["supply"]) != produced:
        raise ValueError(
            f"a message template: '{message.name}' of protocol '{protocol.name}' produces {produced}, "
            f"and the template's supply is {list(template['supply'])}"
        )
    return message


def supply_schema(protocol: Protocol, template: Any) -> dict[str, Any]:
    """The JSON Schema of what *template* asks its sender to supply: the
    ``out`` of the transaction it stands for (the module's doc)."""
    return message_schema(_message(protocol, template), protocol)


def transaction_schema(protocol: Protocol, templates: Any) -> dict[str, Any]:
    """One JSON Schema for the transactions *templates* stand for (the
    module's doc).  One template gives an ``anyOf`` of one.  No template
    gives no schema: nothing is enabled, so there is no transaction to
    describe, and that is a ``ValueError``."""
    if not isinstance(templates, (list, tuple)):
        raise ValueError("the message templates: a list is expected")
    if not templates:
        raise ValueError("no message template: nothing is enabled, so there is no transaction to describe")
    alternatives = []
    for template in templates:
        supply = supply_schema(protocol, template)
        keys = template["keys"]
        alternatives.append({
            "type": "object",
            "properties": {
                "protocol": {"const": template["protocol"]},
                "message": {"const": template["message"]},
                "keys": {
                    "type": "object",
                    "properties": {k: {"const": keys[k]} for k in keys},
                    "required": list(keys),
                    "additionalProperties": False,
                },
                "out": {member: value for member, value in supply.items() if member != "$schema"},
            },
            "required": ["protocol", "message", "keys", "out"],
            "additionalProperties": False,
        })
    return {"$schema": JSON_SCHEMA_DIALECT, "anyOf": alternatives}


__all__ = ["supply_schema", "transaction_schema"]
