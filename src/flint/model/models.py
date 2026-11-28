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
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Literal, get_args

from flint.model.names import sorted_by_name
from flint.model.values import double_of, is_number


FORM_RULE = "CONF-1"
"""The rule that a check names while its own section of the specification is
not written: the types (section 6) and the form of a protocol document
(section 7).  ``CONF-1`` asks a protocol document to have the form of section
7.  Such a check gets a rule of its own when its section is written."""


class RuleBroken(ValueError):
    """What refuses a protocol, or a protocol document, that breaks a rule of
    the specification.

    ``rules`` names the rule that is broken, by its identifier, as a list of
    one.  It is a list because the answer of a loader names one or more rules
    (:func:`flint.document.check`).  A rule that is named is one that is
    really broken.  Not every broken rule is named: a check stops at the
    first one it finds.

    The text is a sentence for a person.  It is not part of any answer that
    is compared, so another implementation can word it in its own way."""

    def __init__(self, rule: str, sentence: str) -> None:
        super().__init__(sentence)
        self.rules = [rule]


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
# The types of parameters (the specification's section 6)
# ---------------------------------------------------------------------------

ScalarName = Literal[
    "String", "Boolean", "Integer", "Decimal", "Float",
    "Date", "DateTime", "Duration", "URI", "UUID", "Bytes", "JSON",
]


SCALAR_NAMES: frozenset[str] = frozenset(get_args(ScalarName))


@dataclass(init=False)
class ScalarType:
    """A built-in scalar: ``String``, ``UUID``, ``Decimal`` and so on.

    A ``Decimal`` may declare its digits, ``Decimal(p, s)``: at most
    *precision* digits in all, at most *scale* of them after the point.
    Both are absent otherwise, and then absent from the canonical form."""

    name: str
    precision: int | None
    scale: int | None

    def __init__(self, name: str, precision: int | None = None, scale: int | None = None) -> None:
        if not isinstance(name, str) or name not in SCALAR_NAMES:
            raise RuleBroken(FORM_RULE, f"a scalar type: {name!r} is not the name of a scalar")
        if precision is not None:
            _is(precision, int, f"{name}, precision", "a whole number")
        if scale is not None:
            _is(scale, int, f"{name}, scale", "a whole number")
        self.name = name
        self.precision = precision
        self.scale = scale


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


@dataclass(init=False)
class ListType:
    """``T[]``."""

    item: ParamType

    def __init__(self, item: ParamType) -> None:
        _is_type(item, "a list type")
        self.item = item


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


@dataclass(init=False)
class StructType:
    """``{ amount: Decimal; currency: String; }``.  The fields are held in
    the order of names."""

    fields: list[StructField]

    def __init__(self, fields: Sequence[StructField]) -> None:
        given = list_of(fields, StructField, "a struct type", "a field of a struct")
        seen: list[str] = []
        for struct_field in given:
            if struct_field.name in seen:
                raise RuleBroken(FORM_RULE, f"a struct type: the field '{struct_field.name}' is listed twice")
            seen.append(struct_field.name)
        self.fields = sorted_by_name(given)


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


@dataclass(init=False)
class EnumType:
    """``"approve" | "reject"``: a closed set of string values, in declared
    order.  The set is part of the protocol and of its identity."""

    values: list[str]

    def __init__(self, values: Sequence[str]) -> None:
        given = list_of(values, str, "an enumeration", "a string")
        seen: list[str] = []
        for value in given:
            if value in seen:
                raise RuleBroken(FORM_RULE, f"an enumeration: the value {value!r} is listed twice")
            seen.append(value)
        self.values = given


ParamType = ScalarType | OptionalType | ListType | StructType | RefType | EnumType
_PARAM_TYPES = (ScalarType, OptionalType, ListType, StructType, RefType, EnumType)

STRING_TYPE = ScalarType(name="String")


def ref_types(t: ParamType) -> list[RefType]:
    """Every ``Ref<K>`` inside *t*, through ``?``, ``[]`` and the fields of a struct,
    in the order they are written."""
    if isinstance(t, RefType):
        return [t]
    if isinstance(t, OptionalType):
        return ref_types(t.inner)
    if isinstance(t, ListType):
        return ref_types(t.item)
    if isinstance(t, StructType):
        found: list[RefType] = []
        for f in t.fields:
            found.extend(ref_types(f.type))
        return found
    return []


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


class Designation(StrEnum):
    IN = "in"
    OUT = "out"
    NIL = "nil"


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


DIGITS_ARGUMENTS = "Decimal(p, s) takes two whole numbers, its precision p and its scale s"
"""Why digits are refused when one of the two is missing or not a whole number."""


def digits_refusal(precision: int | None, scale: int | None) -> str | None:
    """Why ``Decimal(precision, scale)`` is not a type, or ``None``: the
    precision is from 1 to 38 and the scale from 0 to the precision.  The
    one wording for every caller."""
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
"""Why an enumeration with no values is not a type.  The one wording for
every caller."""


