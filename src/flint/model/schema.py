"""The values of a message: the check against the declared types, the
normal form, and the JSON Schema published for others.

**The check.**  A message's out values are accepted when there is a value
for each out parameter and no other, and each is a value of its parameter's
declared type (:func:`type_problem`, one case for each ``type`` a type has).  That
is the whole rule, and it is the engine's own: it reads the declared types,
not a schema.  What is wrong is reported as data, which problem it is and the place
(:func:`problem`), and never as a text.

**The schema.**  :func:`json_schema` and :func:`message_schema` write the
same rule as a JSON Schema, for a form, a constrained decoder or any other
system that reads one.  It is written in a keyword subset such a decoder
enforces as well (``type``, ``properties``, ``required``,
``additionalProperties``, ``items``, ``enum``, ``anyOf``, ``pattern``,
``minimum``, ``maximum``), positively, without ``format``,
``contentEncoding``, conditionals or lookaround.
``x-type`` and ``x-ref`` are annotations, which nothing relies on.  Nothing
here runs a schema: the tests hold the published schema to the check, value
by value, with a JSON Schema validator of their own.

**The normal form.**  :func:`normalize_value` puts an accepted value in the
form it is stored and compared in.
"""

from __future__ import annotations

import re
from typing import Any

from flint.model.values import MAX_SAFE_INTEGER, double_of, is_number, number_form
from flint.model.identity import (
    PLAIN_DECIMAL_PATTERN,
    normalize_datetime,
    normalize_decimal,
    sorted_names,
)
from flint.model.models import (
    Designation,
    EnumType,
    is_json_value,
    ListType,
    MessageDefinition,
    OptionalType,
    ParamType,
    Protocol,
    StructType,
    RefType,
    ScalarType,
)

JSON_SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"
"""The dialect every message schema names in ``$schema`` and is validated in."""

X_TYPE_SCALARS = frozenset(
    {"Decimal", "Date", "DateTime", "Duration", "URI", "UUID", "Bytes", "Integer", "Float", "JSON"}
)
"""The scalars whose schema carries ``x-type``: those the JSON type alone
does not name, and ``Integer`` and ``Float``.  ``String`` and ``Boolean`` are
their JSON type."""


# -- The string scalars' values ------------------------------------------------
#
# Each pattern is all of its type's validity: a value is exactly a string the
# pattern accepts, and nothing is checked beside it.  They are written for
# every regular-expression dialect a validator or a constrained decoder
# speaks: character classes, groups, alternation and counted repetition; no
# lookaround, no backreference, no inline flag, no shorthand class (``\d`` is
# Unicode in some engines).  ``tests/wire/vectors/scalars.json`` holds the
# final text of each pattern, for every implementation.

_YEAR = "(000[1-9]|00[1-9][0-9]|0[1-9][0-9]{2}|[1-9][0-9]{3})"
_INNER_YEAR = "(000[2-9]|00[1-9][0-9]|0[1-9][0-9]{2}|[1-8][0-9]{3}|9[0-8][0-9]{2}|99[0-8][0-9]|999[0-8])"
"""The years 0002 to 9998, in which any offset keeps the instant in the
years 0001 to 9999."""
_MONTH_DAY = "((0[1-9]|1[0-2])-(0[1-9]|1[0-9]|2[0-8])|(0[13-9]|1[0-2])-(29|30)|(0[13578]|1[02])-31)"
_LEAP_YEAR = "([0-9]{2}(0[48]|[2468][048]|[13579][26])|(0[48]|[2468][048]|[13579][26])00)"
_DATE = f"({_YEAR}-{_MONTH_DAY}|{_LEAP_YEAR}-02-29)"
"""A real calendar date of the years 0001 to 9999: February has its 29th in
a leap year, a year divisible by 4 and not by 100 unless by 400."""
_INNER_DATE = f"({_INNER_YEAR}-{_MONTH_DAY}|{_LEAP_YEAR}-02-29)"
"""A real calendar date of the years 0002 to 9998.  The years 0001 and 9999
are not leap years, so a date of theirs is ``(0001|9999)-`` and a month and
day."""
_TIME = r"([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9](\.[0-9]{1,6}0*)?"
"""No leap second; fractional digits past the sixth only zeros, so a value
is never rounded."""
_OFFSET = "(Z|[+-]([01][0-9]|2[0-3]):[0-5][0-9])"

