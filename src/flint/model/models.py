"""The protocol model: a protocol, its roles, parameters, messages and types.

Each class is a frozen dataclass of the standard library.  A value is checked
when it is built: every field has the type it is declared with, with no
conversion (``1`` is not ``True``, ``"in"`` is not an adornment), and every
rule about a protocol is checked by :class:`Protocol`.  What breaks one is
refused with :class:`RuleBroken`, which names the rule that is broken and
holds a sentence for a person.  A list handed in is copied.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum
from functools import cached_property
from typing import Any, Literal, get_args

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


def _name(value: Any, what: str) -> None:
    """Refuse *value* unless it is a name (:func:`is_name`)."""
    _is(value, str, what, "a name")
    if not is_name(value):
        raise RuleBroken("PRO-4", f"{what}: the name {value!r} is not {NAME_FORM}")


def _list_of(value: Any, kind: type | tuple[type, ...], what: str, expected: str) -> list[Any]:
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


@dataclass(frozen=True)
class ScalarType:
    """A built-in scalar: ``String``, ``UUID``, ``Decimal`` and so on.

    A ``Decimal`` may declare its digits, ``Decimal(p, s)``: at most
    *precision* digits in all, at most *scale* of them after the point.
    Both are absent otherwise, and then absent from the canonical form."""

    name: str
    precision: int | None = None
    scale: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or self.name not in SCALAR_NAMES:
            raise RuleBroken(FORM_RULE, f"a scalar type: {self.name!r} is not the name of a scalar")
        for what, digits in (("precision", self.precision), ("scale", self.scale)):
            if digits is not None:
                _is(digits, int, f"{self.name}, {what}", "a whole number")


def _is_type(value: Any, what: str) -> None:
    if not isinstance(value, _PARAM_TYPES):
        raise RuleBroken(FORM_RULE, f"{what}: a parameter type is expected, not {value!r}")


@dataclass(frozen=True)
class OptionalType:
    """``T?``: the values of ``T``, and ``null``."""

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
class StructField:
    name: str
    type: ParamType

    def __post_init__(self) -> None:
        _name(self.name, "a field of a struct")
        _is_type(self.type, f"the field '{self.name}' of a struct")


@dataclass(frozen=True)
class StructType:
    """``{ amount: Decimal; currency: String; }``."""

    fields: list[StructField]

    def __post_init__(self) -> None:
        object.__setattr__(self, "fields", _list_of(self.fields, StructField, "a struct type", "a field of a struct"))
        seen: list[str] = []
        for struct_field in self.fields:
            if struct_field.name in seen:
                raise RuleBroken(FORM_RULE, f"a struct type: the field '{struct_field.name}' is listed twice")
            seen.append(struct_field.name)


@dataclass(frozen=True)
class RefType:
    """``Ref<K>``: a reference, a pointer to something that is not carried
    inline.  Its value is a URI, a string, of any scheme.

    ``of`` names what is addressed there: a kind the protocol declares,
    which the :class:`Protocol` lists in its ``kinds``.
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
    order.  The set is part of the protocol and of its identity."""

    values: list[str]

    def __post_init__(self) -> None:
        object.__setattr__(self, "values", _list_of(self.values, str, "an enumeration", "a string"))
        seen: list[str] = []
        for value in self.values:
            if value in seen:
                raise RuleBroken(FORM_RULE, f"an enumeration: the value {value!r} is listed twice")
            seen.append(value)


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


MetadataValue = bool | int | float | str
"""A value in a role type's body: true, false, a number or a string."""


@dataclass(frozen=True)
class RoleTypeDefinition:
    """A role type the protocol declares, with the type it extends, which it
    narrows.

    *metadata* is the declaration's body, such as ``{"interactive": true}``:
    what a caller may read to route by type.  It is not part of the protocol's
    identity (:func:`flint.model.identity.canonical_form` leaves it out) and it
    travels in the head of the protocol document
    (:func:`flint.document.protocol_document`).  Nothing in the rules, the
    verifier or the engine reads it."""

    name: str
    extends: str = AGENT
    metadata: dict[str, MetadataValue] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _name(self.name, "a role type")
        _is(self.extends, str, f"Role type '{self.name}'", "the name of the type it extends")
        if not isinstance(self.metadata, dict):
            raise RuleBroken(FORM_RULE, f"Role type '{self.name}': its entries are an object, not {self.metadata!r}")
        for key, value in self.metadata.items():
            if not is_part(key):
                raise RuleBroken(FORM_RULE, f"Role type '{self.name}': the entry name {key!r} is not {PART_FORM}")
            if not isinstance(value, (bool, int, float, str)):
                raise RuleBroken(
                    FORM_RULE, f"Role type '{self.name}': the entry '{key}' is {value!r}, not true, false, a number or a string"
                )
            if is_number(value) and double_of(value) is None:
                raise RuleBroken(FORM_RULE, f"Role type '{self.name}': the entry '{key}' is not a finite number")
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
        _name(self.name, "a role")
        _is(self.type, str, f"Role '{self.name}'", "the name of a role type")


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


