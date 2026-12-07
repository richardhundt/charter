"""Deterministic synthetic value generation for declared protocol parameter types.

Used by the LoST verifiers (:mod:`charter.verifier.search` and
:mod:`charter.verifier.constraints`). Runtime engines do not import this module.
"""

from __future__ import annotations

import base64
from typing import Any

from charter.model.models import EnumType, ListType, OptionalType, ParamType, RefType, Scalar, ScalarType, StructType


def _padded(text: str, width: int) -> str:
    """Left-pad ``text`` with zeros to ``width`` characters."""
    return text.rjust(width, "0")


def _date(n: int) -> str:
    """Return the ``n``-th ISO date cycling days 1..28 of each month from ``0001-01-01``."""
    year, month, day = 1 + n // 336, n // 28 % 12 + 1, n % 28 + 1
    return _padded(str(year), 4) + "-" + _padded(str(month), 2) + "-" + _padded(str(day), 2)


_STRING_SCALARS = (Scalar.DATE, Scalar.DATETIME, Scalar.DURATION, Scalar.URI, Scalar.UUID, Scalar.BYTES)
"""Pattern-constrained string scalar types."""


def _string_value(scalar: Scalar, name: str, n: int) -> str:
    """Generate the ``n``-th canonical string value for a pattern-constrained scalar."""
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
            # Unpadded base64url encoding.
            return base64.urlsafe_b64encode(f"{name}_{n}".encode()).decode().rstrip("=")
        case _:
            raise ValueError(f"{scalar!r} is not a string scalar with a pattern")


def _digits(precision: int, scale: int, n: int) -> str:
    """Generate the ``n``-th wire-format string for ``Decimal(precision, scale)``.

    Uses whole-number strings while they fit in ``precision - scale`` integer
    digits, then wraps within the representable positive range. Because
    ``precision`` can reach 38, ``10**precision`` exceeds 64-bit integers; ports
    to fixed-width integer languages require arbitrary-precision arithmetic or
    digit-level manipulation.
    """
    whole = precision - scale
    if whole > 0 and len(str(n + 1)) <= whole:
        return str(n + 1)
    if scale == 0:
        return str(n % (10**precision - 1) + 1)
    return "0." + _padded(str(n % (10**scale - 1) + 1), scale)


def synthetic_value(t: ParamType, name: str, n: int) -> Any:
    """Generate the ``n``-th synthetic value for parameter ``name`` of type ``t``.

    Every generated value satisfies :func:`charter.model.check.type_problem` and
    its corresponding JSON Schema. Distinct indices ``n`` yield distinct values
    up to :func:`domain_size`; finite domains wrap modulo their size.

    Encoding rules by type:
        * ``String``: ``<name>_<n>``.
        * Pattern-constrained string scalars: canonical values via :func:`_string_value`.
        * ``Decimal``: decimal digit strings.
        * ``T?``: values of ``T``, plus ``None`` at the final index if ``T`` is
          finite (nested ``?`` adds ``None`` at most once; unbounded ``T`` never
          emits ``None``).
        * ``List``: ``n`` copies of the 0-th item value.
        * ``Struct``: mixed-radix encoding across fields, giving the remaining
          quotient to the first unbounded field.
        * ``Ref<K>``: an ``https:`` URI valid for any referent kind ``K``.

    Args:
        t: Declared parameter type.
        name: Parameter name used to construct deterministic identifiers.
        n: Non-negative ordinal index of the synthetic value.

    Returns:
        A valid value of type ``t``.

    Raises:
        TypeError: If ``t`` is not a recognized parameter type.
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
            # Mixed-radix decomposition across fields; an unbounded field consumes the remainder.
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
    """Return the ``n``-th synthetic value for scalar type ``t``."""
    match t.name:
        case Scalar.INTEGER:
            return n + 1
        case Scalar.DECIMAL if t.precision is not None and t.scale is not None:
            return _digits(t.precision, t.scale, n)
        case Scalar.DECIMAL:
            # Wire format for unconstrained Decimal is a string; emit whole number n + 1.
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
            return f"{name}_{n}"    # String


def domain_size(t: ParamType) -> int | None:
    """Return the number of distinct values :func:`synthetic_value` generates for ``t``.

    Args:
        t: Declared parameter type.

    Returns:
        The exact finite cardinality for ``Boolean``, enums, and finite
        optionals/structs, or ``None`` if synthetic generation is unbounded.

    Raises:
        TypeError: If ``t`` is not a recognized parameter type.
    """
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
