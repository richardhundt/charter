"""The check of a value against its declared type.

A message's out values are accepted when there is a value for each out
parameter and no other, and each is a value of its parameter's declared type
(:func:`type_problem`, one case for each ``type`` a type has).  That is the
whole rule, and it is the engine's own: it reads the declared types, not a
schema.  What is wrong is reported as data, which problem it is and the
place (:func:`problem`), and never as a text.

Nothing here writes or runs a JSON Schema.  An adapter writes the same rule
as one, and the tests hold the two together, value by value.
"""

from __future__ import annotations

import re
from typing import Any, TypedDict

from flint.model.models import (
    EnumType,
    is_json_value,
    ListType,
    OptionalType,
    ParamType,
    StructType,
    RefType,
    Scalar,
    ScalarType,
)
from flint.model.names import sorted_names
from flint.model.patterns import PLAIN_DECIMAL_PATTERN, STRING_PATTERNS, URI_PATTERN
from flint.model.values import MAX_SAFE_INTEGER, double_of


class Problem(TypedDict):
    """One thing that is wrong with a value, as data: which problem it is,
    and the place, a list of steps from the top of what was checked (a
    string for a member of an object, a whole number for a position in a
    list)."""

    problem: str
    at: list[Any]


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
_STRING_REGEXES: dict[Scalar, re.Pattern[str]] = {name: _ecma_regex(pattern) for name, pattern in STRING_PATTERNS.items()}
_URI_REGEX = _ecma_regex(URI_PATTERN)
_PLAIN_DECIMAL_REGEX = _ecma_regex(PLAIN_DECIMAL_PATTERN)


def _matches(value: Any, regex: re.Pattern[str]) -> bool:
    return isinstance(value, str) and regex.search(value) is not None


def has_digits(value: Any, precision: int, scale: int) -> bool:
    """Whether *value* is a string of ``Decimal(precision, scale)``.  It
    says by counting exactly what
    :func:`flint.model.patterns.digits_pattern` says as a pattern:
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


def problem(name: str, at: list[Any]) -> Problem:
    """A problem, as data: which problem it is, and the place where it is.  The place
    is a list of steps from the top of what was checked: a string for a
    member of an object, a whole number for a position in a list.  A problem
    holds no text, not the faulty value (it is at the place) and not the
    type that was expected (the protocol has it)."""
    return {"problem": name, "at": list(at)}


def _is_scalar_value(value: Any, t: ScalarType) -> bool:
    match t.name:
        case Scalar.STRING:
            return isinstance(value, str)
        case Scalar.BOOLEAN:
            return isinstance(value, bool)
        case Scalar.INTEGER:
            # A double with no fraction, within the range in which a double
            # holds every integer exactly.
            double = double_of(value)
            return double is not None and double.is_integer() and -MAX_SAFE_INTEGER <= double <= MAX_SAFE_INTEGER
        case Scalar.FLOAT:
            return _number(value)
        case Scalar.DECIMAL if t.precision is not None and t.scale is not None:
            return has_digits(value, t.precision, t.scale)
        case Scalar.DECIMAL:
            # A string only, with or without declared digits.
            return _matches(value, _PLAIN_DECIMAL_REGEX)
        case Scalar.JSON:
            # Any JSON value but ``null``: a null inside one is data.  A
            # number inside one is held to the same rule as a number alone.
            return value is not None and is_json_value(value)
        case name:
            return _matches(value, _STRING_REGEXES[name])    # one of the six string scalars


def type_problem(value: Any, t: ParamType, at: list[Any]) -> Problem | None:
    """What keeps *value* from being a value of the declared type *t*, as a
    problem (:func:`problem`) whose place starts with *at*; ``None`` when
    nothing does.  The first problem is the answer: for a struct, the first
    field by name that is missing, then the first member by name that is no
    field, then inside each field, by name; for a list, its items in order.
    The order in which a struct's fields were declared is not read.

    ``T?`` admits ``null``; a list is a JSON array of its item's type; a
    struct is an object with exactly its fields; an enumeration is one of
    its strings; a ``Ref<K>`` is a URI, as the scalar ``URI`` is, whatever
    ``K``; a string scalar is its pattern
    (:data:`flint.model.patterns.STRING_PATTERNS`); an
    ``Integer`` is within ±(2^53 − 1); a ``Decimal`` is a plain decimal
    string and never a number, and with declared digits a string of at most
    those digits; ``true`` and ``false`` are never numbers.
    """
    match t:
        case OptionalType(inner=inner):
            return None if value is None else type_problem(value, inner, at)
        case ScalarType():
            return None if _is_scalar_value(value, t) else problem(WRONG_TYPE, at)
        case RefType():
            return None if _matches(value, _URI_REGEX) else problem(WRONG_TYPE, at)
        case EnumType(values=values):
            return None if isinstance(value, str) and value in values else problem(WRONG_TYPE, at)
        case ListType(item=item):
            return _list_problem(value, item, at)
        case StructType():
            return _struct_problem(value, t, at)
        case _:
            raise TypeError(f"{t!r} is not a parameter type")


def _list_problem(value: Any, item: ParamType, at: list[Any]) -> Problem | None:
    """The first problem of *value* as a list of *item*: it is no list, or
    the first of its items, in order, that has a problem."""
    if not isinstance(value, list):
        return problem(WRONG_TYPE, at)
    for i in range(len(value)):
        inner = type_problem(value[i], item, [*at, i])
        if inner is not None:
            return inner
    return None


def _struct_problem(value: Any, t: StructType, at: list[Any]) -> Problem | None:
    """The first problem of *value* as a struct of type *t*: it is no
    object; the first field by name that is missing; the first member by
    name that is no field; then inside each field, by name."""
    if not isinstance(value, dict):
        return problem(WRONG_TYPE, at)
    types = {struct_field.name: struct_field.type for struct_field in t.fields}
    names = sorted_names(types)
    for name in names:
        if name not in value:
            return problem(MISSING, [*at, name])
    extra = sorted_names(str(member) for member in value if member not in types)
    if len(extra) > 0:
        return problem(NOT_EXPECTED, [*at, extra[0]])
    for name in names:
        inner = type_problem(value[name], types[name], [*at, name])
        if inner is not None:
            return inner
    return None