BUILTIN_ANNOTATIONS: frozenset[str] = frozenset({"key", "fresh", "external", "role", "private", "nilable", "personal"})
"""The names of the built-in marks, which no passed-through annotation may
take.  An annotation of any other name is passed through as data and read
by nothing in the core."""


def personal_refusal(personal: bool, key: bool) -> str | None:
    """Why the mark "personal" is refused on a parameter, if it is (PAR-5):
    a key is in the clear in every record, every message template and every
    transaction, and can never be withheld or erased, so personal data is
    never a key.  The one wording for every caller."""
    if personal and key:
        return "a key is read by every step and can never be withheld, so it cannot be personal"
    return None


def annotation_refusal(name: Any, argument: Any) -> str | None:
    """Why a passed-through annotation is refused, if it is: its name is of
    one part (:func:`is_part`) and none of the built-in ones, and its
    argument, when it has one, is a JSON value.  ``None`` stands for no
    argument."""
    if not is_part(name):
        return f"an annotation's name is {PART_FORM}, not {name!r}"
    if name in BUILTIN_ANNOTATIONS:
        return f"'@{name}' is a built-in annotation, not one to pass through"
    if argument is not None and not is_json_value(argument):
        return f"the argument of '@{name}' is a JSON value"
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


@dataclass(frozen=True)
class ParameterDefinition:
    """A parameter of a protocol.

    ``is_`` is ``in`` for an external parameter and ``out`` otherwise.
    ``datatype`` is the declared type.
    """

    name: str
    is_: Designation
    key: bool = False
    datatype: ParamType = STRING_TYPE
    role: str | None = None
    private: bool = False
    """A *private* parameter (BSPL): bound, carried and known like any other,
    but not part of the protocol's public interface, so an enactment can be
    done while it has no value.  A key is always public (PAR-2)."""
    nilable: bool = False
    """A *nilable* parameter: public and not a key, and an enactment can be
    done while it has no value.  It changes nothing else.  Never a key,
    private or external (PAR-3, PAR-6)."""
    personal: bool = False
    """A *personal* parameter: its values are personal data.  Its one effect
    in the core is that it is never a key (PAR-5); it is part of the
    protocol's identity.  What a driver or a mapper does with the mark is
    theirs."""
    annotations: dict[str, Any] = field(default_factory=dict)
    """The passed-through annotations this parameter carries, each by name
    with its JSON argument, ``None`` for one written without.  They are
    data: read by nothing in the core, and not part of the protocol's
    identity (they are in the head of its document)."""

    def __post_init__(self) -> None:
        _name(self.name, "a parameter")
        where = f"parameter '{self.name}'"
        _is(self.is_, Designation, where, "in or out")
        if self.is_ is Designation.NIL:
            # nil is an adornment of a parameter in a message; a parameter of a
            # protocol is given from outside (in) or produced by a message (out)
            raise RuleBroken(FORM_RULE, f"{where}: a parameter of a protocol is in or out, not nil")
        _is(self.key, bool, f"{where}, key", "true or false")
        _is(self.private, bool, f"{where}, private", "true or false")
        _is(self.nilable, bool, f"{where}, nilable", "true or false")
        _is(self.personal, bool, f"{where}, personal", "true or false")
        _is(self.annotations, dict, f"{where}, annotations", "an object of annotations by name")
        object.__setattr__(self, "annotations", dict(self.annotations))    # copied, as every list handed in is
        for annotation, argument in self.annotations.items():
            reason = annotation_refusal(annotation, argument)
            if reason is not None:
                raise RuleBroken(FORM_RULE, f"parameter '{self.name}': {reason}")
        reason = personal_refusal(self.personal, self.key)
        if reason is not None:
            raise RuleBroken("PAR-5", f"parameter '{self.name}': {reason}")
        _is_type(self.datatype, where)
        if self.role is not None:
            _is(self.role, str, f"{where}, role", "the name of a role")
        # PAR-2: a key is not private.
        if self.key and self.private:
            raise RuleBroken("PAR-2", f"parameter '{self.name}': a key is public and cannot be private")
        reason = nilable_refusal(self.nilable, self.key, self.private, self.is_ is Designation.IN)
        if reason is not None:
            # PAR-3: a key is not nilable.  PAR-6: a nilable parameter is
            # neither private nor external.
            if self.key:
                raise RuleBroken("PAR-3", f"parameter '{self.name}': {reason}")
            raise RuleBroken("PAR-6", f"parameter '{self.name}': {reason}")
        reason = type_digits_refusal(self.datatype)
        if reason is not None:
            raise RuleBroken(FORM_RULE, f"parameter '{self.name}': {reason}")
        if has_empty_enumeration(self.datatype):
            raise RuleBroken(FORM_RULE, f"parameter '{self.name}': {EMPTY_ENUMERATION}")
        # PAR-4: a key value identifies an enactment, and null identifies nothing.
        if self.key and isinstance(self.datatype, OptionalType):
            raise RuleBroken("PAR-4", f"parameter '{self.name}': a key cannot have an optional type")


