"""The protocol model: a protocol, its roles, parameters, messages and types.

Each class is a frozen dataclass of the standard library.  A value is checked
when it is built: every field has the type it is declared with, with no
conversion (``1`` is not ``True``, ``"in"`` is not an adornment), and every
rule about a protocol is checked by :class:`Protocol`.  What breaks one is
refused with a ``ValueError`` that names it.  A list handed in is copied.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from enum import StrEnum
from functools import cached_property
from typing import Any, Literal, get_args


JsonType = Literal["string", "number", "integer", "boolean", "object", "array"]


def _is(value: Any, kind: type | tuple[type, ...], what: str, expected: str) -> None:
    """Refuse *value* unless it is exactly of *kind*; ``True`` and ``False``
    are never numbers."""
    kinds = kind if isinstance(kind, tuple) else (kind,)
    if not isinstance(value, kinds) or (isinstance(value, bool) and bool not in kinds):
        raise ValueError(f"{what}: {expected} is expected, not {value!r}")


def _list_of(value: Any, kind: type | tuple[type, ...], what: str, expected: str) -> list[Any]:
    """*value*, a list or a tuple whose items are each of *kind*, as a new
    list."""
    if not isinstance(value, (list, tuple)):
        raise ValueError(f"{what}: a list is expected, not {value!r}")
    for item in value:
        _is(item, kind, what, expected)
    return list(value)

# ---------------------------------------------------------------------------
# Parameter types (charter spec section 6)
# ---------------------------------------------------------------------------

ScalarName = Literal[
    "String", "Boolean", "Integer", "Decimal", "Float",
    "Date", "DateTime", "Duration", "URI", "UUID", "Bytes", "JSON",
]


SCALAR_NAMES: frozenset[str] = frozenset(get_args(ScalarName))


@dataclass(frozen=True)
class ScalarType:
    """A built-in scalar: ``String``, ``UUID``, ``Decimal`` and so on.

    A ``Decimal`` may declare its digits, ``Decimal(p, s)`` (record 0030):
    at most *precision* digits in all, at most *scale* of them after the
    point.  Both are absent otherwise, and absent from the canonical form, so
    a type without them has the form it had before they existed."""

    name: str
    precision: int | None = None
    scale: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or self.name not in SCALAR_NAMES:
            raise ValueError(f"a scalar type: {self.name!r} is not the name of a scalar")
        for what, digits in (("precision", self.precision), ("scale", self.scale)):
            if digits is not None:
                _is(digits, int, f"{self.name}, {what}", "a whole number")


def _is_type(value: Any, what: str) -> None:
    if not isinstance(value, _PARAM_TYPES):
        raise ValueError(f"{what}: a parameter type is expected, not {value!r}")


@dataclass(frozen=True)
class OptionalType:
    """``T?``: the value domain of ``T`` plus ``null`` (spec 6.3)."""

    inner: ParamType

    def __post_init__(self) -> None:
        _is_type(self.inner, "an optional type")


@dataclass(frozen=True)
class ListType:
    """``T[]``."""

    item: ParamType

    def __post_init__(self) -> None:
        _is_type(self.item, "a list type")


@dataclass(frozen=True)
class RecordField:
    name: str
    type: ParamType

    def __post_init__(self) -> None:
        _is(self.name, str, "a record field", "a name")
        _is_type(self.type, f"record field '{self.name}'")


@dataclass(frozen=True)
class RecordType:
    """``{ amount: Decimal; currency: String; }``."""

    fields: list[RecordField]

    def __post_init__(self) -> None:
        object.__setattr__(self, "fields", _list_of(self.fields, RecordField, "a record type", "a record field"))
        seen: list[str] = []
        for record_field in self.fields:
            if record_field.name in seen:
                raise ValueError(f"a record type: the field '{record_field.name}' is listed twice")
            seen.append(record_field.name)


@dataclass(frozen=True)
class RefType:
    """``Ref<K>``: a reference, a pointer to something that is not carried
    inline.  Its value is a URI, a string, of any scheme.

    ``of`` names what is addressed there: a kind the charter declares
    (``kind Reviewer;``), which the :class:`Protocol` lists in its ``kinds``.
    No kind is built in.  The engine checks that the value is a URI and
    compares it by equality; it never reads ``of``, never looks at the URI's
    scheme or path, and never follows it.  A caller that wants to pin what
    is addressed can put a hash in the URI, in its fragment for one.  A
    pointer about which nothing is said is the scalar ``URI``.
    """

    of: str

    def __post_init__(self) -> None:
        _is(self.of, str, "a reference type", "the name of a kind")


@dataclass(frozen=True)
class EnumType:
    """``"approve" | "reject"``: a closed set of string values, in declared
    order (spec 6.9).  The set is part of the protocol and of its identity."""

    values: list[str]

    def __post_init__(self) -> None:
        object.__setattr__(self, "values", _list_of(self.values, str, "an enumeration", "a string"))
        seen: list[str] = []
        for value in self.values:
            if value in seen:
                raise ValueError(f"an enumeration: the value {value!r} is listed twice")
            seen.append(value)


ParamType = ScalarType | OptionalType | ListType | RecordType | RefType | EnumType
_PARAM_TYPES = (ScalarType, OptionalType, ListType, RecordType, RefType, EnumType)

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


AGENT = "Agent"
"""The one built-in role type, and the top one: every role type is ``Agent``
or is declared to extend it, directly or through other declared types.  A
role declared ``Agent`` says nothing of who plays it; a declared type narrows
that.  Nothing in the rules reads a role's type: it is part of the protocol's
identity, and it is there for a system around the engine to route by."""


MetadataValue = bool | int | float | str
"""A value in a role type's body: what the charter can write there."""

