"""How many values a type has (the specification's section 6.3).

A type of infinitely many values always has a new value.  A type of finitely
many values can run out (``docs/theory/one_line_walk_proofs.md``, section 8).
It was written for the decision of completion on one record, which went on
2026-12-01.  The verdict does not use it: the search has a count of its own
(:func:`flint.verifier.synthetic.domain_size`).  ``tests/verdict/test_peer_verdict.py``
uses it to know whether a walk can run out of the values of a key.

Three answers:

* *infinite*: ``String``, ``URI``, ``Bytes``, ``JSON``, ``Duration``, a
  ``Decimal`` with no declared digits, a reference, a list, and a struct or
  an optional of one of these;
* *finite, with its values*: ``Boolean``, an enumeration, a ``Decimal``
  with declared digits, and a struct or an optional of these, when the
  values are no more than the caller asks for;
* *finite, with too many values to list*: ``Integer``, ``Float``, ``Date``,
  ``DateTime`` and ``UUID``, and each type of the second answer that has
  more values than the caller asks for.

Each value that is listed is one that the check of the type accepts
(:func:`flint.model.check.type_problem`), in its normal form
(:func:`flint.model.normal_form.normalize_value`), and no two are equal.

:func:`flint.verifier.synthetic.domain_size` is an older helper for the
searches under LoST.  It answers "no limit" for the scalars of the third
answer and for a ``Decimal`` with digits.  Nothing here uses it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from itertools import product
from typing import Any

from flint.model.check import type_problem
from flint.model.models import EnumType, ListType, OptionalType, ParamType, RefType, Scalar, ScalarType, StructType
from flint.model.normal_form import normalize_value
from flint.verifier.synthetic import synthetic_value

INFINITE_SCALARS = (Scalar.STRING, Scalar.URI, Scalar.BYTES, Scalar.JSON, Scalar.DURATION)
"""The scalars that have infinitely many values (section 6.3 and the patterns of section 6.4)."""

TOO_MANY_SCALARS = (Scalar.INTEGER, Scalar.FLOAT, Scalar.DATE, Scalar.DATETIME, Scalar.UUID)
"""The scalars that have finitely many values, and more than a walk can list."""


LISTED = 4096
"""The most values of a finite type that :func:`distinct_values` lists to choose from."""


class NotEnoughValues(ValueError):
    """A type gave fewer different values than were asked for."""


@dataclass(frozen=True)
class Domain:
    """The values of one type (the module's doc)."""

    infinite: bool
    """The type has infinitely many values."""
    values: tuple[Any, ...] | None
    """Every value of the type, in normal form, when the type has finitely
    many and no more than were asked for; none otherwise."""

    @staticmethod
    def without_limit() -> Domain:
        return Domain(True, None)

    @staticmethod
    def too_many() -> Domain:
        return Domain(False, None)

    @staticmethod
    def of(values: list[Any], t: ParamType, most: int) -> Domain:
        """The domain of *t* whose candidate values are *values*: each is
        checked and put in its normal form, and equal ones are counted once."""
        seen: dict[str, Any] = {}
        for value in values:
            problem = type_problem(value, t, [])
            if problem is not None:
                raise ValueError(f"{value!r} is not a value of {t!r}: {problem}")
            normal = normalize_value(value, t)
            seen.setdefault(_text(normal), normal)
        if len(seen) > most:
            return Domain.too_many()
        return Domain(False, tuple(seen.values()))


def _text(value: Any) -> str:
    """One text for each value in normal form."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


def domain(t: ParamType, most: int) -> Domain:
    """The values of *t*, listed when *t* has *most* or fewer (the module's doc)."""
    match t:
        case ScalarType():
            return _scalar_domain(t, most)
        case EnumType(values=values):
            return Domain.of(list(values), t, most)
        case OptionalType(inner=inner):
            return _optional_domain(t, inner, most)
        case StructType():
            return _struct_domain(t, most)
        case ListType() | RefType():
            return Domain.without_limit()
        case _:
            raise TypeError(f"{t!r} is not a parameter type")


def _scalar_domain(t: ScalarType, most: int) -> Domain:
    match t.name:
        case Scalar.BOOLEAN:
            return Domain.of([False, True], t, most)
        case Scalar.DECIMAL if t.precision is not None and t.scale is not None:
            return _decimal_domain(t, t.precision, t.scale, most)
        case Scalar.DECIMAL:
            return Domain.without_limit()
        case name if name in INFINITE_SCALARS:
            return Domain.without_limit()
        case name if name in TOO_MANY_SCALARS:
            return Domain.too_many()
        case other:
            raise TypeError(f"{other!r} is not a scalar")


def _decimal_domain(t: ScalarType, precision: int, scale: int, most: int) -> Domain:
    """``Decimal(precision, scale)``: each whole number of units of the last
    place from ``-(10**precision - 1)`` to ``10**precision - 1``."""
    largest = 10**precision - 1
    if 2 * largest + 1 > most:
        return Domain.too_many()
    return Domain.of([_decimal_text(units, scale) for units in range(-largest, largest + 1)], t, most)


def _decimal_text(units: int, scale: int) -> str:
    """*units* of the last place as a decimal with *scale* digits after the point."""
    sign = "-" if units < 0 else ""
    whole, part = divmod(abs(units), 10**scale)
    if scale == 0:
        return f"{sign}{whole}"
    return f"{sign}{whole}.{str(part).rjust(scale, '0')}"


def _optional_domain(t: OptionalType, inner: ParamType, most: int) -> Domain:
    """``T?`` has the values of ``T`` and null."""
    found = domain(inner, most)
    if found.values is None:
        return found
    return Domain.of([None, *found.values], t, most)


def _struct_domain(t: StructType, most: int) -> Domain:
    """A struct has one value for each choice of a value for each field."""
    fields = [domain(field.type, most) for field in t.fields]
    if any(found.infinite for found in fields):
        return Domain.without_limit()
    count = 1
    for found in fields:
        if found.values is None:
            return Domain.too_many()
        count *= len(found.values)
        if count > most:
            return Domain.too_many()
    names = [field.name for field in t.fields]
    choices = product(*(found.values or () for found in fields))
    return Domain.of([dict(zip(names, chosen, strict=True)) for chosen in choices], t, most)


def distinct_values(t: ParamType, name: str, count: int) -> list[Any]:
    """*count* different values of *t* in normal form, for a parameter
    *name*.  Raises :class:`NotEnoughValues` when *t* has fewer."""
    found = domain(t, max(count, LISTED))
    if found.values is not None:
        if len(found.values) < count:
            raise NotEnoughValues(f"'{name}' has {len(found.values)} values, fewer than {count}")
        return list(found.values[:count])
    made: dict[str, Any] = {}
    tries = 0
    while len(made) < count:
        if tries > 4 * count + 8:
            raise NotEnoughValues(f"no {count} different values were made for '{name}'")
        normal = normalize_value(synthetic_value(t, name, tries), t)
        made.setdefault(_text(normal), normal)
        tries += 1
    return list(made.values())


__all__ = ["Domain", "NotEnoughValues", "distinct_values", "domain"]
