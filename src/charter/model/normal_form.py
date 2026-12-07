"""Canonical value normalization for storage and equality comparison.

:func:`normalize_value` converts values that have already passed type validation
(:func:`charter.model.check.type_problem`) into their canonical representation.
Decimal and timestamp normalizers (:func:`normalize_decimal`,
:func:`normalize_datetime`) operate purely on string representations to avoid
floating-point rounding.
"""

from __future__ import annotations

import re
from typing import Any

from charter.model.models import EnumType, ListType, OptionalType, ParamType, RefType, Scalar, ScalarType, StructType
from charter.model.patterns import PLAIN_DECIMAL_PATTERN
from charter.model.values import double_of, is_number, number_form

_PLAIN_DECIMAL_RE = re.compile(PLAIN_DECIMAL_PATTERN)


def _normalized_plain(text: str) -> str:
    """Strip redundant leading/trailing zeros from a validated plain decimal string, normalizing ``-0`` to ``0``."""
    negative = text.startswith("-")
    body = text[1:] if negative else text
    whole, _, places = body.partition(".")
    while len(whole) > 1 and whole.startswith("0"):
        whole = whole[1:]
    while places.endswith("0"):
        places = places[:-1]
    if whole == "0" and places == "":
        return "0"
    plain = whole if places == "" else whole + "." + places
    return "-" + plain if negative else plain


def normalize_decimal(value: str) -> str:
    """Normalize a plain decimal string without numeric conversion.

    Strips redundant leading integer zeros, trailing fractional zeros, and
    trailing decimal points, and normalizes negative zero to ``"0"``. Operates
    strictly on text because IEEE 754 doubles cannot preserve arbitrary decimal
    precision.

    Args:
        value: Plain decimal string (optional ``-``, digits, optional ``.digits``).

    Returns:
        Normalized plain decimal string.

    Raises:
        TypeError: If ``value`` is not a ``str``.
        ValueError: If ``value`` does not match the plain decimal pattern.
    """
    if not isinstance(value, str):
        raise TypeError("a decimal is a string")
    if not _PLAIN_DECIMAL_RE.fullmatch(value):
        raise ValueError(f"{value!r} is not a decimal string")
    return _normalized_plain(value)


def _days_in(year: int, month: int) -> int:
    """Return the number of days in ``month`` of Gregorian ``year``."""
    if month == 2:
        leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
        return 29 if leap else 28
    if month in (4, 6, 9, 11):
        return 30
    return 31


def _padded(number: int, width: int) -> str:
    """Zero-pad non-negative integer ``number`` on the left to ``width`` digits."""
    return str(number).rjust(width, "0")


def normalize_datetime(value: str) -> str:
    """Normalize a validated RFC 3339 ``DateTime`` string to UTC with ``Z`` and 6 fractional digits.

    Example: ``"2026-11-04T09:30:00.250000Z"``.

    Assumes ``value`` has already passed :func:`charter.model.check.type_problem`
    (valid RFC 3339 with offset, zero-only digits beyond microsecond precision,
    and zero offset in boundary years 0001 and 9999), so shifting to UTC
    requires no rounding and remains within years 0001–9999.
    """
    year, month, day = int(value[0:4]), int(value[5:7]), int(value[8:10])
    hour, minute, second = int(value[11:13]), int(value[14:16]), value[17:19]
    rest = value[19:]
    fraction = ""
    if rest.startswith("."):
        end = 1
        while end < len(rest) and rest[end] in "0123456789":
            end += 1
        fraction = rest[1:end][:6]
        rest = rest[end:]
    fraction = fraction.ljust(6, "0")
    offset = 0      # in minutes, east of UTC
    if rest != "Z":
        offset = int(rest[1:3]) * 60 + int(rest[4:6])
        if rest[0] == "-":
            offset = -offset
    minutes = hour * 60 + minute - offset
    if minutes < 0:
        minutes += 24 * 60
        day -= 1
        if day < 1:
            month -= 1
            if month < 1:
                month = 12
                year -= 1
            day = _days_in(year, month)
    elif minutes >= 24 * 60:
        minutes -= 24 * 60
        day += 1
        if day > _days_in(year, month):
            day = 1
            month += 1
            if month > 12:
                month = 1
                year += 1
    date = _padded(year, 4) + "-" + _padded(month, 2) + "-" + _padded(day, 2)
    time = _padded(minutes // 60, 2) + ":" + _padded(minutes % 60, 2) + ":" + second
    return date + "T" + time + "." + fraction + "Z"


def with_places(plain: str, scale: int) -> str:
    """Pad normalized decimal string ``plain`` to exactly ``scale`` fractional digits.

    Omits the decimal point when ``scale == 0``. Expects ``plain`` to have at
    most ``scale`` fractional digits (as guaranteed after type validation).

    Raises:
        ValueError: If ``plain`` has more than ``scale`` fractional digits.
    """
    whole, _, places = plain.partition(".")
    if len(places) > scale:
        raise ValueError(f"{plain!r} has more than {scale} digits after the point")
    return whole if scale == 0 else f"{whole}.{places.ljust(scale, '0')}"


def normalize_value(value: Any, t: ParamType) -> Any:
    """Normalize a type-validated ``value`` for parameter type ``t``.

    Normalization rules:
    * ``Decimal``: normalized plain decimal string; ``Decimal(p, s)`` padded to
      exactly ``s`` fractional digits (:func:`with_places`).
    * ``DateTime``: UTC RFC 3339 with ``Z`` and 6 fractional digits.
    * ``UUID``: lowercase hexadecimal.
    * ``Integer``, ``Float``, and numbers inside ``JSON``: canonical double form
      via :func:`charter.model.values.number_form` (``Decimal`` is a string and
      unaffected).
    * All other validated values are returned unchanged.

    Args:
        value: Value previously accepted by :func:`charter.model.check.type_problem`.
        t: Declared parameter type.

    Returns:
        Normalized value ready for storage and equality comparison.

    Raises:
        TypeError: If ``t`` is not a recognized :class:`ParamType`.
    """
    if value is None:
        return None
    match t:
        case OptionalType(inner=inner):
            return normalize_value(value, inner)
        case ScalarType():
            return _normalize_scalar(value, t)
        case ListType(item=item):
            return [normalize_value(entry, item) for entry in value]
        case StructType(fields=fields):
            types = {struct_field.name: struct_field.type for struct_field in fields}
            return {name: normalize_value(member, types[name]) for name, member in value.items()}
        case RefType() | EnumType():
            return value
        case _:
            raise TypeError(f"{t!r} is not a parameter type")


def _normalize_scalar(value: Any, t: ScalarType) -> Any:
    match t.name:
        case Scalar.DECIMAL:
            plain = normalize_decimal(value)
            return plain if t.scale is None else with_places(plain, t.scale)
        case Scalar.DATETIME:
            return normalize_datetime(value)
        case Scalar.UUID:
            return value.lower()
        case Scalar.FLOAT | Scalar.INTEGER:
            double = double_of(value)
            return value if double is None else number_form(double)
        case Scalar.JSON:
            return _json_form(value)
        case _:
            return value


def _json_form(value: Any) -> Any:
    """Recursively normalize all numbers in a JSON value via :func:`charter.model.values.number_form`."""
    if is_number(value):
        double = double_of(value)
        return value if double is None else number_form(double)
    if isinstance(value, list):
        return [_json_form(v) for v in value]
    if isinstance(value, dict):
        return {k: _json_form(v) for k, v in value.items()}
    return value