_METADATA_KEY = re.compile(r"[A-Za-z][A-Za-z0-9_]*")


@dataclass(frozen=True)
class RoleTypeDefinition:
    """A role type the protocol declares (``roleType Human extends Agent``,
    where ``extends Agent`` may be left out).  It narrows the type it
    extends.

    *metadata* is the declaration's body, ``{ interactive: true; }``: what a
    caller may read to route by type.  It is not part of the protocol's
    identity (:func:`flint.model.identity.canonical_form` leaves it out) and it
    travels in the head of the protocol document
    (:func:`flint.document.protocol_document`).  Nothing in the rules, the
    verifier or the engine reads it."""

    name: str
    extends: str = AGENT
    metadata: dict[str, MetadataValue] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _is(self.name, str, "a role type", "a name")
        _is(self.extends, str, f"Role type '{self.name}'", "the name of the type it extends")
        if not isinstance(self.metadata, dict):
            raise ValueError(f"Role type '{self.name}': its entries are an object, not {self.metadata!r}")
        for key, value in self.metadata.items():
            if not isinstance(key, str) or not _METADATA_KEY.fullmatch(key):
                raise ValueError(f"Role type '{self.name}': the entry name {key!r} is not a name a charter can write")
            if not isinstance(value, (bool, int, float, str)):
                raise ValueError(
                    f"Role type '{self.name}': the entry '{key}' is {value!r}, not true, false, a number or a string"
                )
            if isinstance(value, float) and not math.isfinite(value):
                raise ValueError(f"Role type '{self.name}': the entry '{key}' is not a finite number")
        object.__setattr__(self, "metadata", dict(self.metadata))


class Designation(StrEnum):
    IN = "in"
    OUT = "out"
    NIL = "nil"


@dataclass(frozen=True)
class RoleDefinition:
    """Protocol-level role with its declared role type: ``Agent`` or the name
    of a type the protocol declares."""

    name: str
    type: str = AGENT

    def __post_init__(self) -> None:
        _is(self.name, str, "a role", "a name")
        _is(self.type, str, f"Role '{self.name}'", "the name of a role type")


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


BUILTIN_ANNOTATIONS: frozenset[str] = frozenset({"key", "fresh", "external", "role", "private", "nilable", "personal"})
"""The annotations the language defines.  Any other name a binding carries is
one the charter declares (``annotation retention;``), passed through as data
and read by nothing in the core."""

ANNOTATION_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
"""An annotation's name: an identifier, as the charter grammar reads one."""


def personal_refusal(personal: bool, key: bool) -> str | None:
    """Why ``@personal`` is refused on a parameter, if it is: a key is in
    the clear in every state, every message template and every transaction,
    and can never be withheld or erased, so personal data is never a key.
    The one wording for the compiler and every loader."""
    if personal and key:
        return "a key is read by every step and can never be withheld, so it cannot be @personal"
    return None


def annotation_refusal(name: Any, argument: Any) -> str | None:
    """Why a passed-through annotation is refused, if it is: its name is an
    identifier and none of the built-in ones, and its argument, when it has
    one, is a JSON value.  ``None`` stands for no argument."""
    if not isinstance(name, str) or not ANNOTATION_NAME.fullmatch(name):
        return f"an annotation's name is an identifier, not {name!r}"
    if name in BUILTIN_ANNOTATIONS:
        return f"'@{name}' is a built-in annotation, not one to pass through"
    if argument is not None and not is_json_value(argument):
        return f"the argument of '@{name}' is a JSON value"
    return None


