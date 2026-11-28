"""Schemas for filling a role: what a message template asks for, as JSON Schema.

The engine answers what a role may send now (``Engine.enabled``) as a
list of message templates, each ``{"protocol", "message", "keys", "in",
"supply"}`` with ``supply`` the names the sender must give.  This adapter
writes those templates as JSON Schema, for a form, a constrained decoder or
anything else that reads one.  :class:`Schemas` holds the protocol and
writes them.  Nothing here reads the record: the schemas follow from the
protocol and the templates alone.
That is why they are here and not in the engine (Richard, 2026-11-25: a
minimal core, and convenience around it), and an engine need not write a
schema.

**Schemas(protocol).supply(template)** is the schema of the ``out`` of the
transaction the template stands for: an object with a value of its declared
type for each name in the template's ``supply``, and no other member.  It is
the message schema the front end publishes
(``flint.model.schema.message_schema``).  What it accepts, handed to
``Engine.fill`` with the template, is a transaction.  For a person at
a form: the template's fixed parts and its ``in`` values are shown and not
edited; each member of the schema is an input, typed by its schema; what is
entered is validated against it.

**Schemas(protocol).transaction(templates)** is one schema for the templates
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
itself, so the class is made from the protocol and refuses a template that
names another.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from flint.engine.types import Template
from flint.model.models import Designation, MessageDefinition
from flint.model.names import sorted_names
from flint.model.protocol import Protocol
from flint.model.schema import JSON_SCHEMA_DIALECT, message_schema

TEMPLATE_MEMBERS = {"protocol", "message", "keys", "in", "supply"}
"""The members of a message template: exactly these."""

JsonSchema = dict[str, Any]
"""A JSON Schema, as a JSON object."""


class Schemas:
    """The JSON Schemas for filling the roles of one protocol (the module's
    doc)."""

    protocol: Protocol

    def __init__(self, protocol: Protocol) -> None:
        self.protocol = protocol

    def supply(self, template: Template) -> JsonSchema:
        """The JSON Schema of what *template* asks its sender to supply: the
        ``out`` of the transaction it stands for."""
        return message_schema(self._message(template), self.protocol)

    def transaction(self, templates: Sequence[Template]) -> JsonSchema:
        """One JSON Schema for the transactions that *templates* stand for.
        One template gives an ``anyOf`` of one.  No template gives no
        schema: nothing is enabled, so there is no transaction to describe,
        and that is a ``ValueError``."""
        if not isinstance(templates, (list, tuple)):
            raise ValueError("the message templates: a list is expected")
        if len(templates) == 0:
            raise ValueError("no message template: nothing is enabled, so there is no transaction to describe")
        return {"$schema": JSON_SCHEMA_DIALECT, "anyOf": [self._alternative(template) for template in templates]}

    def _alternative(self, template: Template) -> JsonSchema:
        """The schema of the whole transaction of one template: its
        protocol, message and keys as constants, and its supply schema as
        ``out``."""
        supply = self.supply(template)
        keys = template["keys"]
        return {
            "type": "object",
            "properties": {
                "protocol": {"const": template["protocol"]},
                "message": {"const": template["message"]},
                "keys": {
                    "type": "object",
                    "properties": {key: {"const": keys[key]} for key in keys},
                    "required": list(keys),
                    "additionalProperties": False,
                },
                "out": {member: value for member, value in supply.items() if member != "$schema"},
            },
            "required": ["protocol", "message", "keys", "out"],
            "additionalProperties": False,
        }

    def _message(self, template: Template) -> MessageDefinition:
        """The message that *template* is about, having checked that it has
        the form of one of ``enabled``'s and is a template of this
        protocol."""
        protocol = self.protocol
        if not isinstance(template, Mapping) or set(template) != TEMPLATE_MEMBERS:
            raise ValueError(
                "a message template: an object with exactly 'protocol', 'message', 'keys', 'in' and 'supply' is expected"
            )
        if template["protocol"] != protocol.content_hash:
            raise ValueError(
                f"a message template: it is of protocol {template['protocol']!r}, "
                f"and this is protocol '{protocol.name}' ({protocol.content_hash})"
            )
        message = None
        for candidate in protocol.messages:
            if candidate.name == template["message"]:
                message = candidate
        if message is None:
            raise ValueError(f"a message template: {template['message']!r} is not a message of protocol '{protocol.name}'")
        # by name, as the engine lists them in a template
        produced = sorted_names(carried.name for carried in message.parameters if carried.is_ is Designation.OUT)
        if list(template["supply"]) != produced:
            raise ValueError(
                f"a message template: '{message.name}' of protocol '{protocol.name}' produces {produced}, "
                f"and the template's supply is {list(template['supply'])}"
            )
        return message


__all__ = ["JsonSchema", "Schemas"]