_DUR_TIME = "T([0-9]+H([0-9]+M([0-9]+S)?)?|[0-9]+M([0-9]+S)?|[0-9]+S)"
_DUR_DATE = f"([0-9]+D|[0-9]+M([0-9]+D)?|[0-9]+Y([0-9]+M([0-9]+D)?)?)({_DUR_TIME})?"

_PCT = "%[0-9A-Fa-f]{2}"
_UNRESERVED_SUB = "A-Za-z0-9._~!$&'()*+,;="
"""RFC 3986's ``unreserved`` and ``sub-delims`` but ``-``, which each class
below puts last."""
_PCHAR = f"([{_UNRESERVED_SUB}:@-]|{_PCT})"
_SEGMENT_NZ = f"{_PCHAR}+"
_SEGMENTS = f"(/{_PCHAR}*)*"
_H16 = "[0-9A-Fa-f]{1,4}"
_DEC_OCTET = "(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])"
_IPV4 = rf"{_DEC_OCTET}\.{_DEC_OCTET}\.{_DEC_OCTET}\.{_DEC_OCTET}"
_LS32 = f"({_H16}:{_H16}|{_IPV4})"
_IPV6 = "(" + "|".join((
    f"({_H16}:){{6}}{_LS32}",
    f"::({_H16}:){{5}}{_LS32}",
    f"({_H16})?::({_H16}:){{4}}{_LS32}",
    f"(({_H16}:)?{_H16})?::({_H16}:){{3}}{_LS32}",
    f"(({_H16}:){{0,2}}{_H16})?::({_H16}:){{2}}{_LS32}",
    f"(({_H16}:){{0,3}}{_H16})?::{_H16}:{_LS32}",
    f"(({_H16}:){{0,4}}{_H16})?::{_LS32}",
    f"(({_H16}:){{0,5}}{_H16})?::{_H16}",
    f"(({_H16}:){{0,6}}{_H16})?::",
)) + ")"
_IP_LITERAL = rf"\[({_IPV6}|[Vv][0-9A-Fa-f]+\.[{_UNRESERVED_SUB}:-]+)\]"
_AUTHORITY = f"(([{_UNRESERVED_SUB}:-]|{_PCT})*@)?({_IP_LITERAL}|([{_UNRESERVED_SUB}-]|{_PCT})*)(:[0-9]*)?"
"""``[userinfo "@"] host [":" port]``.  A host is an IP literal or a
registered name; an IPv4 address is spelled as a registered name is, so it
needs no alternative of its own."""
_QUERY = f"([{_UNRESERVED_SUB}:@/?-]|{_PCT})*"

DATE_PATTERN = f"^{_DATE}$"
"""A ``Date``: ``YYYY-MM-DD``, a real calendar date, years 0001 to 9999."""

DATETIME_PATTERN = f"^({_INNER_DATE}T{_TIME}{_OFFSET}|(0001|9999)-{_MONTH_DAY}T{_TIME}(Z|[+-]00:00))$"
"""A ``DateTime``: an RFC 3339 ``date-time`` with ``T``, and ``Z`` or a
numeric offset; a value without one names no instant.  In the years 0001
and 9999 the offset is zero, so every value's instant is in the years 0001
to 9999 and it has a normalised form."""

DURATION_PATTERN = f"^P({_DUR_DATE}|{_DUR_TIME}|[0-9]+W)$"
"""A ``Duration``: RFC 3339 appendix A, ``P3D``, ``PT1H30M``, ``P2W``."""

URI_PATTERN = (
    f"^[A-Za-z][A-Za-z0-9+.-]*:(//{_AUTHORITY}{_SEGMENTS}|/({_SEGMENT_NZ}{_SEGMENTS})?|{_SEGMENT_NZ}{_SEGMENTS})?"
    rf"(\?{_QUERY})?(#{_QUERY})?$"
)
"""A ``URI``: RFC 3986's ``URI``, a scheme and its hierarchical part (an
authority and a path, an absolute, rootless or empty path), an optional
query and fragment; ASCII."""