@dataclass(frozen=True)
class MessageParameter:
    """A parameter in the list of a message, with its adornment (MSG-3)."""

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
        _name(self.name, "a message")
        where = f"Message '{self.name}'"
        _is(self.sender, str, f"{where}, sender", "the name of a role")
        _is(self.receiver, str, f"{where}, receiver", "the name of a role")
        _is(self.instruction, str, f"{where}, instruction", "a string")
        object.__setattr__(self, "parameters", _list_of(self.parameters, MessageParameter, where, "a parameter"))
        # MSG-1, its second half: the sender is not the receiver.
        if self.sender == self.receiver:
            raise RuleBroken("MSG-1", f"Message '{self.name}': sender and receiver must differ")


@dataclass(frozen=True)
class Protocol:
    """A protocol.  The rules of section 5 of the specification are checked
    when one is built, whatever form the protocol was written in.  PRO-4,
    what a name is, is checked by each class for its own name.  The rules
    about one parameter are checked by :class:`ParameterDefinition` and the
    first half of MSG-1 by :class:`MessageDefinition`; the others are in
    ``_check_rules``, each marked with its identifier."""

    name: str
    roles: list[RoleDefinition]
    parameters: list[ParameterDefinition]
    messages: list[MessageDefinition]
    kinds: list[str] = field(default_factory=list)
    """The declared kinds the protocol's references name: each a name,
    without structure, and part of the protocol's identity.  None is built
    in."""
    role_types: list[RoleTypeDefinition] = field(default_factory=list)
    """The role types the protocol declares, each with the type it extends.
    They are part of the protocol's identity.  ``Agent`` is built in and is
    not listed."""

    @cached_property
    def content_hash(self) -> str:
        """The protocol's content hash (:func:`flint.model.identity.content_hash`),
        worked out once: the name by which a record, a message template and a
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
        _name(self.name, "a protocol")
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
        # ROL-2: Agent is built in, and a role type is declared once.
        # ROL-3: a declared type extends Agent or a declared type, and none
        # extends itself.  ROL-1: the type of a role is Agent or declared.
        extends: dict[str, str] = {}
        for t in self.role_types:
            if t.name == AGENT:
                raise RuleBroken("ROL-2", f"Role type '{AGENT}' is built in and cannot be declared")
            if t.name in extends:
                raise RuleBroken("ROL-2", f"Role type '{t.name}' is declared twice")
            extends[t.name] = t.extends
        for name, base in extends.items():
            seen = {name}
            while base != AGENT:
                if base not in extends:
                    raise RuleBroken("ROL-3", f"Role type '{name}' extends '{base}', which is neither '{AGENT}' nor declared")
                if base in seen:
                    raise RuleBroken("ROL-3", f"Role type '{name}' extends itself")
                seen.add(base)
                base = extends[base]
        for r in self.roles:
            if r.type != AGENT and r.type not in extends:
                raise RuleBroken("ROL-1", f"Role '{r.name}': the role type '{r.type}' is neither '{AGENT}' nor declared")

        # A kind is listed once, and a reference names a declared kind (the
        # types are the specification's section 6, which is not written, so
        # these two name FORM_RULE).
        # PRO-4: the name of a kind is a name.
        declared: set[str] = set()
        for k in self.kinds:
            _name(k, "a kind")
            if k in declared:
                raise RuleBroken(FORM_RULE, f"Kind '{k}' is listed twice")
            declared.add(k)
        for p in self.parameters:
            for r in ref_types(p.datatype):
                if r.of not in declared:
                    raise RuleBroken(FORM_RULE, f"Parameter '{p.name}': Ref<{r.of}> names a kind the protocol does not declare")

        # PRO-3: no two roles, parameters or messages have one name.
        for what, names in (
            ("Role", [r.name for r in self.roles]),
            ("Parameter", [p.name for p in self.parameters]),
            ("Message", [m.name for m in self.messages]),
        ):
            seen: set[str] = set()
            for n in names:
                if n in seen:
                    raise RuleBroken("PRO-3", f"{what} '{n}' is declared twice")
                seen.add(n)

        # PRO-2: two or more roles and one or more messages [BSPL L1].
        if len(self.roles) < 2:
            raise RuleBroken("PRO-2", f"Protocol '{self.name}' must have two or more roles")
        if len(self.messages) == 0:
            raise RuleBroken("PRO-2", f"Protocol '{self.name}' must have one or more messages")

        role_names = {r.name for r in self.roles}
        param_names = {p.name for p in self.parameters}
        key_params = {p.name for p in self.parameters if p.key}
        external = {p.name for p in self.parameters if p.is_ is Designation.IN}

        # PAR-1: at least one key [BSPL section 2, "Uniqueness"; BSPL L3].
        if len(key_params) == 0:
            raise RuleBroken("PAR-1", "Protocol must have at least one key parameter")

        # PAR-7: an external parameter brings an external key [LoST III-C, a
        # nonkey parameter shared with another protocol brings its key; BSPL
        # 3.3, an external value is supplied by an outer protocol].
        has_external_key = False
        for name in key_params:
            if name in external:
                has_external_key = True
        if not has_external_key:
            for p in self.parameters:
                if p.is_ is Designation.IN:
                    raise RuleBroken(
                        "PAR-7", f"Parameter '{p.name}' is external and no key is: an external value needs an external key"
                    )

        for msg in self.messages:
            # MSG-1: the sender and the receiver are roles of the protocol.
            if msg.sender not in role_names:
                raise RuleBroken("MSG-1", f"Message '{msg.name}': sender '{msg.sender}' not in roles")
            if msg.receiver not in role_names:
                raise RuleBroken("MSG-1", f"Message '{msg.name}': receiver '{msg.receiver}' not in roles")
            carried: dict[str, Designation] = {}
            for mp in msg.parameters:
                # MSG-2: a parameter of a message is one of the protocol's,
                # and is in the message once.  MSG-3: it has one adornment.
                if mp.name not in param_names:
                    raise RuleBroken("MSG-2", f"Message '{msg.name}': parameter '{mp.name}' not defined in protocol")
                if mp.name in carried:
                    if carried[mp.name] is not mp.is_:
                        raise RuleBroken(
                            "MSG-3", f"Message '{msg.name}': parameter '{mp.name}' is adorned {carried[mp.name]} and {mp.is_}"
                        )
                    raise RuleBroken("MSG-2", f"Message '{msg.name}': parameter '{mp.name}' appears twice")
                carried[mp.name] = mp.is_
                # MSG-5: no key is adorned nil [LoST III-C].
                if mp.is_ is Designation.NIL and mp.name in key_params:
                    raise RuleBroken("MSG-5", f"Message '{msg.name}': key '{mp.name}' must not be adorned nil")
                # MSG-6: an external parameter is in wherever a message
                # carries it [BSPL section 3.3: such parameters "can take no
                # adornment other than in"].
                if mp.is_ is not Designation.IN and mp.name in external:
                    raise RuleBroken(
                        "MSG-6", f"Message '{msg.name}': external parameter '{mp.name}' must not be adorned {mp.is_}"
                    )
            # MSG-4: every message carries a key [BSPL L3].
            carries_a_key = False
            for mp in msg.parameters:
                if mp.name in key_params:
                    carries_a_key = True
            if not carries_a_key:
                raise RuleBroken("MSG-4", f"Message '{msg.name}' carries no key parameter")

        # MSG-7: a parameter that is not external is adorned out by at least
        # one message [BSPL section 3.3: "a parameter that is adorned out in
        # the declaration must be out in at least one reference"].  Without
        # one it never has a value.
        produced: set[str] = set()
        for msg in self.messages:
            for mp in msg.parameters:
                if mp.is_ is Designation.OUT:
                    produced.add(mp.name)
        for p in self.parameters:
            if p.is_ is not Designation.IN and p.name not in produced:
                raise RuleBroken(
                    "MSG-7", f"Parameter '{p.name}' is not external and no message adorns it out, so it can never have a value"
                )

        # PAR-8: the role that a parameter is marked with is a role of the
        # protocol.
        for p in self.parameters:
            if p.role is not None and p.role not in role_names:
                raise RuleBroken("PAR-8", f"Parameter '{p.name}': role '{p.role}' not in roles")

    @cached_property
    def param_defs(self) -> dict[str, ParameterDefinition]:
        return {p.name: p for p in self.parameters}

    @cached_property
    def key_params(self) -> list[ParameterDefinition]:
        return [p for p in self.parameters if p.key]