def is_json_value(value: Any) -> bool:
    """Whether *value* is a JSON value: ``null``, ``true`` or ``false``, a
    string, a finite number, an array of JSON values, or an object whose
    member names are strings and whose members are JSON values."""
    if value is None or isinstance(value, (bool, str)):
        return True
    if isinstance(value, int):
        return True
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, list):
        return all(is_json_value(v) for v in value)
    if isinstance(value, dict):
        return all(isinstance(k, str) and is_json_value(v) for k, v in value.items())
    return False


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


@dataclass(frozen=True)
class ParameterDefinition:
    """Protocol-level parameter definition.

    ``is_`` is ``in`` for an ``@external`` parameter and ``out`` otherwise.
    ``datatype`` is the declared type (spec section 6).
    """

    name: str
    is_: Designation
    key: bool = False
    datatype: ParamType = STRING_TYPE
    role: str | None = None
    private: bool = False
    """A *private* parameter (BSPL): bound, carried and known like any other,
    but not part of the protocol's public interface, so completion
    (:func:`flint.verifier.history.is_done`) does not wait for it.  A key is
    always public."""
    nilable: bool = False
    """A *nilable* parameter (spec 0.4 R-9.11-1, record 0016): public and
    not a key, and a complete enactment may leave it unbound.  It changes
    nothing but completion.  Never a key, private or ``@external``."""
    personal: bool = False
    """A *personal* parameter (``@personal``, Flint, 2026-11-25): its values
    are personal data.  Its one effect in the core is that it is never a
    key; it is part of the protocol's identity.  What a driver, a capsule
    layer or a mapper does with the mark is theirs."""
    annotations: dict[str, Any] = field(default_factory=dict)
    """The annotations the charter declares and this parameter carries, each
    by name with its JSON argument, ``None`` for one written without.  Passed
    through as data: read by nothing in the core, and not part of the
    protocol's identity (they travel in the head of its document)."""

    def __post_init__(self) -> None:
        _is(self.name, str, "a parameter", "a name")
        where = f"parameter '{self.name}'"
        _is(self.is_, Designation, where, "in or out")
        if self.is_ is Designation.NIL:
            # nil is an adornment of a parameter in a message; a parameter of a
            # protocol is given from outside (in) or produced by a message (out)
            raise ValueError(f"{where}: a parameter of a protocol is in or out, not nil")
        _is(self.key, bool, f"{where}, key", "true or false")
        _is(self.private, bool, f"{where}, private", "true or false")
        _is(self.nilable, bool, f"{where}, nilable", "true or false")
        _is(self.personal, bool, f"{where}, personal", "true or false")
        _is(self.annotations, dict, f"{where}, annotations", "an object of annotations by name")
        object.__setattr__(self, "annotations", dict(self.annotations))    # copied, as every list handed in is
        for annotation, argument in self.annotations.items():
            reason = annotation_refusal(annotation, argument)
            if reason is not None:
                raise ValueError(f"parameter '{self.name}': {reason}")
        reason = personal_refusal(self.personal, self.key)
        if reason is not None:
            raise ValueError(f"parameter '{self.name}': {reason}")
        _is_type(self.datatype, where)
        if self.role is not None:
            _is(self.role, str, f"{where}, role", "the name of a role")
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


@dataclass(frozen=True)
class MessageParameter:
    """Parameter reference within a message, carrying only its designation."""

    name: str
    is_: Designation

    def __post_init__(self) -> None:
        _is(self.name, str, "a message's parameter", "a name")
        _is(self.is_, Designation, f"a message's parameter '{self.name}'", "in, out or nil")


@dataclass(frozen=True)
class MessageDefinition:
    """A message in the protocol."""

    name: str
    sender: str
    receiver: str
    parameters: list[MessageParameter]
    instruction: str = ""

    def __post_init__(self) -> None:
        _is(self.name, str, "a message", "a name")
        where = f"Message '{self.name}'"
        _is(self.sender, str, f"{where}, sender", "the name of a role")
        _is(self.receiver, str, f"{where}, receiver", "the name of a role")
        _is(self.instruction, str, f"{where}, instruction", "a string")
        object.__setattr__(self, "parameters", _list_of(self.parameters, MessageParameter, where, "a parameter"))
        if self.sender == self.receiver:
            raise ValueError(
                f"Message '{self.name}': sender and receiver must differ"
            )


