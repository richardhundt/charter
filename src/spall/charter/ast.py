"""Charter syntax tree.

One node per declaration in the v0.3 language spec, each carrying the
:class:`~spall.charter.errors.Span` of its source text.  The tree is
syntax only: names are unresolved strings, types are unresolved
expressions.  Resolution and lowering to :class:`spall.models.Protocol`
happen in :mod:`spall.charter.compiler`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from .errors import Span

# --- Types ------------------------------------------------------------------


@dataclass(frozen=True)
class NamedType:
    """A reference to a built-in or declared type: ``String``, ``ReviewId``."""

    name: str


@dataclass(frozen=True)
class OptionalType:
    """``T?``"""

    inner: TypeExpr


@dataclass(frozen=True)
class ListType:
    """``T[]``"""

    inner: TypeExpr


@dataclass(frozen=True)
class RefType:
    """``Ref<K>``: ``K`` is a kind the charter declares (``kind Reviewer;``).
    Unresolved here; the compiler checks ``K`` against the declarations."""

    of: str


@dataclass(frozen=True)
class RecordType:
    """``{ amount: Decimal; currency: String; }``"""

    fields: tuple[tuple[str, TypeExpr], ...]


@dataclass(frozen=True)
class DecimalType:
    """``Decimal(p, s)``: a ``Decimal`` declaring its digits (record 0030).
    *args* are the arguments as written, unchecked; the compiler refuses
    any but two whole numbers and keeps them as ``int`` spells them."""

    args: tuple[str, ...]


@dataclass(frozen=True)
class EnumType:
    """``"approve" | "reject"``: a closed set of string values (spec 6.9)."""

    values: tuple[str, ...]


TypeExpr = NamedType | OptionalType | ListType | RefType | RecordType | EnumType | DecimalType


# --- Leaf values ------------------------------------------------------------


@dataclass(frozen=True)
class Annotation:
    """``@key``, ``@role(Name)`` or a declared ``@retention({"days": 30})``: a
    name and the raw text between its parens."""

    name: str
    args: str | None = None


Literal = str | int | float | bool


class Adornment(StrEnum):
    IN = "in"
    OUT = "out"
    NIL = "nil"


# --- Top-level declarations -------------------------------------------------


@dataclass(frozen=True)
class TypeDecl:
    """``type Money = { ... };``"""

    name: str
    type: TypeExpr
    span: Span


@dataclass(frozen=True)
class KindDecl:
    """``kind Reviewer;``: a kind ``Ref<Reviewer>`` may name (spec 6.10).
    Nominal, without structure."""

    name: str
    span: Span


@dataclass(frozen=True)
class AnnotationDecl:
    """``annotation retention;``: a name a binding may then carry as
    ``@retention`` or ``@retention(<JSON>)``.  Nominal, without structure:
    the compiler passes the annotation through and reads nothing into it."""

    name: str
    span: Span


@dataclass(frozen=True)
class RoleTypeDecl:
    """``roleType Reviewer extends Human { interactive: true; }``.  *base* is
    ``None`` when ``extends`` is left out, which means ``extends Agent``."""

    name: str
    base: str | None
    metadata: tuple[tuple[str, Literal], ...]
    span: Span


# --- Protocol members -------------------------------------------------------


@dataclass(frozen=True)
class RoleDecl:
    """``collector: Agent;``"""

    name: str
    type: str
    span: Span


@dataclass(frozen=True)
class BindingDecl:
    """``reviewId: UUID @key;``"""

    name: str
    type: TypeExpr
    annotations: tuple[Annotation, ...]
    span: Span

    @property
    def is_key(self) -> bool:
        return any(a.name == "key" for a in self.annotations)


@dataclass(frozen=True)
class KeyView:
    """``Turn(sessionId, turnId);`` inside a ``keys`` block (extension)."""

    name: str
    params: tuple[str, ...]
    span: Span


@dataclass(frozen=True)
class MessageParam:
    """``in reviewId;``"""

    adornment: Adornment
    name: str
    span: Span


@dataclass(frozen=True)
class MessageDecl:
    """``requester -> reviewer.Request { out reviewId; }``

    ``doc`` holds the text of ``///`` comments immediately above the
    message, which lowers to the protocol message's instruction.
    """

    sender: str
    receiver: str
    name: str
    params: tuple[MessageParam, ...]
    doc: str
    span: Span


@dataclass(frozen=True)
class IncludeDecl:
    """``include Review as review;``"""

    protocol: str
    alias: str
    span: Span


@dataclass(frozen=True)
class AliasDecl:
    """``collector: collect.collector | review.requester;``"""

    name: str
    members: tuple[str, ...]
    span: Span


@dataclass(frozen=True)
class AlignDecl:
    """``collect.itemId == review.itemId;``"""

    left: str
    right: str
    span: Span


@dataclass(frozen=True)
class ExtensionBlock:
    """A ``constraints`` or ``project`` block, kept as raw text.

    The core compiler refuses protocols that carry one; the text is kept
    so a tool that implements the extension can pick it up.
    """

    kind: str
    header: str
    body: str
    span: Span


@dataclass(frozen=True)
class ProtocolDecl:
    name: str
    span: Span
    doc: str = ""
    roles: tuple[RoleDecl, ...] = ()
    bindings: tuple[BindingDecl, ...] = ()
    keys: tuple[KeyView, ...] = ()
    messages: tuple[MessageDecl, ...] = ()
    includes: tuple[IncludeDecl, ...] = ()
    aliases: tuple[AliasDecl, ...] = ()
    aligns: tuple[AlignDecl, ...] = ()
    extensions: tuple[ExtensionBlock, ...] = ()


@dataclass(frozen=True)
class Module:
    """One charter source file: type, kind, role-type and annotation
    declarations and protocols."""

    types: tuple[TypeDecl, ...] = field(default=())
    role_types: tuple[RoleTypeDecl, ...] = field(default=())
    protocols: tuple[ProtocolDecl, ...] = field(default=())
    kinds: tuple[KindDecl, ...] = field(default=())
    annotations: tuple[AnnotationDecl, ...] = field(default=())
    source: str | None = field(default=None, compare=False, repr=False)

    def protocol(self, name: str) -> ProtocolDecl:
        for p in self.protocols:
            if p.name == name:
                return p
        raise KeyError(name)
