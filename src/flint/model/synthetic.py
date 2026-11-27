"""The values a verifier's search makes for a declared type.

The searches under LoST use them (:mod:`flint.verifier.search` and the
constraints).  The engine does not.
"""

from __future__ import annotations

import base64
from typing import Any

from flint.model.models import EnumType, ListType, OptionalType, ParamType, RefType, ScalarType


def _padded(text: str, width: int) -> str:
    """*text* with zeros before it up to *width* characters."""
    return text.rjust(width, "0")


def _date(n: int) -> str:
    """The *n*-th of the days 1 to 28 of each month from 0001-01."""
    year, month, day = 1 + n // 336, n // 28 % 12 + 1, n % 28 + 1
    return _padded(str(year), 4) + "-" + _padded(str(month), 2) + "-" + _padded(str(day), 2)


_STRING_SCALARS = ("Date", "DateTime", "Duration", "URI", "UUID", "Bytes")
"""The string scalars that have a pattern."""


def _string_value(scalar: str, name: str, n: int) -> str:
    """The *n*-th value of the string scalar *scalar*, one of
    :data:`_STRING_SCALARS`, for a parameter *name*: distinct for distinct
    *n*, and in normal form."""
    if scalar == "Date":
        return _date(n)
    if scalar == "DateTime":
        return _date(n) + "T00:00:00.000000Z"
    if scalar == "Duration":
        return f"P{n}D"
    if scalar == "URI":
        return f"https://verify.invalid/{name}_{n}"
    if scalar == "UUID":
        return "00000000-0000-0000-0000-" + _padded(format(n, "x"), 12)
    if scalar == "Bytes":
        # base64url without padding
        return base64.urlsafe_b64encode(f"{name}_{n}".encode()).decode().rstrip("=")
    raise ValueError(f"{scalar!r} is not a string scalar with a pattern")


def _digits(precision: int, scale: int, n: int) -> str:
    """The *n*-th value of ``Decimal(precision, scale)``: a string, as the
    type is sent, whole while the digits before the point hold it.

    The precision is up to 38, so ``10**precision`` does not fit in 64
    bits: a port needs a wide integer here, or works on the digits."""
    whole = precision - scale
    if whole > 0 and len(str(n + 1)) <= whole:
        return str(n + 1)
    if scale == 0:
        return str(n % (10**precision - 1) + 1)
    return "0." + _padded(str(n % (10**scale - 1) + 1), scale)


def synthetic_value(t: ParamType, name: str, n: int) -> Any:
    """The *n*-th value the search makes for a parameter *name* of type *t*.

    Every value is one *t*'s schema accepts (:func:`flint.model.schema.json_schema`),
    and distinct *n* give distinct values as far as *t* has them: a type
    with finitely many values (:func:`domain_size`) repeats after the last.
    A ``String`` is ``<name>_<n>``; the other string scalars
    are values of their patterns in normal form (:func:`_string_value`); a
    ``Decimal`` is a string of digits; ``T?`` is a value of ``T`` or, when ``T`` has
    finitely many values, null after the last of them (``T?`` widens ``T``
    by null, once however often ``?`` is written; a ``T`` without limit
    never needs it); a list holds *n* equal items; a struct takes its
    fields' values in mixed radix, a field with unboundedly many taking
    what is left; a ``Ref<K>`` is an ``https:`` reference, which any ``K``
    accepts.
    """
    if isinstance(t, ScalarType):
        if t.name == "Integer":
            return n + 1
        if t.name == "Decimal" and t.precision is not None and t.scale is not None:
            return _digits(t.precision, t.scale, n)
        if t.name == "Decimal":
            # A string, as the type is sent: the whole number n + 1.
            return str(n + 1)
        if t.name == "Float":
            return float(n + 1)
        if t.name == "Boolean":
            return n % 2 == 0
        if t.name == "JSON":
            return {name: n}
        if t.name in _STRING_SCALARS:
            return _string_value(t.name, name, n)
        return f"{name}_{n}"
    if isinstance(t, OptionalType):
        size = domain_size(t)
        if size is None or isinstance(t.inner, OptionalType):
            return synthetic_value(t.inner, name, n)
        return None if n % size == size - 1 else synthetic_value(t.inner, name, n % size)
    if isinstance(t, ListType):
        item = synthetic_value(t.item, name, 0)
        return [item for _ in range(n)]
    if isinstance(t, RefType):
        return f"https://verify.invalid/{name}_{n}"
    if isinstance(t, EnumType):
        return t.values[n % len(t.values)]
    # What is left is a struct type.
    struct: dict[str, Any] = {}
    rest = n
    for f in t.fields:
        size = domain_size(f.type)
        struct[f.name] = synthetic_value(f.type, f.name, rest if size is None else rest % size)
        rest = 0 if size is None else rest // size
    return struct


def domain_size(t: ParamType) -> int | None:
    """How many distinct values :func:`synthetic_value` makes for *t*, or
    ``None`` for unboundedly many."""
    if isinstance(t, ScalarType):
        return 2 if t.name == "Boolean" else None
    if isinstance(t, OptionalType):
        size = domain_size(t.inner)
        return size if size is None or isinstance(t.inner, OptionalType) else size + 1
    if isinstance(t, ListType | RefType):
        return None
    if isinstance(t, EnumType):
        return len(t.values)
    total: int | None = 1
    for f in t.fields:
        size = domain_size(f.type)
        if size is None:
            return None
        total = total * size
    return total