def has_empty_enumeration(t: ParamType) -> bool:
    """Whether *t* holds an enumeration with no values, through ``?``,
    ``[]`` and the fields of a struct."""
    if isinstance(t, EnumType):
        return len(t.values) == 0
    if isinstance(t, OptionalType):
        return has_empty_enumeration(t.inner)
    if isinstance(t, ListType):
        return has_empty_enumeration(t.item)
    if isinstance(t, StructType):
        for f in t.fields:
            if has_empty_enumeration(f.type):
                return True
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
    if isinstance(t, StructType):
        for f in t.fields:
            reason = type_digits_refusal(f.type)
            if reason is not None:
                return reason
    return None


BUILTIN_ANNOTATIONS: frozenset[str] = frozenset({"key", "external", "role", "private", "nilable", "personal"})
"""The names of the built-in marks of a parameter.  An annotation that a
charter passes through takes none of these names; such an annotation is in
the head of the protocol document and not in the model."""


def personal_refusal(personal: bool, key: bool) -> str | None:
    """Why the mark "personal" is refused on a parameter, if it is (PAR-5):
    a key is in the clear in every record, every message template and every
    transaction, and can never be withheld or erased, so personal data is
    never a key.  The one wording for every caller."""
    if personal and key:
        return "a key is read by every step and can never be withheld, so it cannot be personal"
    return None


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


def nilable_refusal(nilable: bool, key: bool, private: bool, external: bool) -> str | None:
    """Why the mark "nilable" is refused on a parameter, if it is (PAR-3,
    PAR-6): a key, a private and an external parameter are never nilable.
    The one wording for every caller."""
    if not nilable:
        return None
    if key:
        return "a key is required and cannot be nilable"
    if private:
        return "a private parameter is never required and cannot be nilable"
    if external:
        return "an external parameter is bound from the start and cannot be nilable"
    return None


@dataclass(init=False)
class ParameterDefinition:
    """A parameter of a protocol.

    ``is_`` is ``in`` for an external parameter and ``out`` otherwise.
    ``datatype`` is the declared type.
    """

    name: str
    is_: Designation
    key: bool
    datatype: ParamType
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
        is_: Designation,
        key: bool = False,
        datatype: ParamType = STRING_TYPE,
        role: str | None = None,
        private: bool = False,
        nilable: bool = False,
        personal: bool = False,
    ) -> None:
        check_name(name, "a parameter")
        where = f"parameter '{name}'"
        _is(is_, Designation, where, "in or out")
        if is_ is Designation.NIL:
            # nil is an adornment of a parameter in a message; a parameter of a
            # protocol is given from outside (in) or produced by a message (out)
            raise RuleBroken(FORM_RULE, f"{where}: a parameter of a protocol is in or out, not nil")
        _is(key, bool, f"{where}, key", "true or false")
        _is(private, bool, f"{where}, private", "true or false")
        _is(nilable, bool, f"{where}, nilable", "true or false")
        _is(personal, bool, f"{where}, personal", "true or false")
        reason = personal_refusal(personal, key)
        if reason is not None:
            raise RuleBroken("PAR-5", f"parameter '{name}': {reason}")
        _is_type(datatype, where)
        if role is not None:
            _is(role, str, f"{where}, role", "the name of a role")
        # PAR-2: a key is not private.
        if key and private:
            raise RuleBroken("PAR-2", f"parameter '{name}': a key is public and cannot be private")
        reason = nilable_refusal(nilable, key, private, is_ is Designation.IN)
        if reason is not None:
            # PAR-3: a key is not nilable.  PAR-6: a nilable parameter is
            # neither private nor external.
            if key:
                raise RuleBroken("PAR-3", f"parameter '{name}': {reason}")
            raise RuleBroken("PAR-6", f"parameter '{name}': {reason}")
        reason = type_digits_refusal(datatype)
        if reason is not None:
            raise RuleBroken(FORM_RULE, f"parameter '{name}': {reason}")
        if has_empty_enumeration(datatype):
            raise RuleBroken(FORM_RULE, f"parameter '{name}': {EMPTY_ENUMERATION}")
        # PAR-4: a key value identifies an enactment, and null identifies nothing.
        if key and isinstance(datatype, OptionalType):
            raise RuleBroken("PAR-4", f"parameter '{name}': a key cannot have an optional type")
        self.name = name
        self.is_ = is_
        self.key = key
        self.datatype = datatype
        self.role = role
        self.private = private
        self.nilable = nilable
        self.personal = personal


@dataclass(init=False)
class MessageParameter:
    """A parameter in the list of a message, with its adornment (MSG-3)."""

    name: str
    is_: Designation

    def __init__(self, name: str, is_: Designation) -> None:
        _is(name, str, "a message's parameter", "a name")
        _is(is_, Designation, f"a message's parameter '{name}'", "in, out or nil")
        self.name = name
        self.is_ = is_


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
        for adornment in (Designation.IN, Designation.OUT, Designation.NIL):
            carried: list[MessageParameter] = []
            for mp in given:
                if mp.is_ is adornment:
                    carried.append(mp)
            ordered.extend(sorted_by_name(carried))
        # MSG-1, its second half: the sender is not the receiver.
        if sender == receiver:
            raise RuleBroken("MSG-1", f"Message '{name}': sender and receiver must differ")
        self.name = name
        self.sender = sender
        self.receiver = receiver
        self.parameters = ordered
