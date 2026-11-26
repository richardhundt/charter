"""Print a :class:`flint.model.models.Protocol` as charter source.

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

from flint.model.identity import string_text
from flint.model.models import (
    AGENT,
    Designation,
    EnumType,
    ListType,
    MetadataValue,
    OptionalType,
    ParameterDefinition,
    ParamType,
    Protocol,
    RefType,
    RoleTypeDefinition,
    ScalarType,
)
from flint.ail.errors import CharterError
from flint.ail.grammar import ANNOTATION_KEYWORD, KIND_KEYWORD


def describe_type(t: ParamType) -> str:
    """The charter spelling of a declared type: ``Decimal(10, 2)``, ``T?``,
    ``T[]``, ``Ref<K>``, ``"a" | "b"``, ``{ name: T; }``."""
    if isinstance(t, ScalarType):
        return t.name if t.precision is None else f"{t.name}({t.precision}, {t.scale})"
    if isinstance(t, OptionalType):
        return f"{_grouped(t.inner)}?"
    if isinstance(t, ListType):
        return f"{_grouped(t.item)}[]"
    if isinstance(t, RefType):
        return f"Ref<{t.of}>"
    if isinstance(t, EnumType):
        return " | ".join(string_text(v) for v in t.values)
    # What is left is a record type.
    inner = " ".join(f"{f.name}: {describe_type(f.type)};" for f in t.fields)
    return f"{{ {inner} }}"


def _grouped(t: ParamType) -> str:
    """A type spelled so a suffix applies to all of it: an enumeration is
    parenthesised, ``("a" | "b")?``; anything else binds tighter already."""
    text = describe_type(t)
    return f"({text})" if isinstance(t, EnumType) else text


def charter_type(param: ParameterDefinition) -> str:
    """The charter spelling of a parameter's declared type."""
    return describe_type(param.datatype)


_NUMBER = re.compile(r"-?[0-9]+(?:\.[0-9]+)?")
"""A number as the charter grammar reads one."""


def _literal(value: MetadataValue, where: str) -> str:
    """*value* as the charter writes a literal: ``true``, ``false``, a number
    or a quoted string."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    text = repr(value)
    if not _NUMBER.fullmatch(text):
        raise CharterError("UnsupportedFeature", f"{where}: charter has no way to write the number {text}")
    return text


def _role_type(t: RoleTypeDefinition) -> str:
    extends = "" if t.extends == AGENT else f" extends {t.extends}"
    entries = "".join(
        f" {key}: {_literal(t.metadata[key], f'roleType {t.name}, {key}')};" for key in sorted(t.metadata)
    )
    return f"roleType {t.name}{extends} {{{entries} }}"


def to_charter(protocol: Protocol) -> str:
    """Render *protocol* as charter source text.

    A normalized composite (section 16) keeps namespaced names such as
    ``collect.Submit``, which charter cannot spell in a declaration; print
    its components instead.
    """
    dotted = [n for n in (
        *(r.name for r in protocol.roles),
        *(p.name for p in protocol.parameters),
        *(m.name for m in protocol.messages),
    ) if "." in n]
    if dotted:
        raise CharterError(
            "UnsupportedFeature",
            f"'{dotted[0]}' is a namespaced name from a normalized composition; charter has no declaration syntax for it",
        )
    out: list[str] = [f"{KIND_KEYWORD} {k};" for k in sorted(protocol.kinds)]
    out += [f"{ANNOTATION_KEYWORD} {name};" for name in sorted({a for p in protocol.parameters for a in p.annotations})]
    out += [_role_type(t) for t in sorted(protocol.role_types, key=lambda t: t.name)]
    if out:
        out.append("")
    out += [f"protocol {protocol.name} {{", "  roles {"]
    for r in protocol.roles:
        out.append(f"    {r.name}: {r.type};")
    out += ["  }", "", "  bindings {"]
    for p in protocol.parameters:
        annotations = ""
        if p.key:
            annotations += " @key"
        if p.is_ is Designation.IN:
            annotations += " @external"
        if p.role is not None:
            annotations += f" @role({p.role})"
        if p.private:
            annotations += " @private"
        if p.nilable:
            annotations += " @nilable"
        if p.personal:
            annotations += " @personal"
        for name in sorted(p.annotations):
            argument = p.annotations[name]
            annotations += f" @{name}" if argument is None else f" @{name}({json.dumps(argument, ensure_ascii=False, sort_keys=True)})"
        out.append(f"    {p.name}: {charter_type(p)}{annotations};")
    out += ["  }", "", "  messages {"]
    for i, m in enumerate(protocol.messages):
        if i:
            out.append("")
        for line in m.instruction.splitlines():
            out.append(f"    /// {line}".rstrip())
        out.append(f"    {m.sender} -> {m.receiver}.{m.name} {{")
        for mp in m.parameters:
            out.append(f"      {mp.is_.value} {mp.name};")
        out.append("    }")
    out += ["  }", "}", ""]
    return "\n".join(out)
