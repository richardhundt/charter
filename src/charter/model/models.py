"""Protocol component models: roles, role types, parameters, messages, and parameter types.

Whole-protocol assembly and cross-component validation live in
:mod:`charter.model.protocol`, which builds on this module.

Construction and invariants
    Every model class validates its arguments in ``__init__`` (with strict
    runtime type checks and no implicit coercion—e.g. ``1`` is not ``True``),
    copies input sequences, sorts order-independent lists, and raises
    :class:`RuleBroken` on any violation so invalid instances cannot exist.
    Model objects are treated as immutable value objects (enforced by
    ``tests/wire/test_constructors.py``) and are not hashable.

Canonical body serialization
    Each class implements ``from_body`` (deserializing untrusted JSON with
    strict kind checks before delegating to ``__init__``) and ``to_body``
    (emitting the canonical JSON structure typed in :mod:`charter.model.body`).

Canonical ordering
    Declaration order is discarded on construction: roles, parameters,
    messages, role types, kinds, and struct fields are sorted by UTF-16 code
    units (:mod:`charter.model.names`). Message parameters are grouped ``in``,
    then ``out``, then ``nil``, each sorted by name. Enum values are the sole
    exception and retain their declared order.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from charter.model.body import (
    EnumBody,
    FieldBody,
    ListBody,
    MessageBody,
    OptionalBody,
    ParameterBody,
    RefBody,
    RoleBody,
    RoleTypeBody,
    ScalarBody,
    StructBody,
    TypeBody,
)
from charter.model.names import first_name, sorted_by_name
from charter.model.values import double_of, is_number, kind_of


# Specification section 7 protocol-document rules. Shared JSON decoders accept
# the governing rule ID as an argument so each error reports the exact rule
# violated (e.g. DOC-8 for roles vs. DOC-9 for types). DOC-12 defines the
# content hash and is not a validation failure code.
DOC_1 = "DOC-1"
"""Document text must be valid JSON."""
DOC_2 = "DOC-2"
"""JSON objects must not contain duplicate keys."""
DOC_3 = "DOC-3"
"""JSON numbers must be representable as finite IEEE 754 doubles."""
DOC_4 = "DOC-4"
"""JSON strings must not contain lone UTF-16 surrogates."""
DOC_5 = "DOC-5"
"""JSON nesting depth must not exceed 64."""
DOC_6 = "DOC-6"
"""Document root must be an object with ``head`` and ``body``."""
DOC_7 = "DOC-7"
"""Protocol body must have valid top-level members and form identifier."""
DOC_8 = "DOC-8"
"""Role, role type, parameter, and message objects must have valid members."""
DOC_9 = "DOC-9"
"""Parameter type objects must have valid members and types."""
DOC_10 = "DOC-10"
"""Canonical body lists must be sorted in canonical name order."""
DOC_11 = "DOC-11"
"""Canonical body must omit false flags and empty optional lists."""
DOC_13 = "DOC-13"
"""Document head must have valid members and a matching protocol hash."""
DOC_14 = "DOC-14"
"""Head ``roleTypes`` metadata entries must be well-formed."""
DOC_15 = "DOC-15"
"""Head message ``instructions`` entries must be well-formed."""
DOC_16 = "DOC-16"
"""Head ``annotations`` entries must be well-formed."""
DOC_17 = "DOC-17"
"""Head ``verdicts`` list must be well-formed and refer to the body (see ``VER-1``–``VER-5`` in :mod:`charter.protocol.verdict`)."""

DOCUMENT_RULES = (
    DOC_1, DOC_2, DOC_3, DOC_4, DOC_5, DOC_6, DOC_7, DOC_8, DOC_9, DOC_10, DOC_11,
    DOC_13, DOC_14, DOC_15, DOC_16, DOC_17,
)
"""All document-schema rule IDs reportable by protocol document loaders."""


class SubjectKind(StrEnum):
    """Protocol component categories attachable to a :class:`RuleBroken` diagnostic."""

    ROLE = "role"
    ROLE_TYPE = "role type"
    PARAMETER = "parameter"
    MESSAGE = "message"


class Subject:
    """Identifies the specific role, role type, parameter, or message at fault in a refusal."""

    kind: SubjectKind
    name: str

    def __init__(self, kind: SubjectKind, name: str) -> None:
        self.kind = kind
        self.name = name


class RuleBroken(ValueError):
    """Raised when a protocol or protocol document violates a specification rule.

    Validation stops at the first violation encountered. Only ``rules`` is part
    of the normative comparison output; the exception message and ``subject``
    are diagnostic aids (for example, mapping failures back to source lines).

    Attributes:
        rules: Single-element list containing the violated specification rule ID.
        subject: Specific protocol component at fault, or ``None`` for
            whole-protocol or document-envelope violations.
    """

    rules: list[str]
    subject: Subject | None

    def __init__(self, rule: str, sentence: str, subject: Subject | None = None) -> None:
        super().__init__(sentence)
        self.rules = [rule]
        self.subject = subject


def _is(value: Any, kind: type | tuple[type, ...], what: str, expected: str, rule: str) -> None:
    """Raise :class:`RuleBroken` with ``rule`` unless ``value`` matches ``kind`` (excluding ``bool`` from numeric types)."""
    kinds = kind if isinstance(kind, tuple) else (kind,)
    if not isinstance(value, kinds) or (isinstance(value, bool) and bool not in kinds):
        raise RuleBroken(rule, f"{what}: {expected} is expected, not {value!r}")


_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
_DIGITS = "0123456789"

PART_FORM = "a letter, then letters, digits and '_'"
"""Diagnostic description of a single identifier segment."""
NAME_FORM = "one or more parts joined by '.', each " + PART_FORM
"""Diagnostic description of a full dotted protocol identifier."""


def is_part(value: Any) -> bool:
    """Return whether ``value`` is an ASCII identifier segment matching ``[A-Za-z][A-Za-z0-9_]*``."""
    if not isinstance(value, str) or len(value) == 0:
        return False
    if value[0] not in _LETTERS:
        return False
    for character in value[1:]:
        if character not in _LETTERS and character not in _DIGITS and character != "_":
            return False
    return True


def is_name(value: Any) -> bool:
    """Return whether ``value`` is a valid protocol identifier (``PRO-4``).

    Matches one or more dot-separated segments (:func:`is_part`), supporting
    both unqualified authored names (``Decision``) and composition-prefixed
    names (``review.Decision``).
    """
    if not isinstance(value, str):
        return False
    for part in value.split("."):
        if not is_part(part):
            return False
    return True


def check_name(value: Any, what: str) -> None:
    """Raise :class:`RuleBroken` (``PRO-4``) if ``value`` is not a valid protocol name."""
    _is(value, str, what, "a name", "PRO-4")
    if not is_name(value):
        raise RuleBroken("PRO-4", f"{what}: the name {value!r} is not {NAME_FORM}")


def list_of(value: Any, kind: type | tuple[type, ...], what: str, expected: str, rule: str) -> list[Any]:
    """Validate that ``value`` is a list/tuple of ``kind`` elements and return a fresh list."""
    if not isinstance(value, (list, tuple)):
        raise RuleBroken(rule, f"{what}: a list is expected, not {value!r}")
    for item in value:
        _is(item, kind, what, expected, rule)
    return list(value)


# ---------------------------------------------------------------------------
# Strict JSON-body decoders (specification section 7)
# ---------------------------------------------------------------------------
# Each helper asserts the expected JSON kind for an untrusted value and raises
# RuleBroken(rule, ...) on mismatch using JSON kind terminology in diagnostics.


def read_object(value: object, what: str, rule: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise RuleBroken(rule, f"{what}: an object is expected, not {kind_of(value)}")
    return value


def read_list(value: object, what: str, rule: str) -> list[Any]:
    if not isinstance(value, list):
        raise RuleBroken(rule, f"{what}: a list is expected, not {kind_of(value)}")
    return value


def read_string(value: object, what: str, rule: str) -> str:
    if not isinstance(value, str):
        raise RuleBroken(rule, f"{what}: a string is expected, not {kind_of(value)}")
    return value


def read_boolean(value: object, what: str, rule: str) -> bool:
    if not isinstance(value, bool):
        raise RuleBroken(rule, f"{what}: true or false is expected, not {kind_of(value)}")
    return value


def read_whole_number(value: object, what: str, rule: str) -> int:
    """Decode an integral JSON number (including e.g. ``12.0``) as a Python ``int``."""
    if not is_number(value):
        raise RuleBroken(rule, f"{what}: a whole number is expected, not {kind_of(value)}")
    double = double_of(value)
    if double is None or not double.is_integer():
        raise RuleBroken(rule, f"{what}: a whole number is expected, and this number is not one")
    return int(double)


def read_members(value: object, what: str, rule: str, required: Collection[str], optional: Collection[str] = ()) -> Mapping[str, Any]:
    """Validate that ``value`` is a JSON object with all ``required`` keys and only ``required | optional`` keys.

    When multiple keys are missing or unexpected, reports the first in canonical
    name order. Does not inspect member values (including ``null``), which are
    validated by per-field decoders.
    """
    members = read_object(value, what, rule)
    missing = first_name(name for name in required if name not in members)
    if missing is not None:
        raise RuleBroken(rule, f"{what}: the member '{missing}' is missing")
    unknown = first_name(name for name in members if name not in required and name not in optional)
    if unknown is not None:
        raise RuleBroken(rule, f"{what}: the member '{unknown}' is not one a protocol document has")
    return members

# ---------------------------------------------------------------------------
# Parameter types (specification section 6)
# ---------------------------------------------------------------------------

class Scalar(StrEnum):
    """Built-in scalar parameter types; values match charter and canonical body names."""

    STRING = "String"
    BOOLEAN = "Boolean"
    INTEGER = "Integer"
    DECIMAL = "Decimal"
    FLOAT = "Float"
    DATE = "Date"
    DATETIME = "DateTime"
    DURATION = "Duration"
    URI = "URI"
    UUID = "UUID"
    BYTES = "Bytes"
    JSON = "JSON"


SCALAR_NAMES: frozenset[str] = frozenset(scalar.value for scalar in Scalar)
"""Set of valid built-in scalar type names."""


DIGITS_ARGUMENTS = "Decimal(p, s) takes two whole numbers, its precision p and its scale s"
"""Diagnostic message for invalid ``Decimal(p, s)`` precision/scale arguments."""


@dataclass(init=False)
class ScalarType:
    """Built-in scalar type, with optional ``(precision, scale)`` for ``Decimal``.

    Only ``Scalar.DECIMAL`` permits ``precision`` and ``scale``, and both must
    be specified together (``TYP-2``); both are omitted from the canonical body
    when ``None``.
    """

    name: Scalar
    precision: int | None
    scale: int | None

    def __init__(self, name: Scalar, precision: int | None = None, scale: int | None = None) -> None:
        _is(name, Scalar, "a scalar type", "one of the scalars", DOC_9)
        if precision is not None:
            _is(precision, int, f"{name.value}, precision", "a whole number", DOC_9)
        if scale is not None:
            _is(scale, int, f"{name.value}, scale", "a whole number", DOC_9)
        self._check_typ_2(name, precision, scale)
        self.name = name
        self.precision = precision
        self.scale = scale

    @staticmethod
    def _check_typ_1(name: str) -> None:
        """Enforce TYP-1: scalar name must be one of the twelve built-in scalars."""
        if name not in SCALAR_NAMES:
            raise RuleBroken("TYP-1", f"a scalar type: {name!r} is not the name of a scalar")

    @staticmethod
    def _check_typ_2(name: Scalar, precision: int | None, scale: int | None) -> None:
        """Enforce TYP-2: only ``Decimal`` accepts precision/scale; both or neither; ``1 <= precision <= 38`` and ``0 <= scale <= precision``."""
        if name is not Scalar.DECIMAL and (precision is not None or scale is not None):
            raise RuleBroken("TYP-2", f"{name.value} declares no digits; a Decimal does")
        if precision is None and scale is None:
            return
        if precision is None or scale is None:
            raise RuleBroken("TYP-2", DIGITS_ARGUMENTS)
        if precision < 1:
            raise RuleBroken("TYP-2", f"Decimal({precision}, {scale}): the precision is at least 1")
        if precision > 38:
            raise RuleBroken("TYP-2", f"Decimal({precision}, {scale}): the precision is at most 38")
        if not 0 <= scale <= precision:
            raise RuleBroken("TYP-2", f"Decimal({precision}, {scale}): the scale is from 0 to the precision")

    @classmethod
    def from_body(cls, described: Mapping[str, Any]) -> ScalarType:
        members = read_members(described, "a type 'scalar'", DOC_9, required=("type", "name"), optional=("precision", "scale"))
        name = read_string(members["name"], "a scalar type, name", DOC_9)
        cls._check_typ_1(name)
        precision = None
        if "precision" in members:
            precision = read_whole_number(members["precision"], f"{name}, precision", DOC_9)
        scale = None
        if "scale" in members:
            scale = read_whole_number(members["scale"], f"{name}, scale", DOC_9)
        return cls(name=Scalar(name), precision=precision, scale=scale)

    def to_body(self) -> ScalarBody:
        body: ScalarBody = {"type": "scalar", "name": self.name.value}
        # Omit precision and scale unless explicitly declared.
        if self.precision is not None:
            body["precision"] = self.precision
        if self.scale is not None:
            body["scale"] = self.scale
        return body


def _is_type(value: Any, what: str, rule: str) -> None:
    if not isinstance(value, _PARAM_TYPES):
        raise RuleBroken(rule, f"{what}: a parameter type is expected, not {value!r}")


@dataclass(init=False)
class OptionalType:
    """Nullable type ``T?`` permitting values of ``inner`` or ``null``."""

    inner: ParamType

    def __init__(self, inner: ParamType) -> None:
        _is_type(inner, "an optional type", DOC_9)
        self.inner = inner

    @classmethod
    def from_body(cls, described: Mapping[str, Any]) -> OptionalType:
        members = read_members(described, "a type 'optional'", DOC_9, required=("type", "inner"))
        return cls(inner=type_from_body(members["inner"]))

    def to_body(self) -> OptionalBody:
        return {"type": "optional", "inner": self.inner.to_body()}


@dataclass(init=False)
class ListType:
    """Homogeneous list type ``T[]``."""

    item: ParamType

    def __init__(self, item: ParamType) -> None:
        _is_type(item, "a list type", DOC_9)
        self.item = item

    @classmethod
    def from_body(cls, described: Mapping[str, Any]) -> ListType:
        members = read_members(described, "a type 'list'", DOC_9, required=("type", "item"))
        return cls(item=type_from_body(members["item"]))

    def to_body(self) -> ListBody:
        return {"type": "list", "item": self.item.to_body()}


@dataclass(init=False)
class StructField:
    """Named, typed field within a :class:`StructType`."""

    name: str
    type: ParamType

    def __init__(self, name: str, type: ParamType) -> None:
        check_name(name, "a field of a struct")
        _is_type(type, f"the field '{name}' of a struct", DOC_9)
        self.name = name
        self.type = type

    @classmethod
    def from_body(cls, entry: object) -> StructField:
        members = read_members(entry, "a field of a struct", DOC_9, required=("name", "type"))
        return cls(name=read_string(members["name"], "a field of a struct, name", DOC_9), type=type_from_body(members["type"]))

    def to_body(self) -> FieldBody:
        return {"name": self.name, "type": self.type.to_body()}


@dataclass(init=False)
class StructType:
    """Record/struct type with canonically sorted unique fields."""

    fields: list[StructField]

    def __init__(self, fields: Sequence[StructField]) -> None:
        given = list_of(fields, StructField, "a struct type", "a field of a struct", DOC_9)
        self._check_typ_3(given)
        self.fields = sorted_by_name(given)

    @staticmethod
    def _check_typ_3(fields: list[StructField]) -> None:
        """Enforce TYP-3: struct field names must be unique."""
        seen: list[str] = []
        for struct_field in fields:
            if struct_field.name in seen:
                raise RuleBroken("TYP-3", f"a struct type: the field '{struct_field.name}' is listed twice")
            seen.append(struct_field.name)

    @classmethod
    def from_body(cls, described: Mapping[str, Any]) -> StructType:
        members = read_members(described, "a type 'struct'", DOC_9, required=("type", "fields"))
        fields: list[StructField] = []
        for entry in read_list(members["fields"], "a struct's fields", DOC_9):
            fields.append(StructField.from_body(entry))
        return cls(fields=fields)

    def to_body(self) -> StructBody:
        return {"type": "struct", "fields": [struct_field.to_body() for struct_field in self.fields]}


@dataclass(init=False)
class RefType:
    """Typed external reference ``Ref<K>``, represented at runtime as a URI string.

    ``of`` names a protocol-declared kind listed in ``Protocol.kinds`` (no kinds
    are built in). The engine validates URI syntax and compares values by
    equality without interpreting ``of``, the URI scheme, or resolving targets;
    untyped pointers use ``Scalar.URI``.
    """

    of: str

    def __init__(self, of: str) -> None:
        _is(of, str, "a reference type", "the name of a kind", DOC_9)
        self.of = of

    @classmethod
    def from_body(cls, described: Mapping[str, Any]) -> RefType:
        members = read_members(described, "a type 'ref'", DOC_9, required=("type", "of"))
        return cls(of=read_string(members["of"], "a reference type, of", DOC_9))

    def to_body(self) -> RefBody:
        return {"type": "ref", "of": self.of}


EMPTY_ENUMERATION = "an enumeration has at least one value"
"""Diagnostic message for an empty enumeration type."""


@dataclass(init=False)
class EnumType:
    """Closed enumeration of one or more distinct strings in declared order."""

    values: list[str]

    def __init__(self, values: Sequence[str]) -> None:
        given = list_of(values, str, "an enumeration", "a string", DOC_9)
        self._check_typ_4(given)
        self.values = given

    @staticmethod
    def _check_typ_4(values: list[str]) -> None:
        """Enforce TYP-4: enumeration must be non-empty and contain no duplicate values."""
        if len(values) == 0:
            raise RuleBroken("TYP-4", EMPTY_ENUMERATION)
        seen: list[str] = []
        for value in values:
            if value in seen:
                raise RuleBroken("TYP-4", f"an enumeration: the value {value!r} is listed twice")
            seen.append(value)

    @classmethod
    def from_body(cls, described: Mapping[str, Any]) -> EnumType:
        members = read_members(described, "a type 'enum'", DOC_9, required=("type", "values"))
        values: list[str] = []
        for entry in read_list(members["values"], "an enumeration's values", DOC_9):
            values.append(read_string(entry, "a value of an enumeration", DOC_9))
        return cls(values=values)

    def to_body(self) -> EnumBody:
        return {"type": "enum", "values": list(self.values)}


ParamType = ScalarType | OptionalType | ListType | StructType | RefType | EnumType
_PARAM_TYPES = (ScalarType, OptionalType, ListType, StructType, RefType, EnumType)

STRING_TYPE = ScalarType(Scalar.STRING)


def type_from_body(value: object) -> ParamType:
    """Deserialize a :class:`ParamType` from its canonical JSON body dict, dispatching on ``type``."""
    described = read_object(value, "a type", DOC_9)
    if "type" not in described:
        raise RuleBroken(DOC_9, "a type: the member 'type' is missing")
    match read_string(described["type"], "a type, 'type'", DOC_9):
        case "scalar":
            return ScalarType.from_body(described)
        case "optional":
            return OptionalType.from_body(described)
        case "list":
            return ListType.from_body(described)
        case "struct":
            return StructType.from_body(described)
        case "ref":
            return RefType.from_body(described)
        case "enum":
            return EnumType.from_body(described)
        case unknown:
            raise RuleBroken(DOC_9, f"a type: the 'type' '{unknown}' is not one a type has")


def ref_types(t: ParamType) -> list[RefType]:
    """Collect all nested :class:`RefType` nodes inside ``t`` in traversal order."""
    match t:
        case RefType():
            return [t]
        case OptionalType(inner=inner):
            return ref_types(inner)
        case ListType(item=item):
            return ref_types(item)
        case StructType(fields=fields):
            found: list[RefType] = []
            for struct_field in fields:
                found.extend(ref_types(struct_field.type))
            return found
        case ScalarType() | EnumType():
            return []
        case _:
            raise TypeError(f"{t!r} is not a parameter type")


AGENT = "Agent"
"""Built-in root role type extended (directly or transitively) by all declared role types.

