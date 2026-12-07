"""Runtime validation of JSON values against declared protocol parameter types.

Validates values directly against the model's :class:`~charter.model.models.ParamType`
AST rather than delegating to JSON Schema, reporting structured :class:`Problem`
diagnostics without prose. Equivalent JSON Schema generation lives in the
schema adapter and is cross-checked against this module by tests.
"""

from __future__ import annotations

import re
from typing import Any, TypedDict

from charter.model.models import (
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
from charter.model.names import sorted_names
from charter.model.patterns import PLAIN_DECIMAL_PATTERN, STRING_PATTERNS, URI_PATTERN
from charter.model.values import MAX_SAFE_INTEGER, double_of


class Problem(TypedDict):
    """Structured validation diagnostic without human-readable prose.

    Attributes:
        problem: Problem code (e.g. ``missing``, ``not expected``, ``wrong type``).
        at: Path from the validated root using ``str`` object keys and ``int`` list indices.
    """

    problem: str
    at: list[Any]


def _ecma_regex(pattern: str) -> re.Pattern[str]:
    """Compile ``pattern`` with ECMA-262 end-of-input semantics for JSON Schema parity.

    Replaces a trailing unescaped ``$`` with ``\\Z`` because Python's ``$``
    matches before a trailing newline whereas ECMA-262 ``$`` does not.
    """
    if pattern.endswith("$") and not pattern.endswith("\\$"):
        pattern = pattern[:-1] + r"\Z"
    return re.compile(pattern)


# Precompiled immutable pattern tables initialized once at import time.
_STRING_REGEXES: dict[Scalar, re.Pattern[str]] = {name: _ecma_regex(pattern) for name, pattern in STRING_PATTERNS.items()}
_URI_REGEX = _ecma_regex(URI_PATTERN)
_PLAIN_DECIMAL_REGEX = _ecma_regex(PLAIN_DECIMAL_PATTERN)


def _matches(value: Any, regex: re.Pattern[str]) -> bool:
    return isinstance(value, str) and regex.search(value) is not None


def has_digits(value: Any, precision: int, scale: int) -> bool:
    """Return whether ``value`` is a valid ``Decimal(precision, scale)`` string.

    Matches the exact language of :func:`charter.model.patterns.digits_pattern`:
    a plain decimal with at most ``precision - scale`` integer digits and at
    most ``scale`` fractional digits, requiring ``0`` before the decimal point
    when ``precision == scale`` and forbidding a decimal point when ``scale == 0``.
    """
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
    """Return whether ``value`` is a finite JSON number (excluding booleans)."""
    return double_of(value) is not None


MISSING = "missing"
"""Problem code: a required member is absent at ``at``."""
NOT_EXPECTED = "not expected"
"""Problem code: an undeclared member is present at ``at``."""
WRONG_TYPE = "wrong type"
"""Problem code: the value at ``at`` does not conform to its declared type."""


def problem(name: str, at: list[Any]) -> Problem:
    """Construct a :class:`Problem` record for code ``name`` at path ``at``."""
    return {"problem": name, "at": list(at)}


def _is_scalar_value(value: Any, t: ScalarType) -> bool:
    match t.name:
        case Scalar.STRING:
            return isinstance(value, str)
        case Scalar.BOOLEAN:
            return isinstance(value, bool)
        case Scalar.INTEGER:
            # Integral IEEE 754 double within the exact safe integer range ±(2^53 - 1).
            double = double_of(value)
            return double is not None and double.is_integer() and -MAX_SAFE_INTEGER <= double <= MAX_SAFE_INTEGER
        case Scalar.FLOAT:
            return _number(value)
        case Scalar.DECIMAL if t.precision is not None and t.scale is not None:
            return has_digits(value, t.precision, t.scale)
        case Scalar.DECIMAL:
            # Always represented as a decimal string, never a JSON number.
            return _matches(value, _PLAIN_DECIMAL_REGEX)
        case Scalar.JSON:
            # Any non-null JSON value; nested nulls and finite doubles are allowed.
            return value is not None and is_json_value(value)
        case name:
            return _matches(value, _STRING_REGEXES[name])    # remaining patterned string scalars


def type_problem(value: Any, t: ParamType, at: list[Any]) -> Problem | None:
    """Return the first type validation :class:`Problem` for ``value`` against ``t``, or ``None``.

    Traversal order is deterministic and independent of struct declaration
    order: for structs, checks missing fields by canonical name, then unexpected
    members by canonical name, then field values recursively by canonical name;
    for lists, checks elements by index.

    Type rules:
    * ``T?`` permits ``None`` or a valid ``T``.
    * ``List<T>`` requires a JSON list of ``T`` elements.
    * ``Struct`` requires a dict with exact declared field names.
    * ``Enum`` requires one of its declared string values.
    * ``Ref<K>`` requires a valid URI regardless of kind ``K``.
    * Patterned string scalars must match :data:`charter.model.patterns.STRING_PATTERNS`.
    * ``Integer`` requires an integral double within ±(2^53 − 1); booleans are rejected.
    * ``Decimal`` requires a plain decimal string (never a JSON number),
      enforcing ``(precision, scale)`` bounds when declared.

    Args:
        value: Candidate JSON value to validate.
        t: Declared parameter type.
        at: Path prefix from the validation root.

    Returns:
        First :class:`Problem` found, or ``None`` if ``value`` conforms to ``t``.

    Raises:
        TypeError: If ``t`` is not a recognized :class:`ParamType`.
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
    """Return the first problem validating ``value`` as a list of ``item`` elements."""
    if not isinstance(value, list):
        return problem(WRONG_TYPE, at)
    for i in range(len(value)):
        inner = type_problem(value[i], item, [*at, i])
        if inner is not None:
            return inner
    return None


def _struct_problem(value: Any, t: StructType, at: list[Any]) -> Problem | None:
    """Return the first problem validating ``value`` against ``StructType`` ``t`` in canonical name order."""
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