UUID_PATTERN = "^[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$"
"""A ``UUID``: ``8-4-4-4-12`` hexadecimal digits in either case."""

BYTES_PATTERN = "^([A-Za-z0-9_-]{4})*([A-Za-z0-9_-]{2}[AEIMQUYcgkosw048]|[A-Za-z0-9_-][AQgw])?$"
"""``Bytes``: base64url without padding (RFC 4648 section 5), in its one
spelling: the bits a last group leaves over are zero (section 3.5)."""

_STRING_PATTERNS: dict[str, str] = {
    "Date": DATE_PATTERN,
    "DateTime": DATETIME_PATTERN,
    "Duration": DURATION_PATTERN,
    "URI": URI_PATTERN,
    "UUID": UUID_PATTERN,
    "Bytes": BYTES_PATTERN,
}
"""The patterns of the six string scalars, each its type's whole validity.
The schema is ``"type": "string"``, the pattern and ``x-type``, and no
``format`` or ``contentEncoding``."""


def json_schema(t: ParamType) -> dict[str, Any]:
    """JSON Schema for a declared parameter type.

    ``T?`` admits ``null`` (:func:`_optional_schema`); structs close over
    their fields; an ``Integer`` is bounded by ±(2^53 − 1); a ``Decimal`` is
    a number or a plain decimal string, which normalisation turns into its
    canonical string; a string scalar is its pattern
    (:data:`_STRING_PATTERNS`); a ``Ref<K>`` is :func:`_ref_schema`.
    ``x-type`` (the name of the scalar, :data:`X_TYPE_SCALARS`, as ``x-ref``
    names ``K``) is an annotation, for forms, which nothing relies on.  No
    schema has ``format`` or ``contentEncoding``.
    """
    if isinstance(t, ScalarType):
        schema: dict[str, Any]
        if t.name == "JSON":
            # Any JSON value but ``null``: a null inside one is data.
            schema = {"anyOf": [{"type": kind} for kind in ("string", "number", "boolean", "object", "array")]}
        elif t.name == "Decimal" and t.precision is not None and t.scale is not None:
            schema = _digits_schema(t.precision, t.scale)
        elif t.name == "Decimal":
            # Submitted as a number or a decimal string; stored as the
            # normalised string, which the string branch admits.
            schema = {"anyOf": [{"type": "number"}, {"type": "string", "pattern": PLAIN_DECIMAL_PATTERN}]}
        elif t.name in _STRING_PATTERNS:
            schema = {"type": "string", "pattern": _STRING_PATTERNS[t.name]}
        elif t.name == "Float":
            schema = {"type": "number"}
        elif t.name == "Integer":
            schema = {"type": "integer", "minimum": -MAX_SAFE_INTEGER, "maximum": MAX_SAFE_INTEGER}
        elif t.name == "Boolean":
            schema = {"type": "boolean"}
        else:
            schema = {"type": "string"}
        if t.name in X_TYPE_SCALARS:
            schema["x-type"] = t.name
        return schema
    if isinstance(t, OptionalType):
        return _optional_schema(t)
    if isinstance(t, ListType):
        return {"type": "array", "items": json_schema(t.item)}
    if isinstance(t, RefType):
        return _ref_schema(t)
    if isinstance(t, EnumType):
        return {"type": "string", "enum": list(t.values)}
    # What is left is a struct type.
    return {
        "type": "object",
        "properties": {f.name: json_schema(f.type) for f in t.fields},
        "required": sorted_names(f.name for f in t.fields),
        "additionalProperties": False,
    }


_ONE_TYPE = "one type"
_ALTERNATIVES = "alternatives"
_WIDENED = "widened"


def _schema_shape(t: ParamType) -> str:
    """Which of three shapes the schema of *t* has, said from *t* alone:

    * one ``type`` that is a string: every type but those below;
    * alternatives under ``anyOf`` and no ``type``: ``JSON``, a ``Decimal``
      without digits, and ``T?`` when the schema of ``T`` is not of the
      first shape;
    * a ``type`` that is a list with ``"null"`` in it: ``T?`` when the
      schema of ``T`` is of the first shape."""
    if isinstance(t, OptionalType):
        return _WIDENED if _schema_shape(t.inner) == _ONE_TYPE else _ALTERNATIVES
    if isinstance(t, ScalarType):
        if t.name == "JSON" or (t.name == "Decimal" and (t.precision is None or t.scale is None)):
            return _ALTERNATIVES
    return _ONE_TYPE