Role types are part of protocol identity for external routing and are ignored by
execution rules.
"""


@dataclass(init=False)
class RoleTypeDefinition:
    """Protocol-declared role type narrowing ``extends``.

    Role type body attributes (e.g. ``interactive: true``) are excluded from
    protocol identity and stored in the document header (:mod:`charter.protocol`).
    """

    name: str
    extends: str

    def __init__(self, name: str, extends: str = AGENT) -> None:
        check_name(name, "a role type")
        _is(extends, str, f"Role type '{name}'", "the name of the type it extends", DOC_8)
        self.name = name
        self.extends = extends

    @classmethod
    def from_body(cls, entry: object) -> RoleTypeDefinition:
        members = read_members(entry, "a role type", DOC_8, required=("name", "extends"))
        name = read_string(members["name"], "a role type, name", DOC_8)
        return cls(name=name, extends=read_string(members["extends"], f"role type '{name}', extends", DOC_8))

    def to_body(self) -> RoleTypeBody:
        return {"name": self.name, "extends": self.extends}


class Adornment(StrEnum):
    """Parameter adornment in a message: ``in`` (read), ``out`` (produced), or ``nil`` (must be unknown) (``MSG-3``)."""

    IN = "in"
    OUT = "out"
    NIL = "nil"

    @classmethod
    def from_body(cls, value: object, where: str) -> Adornment:
        written = read_string(value, f"{where}, 'is'", DOC_8)
        if written not in ("in", "out", "nil"):
            raise RuleBroken(DOC_8, f"{where}: 'is' is '{written}', not in, out or nil")
        return cls(written)


@dataclass(init=False)
class RoleDefinition:
    """Protocol role declaration with its role type (``Agent`` or a declared role type)."""

    name: str
    type: str

    def __init__(self, name: str, type: str = AGENT) -> None:
        check_name(name, "a role")
        _is(type, str, f"Role '{name}'", "the name of a role type", DOC_8)
        self.name = name
        self.type = type

    @classmethod
    def from_body(cls, entry: object) -> RoleDefinition:
        members = read_members(entry, "a role", DOC_8, required=("name", "type"))
        name = read_string(members["name"], "a role, name", DOC_8)
        return cls(name=name, type=read_string(members["type"], f"role '{name}', type", DOC_8))

    def to_body(self) -> RoleBody:
        return {"name": self.name, "type": self.type}


BUILTIN_ANNOTATIONS: frozenset[str] = frozenset({"key", "external", "role", "private", "nilable", "personal"})
"""Reserved built-in parameter modifier names; pass-through charter annotations live in the document head."""


def is_json_value(value: Any) -> bool:
    """Return whether ``value`` is a valid JSON value (with finite IEEE 754 doubles and string dict keys)."""
    if value is None or isinstance(value, (bool, str)):
        return True
    if is_number(value):
        return double_of(value) is not None
    if isinstance(value, list):
        return all(is_json_value(v) for v in value)
    if isinstance(value, dict):
        return all(isinstance(k, str) and is_json_value(v) for k, v in value.items())
    return False


@dataclass(init=False)
class ParameterDefinition:
    """Protocol parameter declaration with its type and modifiers.

    Attributes:
        name: Parameter name.
        type: Declared :class:`ParamType`.
        key: Whether this parameter is a protocol key.
        external: Whether bound externally in the record seed before any message
            (serialized as ``"is": "in"``, versus ``"is": "out"`` for produced
            parameters, matching BSPL).
        role: Optional owning participant role name.
        private: Whether excluded from the protocol's public completion interface
            (BSPL); keys cannot be private (``PAR-2``).
        nilable: Whether allowed to remain unbound at enactment completion;
            cannot combine with ``key``, ``private``, or ``external``
            (``PAR-3``, ``PAR-6``).
        personal: Marks personal data as part of protocol identity; cannot be
            combined with ``key`` (``PAR-5``).
    """

    name: str
    type: ParamType
    key: bool
    external: bool
    role: str | None
    private: bool
    nilable: bool
    personal: bool

    def __init__(
        self,
        name: str,
        type: ParamType = STRING_TYPE,
        key: bool = False,
        external: bool = False,
        role: str | None = None,
        private: bool = False,
        nilable: bool = False,
        personal: bool = False,
    ) -> None:
        check_name(name, "a parameter")
        where = f"parameter '{name}'"
        _is(external, bool, f"{where}, external", "true or false", DOC_8)
        _is(key, bool, f"{where}, key", "true or false", DOC_8)
        _is(private, bool, f"{where}, private", "true or false", DOC_8)
        _is(nilable, bool, f"{where}, nilable", "true or false", DOC_8)
        _is(personal, bool, f"{where}, personal", "true or false", DOC_8)
        _is_type(type, where, DOC_8)
        if role is not None:
            _is(role, str, f"{where}, role", "the name of a role", DOC_8)
        # Enforce single-parameter rules (specification section 5) in spec order.
        self._check_par_2(name, key, private)
        self._check_par_3(name, key, nilable)
        self._check_par_4(name, key, type)
        self._check_par_5(name, key, personal)
        self._check_par_6(name, nilable, private, external)
        self.name = name
        self.type = type
        self.key = key
        self.external = external
        self.role = role
        self.private = private
        self.nilable = nilable
        self.personal = personal

    @staticmethod
    def _check_par_2(name: str, key: bool, private: bool) -> None:
        """Enforce PAR-2: a key cannot be private [BSPL section 3.4.3]."""
        if key and private:
            raise RuleBroken("PAR-2", f"parameter '{name}': a key is public and cannot be private", Subject(SubjectKind.PARAMETER, name))

    @staticmethod
    def _check_par_3(name: str, key: bool, nilable: bool) -> None:
        """Enforce PAR-3: a key cannot be nilable [BSPL L1]."""
        if key and nilable:
            raise RuleBroken("PAR-3", f"parameter '{name}': a key is required and cannot be nilable", Subject(SubjectKind.PARAMETER, name))

    @staticmethod
    def _check_par_4(name: str, key: bool, type: ParamType) -> None:
        """Enforce PAR-4: a key cannot have an optional type (``null`` cannot identify an enactment)."""
        if key and isinstance(type, OptionalType):
            raise RuleBroken("PAR-4", f"parameter '{name}': a key cannot have an optional type", Subject(SubjectKind.PARAMETER, name))

    @staticmethod
    def _check_par_5(name: str, key: bool, personal: bool) -> None:
        """Enforce PAR-5: a key cannot be personal (keys appear in cleartext in every record and cannot be erased)."""
        if key and personal:
            raise RuleBroken(
                "PAR-5",
                f"parameter '{name}': a key is read by every step and can never be withheld, so it cannot be personal",
                Subject(SubjectKind.PARAMETER, name),
            )

    @staticmethod
    def _check_par_6(name: str, nilable: bool, private: bool, external: bool) -> None:
        """Enforce PAR-6: a nilable parameter cannot be private or external."""
        if nilable and private:
            raise RuleBroken(
                "PAR-6", f"parameter '{name}': a private parameter is never required and cannot be nilable", Subject(SubjectKind.PARAMETER, name),
            )
        if nilable and external:
            raise RuleBroken(
                "PAR-6",
                f"parameter '{name}': an external parameter is bound from the start and cannot be nilable",
                Subject(SubjectKind.PARAMETER, name),
            )

    @classmethod
    def from_body(cls, entry: object) -> ParameterDefinition:
        members = read_members(
            entry, "a parameter", DOC_8, required=("name", "is", "key", "type"), optional=("role", "private", "nilable", "personal"),
        )
        name = read_string(members["name"], "a parameter, name", DOC_8)
        try:
            declared = type_from_body(members["type"])
        except RuleBroken as broken:
            raise RuleBroken(broken.rules[0], f"parameter '{name}': {broken}", Subject(SubjectKind.PARAMETER, name)) from broken
        role = None
        if "role" in members:
            role = read_string(members["role"], f"parameter '{name}', role", DOC_8)
        # Omitted boolean modifiers default to False.
        marks = {"private": False, "nilable": False, "personal": False}
        for mark in ("private", "nilable", "personal"):
            if mark in members:
                marks[mark] = read_boolean(members[mark], f"parameter '{name}', {mark}", DOC_8)
        written = Adornment.from_body(members["is"], f"parameter '{name}'")
        if written is Adornment.NIL:
            # Protocol-level parameters are only ``in`` (external) or ``out`` (produced), never ``nil``.
            raise RuleBroken(
                DOC_8, f"parameter '{name}': a parameter of a protocol is in or out, not nil", Subject(SubjectKind.PARAMETER, name),
            )
        return cls(
            name=name,
            type=declared,
            key=read_boolean(members["key"], f"parameter '{name}', key", DOC_8),
            external=written is Adornment.IN,
            role=role,
            private=marks["private"],
            nilable=marks["nilable"],
            personal=marks["personal"],
        )

    def to_body(self) -> ParameterBody:
        """Serialize to canonical body dict, omitting ``role`` if ``None`` and false boolean flags."""
        body: ParameterBody = {
            "name": self.name,
            "is": "in" if self.external else "out",
            "key": self.key,
            "type": self.type.to_body(),
        }
        if self.role is not None:
            body["role"] = self.role
        if self.private:
            body["private"] = True
        if self.nilable:
            body["nilable"] = True
        if self.personal:
            body["personal"] = True
        return body


@dataclass(init=False)
class MessageParameter:
    """Reference to a protocol parameter within a message, paired with its adornment (``MSG-3``)."""

    name: str
    adornment: Adornment

    def __init__(self, name: str, adornment: Adornment) -> None:
        _is(name, str, "a message's parameter", "a name", DOC_8)
        _is(adornment, Adornment, f"a message's parameter '{name}'", "in, out or nil", DOC_8)
        self.name = name
        self.adornment = adornment


@dataclass(init=False)
class MessageDefinition:
    """Protocol message definition with sender, receiver, and adorned parameters.

    Message instructions are excluded from protocol identity and stored in the
    document header. Parameters are stored grouped by adornment (``in``, then
    ``out``, then ``nil``), canonically sorted by name within each group.
    """

    name: str
    sender: str
    receiver: str
    parameters: list[MessageParameter]

    def __init__(self, name: str, sender: str, receiver: str, parameters: Sequence[MessageParameter]) -> None:
        check_name(name, "a message")
        where = f"Message '{name}'"
        _is(sender, str, f"{where}, sender", "the name of a role", DOC_8)
        _is(receiver, str, f"{where}, receiver", "the name of a role", DOC_8)
        given = list_of(parameters, MessageParameter, where, "a parameter", DOC_8)
        ordered: list[MessageParameter] = []
        for adornment in (Adornment.IN, Adornment.OUT, Adornment.NIL):
            carried: list[MessageParameter] = []
            for mp in given:
                if mp.adornment is adornment:
                    carried.append(mp)
            ordered.extend(sorted_by_name(carried))
        self._check_msg_1(name, sender, receiver)
        self.name = name
        self.sender = sender
        self.receiver = receiver
        self.parameters = ordered

    @staticmethod
    def _check_msg_1(name: str, sender: str, receiver: str) -> None:
        """Enforce the single-message half of MSG-1: sender and receiver must differ."""
        if sender == receiver:
            raise RuleBroken("MSG-1", f"Message '{name}': sender and receiver must differ", Subject(SubjectKind.MESSAGE, name))

    @classmethod
    def from_body(cls, entry: object) -> MessageDefinition:
        members = read_members(entry, "a message", DOC_8, required=("name", "sender", "receiver", "in", "out", "nil"))
        name = read_string(members["name"], "a message, name", DOC_8)
        parameters: list[MessageParameter] = []
        for adornment in (Adornment.IN, Adornment.OUT, Adornment.NIL):
            for carried in read_list(members[adornment.value], f"message '{name}', '{adornment.value}'", DOC_8):
                where = f"message '{name}', a parameter under '{adornment.value}'"
                parameters.append(MessageParameter(name=read_string(carried, where, DOC_8), adornment=adornment))
        return cls(
            name=name,
            sender=read_string(members["sender"], f"message '{name}', sender", DOC_8),
            receiver=read_string(members["receiver"], f"message '{name}', receiver", DOC_8),
            parameters=parameters,
        )

    def to_body(self) -> MessageBody:
        """Serialize parameters partitioned into sorted ``in``, ``out``, and ``nil`` name lists."""
        carried: dict[str, list[str]] = {"in": [], "out": [], "nil": []}
        for parameter in self.parameters:
            carried[parameter.adornment.value].append(parameter.name)
        return {
            "name": self.name,
            "sender": self.sender,
            "receiver": self.receiver,
            "in": carried["in"],
            "out": carried["out"],
            "nil": carried["nil"],
        }
