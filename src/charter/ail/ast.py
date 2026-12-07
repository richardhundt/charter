"""Abstract syntax tree for AIL charter source files.

Defines one frozen dataclass per declaration and type-expression form in the
v0.3 language specification, carrying source :class:`~charter.ail.errors.Span`
metadata. Nodes are purely syntactic (unresolved names and raw type
expressions); name resolution and lowering to
:class:`charter.model.protocol.Protocol` occur in :mod:`charter.ail.compiler`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from charter.ail.errors import Span
from charter.model.models import Adornment

# --- Type expressions ---------------------------------------------------------
#
# Surface type syntax prior to resolution. The compiler expands declared type
# aliases and lowers the resulting expressions into ``charter.model.models`` types.


@dataclass(frozen=True)
class NameExpr:
    """Reference to a built-in scalar or declared type alias (e.g. ``String``, ``ReviewId``)."""

    name: str


@dataclass(frozen=True)
class OptionalExpr:
    """Optional type expression (``T?``)."""

    inner: TypeExpr


@dataclass(frozen=True)
class ListExpr:
    """List type expression (``T[]``)."""

    item: TypeExpr


@dataclass(frozen=True)
class RefExpr:
    """Typed reference expression (``Ref<K>``).

    ``of`` holds the unresolved kind name ``K``, validated against ``kind``
    declarations during compilation.
    """

    of: str


@dataclass(frozen=True)
class StructExpr:
    """Anonymous struct type expression (``{ amount: Decimal; currency: String; }``)."""

    fields: tuple[tuple[str, TypeExpr], ...]


@dataclass(frozen=True)
class DecimalExpr:
    """Parameterized decimal type expression (``Decimal(p, s)``, record 0030).

    ``args`` preserves raw argument tokens prior to compilation, which
    validates that exactly two integer precision/scale arguments are supplied.
    """

    args: tuple[str, ...]


@dataclass(frozen=True)
class EnumExpr:
    """Closed string-enumeration type expression (``"approve" | "reject"``, spec 6.9)."""

    values: tuple[str, ...]


TypeExpr = NameExpr | OptionalExpr | ListExpr | RefExpr | StructExpr | EnumExpr | DecimalExpr


# --- Leaf values ------------------------------------------------------------


@dataclass(frozen=True)
class Annotation:
    """Binding annotation (e.g. ``@key``, ``@role(Name)``, ``@retention({"days": 30})``).

    ``args`` holds the raw text inside parentheses, or ``None`` if omitted.
    """

    name: str
    args: str | None = None


Literal = str | int | float | bool


# --- Top-level declarations -------------------------------------------------


@dataclass(frozen=True)
class TypeDecl:
    """Top-level type alias declaration (``type Money = { ... };``)."""

    name: str
    type: TypeExpr
    span: Span


@dataclass(frozen=True)
class KindDecl:
    """Nominal kind declaration (``kind Reviewer;``, spec 6.10) usable in ``Ref<K>``."""

    name: str
    span: Span


@dataclass(frozen=True)
class AnnotationDecl:
    """Nominal pass-through annotation declaration (``annotation retention;``).

    Allows bindings to carry ``@<name>`` or ``@<name>(<JSON>)``, which the
    compiler validates syntactically and forwards verbatim into the document head.
    """

    name: str
    span: Span


@dataclass(frozen=True)
class RoleTypeDecl:
    """Role-type declaration (``roleType Reviewer extends Human { interactive: true; }``).

    ``base`` is ``None`` when ``extends`` is omitted, defaulting to ``Agent``.
    """

    name: str
    base: str | None
    metadata: tuple[tuple[str, Literal], ...]
    span: Span


# --- Protocol members -------------------------------------------------------


@dataclass(frozen=True)
class RoleDecl:
    """Role declaration inside a protocol (``collector: Agent;``)."""

    name: str
    type: str
    span: Span


@dataclass(frozen=True)
class BindingDecl:
    """Parameter binding declaration inside a protocol (``reviewId: UUID @key;``)."""

    name: str
    type: TypeExpr
    annotations: tuple[Annotation, ...]
    span: Span

    @property
    def is_key(self) -> bool:
        return any(a.name == "key" for a in self.annotations)


@dataclass(frozen=True)
class MessageParam:
    """Adorned parameter reference inside a message (``in reviewId;``)."""

    adornment: Adornment
    name: str
    span: Span


@dataclass(frozen=True)
class MessageDecl:
    """Message declaration inside a protocol (``requester -> reviewer.Request { out reviewId; }``).

    ``doc`` captures adjacent leading ``///`` doc-comment lines, lowered into
    ``head.instructions``.
    """

    sender: str
    receiver: str
    name: str
    params: tuple[MessageParam, ...]
    doc: str
    span: Span


@dataclass(frozen=True)
class IncludeDecl:
    """Protocol inclusion directive (``include Review as review;``)."""

    protocol: str
    alias: str
    span: Span


@dataclass(frozen=True)
class AliasDecl:
    """Role-alias mapping in a composite protocol (``collector: collect.collector | review.requester;``)."""

    name: str
    members: tuple[str, ...]
    span: Span


@dataclass(frozen=True)
class ProtocolDecl:
    """Protocol declaration block."""

    name: str
    span: Span
    doc: str = ""
    roles: tuple[RoleDecl, ...] = ()
    bindings: tuple[BindingDecl, ...] = ()
    messages: tuple[MessageDecl, ...] = ()
    includes: tuple[IncludeDecl, ...] = ()
    aliases: tuple[AliasDecl, ...] = ()


@dataclass(frozen=True)
class Module:
    """Parsed charter module containing all top-level declarations and protocols."""

    types: tuple[TypeDecl, ...] = field(default=())
    role_types: tuple[RoleTypeDecl, ...] = field(default=())
    protocols: tuple[ProtocolDecl, ...] = field(default=())
    kinds: tuple[KindDecl, ...] = field(default=())
    annotations: tuple[AnnotationDecl, ...] = field(default=())
    source: str | None = field(default=None, compare=False, repr=False)

    def protocol(self, name: str) -> ProtocolDecl:
        """Return the :class:`ProtocolDecl` named ``name``, or raise ``KeyError``."""
        for p in self.protocols:
            if p.name == name:
                return p
        raise KeyError(name)
