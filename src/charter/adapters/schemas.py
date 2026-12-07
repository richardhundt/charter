"""JSON Schema generation for enabled message templates.

``Engine.enabled`` returns a role's currently enabled actions as message
templates (``{"protocol", "message", "keys", "in", "supply"}``), where
``supply`` lists the parameter names the sender must provide. :class:`Schemas`
turns those templates into JSON Schemas for UI forms, constrained decoders, and
other consumers. Because schemas are derived purely from the protocol and
templates without inspecting the record, this logic lives in an adapter rather
than the core engine.

Two schema views are provided:

- ``Schemas(protocol).supply(template)`` produces the schema for the ``out``
  payload of a single template (delegating to
  :func:`charter.adapters.json_schema.message_schema`). Any value valid under
  this schema can be passed to ``Engine.fill`` together with the template to
  construct a transaction. In a form UI, the template's fixed fields and ``in``
  values are rendered read-only while each property in the schema maps to a
  typed input field.
- ``Schemas(protocol).transaction(templates)`` produces a single ``anyOf``
  schema covering all candidate templates in order, suited to senders such as
  constrained decoders that choose and populate a transaction in one pass. Each
  branch fixes ``protocol``, ``message``, and ``keys`` with ``const`` keywords
  (disambiguating rounds of the same message that share a supply schema) and
  embeds the supply schema under ``out``, excluding read-only ``in`` bindings.

Neither schema can enforce uniqueness of newly minted keys: a duplicate key
value may satisfy the schema yet be rejected by ``Engine.decide``. Schemas
constrain syntactic shape; ``decide`` remains authoritative.

Because templates identify their protocol only by content hash, :class:`Schemas`
is bound to a :class:`Protocol` instance and rejects templates from any other
protocol.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from charter.engine.types import Template
from charter.model.models import Adornment, MessageDefinition
from charter.model.names import sorted_names
from charter.model.protocol import Protocol
from charter.adapters.json_schema import JSON_SCHEMA_DIALECT, JsonSchema, message_schema

TEMPLATE_MEMBERS = {"protocol", "message", "keys", "in", "supply"}
"""Exact set of top-level keys required in a message template."""

class Schemas:
    """JSON Schema generator bound to a single :class:`Protocol`.

    Attributes:
        protocol: Protocol whose message definitions back generated schemas.
    """

    protocol: Protocol

    def __init__(self, protocol: Protocol) -> None:
        self.protocol = protocol

    def supply(self, template: Template) -> JsonSchema:
        """Return the JSON Schema for the ``out`` payload of ``template``.

        Args:
            template: Enabled message template belonging to ``self.protocol``.

        Returns:
            Draft 2020-12 JSON Schema describing the parameters listed in
            ``template["supply"]``.

        Raises:
            ValueError: If ``template`` is malformed, references another
                protocol or unknown message, or has a mismatched ``supply``
                list.
        """
        return message_schema(self._message(template), self.protocol)

    def transaction(self, templates: Sequence[Template]) -> JsonSchema:
        """Return a combined ``anyOf`` JSON Schema for complete transactions
        matching ``templates``.

        A single-element sequence still produces a one-branch ``anyOf``.

        Args:
            templates: Non-empty sequence of enabled message templates for
                ``self.protocol``.

        Returns:
            Draft 2020-12 JSON Schema whose ``anyOf`` branches match full
            transaction objects in the order of ``templates``.

        Raises:
            ValueError: If ``templates`` is not a list/tuple, is empty, or
                contains an invalid template.
        """
        if not isinstance(templates, (list, tuple)):
            raise ValueError("the message templates: a list is expected")
        if len(templates) == 0:
            raise ValueError("no message template: nothing is enabled, so there is no transaction to describe")
        return {"$schema": JSON_SCHEMA_DIALECT, "anyOf": [self._alternative(template) for template in templates]}

    def _alternative(self, template: Template) -> JsonSchema:
        """Build a full-transaction schema branch with ``const`` bindings for
        ``protocol``, ``message``, and ``keys``, plus the supply schema as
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
        """Validate ``template`` against ``self.protocol`` and return its
        :class:`MessageDefinition`."""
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
        # Canonical name order, matching how the engine builds template["supply"].
        produced = sorted_names(carried.name for carried in message.parameters if carried.adornment is Adornment.OUT)
        if list(template["supply"]) != produced:
            raise ValueError(
                f"a message template: '{message.name}' of protocol '{protocol.name}' produces {produced}, "
                f"and the template's supply is {list(template['supply'])}"
            )
        return message


__all__ = ["Schemas"]
