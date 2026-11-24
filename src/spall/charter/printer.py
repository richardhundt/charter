"""Print a :class:`spall.models.Protocol` as charter source.

The inverse of the compiler, as far as the protocol model allows: role
dispatch types print as the built-in role type they lowered from (a
user-defined role type prints as its built-in base), and ``(type, format)`` pairs map back to the
section 6.1 built-ins.  Message instructions become ``///`` doc comments, and
the protocol's declared kinds ``kind`` declarations ahead of it.
"""

from __future__ import annotations

from ..models import Designation, ParameterDefinition, Protocol, RoleType
from ..schema import describe_type
from .errors import CharterError
from .grammar import KIND_KEYWORD

ROLE_TYPE_NAMES: dict[RoleType, str] = {
    RoleType.AGENT: "Agent",
    RoleType.USER: "User",
    RoleType.LOGIC: "Logic",
    RoleType.SERVICE: "Service",
}
"""The section 7.1 built-in each dispatch type lowers from."""


def charter_type(param: ParameterDefinition) -> str:
    """The charter spelling of a parameter's declared type."""
    return describe_type(param.datatype)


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
    if out:
        out.append("")
    out += [f"protocol {protocol.name} {{", "  roles {"]
    for r in protocol.roles:
        out.append(f"    {r.name}: {ROLE_TYPE_NAMES[r.type]};")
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