def _optional_schema(t: OptionalType) -> dict[str, Any]:
    """The schema of ``T?``: that of ``T``, with ``null`` let in in the way
    that fits its shape (:func:`_schema_shape`)."""
    inner = json_schema(t.inner)
    shape = _schema_shape(t.inner)
    if shape == _ONE_TYPE:
        # The one type becomes a list of that type and "null".  An
        # enumeration also lists null among its values.
        widened: dict[str, Any] = {**inner, "type": [inner["type"], "null"]}
        if isinstance(t.inner, EnumType):
            widened["enum"] = [*inner["enum"], None]
        return widened
    if shape == _ALTERNATIVES:
        # Null is one more alternative, and the annotations stay beside them.
        return {**inner, "anyOf": [*inner["anyOf"], {"type": "null"}]}
    # ``T`` is itself optional and its ``type`` is already a list.
    return {"anyOf": [inner, {"type": "null"}]}


def digits_pattern(precision: int, scale: int) -> str:
    """The pattern of ``Decimal(precision, scale)``: an optional ``-``, at most ``precision - scale`` digits before the point and
    at most ``scale`` after it; ``0`` before the point when the two are equal,
    and no point at all when the scale is 0."""
    if scale == 0:
        return f"^-?[0-9]{{1,{precision}}}$"
    whole = "0" if scale == precision else f"[0-9]{{1,{precision - scale}}}"
    return rf"^-?{whole}(\.[0-9]{{1,{scale}}})?$"


def _digits_schema(precision: int, scale: int) -> dict[str, Any]:
    """``Decimal(p, s)``: a string only, its pattern the validity.  The three
    ``x-`` members are annotations."""
    return {
        "type": "string", "pattern": digits_pattern(precision, scale),
        "x-type": "Decimal", "x-precision": precision, "x-scale": scale,
    }


def _ref_schema(t: RefType) -> dict[str, Any]:
    """``Ref<K>``: a URI, as the scalar ``URI`` is (:data:`URI_PATTERN`), of
    any scheme.  ``x-ref`` names ``K``; it is an annotation, and nothing
    checks the value against it."""
    return {"type": "string", "pattern": URI_PATTERN, "x-ref": t.of}


# -- The check ------------------------------------------------------------------


def _ecma_regex(pattern: str) -> re.Pattern[str]:
    """*pattern* compiled to match as ECMA-262 does, the dialect JSON Schema
    names: a final ``$`` matches only at the end of the input, where Python's
    also matches before a final newline.  The patterns use no other construct
    whose meaning differs between the two."""
    if pattern.endswith("$") and not pattern.endswith("\\$"):
        pattern = pattern[:-1] + r"\Z"
    return re.compile(pattern)


# The fixed patterns, compiled once when the module is read.  They are
# constants: nothing is added to them later, and nothing else is kept.
_STRING_REGEXES: dict[str, re.Pattern[str]] = {name: _ecma_regex(pattern) for name, pattern in _STRING_PATTERNS.items()}
_URI_REGEX = _ecma_regex(URI_PATTERN)
_PLAIN_DECIMAL_REGEX = _ecma_regex(PLAIN_DECIMAL_PATTERN)


def _matches(value: Any, regex: re.Pattern[str]) -> bool:
    return isinstance(value, str) and regex.search(value) is not None


def has_digits(value: Any, precision: int, scale: int) -> bool:
    """Whether *value* is a string of ``Decimal(precision, scale)``.  It
    says by counting exactly what :func:`digits_pattern` says as a pattern:
    a plain decimal with at most ``precision - scale`` digits before the
    point and at most ``scale`` after it; ``0`` before the point when the
    two are equal; no point when the scale is 0."""
    if not _matches(value, _PLAIN_DECIMAL_REGEX):
        return False
    body = value[1:] if value.startswith("-") else value
    whole, point, places = body.partition(".")
    if scale == 0:
        return point == "" and len(whole) <= precision
    if scale == precision:
        if whole != "0":
            return False
    elif len(whole) > precision - scale:
        return False
    return len(places) <= scale


