"""Charter source pretty-printer (:class:`Printer` and :func:`describe_type`).

Inverts compilation as closely as the canonical protocol model permits: emits
top-level ``kind``, ``annotation``, and ``roleType`` declarations (omitting
``extends Agent`` and sorting entries by key), emits roles with their declared
types, renders message instructions as leading ``///`` doc comments, and
appends pass-through binding annotations after built-in annotations in sorted
order with compact JSON arguments.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

from charter.model.identity import string_text
from charter.protocol.types import Entry, HeadContent
from charter.model.models import (
    AGENT,
    Adornment,
    EnumType,
    ListType,
    MessageDefinition,
    OptionalType,
    ParameterDefinition,
    ParamType,
    RefType,
    RoleTypeDefinition,
    ScalarType,
    StructType,
)
from charter.model.protocol import Protocol
from charter.ail.errors import CannotPrint
from charter.ail.grammar import ANNOTATION_KEYWORD, KIND_KEYWORD


def describe_type(t: ParamType) -> str:
    """Format a declared :class:`ParamType` in charter surface syntax.

    Examples: ``Decimal(10, 2)``, ``T?``, ``T[]``, ``Ref<K>``, ``"a" | "b"``,
    ``{ name: T; }``.

    Args:
        t: Declared parameter type.

    Returns:
        Charter type expression string.

    Raises:
        TypeError: If ``t`` is not a recognized :class:`ParamType`.
    """
    match t:
        case ScalarType(name=name, precision=None):
            return name.value
        case ScalarType(name=name, precision=precision, scale=scale):
            return f"{name.value}({precision}, {scale})"
        case OptionalType(inner=inner):
            return f"{_grouped(inner)}?"
        case ListType(item=item):
            return f"{_grouped(item)}[]"
        case RefType(of=of):
            return f"Ref<{of}>"
        case EnumType(values=values):
            return " | ".join(string_text(value) for value in values)
        case StructType(fields=fields):
            inner_text = " ".join(f"{struct_field.name}: {describe_type(struct_field.type)};" for struct_field in fields)
            return f"{{ {inner_text} }}"
        case _:
            raise TypeError(f"{t!r} is not a parameter type")


def _grouped(t: ParamType) -> str:
    """Format ``t`` for suffix attachment, parenthesizing enums (``("a" | "b")?``)
    since all other type constructors bind tighter than ``?`` and ``[]``."""
    text = describe_type(t)
    return f"({text})" if isinstance(t, EnumType) else text


_NUMBER = re.compile(r"-?[0-9]+(?:\.[0-9]+)?")
"""Numeric literal syntax accepted by the charter grammar."""


def _literal(value: Entry, where: str) -> str:
    """Format a role-type entry ``value`` as a charter literal (``true``,
    ``false``, finite decimal number, or JSON-quoted string)."""
    match value:
        case bool():
            return "true" if value else "false"
        case str():
            return json.dumps(value, ensure_ascii=False)
        case _:
            text = repr(value)
            if not _NUMBER.fullmatch(text):
                raise CannotPrint(f"{where}: charter has no way to write the number {text}")
            return text


class Printer:
    """Formats a :class:`Protocol` and optional document head back into charter source.

    Head metadata supplies non-canonical charter content (role-type entries,
    message instructions, and pass-through parameter annotations); when omitted,
    those elements are not printed. Declarations are emitted in the model's
    canonical name order rather than original author order.

    Normalized composite protocols (spec section 16) contain namespaced names
    such as ``collect.Submit`` that have no charter declaration syntax;
    :meth:`text` rejects them with :class:`~charter.ail.errors.CannotPrint`.

    Attributes:
        protocol: Canonical protocol model to print.
        role_types: Role-type metadata entries keyed by role-type name.
        instructions: Message instructions keyed by message name.
        annotations: Pass-through parameter annotations keyed by parameter name.
    """

    protocol: Protocol
    role_types: Mapping[str, Mapping[str, Entry]]
    """Role-type metadata entries keyed by role-type name."""
    instructions: Mapping[str, str]
    """Message instructions keyed by message name."""
    annotations: Mapping[str, Mapping[str, Any]]
    """Pass-through parameter annotations keyed by parameter name."""

    def __init__(self, protocol: Protocol, head: HeadContent | None = None) -> None:
        said: Mapping[str, Any] = {} if head is None else head
        self.protocol = protocol
        self.role_types = said.get("roleTypes", {})
        self.instructions = said.get("instructions", {})
        self.annotations = said.get("annotations", {})

    def text(self) -> str:
        """Render the complete charter source (top-level declarations followed
        by the ``protocol`` block).

        Returns:
            Charter source text ending with a trailing newline.

        Raises:
            CannotPrint: If the protocol contains namespaced composite names or
                a role-type number literal unrepresentable in charter syntax.
        """
        self._check_it_can_be_written()
        lines = self._declarations()
        if len(lines) > 0:
            lines.append("")
        lines.append(f"protocol {self.protocol.name} {{")
        lines += ["  roles {", *self._roles(), "  }", ""]
        lines += ["  bindings {", *self._bindings(), "  }", ""]
        lines += ["  messages {", *self._messages(), "  }"]
        lines += ["}", ""]
        return "\n".join(lines)

    def _check_it_can_be_written(self) -> None:
        declared = [*self.protocol.roles, *self.protocol.parameters, *self.protocol.messages]
        for item in declared:
            if "." in item.name:
                raise CannotPrint(
                    f"'{item.name}' is a namespaced name from a normalized composition; "
                    f"charter has no declaration syntax for it",
                )

    def _declarations(self) -> list[str]:
        """Render top-level ``kind``, deduplicated ``annotation``, and
        ``roleType`` declarations."""
        lines = [f"{KIND_KEYWORD} {kind};" for kind in self.protocol.kinds]
        carried: set[str] = set()
        for parameter in self.protocol.parameters:
            carried |= set(self.annotations.get(parameter.name, {}))
        lines += [f"{ANNOTATION_KEYWORD} {name};" for name in sorted(carried)]
        lines += [self._role_type(role_type) for role_type in self.protocol.role_types]
        return lines

    def _role_type(self, role_type: RoleTypeDefinition) -> str:
        """Format a ``roleType`` declaration, omitting ``extends Agent`` and
        sorting metadata entries by key."""
        extends = "" if role_type.extends == AGENT else f" extends {role_type.extends}"
        entries = self.role_types.get(role_type.name, {})
        written = ""
        for key in sorted(entries):
            written += f" {key}: {_literal(entries[key], f'roleType {role_type.name}, {key}')};"
        return f"roleType {role_type.name}{extends} {{{written} }}"

    def _roles(self) -> list[str]:
        return [f"    {role.name}: {role.type};" for role in self.protocol.roles]

    def _bindings(self) -> list[str]:
        return [self._binding(parameter) for parameter in self.protocol.parameters]

    def _binding(self, parameter: ParameterDefinition) -> str:
        """Format a binding line with built-in annotations followed by sorted
        pass-through annotations and compact JSON arguments."""
        marks = ""
        if parameter.key:
            marks += " @key"
        if parameter.external:
            marks += " @external"
        if parameter.role is not None:
            marks += f" @role({parameter.role})"
        if parameter.private:
            marks += " @private"
        if parameter.nilable:
            marks += " @nilable"
        if parameter.personal:
            marks += " @personal"
        carried = self.annotations.get(parameter.name, {})
        for name in sorted(carried):
            argument = carried[name]
            if argument is None:
                marks += f" @{name}"
            else:
                marks += f" @{name}({json.dumps(argument, ensure_ascii=False, sort_keys=True)})"
        return f"    {parameter.name}: {describe_type(parameter.type)}{marks};"

    def _messages(self) -> list[str]:
        """Format all message blocks separated by blank lines."""
        lines: list[str] = []
        for message in self.protocol.messages:
            if len(lines) > 0:
                lines.append("")
            lines += self._message(message)
        return lines

    def _message(self, message: MessageDefinition) -> list[str]:
        """Format a single message block preceded by any ``///`` instruction lines."""
        lines: list[str] = []
        for line in self.instructions.get(message.name, "").splitlines():
            lines.append(f"    /// {line}".rstrip())
        lines.append(f"    {message.sender} -> {message.receiver}.{message.name} {{")
        for carried in message.parameters:
            lines.append(f"      {carried.adornment.value} {carried.name};")
        lines.append("    }")
        return lines


__all__ = ["Printer", "describe_type"]
