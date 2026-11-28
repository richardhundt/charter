"""The normal form of a value: the form in which an accepted value is stored
and compared.

:func:`normalize_value` puts a value that the check accepted
(:func:`flint.model.check.type_problem`) in its normal form.  A decimal and a
timestamp have normal forms of their own (:func:`normalize_decimal`,
:func:`normalize_datetime`); both work on the text and read no number.
"""

from __future__ import annotations

import re
from typing import Any

from flint.model.models import EnumType, ListType, OptionalType, ParamType, RefType, Scalar, ScalarType, StructType
from flint.model.patterns import PLAIN_DECIMAL_PATTERN
from flint.model.values import double_of, is_number, number_form

_PLAIN_DECIMAL_RE = re.compile(PLAIN_DECIMAL_PATTERN)


def _normalized_plain(text: str) -> str:
    """The normalised form of *text*, a plain decimal (an optional ``-``,
    digits, and optionally a point and digits): no zero before the first
    digit but the one before the point, no zero after the last digit behind
    the point, no point with nothing behind it, and zero as ``0`` with no
    sign."""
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
    """The normalised decimal string of *value*, a plain decimal.

    Optional ``-``, digits, optional ``.`` and digits; no exponent, no
    leading zeros but the one before the point, no trailing zeros after
    it, no trailing point, ``-0`` as ``0``.  The string is normalised as
    text and never read as a number: a ``Decimal`` is always a string,
    because a JSON number is a double and cannot carry exact digits.

    Raises :class:`ValueError` for a string that is not a plain decimal and
    :class:`TypeError` for anything that is not a string.
    """
    if not isinstance(value, str):
        raise TypeError("a decimal is a string")
    if not _PLAIN_DECIMAL_RE.fullmatch(value):
        raise ValueError(f"{value!r} is not a decimal string")
    return _normalized_plain(value)


def _days_in(year: int, month: int) -> int:
    """The days of *month* in *year*: February has 29 in a leap year, a
    year divisible by 4 and not by 100 unless by 400."""
    if month == 2:
        leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
        return 29 if leap else 28
    if month in (4, 6, 9, 11):
        return 30
    return 31


def _padded(number: int, width: int) -> str:
    """*number*, which is not negative, in base ten with zeros before it up
    to *width* digits."""
    return str(number).rjust(width, "0")


def normalize_datetime(value: str) -> str:
    """The normalised form of a ``DateTime``: the instant *value* names, as
    RFC 3339 in UTC with ``Z`` and six fractional digits,
    ``2026-11-04T09:30:00.250000Z``.

    *value* is one the type's pattern accepts (an RFC 3339 ``date-time`` with
    an offset, fractional digits past the sixth only zeros, and in the years
    0001 and 9999 a zero offset), so reading it keeps six fractional digits
    and rounds nothing, and its instant is in the years 0001 to 9999.  A
    *value* of another shape is not checked here; the check of the type
    comes first.

    The steps: read the fields by their places; take the offset from the
    hour and the minute; when that passes midnight, move the date one day,
    and with it the month and the year when the day passes the end of one.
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
    """The normal form of a ``Decimal(p, s)``: the normalised decimal string
    *plain* written with exactly *scale* digits after the point, and with no
    point when the scale is 0.  ``9.9`` at two places is ``9.90`` and ``0`` is
    ``0.00``.

    *plain* has at most *scale* digits after the point: the check of the
    type (:func:`flint.model.check.type_problem`) has accepted the value."""
    whole, _, places = plain.partition(".")
    if len(places) > scale:
        raise ValueError(f"{plain!r} has more than {scale} digits after the point")
    return whole if scale == 0 else f"{whole}.{places.ljust(scale, '0')}"


def normalize_value(value: Any, t: ParamType) -> Any:
    """*value*, which the check of the type
    (:func:`flint.model.check.type_problem`) accepted for *t*, in the form it is stored and compared in:

    * a ``Decimal`` as its normalised string, and a ``Decimal(p, s)`` as
      that string with exactly ``s`` digits after the point
      (:func:`with_places`);
    * a ``DateTime`` as its timestamp in UTC;
    * a ``UUID`` in lower case;
    * a number, under ``Integer``, ``Float`` or inside a ``JSON`` value, as
      the double that it is, in the one form of
      :func:`flint.model.values.number_form`;
      A ``Decimal`` is a string, so it is not among them.

    Anything else is returned as it is.  Every value the check accepts has a
    normal form, so this never fails for one.  A number that is not finite
    is no value of any type, so the check refuses it; one that reaches here
    unchecked is returned as it is.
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
