"""The parts of a protocol: its roles, parameters and messages, and the types
of parameters.  A protocol itself, with the step that builds it, is in
:mod:`flint.model.protocol`, which sits above this module.

**A value is made by its constructor and in no other way.**  The constructor
of each class is written out as plain steps: it checks what it is handed,
puts a list in order, and sets each member once.  When a check fails it
refuses with :class:`RuleBroken`, which names the rule that is broken and
holds a sentence for a person, and no value is made.  So no unchecked value
exists.  A list handed in is copied.  Every rule about a whole protocol is
checked by the constructor of :class:`~flint.model.protocol.Protocol`.

A constructor also checks that each thing it is handed is of the declared
type, with no conversion (``1`` is not ``True``, ``"in"`` is not an
adornment).  A language with static types gets that from its types and
leaves those checks out.

**Each class reads and writes its own part of a body.**  ``from_body`` is a
second constructor: it takes the part of a body that describes the value, a
JSON value that nobody has checked, checks the JSON kind of every member,
and hands the members to the constructor.  ``to_body`` writes that part.
:mod:`flint.model.body` describes the shape of each part.

Each class is a dataclass of the standard library for two things only: two
values are equal when their members are equal, and a value has a printed
form.  Nothing changes a member after the constructor has set it; the host
does not enforce that, and a test holds the source to it
(``tests/wire/test_constructors.py``).  A value is not used as a member of a
set or as a key of a table.

**One protocol is held in one way.**  A protocol is a set of roles,
parameters and messages, and the order in which they are written says
nothing.  So each class puts its lists in the order of names
(:mod:`flint.model.names`) when it is built: the roles, parameters,
messages, role types and kinds of a protocol, and the fields of a struct.
The parameters of a message are held as the body of a protocol document
lists them: those adorned ``in``, then ``out``, then ``nil``, each in the
order of names.  Two protocols with one hash are then equal, and no reader
of a protocol can see the order in which it was written.  The values of an
enumeration are the exception: their order is part of the type and is kept.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from flint.model.body import (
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
from flint.model.names import first_name, sorted_by_name
from flint.model.values import double_of, is_number, kind_of


FORM_RULE = "CONF-1"
"""The rule that a check of the form of a protocol document names while its
section of the specification, section 7, is not written.  ``CONF-1`` asks a
protocol document to have the form of section 7.  Such a check gets a rule
of its own when that section is written.  The rules about the types that a
protocol declares have theirs: ``TYP-1`` to ``TYP-5`` (section 6)."""


class SubjectKind(StrEnum):
    """The kinds of thing in a protocol that a refusal can be about."""

    ROLE = "role"
    ROLE_TYPE = "role type"
    PARAMETER = "parameter"
    MESSAGE = "message"


class Subject:
    """What a refusal is about: one role, role type, parameter or message
    of the protocol, by its name.  It is a part of a refusal and not a value
    of the model."""

    kind: SubjectKind
    name: str

    def __init__(self, kind: SubjectKind, name: str) -> None:
        self.kind = kind
        self.name = name


class RuleBroken(ValueError):
    """What refuses a protocol, or a protocol document, that breaks a rule of
    the specification.

    ``rules`` names the rule that is broken, by its identifier, as a list of
    one.  It is a list because the answer of a loader names one or more rules
    (:func:`flint.document.check`).  A rule that is named is one that is
    really broken.  Not every broken rule is named: a check stops at the
    first one it finds.

    The text is a sentence for a person.  It is not part of any answer that
    is compared, so another implementation can word it in its own way.

    ``subject`` says which role, role type, parameter or message of the
    protocol breaks the rule, when it is one of them.  It is ``None`` when
    the rule is about the protocol as a whole or about the form of a
    document.  A caller that holds the source of the protocol finds the
    line by it: the model knows no source.  Like the sentence, it is not
    part of any answer that is compared."""

    rules: list[str]
    subject: Subject | None

    def __init__(self, rule: str, sentence: str, subject: Subject | None = None) -> None:
        super().__init__(sentence)
        self.rules = [rule]
        self.subject = subject


def _is(value: Any, kind: type | tuple[type, ...], what: str, expected: str) -> None:
    """Refuse *value* unless it is exactly of *kind*; ``True`` and ``False``
    are never numbers."""
    kinds = kind if isinstance(kind, tuple) else (kind,)
    if not isinstance(value, kinds) or (isinstance(value, bool) and bool not in kinds):
        raise RuleBroken(FORM_RULE, f"{what}: {expected} is expected, not {value!r}")


_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
_DIGITS = "0123456789"

PART_FORM = "a letter, then letters, digits and '_'"
"""What one part of a name is, in the words a refusal uses."""
NAME_FORM = "one or more parts joined by '.', each " + PART_FORM
"""What a name is, in the words a refusal uses."""


def is_part(value: Any) -> bool:
    """Whether *value* is one part of a name: a string that begins with a
    letter ``A`` to ``Z`` or ``a`` to ``z`` and goes on with such letters,
    the digits ``0`` to ``9`` and ``_``."""
    if not isinstance(value, str) or len(value) == 0:
        return False
    if value[0] not in _LETTERS:
        return False
    for character in value[1:]:
        if character not in _LETTERS and character not in _DIGITS and character != "_":
            return False
    return True


def is_name(value: Any) -> bool:
    """Whether *value* is a name (PRO-4): one or more parts
    (:func:`is_part`) joined by single dots, ``Decision`` or
    ``review.Decision``.  A name of one part is what an author declares.  A
    name of several parts is what composition writes for a name of an
    included protocol: the alias, a dot, and the name."""
    if not isinstance(value, str):
        return False
    for part in value.split("."):
        if not is_part(part):
            return False
    return True


def check_name(value: Any, what: str) -> None:
    """Refuse *value* unless it is a name (:func:`is_name`)."""
    _is(value, str, what, "a name")
    if not is_name(value):
        raise RuleBroken("PRO-4", f"{what}: the name {value!r} is not {NAME_FORM}")


def list_of(value: Any, kind: type | tuple[type, ...], what: str, expected: str) -> list[Any]:
    """*value*, a list or a tuple whose items are each of *kind*, as a new
    list."""
    if not isinstance(value, (list, tuple)):
        raise RuleBroken(FORM_RULE, f"{what}: a list is expected, not {value!r}")
    for item in value:
        _is(item, kind, what, expected)
    return list(value)


# ---------------------------------------------------------------------------
# Reading a JSON value that nobody has checked
# ---------------------------------------------------------------------------
#
# Each function takes a JSON value and gives it back as the kind that is
# expected there, or refuses with the rule of the form, naming the kind that
# was found in the words of JSON.  *what* names the place, for the sentence.


def read_object(value: object, what: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise RuleBroken(FORM_RULE, f"{what}: an object is expected, not {kind_of(value)}")
    return value


def read_list(value: object, what: str) -> list[Any]:
    if not isinstance(value, list):
        raise RuleBroken(FORM_RULE, f"{what}: a list is expected, not {kind_of(value)}")
    return value


def read_string(value: object, what: str) -> str:
    if not isinstance(value, str):
        raise RuleBroken(FORM_RULE, f"{what}: a string is expected, not {kind_of(value)}")
    return value


def read_boolean(value: object, what: str) -> bool:
    if not isinstance(value, bool):
        raise RuleBroken(FORM_RULE, f"{what}: true or false is expected, not {kind_of(value)}")
    return value


def read_whole_number(value: object, what: str) -> int:
    """*value*, a JSON number with no fraction, as an integer.  Every JSON
    number is a double (:mod:`flint.model.values`), so ``12.0`` is the whole
    number 12."""
    if not is_number(value):
        raise RuleBroken(FORM_RULE, f"{what}: a whole number is expected, not {kind_of(value)}")
    double = double_of(value)
    if double is None or not double.is_integer():
        raise RuleBroken(FORM_RULE, f"{what}: a whole number is expected, and this number is not one")
    return int(double)


def read_members(value: object, what: str, required: Collection[str], optional: Collection[str] = ()) -> Mapping[str, Any]:
    """*value* as an object with exactly these members: every one of
    *required*, and any of *optional*.  Where several names are at fault,
    the refusal reports the first in the order of names."""
    members = read_object(value, what)
    missing = first_name(name for name in required if name not in members)
    if missing is not None:
        raise RuleBroken(FORM_RULE, f"{what}: the member '{missing}' is missing")
    unknown = first_name(name for name in members if name not in required and name not in optional)
    if unknown is not None:
        raise RuleBroken(FORM_RULE, f"{what}: the member '{unknown}' is not one a protocol document has")
    # A member that may be left out is left out, never written as null: one
    # protocol has one body, so that it has one hash.
    absent = first_name(name for name in optional if name in members and members[name] is None)
    if absent is not None:
        raise RuleBroken(FORM_RULE, f"{what}: the member '{absent}' is null; a member with no value is left out")
    return members

# ---------------------------------------------------------------------------
# The types of parameters (the specification's section 6)
# ---------------------------------------------------------------------------

class Scalar(StrEnum):
    """The twelve built-in scalars.  The value of a member is the name that
    a charter and a body write."""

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
"""The names of the scalars, as a charter and a body write them."""


DIGITS_ARGUMENTS = "Decimal(p, s) takes two whole numbers, its precision p and its scale s"
"""Why digits are refused when one of the two is missing or not a whole number."""


@dataclass(init=False)
class ScalarType:
    """A built-in scalar: ``String``, ``UUID``, ``Decimal`` and so on.

    A ``Decimal`` may declare its digits, ``Decimal(p, s)``: at most
    *precision* digits in all, at most *scale* of them after the point.
    Both are absent otherwise, and then absent from the canonical form.
    No other scalar has digits.  The constructor checks all of that, so no
    scalar with wrong digits exists."""

    name: Scalar
    precision: int | None
    scale: int | None

    def __init__(self, name: Scalar, precision: int | None = None, scale: int | None = None) -> None:
        _is(name, Scalar, "a scalar type", "one of the scalars")
        if precision is not None:
            _is(precision, int, f"{name.value}, precision", "a whole number")
        if scale is not None:
            _is(scale, int, f"{name.value}, scale", "a whole number")
        self._check_typ_2(name, precision, scale)
        self.name = name
        self.precision = precision
        self.scale = scale

    @staticmethod
    def _check_typ_1(name: str) -> None:
        """TYP-1: the name of a scalar is one of the twelve."""
        if name not in SCALAR_NAMES:
            raise RuleBroken("TYP-1", f"a scalar type: {name!r} is not the name of a scalar")

    @staticmethod
    def _check_typ_2(name: Scalar, precision: int | None, scale: int | None) -> None:
        """TYP-2: only a ``Decimal`` declares digits; it declares both or
        neither; the precision is from 1 to 38 and the scale from 0 to the
        precision."""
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
        members = read_members(described, "a type 'scalar'", required=("type", "name"), optional=("precision", "scale"))
        name = read_string(members["name"], "a scalar type, name")
        cls._check_typ_1(name)
        precision = None
        if "precision" in members:
            precision = read_whole_number(members["precision"], f"{name}, precision")
        scale = None
        if "scale" in members:
            scale = read_whole_number(members["scale"], f"{name}, scale")
        return cls(name=Scalar(name), precision=precision, scale=scale)

    def to_body(self) -> ScalarBody:
        body: ScalarBody = {"type": "scalar", "name": self.name.value}
        # The digits are members only when the type declares them.
        if self.precision is not None:
            body["precision"] = self.precision
        if self.scale is not None:
            body["scale"] = self.scale
        return body


def _is_type(value: Any, what: str) -> None:
    if not isinstance(value, _PARAM_TYPES):
        raise RuleBroken(FORM_RULE, f"{what}: a parameter type is expected, not {value!r}")


@dataclass(init=False)
class OptionalType:
    """``T?``: the values of ``T``, and ``null``."""

    inner: ParamType

    def __init__(self, inner: ParamType) -> None:
        _is_type(inner, "an optional type")
        self.inner = inner

    @classmethod
    def from_body(cls, described: Mapping[str, Any]) -> OptionalType:
        members = read_members(described, "a type 'optional'", required=("type", "inner"))
        return cls(inner=type_from_body(members["inner"]))

    def to_body(self) -> OptionalBody:
        return {"type": "optional", "inner": self.inner.to_body()}


@dataclass(init=False)
class ListType:
    """``T[]``."""

    item: ParamType

    def __init__(self, item: ParamType) -> None:
        _is_type(item, "a list type")
        self.item = item

    @classmethod
    def from_body(cls, described: Mapping[str, Any]) -> ListType:
        members = read_members(described, "a type 'list'", required=("type", "item"))
        return cls(item=type_from_body(members["item"]))

    def to_body(self) -> ListBody:
        return {"type": "list", "item": self.item.to_body()}


@dataclass(init=False)
class StructField:
    """A field of a struct: its name and its type."""

    name: str
    type: ParamType

    def __init__(self, name: str, type: ParamType) -> None:
        check_name(name, "a field of a struct")
        _is_type(type, f"the field '{name}' of a struct")
        self.name = name
        self.type = type

    @classmethod
    def from_body(cls, entry: object) -> StructField:
        members = read_members(entry, "a field of a struct", required=("name", "type"))
        return cls(name=read_string(members["name"], "a field of a struct, name"), type=type_from_body(members["type"]))

    def to_body(self) -> FieldBody:
        return {"name": self.name, "type": self.type.to_body()}


@dataclass(init=False)
class StructType:
    """``{ amount: Decimal; currency: String; }``.  The fields are held in
    the order of names."""

    fields: list[StructField]

    def __init__(self, fields: Sequence[StructField]) -> None:
        given = list_of(fields, StructField, "a struct type", "a field of a struct")
        self._check_typ_3(given)
        self.fields = sorted_by_name(given)

    @staticmethod
    def _check_typ_3(fields: list[StructField]) -> None:
        """TYP-3: no two fields of a struct have one name."""
        seen: list[str] = []
        for struct_field in fields:
            if struct_field.name in seen:
                raise RuleBroken("TYP-3", f"a struct type: the field '{struct_field.name}' is listed twice")
            seen.append(struct_field.name)

    @classmethod
    def from_body(cls, described: Mapping[str, Any]) -> StructType:
        members = read_members(described, "a type 'struct'", required=("type", "fields"))
        fields: list[StructField] = []
        for entry in read_list(members["fields"], "a struct's fields"):
            fields.append(StructField.from_body(entry))
        return cls(fields=fields)

    def to_body(self) -> StructBody:
        return {"type": "struct", "fields": [struct_field.to_body() for struct_field in self.fields]}


@dataclass(init=False)
class RefType:
    """``Ref<K>``: a reference, a pointer to something that is not carried
    inline.  Its value is a URI, a string, of any scheme.

    ``of`` names what is addressed there: a kind the protocol declares,
    which the :class:`~flint.model.protocol.Protocol` lists in its ``kinds``.
    No kind is built in.  The engine checks that the value is a URI and
    compares it by equality; it never reads ``of``, never looks at the URI's
    scheme or path, and never follows it.  A caller that wants to pin what
    is addressed can put a hash in the URI, in its fragment for one.  A
    pointer about which nothing is said is the scalar ``URI``.
    """

    of: str

    def __init__(self, of: str) -> None:
        _is(of, str, "a reference type", "the name of a kind")
        self.of = of

    @classmethod
    def from_body(cls, described: Mapping[str, Any]) -> RefType:
        members = read_members(described, "a type 'ref'", required=("type", "of"))
        return cls(of=read_string(members["of"], "a reference type, of"))

    def to_body(self) -> RefBody:
        return {"type": "ref", "of": self.of}


EMPTY_ENUMERATION = "an enumeration has at least one value"
"""Why an enumeration with no values is not a type.  The one wording for
every caller."""


@dataclass(init=False)
class EnumType:
    """``"approve" | "reject"``: a closed set of string values, in declared
    order, at least one.  The set is part of the protocol and of its
    identity."""

    values: list[str]

    def __init__(self, values: Sequence[str]) -> None:
        given = list_of(values, str, "an enumeration", "a string")
        self._check_typ_4(given)
        self.values = given

    @staticmethod
    def _check_typ_4(values: list[str]) -> None:
        """TYP-4: an enumeration has one or more values, and no value
        twice."""
        if len(values) == 0:
            raise RuleBroken("TYP-4", EMPTY_ENUMERATION)
        seen: list[str] = []
        for value in values:
            if value in seen:
                raise RuleBroken("TYP-4", f"an enumeration: the value {value!r} is listed twice")
            seen.append(value)

    @classmethod
    def from_body(cls, described: Mapping[str, Any]) -> EnumType:
        members = read_members(described, "a type 'enum'", required=("type", "values"))
        values: list[str] = []
        for entry in read_list(members["values"], "an enumeration's values"):
            values.append(read_string(entry, "a value of an enumeration"))
        return cls(values=values)

    def to_body(self) -> EnumBody:
        return {"type": "enum", "values": list(self.values)}


ParamType = ScalarType | OptionalType | ListType | StructType | RefType | EnumType
_PARAM_TYPES = (ScalarType, OptionalType, ListType, StructType, RefType, EnumType)

STRING_TYPE = ScalarType(Scalar.STRING)


def type_from_body(value: object) -> ParamType:
    """The parameter type that *value* describes, as a body writes one.  Its
    member ``type`` says which type it is."""
    described = read_object(value, "a type")
    if "type" not in described:
        raise RuleBroken(FORM_RULE, "a type: the member 'type' is missing")
    match read_string(described["type"], "a type, 'type'"):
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
            raise RuleBroken(FORM_RULE, f"a type: the 'type' '{unknown}' is not one a type has")


def ref_types(t: ParamType) -> list[RefType]:
    """Every ``Ref<K>`` inside *t*, through ``?``, ``[]`` and the fields of a struct,
    in the order they are written."""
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
"""The one built-in role type, and the top one: every role type is ``Agent``
or is declared to extend it, directly or through other declared types.  A
role declared ``Agent`` says nothing of who plays it; a declared type narrows
that.  Nothing in the rules reads a role's type: it is part of the protocol's
identity, and it is there for a system around the engine to route by."""


@dataclass(init=False)
class RoleTypeDefinition:
    """A role type the protocol declares, with the type it extends, which it
    narrows.

    The entries of the declaration, such as ``interactive: true``, are not
    here: they are not part of the protocol's identity, and they travel in
    the head of the protocol document (:mod:`flint.document`)."""

    name: str
    extends: str

    def __init__(self, name: str, extends: str = AGENT) -> None:
        check_name(name, "a role type")
        _is(extends, str, f"Role type '{name}'", "the name of the type it extends")
        self.name = name
        self.extends = extends

    @classmethod
    def from_body(cls, entry: object) -> RoleTypeDefinition:
        members = read_members(entry, "a role type", required=("name", "extends"))
        name = read_string(members["name"], "a role type, name")
        return cls(name=name, extends=read_string(members["extends"], f"role type '{name}', extends"))

    def to_body(self) -> RoleTypeBody:
        return {"name": self.name, "extends": self.extends}


class Adornment(StrEnum):
    """The adornment of a parameter in a message: ``in``, the sender reads
    it; ``out``, the sender produces it; ``nil``, the sender does not know
    it (MSG-3)."""

    IN = "in"
    OUT = "out"
    NIL = "nil"

    @classmethod
    def from_body(cls, value: object, where: str) -> Adornment:
        written = read_string(value, f"{where}, 'is'")
        if written not in ("in", "out", "nil"):
            raise RuleBroken(FORM_RULE, f"{where}: 'is' is '{written}', not in, out or nil")
        return cls(written)


@dataclass(init=False)
class RoleDefinition:
    """Protocol-level role with its declared role type: ``Agent`` or the name
    of a type the protocol declares."""

    name: str
    type: str

    def __init__(self, name: str, type: str = AGENT) -> None:
        check_name(name, "a role")
        _is(type, str, f"Role '{name}'", "the name of a role type")
        self.name = name
        self.type = type

    @classmethod
    def from_body(cls, entry: object) -> RoleDefinition:
        members = read_members(entry, "a role", required=("name", "type"))
        name = read_string(members["name"], "a role, name")
        return cls(name=name, type=read_string(members["type"], f"role '{name}', type"))

    def to_body(self) -> RoleBody:
        return {"name": self.name, "type": self.type}


BUILTIN_ANNOTATIONS: frozenset[str] = frozenset({"key", "external", "role", "private", "nilable", "personal"})
"""The names of the built-in marks of a parameter.  An annotation that a
charter passes through takes none of these names; such an annotation is in
the head of the protocol document and not in the model."""


def is_json_value(value: Any) -> bool:
    """Whether *value* is a JSON value: ``null``, ``true`` or ``false``, a
    string, a number that is a finite double
    (:func:`flint.model.values.double_of`), an array of JSON values, or an
    object whose member names are strings and whose members are JSON
    values."""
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
    """A parameter of a protocol, with its declared type and its marks."""

    name: str
    type: ParamType
    """The declared type."""
    key: bool
    external: bool
    """An *external* parameter: its value is given before the first message,
    in the seed of a record.  A body writes ``"is": "in"`` for it, and
    ``"is": "out"`` for every other parameter, as BSPL adorns the parameters
    of a protocol."""
    role: str | None
    private: bool
    """A *private* parameter (BSPL): bound, carried and known like any other,
    but not part of the protocol's public interface, so an enactment can be
    done while it has no value.  A key is always public (PAR-2)."""
    nilable: bool
    """A *nilable* parameter: public and not a key, and an enactment can be
    done while it has no value.  It changes nothing else.  Never a key,
    private or external (PAR-3, PAR-6)."""
    personal: bool
    """A *personal* parameter: its values are personal data.  Its one effect
    in the core is that it is never a key (PAR-5); it is part of the
    protocol's identity.  What a driver or a mapper does with the mark is
    theirs."""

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
        _is(external, bool, f"{where}, external", "true or false")
        _is(key, bool, f"{where}, key", "true or false")
        _is(private, bool, f"{where}, private", "true or false")
        _is(nilable, bool, f"{where}, nilable", "true or false")
        _is(personal, bool, f"{where}, personal", "true or false")
        _is_type(type, where)
        if role is not None:
            _is(role, str, f"{where}, role", "the name of a role")
        # The rules of section 5 about one parameter alone, one check for
        # each, in the order of the specification.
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
        """PAR-2: a key is not private [BSPL section 3.4.3]."""
        if key and private:
            raise RuleBroken("PAR-2", f"parameter '{name}': a key is public and cannot be private", Subject(SubjectKind.PARAMETER, name))

    @staticmethod
    def _check_par_3(name: str, key: bool, nilable: bool) -> None:
        """PAR-3: a key is not nilable [BSPL L1]."""
        if key and nilable:
            raise RuleBroken("PAR-3", f"parameter '{name}': a key is required and cannot be nilable", Subject(SubjectKind.PARAMETER, name))

    @staticmethod
    def _check_par_4(name: str, key: bool, type: ParamType) -> None:
        """PAR-4: a key has no optional type.  A key value names an
        enactment, and null names nothing."""
        if key and isinstance(type, OptionalType):
            raise RuleBroken("PAR-4", f"parameter '{name}': a key cannot have an optional type", Subject(SubjectKind.PARAMETER, name))

    @staticmethod
    def _check_par_5(name: str, key: bool, personal: bool) -> None:
        """PAR-5: a key is not personal.  A key is in the clear in every
        record, every message template and every transaction, and can never
        be withheld or erased, so personal data is never a key."""
        if key and personal:
            raise RuleBroken(
                "PAR-5",
                f"parameter '{name}': a key is read by every step and can never be withheld, so it cannot be personal",
                Subject(SubjectKind.PARAMETER, name),
            )

    @staticmethod
    def _check_par_6(name: str, nilable: bool, private: bool, external: bool) -> None:
        """PAR-6: a nilable parameter is not private and not external."""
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
            entry, "a parameter", required=("name", "is", "key", "type"), optional=("role", "private", "nilable", "personal"),
        )
        name = read_string(members["name"], "a parameter, name")
        try:
            declared = type_from_body(members["type"])
        except RuleBroken as broken:
            raise RuleBroken(broken.rules[0], f"parameter '{name}': {broken}", Subject(SubjectKind.PARAMETER, name)) from broken
        role = None
        if "role" in members:
            role = read_string(members["role"], f"parameter '{name}', role")
        # A mark that is left out is false.
        marks = {"private": False, "nilable": False, "personal": False}
        for mark in ("private", "nilable", "personal"):
            if mark in members:
                marks[mark] = read_boolean(members[mark], f"parameter '{name}', {mark}")
        written = Adornment.from_body(members["is"], f"parameter '{name}'")
        if written is Adornment.NIL:
            # nil is an adornment of a parameter in a message; a parameter of a
            # protocol is given from outside (in) or produced by a message (out)
            raise RuleBroken(
                FORM_RULE, f"parameter '{name}': a parameter of a protocol is in or out, not nil", Subject(SubjectKind.PARAMETER, name),
            )
        return cls(
            name=name,
            type=declared,
            key=read_boolean(members["key"], f"parameter '{name}', key"),
            external=written is Adornment.IN,
            role=role,
            private=marks["private"],
            nilable=marks["nilable"],
            personal=marks["personal"],
        )

    def to_body(self) -> ParameterBody:
        """A mark that is false is left out, and so is the role when the
        parameter names none: a protocol without them keeps its hash."""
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
    """A parameter in the list of a message, with its adornment (MSG-3)."""

    name: str
    adornment: Adornment

    def __init__(self, name: str, adornment: Adornment) -> None:
        _is(name, str, "a message's parameter", "a name")
        _is(adornment, Adornment, f"a message's parameter '{name}'", "in, out or nil")
        self.name = name
        self.adornment = adornment


@dataclass(init=False)
class MessageDefinition:
    """A message in the protocol.  Its instruction, a text for whoever
    sends it, is not here: it is not part of the protocol's identity, and it
    travels in the head of the protocol document.

    The parameters are held as the body of a protocol document lists them:
    those adorned ``in``, then ``out``, then ``nil``, each in the order of
    names."""

    name: str
    sender: str
    receiver: str
    parameters: list[MessageParameter]

    def __init__(self, name: str, sender: str, receiver: str, parameters: Sequence[MessageParameter]) -> None:
        check_name(name, "a message")
        where = f"Message '{name}'"
        _is(sender, str, f"{where}, sender", "the name of a role")
        _is(receiver, str, f"{where}, receiver", "the name of a role")
        given = list_of(parameters, MessageParameter, where, "a parameter")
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
        """MSG-1, the half about one message alone: the sender is not the
        receiver.  That both are roles is the protocol's to check."""
        if sender == receiver:
            raise RuleBroken("MSG-1", f"Message '{name}': sender and receiver must differ", Subject(SubjectKind.MESSAGE, name))

    @classmethod
    def from_body(cls, entry: object) -> MessageDefinition:
        members = read_members(entry, "a message", required=("name", "sender", "receiver", "in", "out", "nil"))
        name = read_string(members["name"], "a message, name")
        parameters: list[MessageParameter] = []
        for adornment in (Adornment.IN, Adornment.OUT, Adornment.NIL):
            for carried in read_list(members[adornment.value], f"message '{name}', '{adornment.value}'"):
                where = f"message '{name}', a parameter under '{adornment.value}'"
                parameters.append(MessageParameter(name=read_string(carried, where), adornment=adornment))
        return cls(
            name=name,
            sender=read_string(members["sender"], f"message '{name}', sender"),
            receiver=read_string(members["receiver"], f"message '{name}', receiver"),
            parameters=parameters,
        )

    def to_body(self) -> MessageBody:
        """The parameters by their adornment, each list in the order of
        names."""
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
