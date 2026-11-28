"""The values a verifier's search makes for a declared type.

The searches under LoST use them (:mod:`flint.verifier.search` and the
constraints).  The engine does not.
"""

from __future__ import annotations

import base64
from typing import Any

from flint.model.models import EnumType, ListType, OptionalType, ParamType, RefType, Scalar, ScalarType, StructType


def _padded(text: str, width: int) -> str:
    """*text* with zeros before it up to *width* characters."""
    return text.rjust(width, "0")


def _date(n: int) -> str:
    """The *n*-th of the days 1 to 28 of each month from 0001-01."""
    year, month, day = 1 + n // 336, n // 28 % 12 + 1, n % 28 + 1
    return _padded(str(year), 4) + "-" + _padded(str(month), 2) + "-" + _padded(str(day), 2)


_STRING_SCALARS = (Scalar.DATE, Scalar.DATETIME, Scalar.DURATION, Scalar.URI, Scalar.UUID, Scalar.BYTES)
"""The string scalars that have a pattern."""


def _string_value(scalar: Scalar, name: str, n: int) -> str:
    """The *n*-th value of the string scalar *scalar*, one of
    :data:`_STRING_SCALARS`, for a parameter *name*: distinct for distinct
    *n*, and in normal form."""
    match scalar:
        case Scalar.DATE:
            return _date(n)
        case Scalar.DATETIME:
            return _date(n) + "T00:00:00.000000Z"
        case Scalar.DURATION:
            return f"P{n}D"
        case Scalar.URI:
            return f"https://verify.invalid/{name}_{n}"
        case Scalar.UUID:
            return "00000000-0000-0000-0000-" + _padded(format(n, "x"), 12)
        case Scalar.BYTES:
            # base64url without padding
            return base64.urlsafe_b64encode(f"{name}_{n}".encode()).decode().rstrip("=")
        case _:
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

    Every value is one that the check of *t* accepts
    (:func:`flint.model.check.type_problem`), and so does its JSON Schema,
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
    match t:
        case ScalarType():
            return _scalar_value(t, name, n)
        case OptionalType(inner=inner):
            size = domain_size(t)
            if size is None or isinstance(inner, OptionalType):
                return synthetic_value(inner, name, n)
            return None if n % size == size - 1 else synthetic_value(inner, name, n % size)
        case ListType(item=item):
            made = synthetic_value(item, name, 0)
            return [made for _ in range(n)]
        case RefType():
            return f"https://verify.invalid/{name}_{n}"
        case EnumType(values=values):
            return values[n % len(values)]
        case StructType(fields=fields):
            # The fields' values in mixed radix: a field with unboundedly
            # many values takes what is left.
            struct: dict[str, Any] = {}
            rest = n
            for struct_field in fields:
                size = domain_size(struct_field.type)
                struct[struct_field.name] = synthetic_value(struct_field.type, struct_field.name, rest if size is None else rest % size)
                rest = 0 if size is None else rest // size
            return struct
        case _:
            raise TypeError(f"{t!r} is not a parameter type")


def _scalar_value(t: ScalarType, name: str, n: int) -> Any:
    """The *n*-th value of the scalar *t* for a parameter *name*."""
    match t.name:
        case Scalar.INTEGER:
            return n + 1
        case Scalar.DECIMAL if t.precision is not None and t.scale is not None:
            return _digits(t.precision, t.scale, n)
        case Scalar.DECIMAL:
            # A string, as the type is sent: the whole number n + 1.
            return str(n + 1)
        case Scalar.FLOAT:
            return float(n + 1)
        case Scalar.BOOLEAN:
            return n % 2 == 0
        case Scalar.JSON:
            return {name: n}
        case scalar if scalar in _STRING_SCALARS:
            return _string_value(scalar, name, n)
        case _:
            return f"{name}_{n}"    # a String


def domain_size(t: ParamType) -> int | None:
    """How many distinct values :func:`synthetic_value` makes for *t*, or
    ``None`` for unboundedly many."""
    match t:
        case ScalarType(name=name):
            return 2 if name is Scalar.BOOLEAN else None
        case OptionalType(inner=inner):
            size = domain_size(inner)
            return size if size is None or isinstance(inner, OptionalType) else size + 1
        case ListType() | RefType():
            return None
        case EnumType(values=values):
            return len(values)
        case StructType(fields=fields):
            total = 1
            for struct_field in fields:
                size = domain_size(struct_field.type)
                if size is None:
                    return None
                total = total * size
            return total
        case _:
            raise TypeError(f"{t!r} is not a parameter type")