def _number(value: Any) -> bool:
    """A JSON number: a finite double (:func:`flint.model.values.double_of`).
    Never ``true`` or ``false``, never infinite or not-a-number, and never
    an integer too long for a double."""
    return double_of(value) is not None


MISSING = "missing"
"""A problem: a value must be at the place, and none is."""
NOT_EXPECTED = "not expected"
"""A problem: a member is at the place, and the form has no such member."""
WRONG_TYPE = "wrong type"
"""A problem: the value at the place is not of the type that belongs there."""


def problem(name: str, at: list[Any]) -> dict[str, Any]:
    """A problem, as data: which problem it is, and the place where it is.  The place
    is a list of steps from the top of what was checked: a string for a
    member of an object, a whole number for a position in a list.  A problem
    holds no text, not the faulty value (it is at the place) and not the
    type that was expected (the protocol has it)."""
    return {"problem": name, "at": list(at)}


def _is_scalar_value(value: Any, t: ScalarType) -> bool:
    name = t.name
    if name == "String":
        return isinstance(value, str)
    if name == "Boolean":
        return isinstance(value, bool)
    if name == "Integer":
        # A double with no fraction, within the range in which a double
        # holds every integer exactly.
        double = double_of(value)
        return double is not None and double.is_integer() and -MAX_SAFE_INTEGER <= double <= MAX_SAFE_INTEGER
    if name == "Float":
        return _number(value)
    if name == "Decimal" and t.precision is not None and t.scale is not None:
        return has_digits(value, t.precision, t.scale)
    if name == "Decimal":
        return _number(value) or _matches(value, _PLAIN_DECIMAL_REGEX)
    if name == "JSON":
        # Any JSON value but ``null``: a null inside one is data.  A number
        # inside one is held to the same rule as a number alone.
        return value is not None and is_json_value(value)
    return _matches(value, _STRING_REGEXES[name])


def type_problem(value: Any, t: ParamType, at: list[Any]) -> dict[str, Any] | None:
    """What keeps *value* from being a value of the declared type *t*, as a
    problem (:func:`problem`) whose place starts with *at*; ``None`` when
    nothing does.  The first problem is the answer: for a struct, the first
    field by name that is missing, then the first member by name that is no
    field, then inside each field, by name; for a list, its items in order.
    The order in which a struct's fields were declared is not read.

    ``T?`` admits ``null``; a list is a JSON array of its item's type; a
    struct is an object with exactly its fields; an enumeration is one of
    its strings; a ``Ref<K>`` is a URI, as the scalar ``URI`` is, whatever
    ``K``; a string scalar is its pattern (:data:`_STRING_PATTERNS`); an
    ``Integer`` is within ±(2^53 − 1); a ``Decimal`` is a number or a plain
    decimal string, and with declared digits a string of at most those
    digits; ``true`` and ``false`` are never numbers.  This says exactly
    what :func:`json_schema` writes as a schema.
    """
    if isinstance(t, OptionalType):
        return None if value is None else type_problem(value, t.inner, at)
    if isinstance(t, ScalarType):
        return None if _is_scalar_value(value, t) else problem(WRONG_TYPE, at)
    if isinstance(t, RefType):
        return None if _matches(value, _URI_REGEX) else problem(WRONG_TYPE, at)
    if isinstance(t, EnumType):
        return None if isinstance(value, str) and value in t.values else problem(WRONG_TYPE, at)
    if isinstance(t, ListType):
        if not isinstance(value, list):
            return problem(WRONG_TYPE, at)
        for i in range(len(value)):
            inner = type_problem(value[i], t.item, [*at, i])
            if inner is not None:
                return inner
        return None
    # What is left is a struct type.
    if not isinstance(value, dict):
        return problem(WRONG_TYPE, at)
    types = {f.name: f.type for f in t.fields}
    names = sorted_names(types)
    for name in names:
        if name not in value:
            return problem(MISSING, [*at, name])
    extra = sorted_names(str(k) for k in value if k not in types)
    if len(extra) > 0:
        return problem(NOT_EXPECTED, [*at, extra[0]])
    for name in names:
        inner = type_problem(value[name], types[name], [*at, name])
        if inner is not None:
            return inner
    return None