@dataclass(frozen=True)
class Protocol:
    """Top-level BSPL protocol definition.  Every rule about a protocol is
    the model's, whatever form it was written in (record 0026)."""

    name: str
    roles: list[RoleDefinition]
    parameters: list[ParameterDefinition]
    messages: list[MessageDefinition]
    kinds: list[str] = field(default_factory=list)
    """The declared kinds the protocol's references name (``kind Reviewer;``
    in charter): nominal, without structure, and part of the protocol's
    identity.  None is built in."""
    role_types: list[RoleTypeDefinition] = field(default_factory=list)
    """The role types the protocol declares (``roleType Human;`` in charter):
    each with the type it extends, and part of the protocol's identity.
    ``Agent`` is built in and is not listed."""

    @cached_property
    def content_hash(self) -> str:
        """The protocol's content hash (:func:`flint.model.identity.content_hash`),
        worked out once: the name by which a state, a message template and a
        transaction say which protocol they are of.  It is the hash in the
        head of the protocol's document, which the loader checks against the
        body."""
        from flint.model.identity import content_hash

        return content_hash(self)

    def role_type_chain(self, name: str) -> list[str]:
        """``[name, the type it extends, ..., "Agent"]`` for a role type of
        this protocol."""
        extends = {t.name: t.extends for t in self.role_types}
        chain = [name]
        while chain[-1] != AGENT:
            chain.append(extends[chain[-1]])
        return chain

    def __post_init__(self) -> None:
        _is(self.name, str, "a protocol", "a name")
        where = f"Protocol '{self.name}'"
        for name, kind, expected in (
            ("roles", RoleDefinition, "a role"),
            ("parameters", ParameterDefinition, "a parameter"),
            ("messages", MessageDefinition, "a message"),
            ("kinds", str, "the name of a kind"),
            ("role_types", RoleTypeDefinition, "a role type"),
        ):
            object.__setattr__(self, name, _list_of(getattr(self, name), kind, f"{where}, {name}", expected))
        self._check_rules()

    def _check_rules(self) -> None:
        # Role types: Agent is built in; every other is declared once, and
        # extends Agent or a declared type, with no type extending itself.
        extends: dict[str, str] = {}
        for t in self.role_types:
            if t.name == AGENT:
                raise ValueError(f"Role type '{AGENT}' is built in and cannot be declared")
            if t.name in extends:
                raise ValueError(f"Role type '{t.name}' is declared twice")
            extends[t.name] = t.extends
        for name, base in extends.items():
            seen = {name}
            while base != AGENT:
                if base not in extends:
                    raise ValueError(f"Role type '{name}' extends '{base}', which is neither '{AGENT}' nor declared")
                if base in seen:
                    raise ValueError(f"Role type '{name}' extends itself")
                seen.add(base)
                base = extends[base]
        for r in self.roles:
            if r.type != AGENT and r.type not in extends:
                raise ValueError(f"Role '{r.name}': the role type '{r.type}' is neither '{AGENT}' nor declared")

        declared: set[str] = set()
        for k in self.kinds:
            if k in declared:
                raise ValueError(f"Kind '{k}' is listed twice")
            declared.add(k)
        for p in self.parameters:
            for r in ref_types(p.datatype):
                if r.of not in declared:
                    raise ValueError(f"Parameter '{p.name}': Ref<{r.of}> names a kind the protocol does not declare")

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

        # Two or more roles and one or more messages (BSPL L1).
        if len(self.roles) < 2:
            raise ValueError(f"Protocol '{self.name}' must have two or more roles")
        if not self.messages:
            raise ValueError(f"Protocol '{self.name}' must have one or more messages")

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

        # A parameter that is not @external is adorned out by at least one
        # message (BSPL section 3.3: "a parameter that is adorned out in the
        # declaration must be out in at least one reference").  Without one
        # it never has a value.
        produced = {mp.name for msg in self.messages for mp in msg.parameters if mp.is_ is Designation.OUT}
        for p in self.parameters:
            if p.is_ is not Designation.IN and p.name not in produced:
                raise ValueError(
                    f"Parameter '{p.name}' is not @external and no message adorns it out, so it can never have a value"
                )

        for p in self.parameters:
            if p.role is not None and p.role not in role_names:
                raise ValueError(
                    f"Parameter '{p.name}': role '{p.role}' not in roles"
                )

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
