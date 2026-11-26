"""The values a verifier's search makes for a declared type.

The searches under LoST use them (:mod:`flint.verifier.search` and the
constraints).  The Rust plane has the same module
(``flint_wire::synthetic``).
"""

from __future__ import annotations

import base64
from collections.abc import Callable
from typing import Any

from flint.model.models import EnumType, ListType, OptionalType, ParamType, RefType, ScalarType


def _date(n: int) -> str:
    """The *n*-th of the days 1 to 28 of each month from 0001-01."""
    return f"{1 + n // 336:04}-{n // 28 % 12 + 1:02}-{n % 28 + 1:02}"


_STRING_VALUES: dict[str, Callable[[str, int], str]] = {
    "Date": lambda name, n: _date(n),
    "DateTime": lambda name, n: f"{_date(n)}T00:00:00.000000Z",
    "Duration": lambda name, n: f"P{n}D",
    "URI": lambda name, n: f"https://verify.invalid/{name}_{n}",
    "UUID": lambda name, n: f"00000000-0000-0000-0000-{n:012x}",
    "Bytes": lambda name, n: base64.urlsafe_b64encode(f"{name}_{n}".encode()).decode().rstrip("="),
}
"""The *n*-th value of each string scalar with a pattern (record 0029), for
a parameter *name*: distinct for distinct *n*, and normalised."""


def _digits(precision: int, scale: int, n: int) -> str:
    """The *n*-th value of ``Decimal(precision, scale)``: a string, as the
    type is sent, whole while the digits before the point hold it."""
    whole = precision - scale
    if whole and len(str(n + 1)) <= whole:
        return str(n + 1)
    if scale == 0:
        return str(n % (10**precision - 1) + 1)
    return f"0.{n % (10**scale - 1) + 1:0{scale}d}"


def synthetic_value(t: ParamType, name: str, n: int) -> Any:
    """The *n*-th value the search makes for a parameter *name* of type *t*.

    Every value is one *t*'s schema accepts (:func:`flint.model.schema.json_schema`),
    and distinct *n* give distinct values as far as *t* has them: a type
    with finitely many values (:func:`domain_size`) repeats after the last.
    A ``String`` is ``<name>_<n>``; the other string scalars
    are values of their patterns in normalised form (:data:`_STRING_VALUES`);
    a ``Decimal`` is a number; ``T?`` is a value of ``T``
    or, when ``T`` has finitely many values, null after the last of them
    (R-6.3-1: ``T?`` widens ``T`` by null, once however often ``?`` is
    written; an unlimited ``T`` never needs it); a list holds *n* items; a record takes its fields' values in
    mixed radix, a field with unboundedly many taking what is left; a
    ``Ref<K>`` is an ``https:`` reference, which any ``K`` accepts.
    """
    if isinstance(t, ScalarType):
        if t.name == "Integer":
            return n + 1
        if t.name == "Decimal" and t.precision is not None and t.scale is not None:
            return _digits(t.precision, t.scale, n)
        if t.name in ("Decimal", "Float"):
            return float(n + 1)
        if t.name == "Boolean":
            return n % 2 == 0
        if t.name == "JSON":
            return {name: n}
        if t.name in _STRING_VALUES:
            return _STRING_VALUES[t.name](name, n)
        return f"{name}_{n}"
    if isinstance(t, OptionalType):
        size = domain_size(t)
        if size is None or isinstance(t.inner, OptionalType):
            return synthetic_value(t.inner, name, n)
        return None if n % size == size - 1 else synthetic_value(t.inner, name, n % size)
    if isinstance(t, ListType):
        return [synthetic_value(t.item, name, 0)] * n
    if isinstance(t, RefType):
        return f"https://verify.invalid/{name}_{n}"
    if isinstance(t, EnumType):
        return t.values[n % len(t.values)]
    record: dict[str, Any] = {}
    rest = n
    for f in t.fields:
        size = domain_size(f.type)
        record[f.name] = synthetic_value(f.type, f.name, rest if size is None else rest % size)
        rest = 0 if size is None else rest // size
    return record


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