# -- Normalisation -------------------------------------------------------------


def with_places(plain: str, scale: int) -> str:
    """The normal form of a ``Decimal(p, s)``: the normalised decimal string
    *plain* written with exactly *scale* digits after the point, and with no
    point when the scale is 0.  ``9.9`` at two places is ``9.90`` and ``0`` is
    ``0.00``.

    *plain* has at most *scale* digits after the point: the check of the
    type (:func:`type_problem`) has accepted the value."""
    whole, _, places = plain.partition(".")
    if len(places) > scale:
        raise ValueError(f"{plain!r} has more than {scale} digits after the point")
    return whole if scale == 0 else f"{whole}.{places.ljust(scale, '0')}"


def normalize_value(value: Any, t: ParamType) -> Any:
    """*value*, which the check of the type (:func:`type_problem`) accepted
    for *t*, in the form it is stored and compared in:

    * a ``Decimal`` as its normalised string, and a ``Decimal(p, s)`` as
      that string with exactly ``s`` digits after the point
      (:func:`with_places`);
    * a ``DateTime`` as its timestamp in UTC;
    * a ``UUID`` in lower case;
    * a number, under ``Integer``, ``Float`` or inside a ``JSON`` value, as
      the double that it is, in the one form of
      :func:`flint.model.values.number_form`;
    * a number under ``Decimal`` as the shortest decimal string that reads
      back as its double.

    Anything else is returned as it is.  Every value the check accepts has a
    normal form, so this never fails for one.  A number that is not finite
    is no value of any type, so the check refuses it; one that reaches here
    unchecked is returned as it is.
    """
    if value is None:
        return None
    if isinstance(t, OptionalType):
        return normalize_value(value, t.inner)
    if isinstance(t, ScalarType):
        if t.name == "Decimal":
            if is_number(value):
                double = double_of(value)
                if double is None:
                    return value
                plain = normalize_decimal(number_form(double))
            else:
                plain = normalize_decimal(value)
            return plain if t.scale is None else with_places(plain, t.scale)
        if t.name == "DateTime":
            return normalize_datetime(value)
        if t.name == "UUID":
            return value.lower()
        if t.name in ("Float", "Integer"):
            double = double_of(value)
            return value if double is None else number_form(double)
        if t.name == "JSON":
            return _json_form(value)
        return value
    if isinstance(t, ListType):
        return [normalize_value(v, t.item) for v in value]
    if isinstance(t, StructType):
        types = {f.name: f.type for f in t.fields}
        return {k: normalize_value(v, types[k]) for k, v in value.items()}
    return value


def _json_form(value: Any) -> Any:
    """*value*, a JSON value, with every number in it as the double that it
    is (:func:`flint.model.values.number_form`), at any depth."""
    if is_number(value):
        double = double_of(value)
        return value if double is None else number_form(double)
    if isinstance(value, list):
        return [_json_form(v) for v in value]
    if isinstance(value, dict):
        return {k: _json_form(v) for k, v in value.items()}
    return value


def message_schema(message: MessageDefinition, protocol: Protocol) -> dict[str, Any]:
    """The JSON Schema of the values a sender supplies for *message*: a
    value for each parameter the message adorns ``out`` and for no other
    name, each of its declared type.  That is the rule the engine applies
    to the ``out`` of a transaction, written as a schema.

    A key the message mints is among them: the sender makes its value.  The
    ``required`` is by name, as the ``required`` of a struct is, so the
    schema is a function of the protocol and the message alone, whatever
    order the protocol's parts were written in;
    ``tests/wire/vectors/message_schemas.json`` holds it for every
    implementation.
    """
    param_defs = protocol.param_defs
    properties: dict[str, Any] = {}
    required: list[str] = []

    for mp in message.parameters:
        if mp.is_ != Designation.OUT:
            continue
        properties[mp.name] = json_schema(param_defs[mp.name].datatype)
        required.append(mp.name)
    required = sorted_names(required)

    return {
        "$schema": JSON_SCHEMA_DIALECT,
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }
