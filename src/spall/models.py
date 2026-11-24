"""Pydantic models for BSPL protocol definitions and runtime bindings."""

from __future__ import annotations

from collections.abc import Iterator
from enum import StrEnum
from functools import cached_property
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator


JsonType = Literal["string", "number", "integer", "boolean", "object", "array"]

# BsplType extends JsonType with "text" — behaves as "string" in the engine;
# signals full-text indexing to the storage layer.  It is the *lowered* view
# of a parameter's type (see ``ParameterDefinition.type``); the declared type
# is a ``ParamType``.
BsplType = Literal["string", "number", "integer", "boolean", "object", "array", "text"]


# ---------------------------------------------------------------------------
# Parameter types (charter spec section 6)
# ---------------------------------------------------------------------------

ScalarName = Literal[
    "String", "Text", "Boolean", "Integer", "Decimal", "Float",
    "Date", "DateTime", "Duration", "URI", "UUID", "Bytes", "JSON",
]


class ScalarType(BaseModel):
    """A built-in scalar: ``String``, ``UUID``, ``Decimal`` and so on.

    A ``Decimal`` may declare its digits, ``Decimal(p, s)`` (record 0030):
    at most *precision* digits in all, at most *scale* of them after the
    point.  Both are absent otherwise, and absent from the dump, so a type
    without them has the form it had before they existed."""

    model_config = ConfigDict(frozen=True)

    kind: Literal["scalar"] = "scalar"
    name: ScalarName
    precision: StrictInt | None = Field(default=None, exclude_if=lambda v: v is None)
    scale: StrictInt | None = Field(default=None, exclude_if=lambda v: v is None)


class OptionalType(BaseModel):
    """``T?``: the value domain of ``T`` plus ``null`` (spec 6.3)."""

    model_config = ConfigDict(frozen=True)

    kind: Literal["optional"] = "optional"
    inner: ParamType


class ListType(BaseModel):
    """``T[]``."""

    model_config = ConfigDict(frozen=True)

    kind: Literal["list"] = "list"
    item: ParamType


class RecordField(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    type: ParamType


class RecordType(BaseModel):
    """``{ amount: Decimal; currency: String; }``."""

    model_config = ConfigDict(frozen=True)

    kind: Literal["record"] = "record"
    fields: list[RecordField]


_BUILTIN_URI_KINDS: dict[str, str] = {
    "Document": "document",
    "Blob": "blob",
    "Transaction": "transaction",
    "Protocol": "protocol",
    "Entity": "entity",
}

BUILTIN_REF_KINDS: frozenset[str] = frozenset(_BUILTIN_URI_KINDS)
"""The kinds the spec declares, which a ``Ref<K>`` may name without a
declaration (spec 6.10), spelled as types are.  Any other ``K`` is a kind
the charter declares (``kind Reviewer;``); ``Entity`` is any entity, of no
declared kind.

These are type names.  The path segments of a ``tag:`` URI are a separate,
lower-case vocabulary (:data:`spall.refs.URI_KINDS`), and
:attr:`RefType.uri_kind` maps one to the other."""


def builtin_ref_kind_like(name: str) -> str | None:
    """The built-in reference kind *name* spells, ignoring case, or ``None``.

    ``document`` is not ``Document``, but declaring it as a kind would
    make the old spelling compile to something else, so a declaration
    that differs from a built-in only in case is refused with it."""
    folded = name.casefold()
    return next((k for k in BUILTIN_REF_KINDS if k.casefold() == folded), None)


class RefType(BaseModel):
    """``Ref<K>``: a reference to an asset, carried as ``{uri, hash?}``
    (spec 6.10).

    ``of`` is a type name: a built-in kind from :data:`BUILTIN_REF_KINDS`
    (``Ref<Document>``) or a kind the protocol declares (``Ref<Reviewer>``),
    which the :class:`Protocol` lists in its ``kinds``.  The namespace is
    closed, so a name that is not built in is a declared kind and the type
    alone says which it is.  The engine checks a reference's shape and
    compares it by equality, the same for every kind; it never dereferences
    it, never reads its URI's path, and never checks a declared kind against
    a data model.
    """

    model_config = ConfigDict(frozen=True)

    kind: Literal["ref"] = "ref"
    of: str

    @property
    def is_builtin(self) -> bool:
        """Is ``of`` a kind the spec declares?"""
        return self.of in BUILTIN_REF_KINDS

    @property
    def is_declared(self) -> bool:
        """Is ``of`` a kind the charter declares (``kind Reviewer;``)?  A
        deployment binds such a kind, as it does ``Entity``, to entity types."""
        return not self.is_builtin

    @property
    def uri_kind(self) -> str:
        """The first path segment a ``tag:`` URI of this type carries when a
        resolver looks it up: the built-in kind's own (``Document`` →
        ``document``), or ``entity`` for ``Entity`` and every declared kind.
        A resolution helper; the engine never reads it."""
        return _BUILTIN_URI_KINDS.get(self.of, "entity")


class EnumType(BaseModel):
    """``"approve" | "reject"``: a closed set of string values, in declared
    order (spec 6.9).  The set is part of the protocol and of its identity."""

    model_config = ConfigDict(frozen=True)

    kind: Literal["enum"] = "enum"
    values: list[str]


ParamType = Annotated[
    ScalarType | OptionalType | ListType | RecordType | RefType | EnumType,
    Field(discriminator="kind"),
]

OptionalType.model_rebuild()
ListType.model_rebuild()
RecordField.model_rebuild()
RecordType.model_rebuild()

STRING_TYPE = ScalarType(name="String")


def ref_types(t: ParamType) -> Iterator[RefType]:
    """Every ``Ref<K>`` inside *t*, through ``?``, ``[]`` and record fields."""
    if isinstance(t, RefType):
        yield t
    elif isinstance(t, OptionalType):
        yield from ref_types(t.inner)
    elif isinstance(t, ListType):
        yield from ref_types(t.item)
    elif isinstance(t, RecordType):
        for f in t.fields:
            yield from ref_types(f.type)


# Lowering of scalars to the engine's (type, format) pair, and back.
_SCALAR_LOWERING: dict[str, tuple[BsplType, str | None]] = {
    "String": ("string", None),
    "Text": ("text", None),
    "Boolean": ("boolean", None),
    "Integer": ("integer", None),
    "Decimal": ("number", None),
    "Float": ("number", "float"),
    "Date": ("string", "date"),
    "DateTime": ("string", "date-time"),
    "Duration": ("string", "duration"),
    "URI": ("string", "uri"),
    "UUID": ("string", "uuid"),
    "Bytes": ("string", "byte"),
    "JSON": ("object", None),
}
_FORMAT_SCALARS: dict[str, ScalarName] = {
    "date": "Date", "date-time": "DateTime", "duration": "Duration",
    "uri": "URI", "uuid": "UUID", "byte": "Bytes",
}


def lower_param_type(t: ParamType) -> tuple[BsplType, str | None]:
    """The engine's ``(type, format)`` view of a declared type.

    Optionality is not visible here; lists lower to ``array``, records and
    ``JSON`` to ``object``, and a ``Ref<K>`` to an object with format
    ``ref:K``.
    """
    if isinstance(t, ScalarType):
        return _SCALAR_LOWERING[t.name]
    if isinstance(t, OptionalType):
        return lower_param_type(t.inner)
    if isinstance(t, ListType):
        return ("array", None)
    if isinstance(t, RefType):
        return ("object", f"ref:{t.of}")
    if isinstance(t, EnumType):
        return ("string", None)
    return ("object", None)


def param_type_from_legacy(type_: str, format_: str | None) -> ParamType:
    """The declared type that a legacy ``type``/``format`` pair denotes.

    ``object`` with format ``ref:K`` is a ``Ref<K>``; so is ``string`` with
    that format, the spelling written before references became objects.
    """
    if format_ is not None and format_.startswith("ref:") and type_ in ("object", "string"):
        return RefType(of=format_[4:])
    if type_ in ("string", "text"):
        if format_ is None:
            return ScalarType(name="Text" if type_ == "text" else "String")
        return ScalarType(name=_FORMAT_SCALARS.get(format_, "String"))
    if type_ == "number":
        # Legacy ``number`` is Decimal; ``format: float`` asks for Float.
        return ScalarType(name="Float" if format_ == "float" else "Decimal")
    if type_ == "integer":
        return ScalarType(name="Integer")
    if type_ == "boolean":
        return ScalarType(name="Boolean")
    if type_ == "array":
        return ListType(item=ScalarType(name="JSON"))
    if type_ == "object":
        return ScalarType(name="JSON")
    raise ValueError(f"unknown parameter type '{type_}'")


class RoleType(StrEnum):
    """A role's dispatch type: the section 7.1 built-in it lowers to.

    Each built-in keeps its own value.  ``Logic`` (deterministic: rules, a
    classifier, a calculation) and ``Service`` (an external system reached
    through an adapter or another control plane) were once both ``system``;
    the team runtime binds them differently, so they stay apart.
    """

    AGENT = "agent"
    USER = "user"
    LOGIC = "logic"
    SERVICE = "service"


class Designation(StrEnum):
    IN = "in"
    OUT = "out"
    NIL = "nil"


class RoleDefinition(BaseModel):
    """Protocol-level role with a dispatch type."""

    model_config = ConfigDict(frozen=True)

    name: str
    type: RoleType


DIGITS_ARGUMENTS = "Decimal(p, s) takes two whole numbers, its precision p and its scale s"
"""Why digits are refused when one of the two is missing or not a whole number."""


def digits_refusal(precision: int | None, scale: int | None) -> str | None:
    """Why ``Decimal(precision, scale)`` is not a type (record 0030), or
    ``None``: the precision is from 1 to 38 (record 0032) and the scale from
    0 to it.  The one wording for the compiler and every loader; Rust:
    ``digits_refusal``."""
    if precision is None and scale is None:
        return None
    if precision is None or scale is None:
        return DIGITS_ARGUMENTS
    if precision < 1:
        return f"Decimal({precision}, {scale}): the precision is at least 1"
    if precision > 38:
        return f"Decimal({precision}, {scale}): the precision is at most 38"
    if not 0 <= scale <= precision:
        return f"Decimal({precision}, {scale}): the scale is from 0 to the precision"
    return None


EMPTY_ENUMERATION = "an enumeration has at least one value"
"""Why an enumeration with no values is not a type (spec 6.9; the charter
cannot write one).  The one wording for every form; Rust:
``EMPTY_ENUMERATION``."""


def has_empty_enumeration(t: ParamType) -> bool:
    """Whether *t* holds an enumeration with no values, through ``?``,
    ``[]`` and record fields."""
    if isinstance(t, EnumType):
        return not t.values
    if isinstance(t, OptionalType):
        return has_empty_enumeration(t.inner)
    if isinstance(t, ListType):
        return has_empty_enumeration(t.item)
    if isinstance(t, RecordType):
        return any(has_empty_enumeration(f.type) for f in t.fields)
    return False


def type_digits_refusal(t: ParamType) -> str | None:
    """:func:`digits_refusal` for every scalar inside *t*, and digits on a
    scalar that is not a ``Decimal``."""
    if isinstance(t, ScalarType):
        if t.name != "Decimal" and (t.precision is not None or t.scale is not None):
            return f"{t.name} declares no digits; a Decimal does"
        return digits_refusal(t.precision, t.scale)
    if isinstance(t, OptionalType):
        return type_digits_refusal(t.inner)
    if isinstance(t, ListType):
        return type_digits_refusal(t.item)
    if isinstance(t, RecordType):
        return next((r for f in t.fields if (r := type_digits_refusal(f.type)) is not None), None)
    return None


def nilable_refusal(nilable: bool, key: bool, private: bool, external: bool) -> str | None:
    """Why ``@nilable`` is refused on a parameter, if it is (spec 0.4
    R-9.11-2 to R-9.11-4): a key, a private and an ``@external`` parameter
    are never nilable.  The one wording for the compiler and every loader."""
    if not nilable:
        return None
    if key:
        return "a key is required and cannot be @nilable"
    if private:
        return "a private parameter is never required and cannot be @nilable"
    if external:
        return "an @external parameter is bound from the start and cannot be @nilable"
    return None


class ParameterDefinition(BaseModel):
    """Protocol-level parameter definition.

    ``datatype`` is the declared type (spec section 6).  ``type`` and
    ``format`` are its lowered JSON-Schema view, kept as read-only
    properties for the engine and for callers that predate ``datatype``;
    the legacy ``type``/``format`` keys are still accepted on input and
    converted.
    """

    model_config = ConfigDict(frozen=True, populate_by_name=True)

    name: str
    is_: Designation = Field(alias="is")
    key: bool = False
    datatype: ParamType = STRING_TYPE
    role: str | None = None
    private: bool = False
    """A *private* parameter (BSPL): bound, carried and known like any other,
    but not part of the protocol's public interface, so completion
    (:func:`spall.history.is_done`) does not wait for it.  A key is
    always public."""
    nilable: bool = False
    """A *nilable* parameter (spec 0.4 R-9.11-1, record 0016): public and
    not a key, and a complete enactment may leave it unbound.  It changes
    nothing but completion.  Never a key, private or ``@external``."""

    @model_validator(mode="before")
    @classmethod
    def _accept_legacy_type(cls, data: Any) -> Any:
        if isinstance(data, dict) and "datatype" not in data and ("type" in data or "format" in data):
            data = dict(data)
            data["datatype"] = param_type_from_legacy(data.pop("type", "string"), data.pop("format", None))
        return data

    @property
    def type(self) -> BsplType:
        return lower_param_type(self.datatype)[0]

    @property
    def format(self) -> str | None:
        return lower_param_type(self.datatype)[1]

    @model_validator(mode="after")
    def _key_is_public(self) -> ParameterDefinition:
        if self.key and self.private:
            raise ValueError(f"parameter '{self.name}': a key is public and cannot be private")
        reason = nilable_refusal(self.nilable, self.key, self.private, self.is_ is Designation.IN)
        if reason is not None:
            raise ValueError(f"parameter '{self.name}': {reason}")
        reason = type_digits_refusal(self.datatype)
        if reason is not None:
            raise ValueError(f"parameter '{self.name}': {reason}")
        if has_empty_enumeration(self.datatype):
            raise ValueError(f"parameter '{self.name}': {EMPTY_ENUMERATION}")
        # A key value identifies an enactment, and null identifies nothing (R-9.5-3).
        if self.key and isinstance(self.datatype, OptionalType):
            raise ValueError(f"parameter '{self.name}': a key cannot have an optional type")
        return self


class MessageParameter(BaseModel):
    """Parameter reference within a message, carrying only its designation."""

    model_config = ConfigDict(frozen=True, populate_by_name=True)

    name: str
    is_: Designation = Field(alias="is")


class MessageDefinition(BaseModel):
    """A message in the protocol."""

    model_config = ConfigDict(frozen=True)

    name: str
    sender: str
    receiver: str
    parameters: list[MessageParameter]
    instruction: str = ""

    @model_validator(mode="after")
    def _validate_sender_receiver_differ(self) -> MessageDefinition:
        if self.sender == self.receiver:
            raise ValueError(
                f"Message '{self.name}': sender and receiver must differ"
            )
        return self


class Protocol(BaseModel):
    """Top-level BSPL protocol definition.  Every rule about a protocol is
    the model's, whatever form it was written in (record 0026)."""

    model_config = ConfigDict(frozen=True)

    name: str
    roles: list[RoleDefinition]
    parameters: list[ParameterDefinition]
    messages: list[MessageDefinition]
    kinds: list[str] = Field(default_factory=list)
    """The declared kinds the protocol's references name (``kind Reviewer;``
    in charter, spec 6.10): nominal, without structure, and part of the
    protocol's identity (appendix C).  The kinds the spec declares are not
    listed."""

    @model_validator(mode="after")
    def _validate_protocol(self) -> Protocol:
        declared: set[str] = set()
        for k in self.kinds:
            builtin = builtin_ref_kind_like(k)
            if builtin is not None:
                raise ValueError(f"Kind '{k}' is '{builtin}', a kind the spec declares")
            if k in declared:
                raise ValueError(f"Kind '{k}' is listed twice")
            declared.add(k)
        for p in self.parameters:
            for r in ref_types(p.datatype):
                if not r.is_builtin and r.of not in declared:
                    raise ValueError(
                        f"Parameter '{p.name}': Ref<{r.of}> names neither a kind the spec declares "
                        f"nor one the protocol declares"
                    )

        # Nothing is declared twice (R-10.1-1 for messages).
        for what, names in (
            ("Role", [r.name for r in self.roles]),
            ("Parameter", [p.name for p in self.parameters]),
            ("Message", [m.name for m in self.messages]),
        ):
            seen: set[str] = set()
            for n in names:
                if n in seen:
                    raise ValueError(f"{what} '{n}' is declared twice")
                seen.add(n)

        role_names = {r.name for r in self.roles}
        param_names = {p.name for p in self.parameters}
        key_params = {p.name for p in self.parameters if p.key}
        external = {p.name for p in self.parameters if p.is_ is Designation.IN}

        if not key_params:
            raise ValueError("Protocol must have at least one key parameter")

        # An @external parameter brings an @external key (record 0042; LoST
        # III-C, a nonkey parameter shared with another protocol brings its
        # key; BSPL 3.3, an external value is supplied by an outer protocol).
        if not key_params & external:
            for p in self.parameters:
                if p.is_ is Designation.IN:
                    raise ValueError(
                        f"Parameter '{p.name}' is @external and no key is: an external value needs an "
                        f"external key; declare the key @external"
                    )

        for msg in self.messages:
            if msg.sender not in role_names:
                raise ValueError(
                    f"Message '{msg.name}': sender '{msg.sender}' not in roles"
                )
            if msg.receiver not in role_names:
                raise ValueError(
                    f"Message '{msg.name}': receiver '{msg.receiver}' not in roles"
                )
            carried: set[str] = set()
            for mp in msg.parameters:
                if mp.name not in param_names:
                    raise ValueError(
                        f"Message '{msg.name}': parameter '{mp.name}' "
                        f"not defined in protocol"
                    )
                # A parameter appears once in a message (R-10.1-1).
                if mp.name in carried:
                    raise ValueError(f"Message '{msg.name}': parameter '{mp.name}' appears twice")
                carried.add(mp.name)
                # No key is adorned nil (R-9.5-1).
                if mp.is_ is Designation.NIL and mp.name in key_params:
                    raise ValueError(f"Message '{msg.name}': key '{mp.name}' must not be adorned nil")
                # An @external parameter is in wherever a message carries it
                # (R-9.7-2; BSPL section 3.3: such parameters "can take no
                # adornment other than in").
                if mp.is_ is not Designation.IN and mp.name in external:
                    raise ValueError(f"Message '{msg.name}': @external parameter '{mp.name}' must not be adorned {mp.is_}")
            # Every message carries a key (R-11.1-2, BSPL L3; record 0020).
            if not any(mp.name in key_params for mp in msg.parameters):
                raise ValueError(f"Message '{msg.name}' carries no key parameter")

        for p in self.parameters:
            if p.role is not None and p.role not in role_names:
                raise ValueError(
                    f"Parameter '{p.name}': role '{p.role}' not in roles"
                )

        return self

    @cached_property
    def param_defs(self) -> dict[str, ParameterDefinition]:
        return {p.name: p for p in self.parameters}

    @cached_property
    def role_defs(self) -> dict[str, RoleDefinition]:
        return {r.name: r for r in self.roles}

    @cached_property
    def key_params(self) -> list[ParameterDefinition]:
        return [p for p in self.parameters if p.key]

    @cached_property
    def visible_params(self) -> dict[str, frozenset[str]]:
        """Per-role parameter visibility sets.

        A role can see a parameter if it appears as ``in`` or ``out`` on
        any message where the role is sender or receiver.  ``nil`` params
        are excluded — nil asserts "I don't know this value", so the
        param name appears on the message but no value is carried.

        Statically derivable from the protocol definition: an agent's
        context lists the parameters its role can see.
        """
        vis: dict[str, set[str]] = {r.name: set() for r in self.roles}
        for msg in self.messages:
            for mp in msg.parameters:
                if mp.is_ in (Designation.IN, Designation.OUT):
                    vis[msg.sender].add(mp.name)
                    vis[msg.receiver].add(mp.name)
        return {role: frozenset(params) for role, params in vis.items()}


# ---------------------------------------------------------------------------
# Runtime models
# ---------------------------------------------------------------------------


class RoleBindings(BaseModel):
    """Runtime: maps role names to concrete identifiers (dynamic role
    bindings, a parameter with ``role:``)."""

    model_config = ConfigDict(frozen=True)

    bindings: dict[str, str] = Field(default_factory=dict)

    def is_bound(self, role: str) -> bool:
        return role in self.bindings

    def bind(self, role: str, identifier: str) -> RoleBindings:
        if role in self.bindings:
            raise ValueError(f"Role '{role}' is already bound")
        return RoleBindings(bindings={**self.bindings, role: identifier})

    def resolve(self, role: str) -> str | None:
        return self.bindings.get(role)


class EnabledMessage(BaseModel):
    """A message a role may send now, from its own rows
    (:func:`spall.history.enabled_by_keys`)."""

    model_config = ConfigDict(frozen=True)

    message: MessageDefinition
    sender_id: str | None = None
    receiver_id: str | None = None
    key_scope: dict[str, Any] = Field(default_factory=dict)
    in_values: dict[str, Any] = Field(default_factory=dict)
    out_parameters: list[str] = Field(default_factory=list)
    nil_parameters: list[str] = Field(default_factory=list)
    schema_: dict[str, Any] = Field(default_factory=dict, alias="schema")


# ---------------------------------------------------------------------------
# Selection from values (spall.history.select, as a role reports it)
# ---------------------------------------------------------------------------


class Unique(BaseModel):
    """Exactly one enabled message is satisfied by the candidate values:
    the one to submit, with the values it declares as ``out``."""

    model_config = ConfigDict(frozen=True)

    kind: Literal["unique"] = "unique"
    message: EnabledMessage
    out_values: dict[str, Any]


class Ambiguous(BaseModel):
    """Two or more enabled messages are satisfied: refused, all named."""

    model_config = ConfigDict(frozen=True)

    kind: Literal["ambiguous"] = "ambiguous"
    messages: list[EnabledMessage]


class Unmet(BaseModel):
    """Why one candidate message is not satisfied by the values."""

    model_config = ConfigDict(frozen=True)

    message: str
    missing: list[str] = Field(default_factory=list)
    """``out`` parameters the values do not supply."""
    nil_present: list[str] = Field(default_factory=list)
    """``nil`` parameters the values supply."""


class NoneEnabled(BaseModel):
    """No enabled message is satisfied: nothing to submit.  One entry per
    candidate (none at all when the role has no enabled message at the scope)."""

    model_config = ConfigDict(frozen=True)

    kind: Literal["none"] = "none"
    diagnostics: list[Unmet]


Selection = Annotated[Unique | Ambiguous | NoneEnabled, Field(discriminator="kind")]
"""A selection from values (:func:`spall.history.select`) with each
candidate as an :class:`EnabledMessage`."""
