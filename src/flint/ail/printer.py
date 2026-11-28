"""Print a :class:`flint.model.protocol.Protocol` as charter source:
:class:`Printer`.

The inverse of the compiler, as far as the protocol model allows: a role
prints with its declared role type, the role types the protocol declares
print as ``roleType`` declarations ahead of it (``extends Agent`` left
out), each with its body, the entries in the order of their names.  Message
instructions become ``///`` doc comments, and the protocol's declared kinds
``kind`` declarations ahead of it.  The annotations its parameters carry
print as ``annotation`` declarations ahead of it, each once, and on each
binding after the built-in ones, in the order of their names, with the
argument as compact JSON.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

from flint.model.identity import string_text
from flint.document.types import Entry, HeadContent
from flint.model.models import (
    AGENT,
    Designation,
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
from flint.model.protocol import Protocol
from flint.ail.errors import CannotPrint
from flint.ail.grammar import ANNOTATION_KEYWORD, KIND_KEYWORD


def describe_type(t: ParamType) -> str:
    """The charter spelling of a declared type: ``Decimal(10, 2)``, ``T?``,
    ``T[]``, ``Ref<K>``, ``"a" | "b"``, ``{ name: T; }``."""
    match t:
        case ScalarType(name=name, precision=None):
            return name
        case ScalarType(name=name, precision=precision, scale=scale):
            return f"{name}({precision}, {scale})"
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
    """A type spelled so a suffix applies to all of it: an enumeration is
    parenthesised, ``("a" | "b")?``; anything else binds tighter already."""
    text = describe_type(t)
    return f"({text})" if isinstance(t, EnumType) else text


_NUMBER = re.compile(r"-?[0-9]+(?:\.[0-9]+)?")
"""A number as the charter grammar reads one."""


def _literal(value: Entry, where: str) -> str:
    """*value* as the charter writes a literal: ``true``, ``false``, a number
    or a quoted string."""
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
    """A protocol, and the content of the head of its document, as charter
    source text.

    The head holds what the charter says that is not in the protocol: the
    entries of role types, the instructions of messages and the
    passed-through annotations of parameters.  Without it the text has none
    of them.

    The declarations are in the order in which the model holds them, the
    order of names: the text does not keep the order in which an author
    wrote the protocol.

    A normalized composite (section 16) keeps namespaced names such as
    ``collect.Submit``, which a charter cannot spell in a declaration; it is
    refused with :class:`~flint.ail.errors.CannotPrint`.  Print its
    components.
    """

    protocol: Protocol
    role_types: Mapping[str, Mapping[str, Entry]]
    """The entries of each role type, by the type's name."""
    instructions: Mapping[str, str]
    """The instruction of each message, by the message's name."""
    annotations: Mapping[str, Mapping[str, Any]]
    """The passed-through annotations of each parameter, by the parameter's
    name."""

    def __init__(self, protocol: Protocol, head: HeadContent | None = None) -> None:
        said: Mapping[str, Any] = {} if head is None else head
        self.protocol = protocol
        self.role_types = said.get("roleTypes", {})
        self.instructions = said.get("instructions", {})
        self.annotations = said.get("annotations", {})

    def text(self) -> str:
        """The charter: the declarations that the protocol needs, then the
        protocol."""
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
        """The kinds, the annotations that a parameter carries, each once,
        and the role types, ahead of the protocol."""
        lines = [f"{KIND_KEYWORD} {kind};" for kind in self.protocol.kinds]
        carried: set[str] = set()
        for parameter in self.protocol.parameters:
            carried |= set(self.annotations.get(parameter.name, {}))
        lines += [f"{ANNOTATION_KEYWORD} {name};" for name in sorted(carried)]
        lines += [self._role_type(role_type) for role_type in self.protocol.role_types]
        return lines

    def _role_type(self, role_type: RoleTypeDefinition) -> str:
        """``roleType Senior extends Human { level: 2; }``, with ``extends
        Agent`` left out and the entries in the order of their names."""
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
        """``amount: Decimal(10, 2) @key;``: the built-in marks, then the
        passed-through annotations in the order of their names, each with
        its argument as compact JSON."""
        marks = ""
        if parameter.key:
            marks += " @key"
        if parameter.is_ is Designation.IN:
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
        return f"    {parameter.name}: {describe_type(parameter.datatype)}{marks};"

    def _messages(self) -> list[str]:
        """The messages, with an empty line between two."""
        lines: list[str] = []
        for message in self.protocol.messages:
            if len(lines) > 0:
                lines.append("")
            lines += self._message(message)
        return lines

    def _message(self, message: MessageDefinition) -> list[str]:
        """The instruction as ``///`` doc comments, then the message with
        its parameters."""
        lines: list[str] = []
        for line in self.instructions.get(message.name, "").splitlines():
            lines.append(f"    /// {line}".rstrip())
        lines.append(f"    {message.sender} -> {message.receiver}.{message.name} {{")
        for carried in message.parameters:
            lines.append(f"      {carried.is_.value} {carried.name};")
        lines.append("    }")
        return lines


__all__ = ["Printer", "describe_type"]
