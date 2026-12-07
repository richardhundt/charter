"""Type domain cardinality and enumeration (Specification section 6.3).

Infinite types always admit fresh values, whereas finite types can be exhausted
(``docs/theory/one_line_walk_proofs.md``, section 8). Originally written for the
single-record completion decision removed on 2026-12-01, this module is not used
by :mod:`charter.verifier.verdict` (the search uses
:func:`charter.verifier.synthetic.domain_size`); ``tests/verdict/test_peer_verdict.py``
uses it to detect whether a walk can exhaust a key's domain.

Each type falls into one of three categories:

* *infinite*: ``String``, ``URI``, ``Bytes``, ``JSON``, ``Duration``,
  unconstrained ``Decimal``, references, lists, and any struct or optional
  containing an infinite type;
* *finite and enumerated*: ``Boolean``, enumerations, ``Decimal`` with declared
  precision and scale, and structs or optionals over these, provided the total
  cardinality does not exceed the caller's bound;
* *finite but too large to enumerate*: ``Integer``, ``Float``, ``Date``,
  ``DateTime``, ``UUID``, and any finite type whose cardinality exceeds the
  caller's bound.

Every enumerated value passes :func:`charter.model.check.type_problem`, is
canonicalized via :func:`charter.model.normal_form.normalize_value`, and is
deduplicated.

Note:
    :func:`charter.verifier.synthetic.domain_size` is a separate helper for LoST
    searches that treats ``TOO_MANY_SCALARS`` and fixed-precision ``Decimal`` as
    unbounded; this module does not use it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from itertools import product
from typing import Any

from charter.model.check import type_problem
from charter.model.models import EnumType, ListType, OptionalType, ParamType, RefType, Scalar, ScalarType, StructType
from charter.model.normal_form import normalize_value
from charter.verifier.synthetic import synthetic_value

INFINITE_SCALARS = (Scalar.STRING, Scalar.URI, Scalar.BYTES, Scalar.JSON, Scalar.DURATION)
"""Scalar types with infinite domains (Specification sections 6.3 and 6.4)."""

TOO_MANY_SCALARS = (Scalar.INTEGER, Scalar.FLOAT, Scalar.DATE, Scalar.DATETIME, Scalar.UUID)
"""Finite scalar types whose domains are too large to enumerate during a walk."""


LISTED = 4096
"""Default upper bound on enumerated finite-domain values in :func:`distinct_values`."""


class NotEnoughValues(ValueError):
    """Raised when a type cannot supply the requested number of distinct values."""


@dataclass(frozen=True)
class Domain:
    """Cardinality classification and optional enumerated values of a type.

    Attributes:
        infinite: ``True`` if the type's domain is infinite.
        values: All canonical values of the type if it is finite and within the
            requested bound; otherwise ``None``.
    """

    infinite: bool
    """Whether the type's domain is infinite."""
    values: tuple[Any, ...] | None
    """Canonical values for an enumerated finite domain, or ``None``."""

    @staticmethod
    def without_limit() -> Domain:
        return Domain(True, None)

    @staticmethod
    def too_many() -> Domain:
        return Domain(False, None)

    @staticmethod
    def of(values: list[Any], t: ParamType, most: int) -> Domain:
        """Construct a finite domain from candidate values.

        Each candidate is validated against ``t``, normalized, and deduplicated.

        Args:
            values: Candidate values to validate and normalize.
            t: Parameter type to validate against.
            most: Maximum number of distinct values to retain.

        Returns:
            An enumerated :class:`Domain` if the distinct count is at most
            ``most``, or :meth:`too_many` otherwise.

        Raises:
            ValueError: If any candidate fails :func:`charter.model.check.type_problem`.
        """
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
    """Return a deterministic JSON string key for a normalized value."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


def domain(t: ParamType, most: int) -> Domain:
    """Classify the domain of ``t`` and enumerate its values if within ``most``.

    Args:
        t: Parameter type to inspect.
        most: Maximum number of distinct values to enumerate.

    Returns:
        A :class:`Domain` describing whether ``t`` is infinite, finite and
        enumerated, or finite and larger than ``most``.

    Raises:
        TypeError: If ``t`` is not a recognized parameter type.
    """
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
    """Enumerate ``Decimal(precision, scale)`` across ``[-(10**precision - 1), 10**precision - 1]`` ULPs."""
    largest = 10**precision - 1
    if 2 * largest + 1 > most:
        return Domain.too_many()
    return Domain.of([_decimal_text(units, scale) for units in range(-largest, largest + 1)], t, most)


def _decimal_text(units: int, scale: int) -> str:
    """Format integer ``units`` as a fixed-point decimal string with ``scale`` fractional digits."""
    sign = "-" if units < 0 else ""
    whole, part = divmod(abs(units), 10**scale)
    if scale == 0:
        return f"{sign}{whole}"
    return f"{sign}{whole}.{str(part).rjust(scale, '0')}"


def _optional_domain(t: OptionalType, inner: ParamType, most: int) -> Domain:
    """Compute the domain of ``T?`` by adjoining ``None`` to the domain of ``T``."""
    found = domain(inner, most)
    if found.values is None:
        return found
    return Domain.of([None, *found.values], t, most)


def _struct_domain(t: StructType, most: int) -> Domain:
    """Compute the domain of a struct as the Cartesian product of its field domains."""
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
    """Return ``count`` distinct normalized values of type ``t``.

    Args:
        t: Parameter type to sample from.
        name: Parameter name used to seed synthetic values.
        count: Number of distinct values required.

    Returns:
        A list of ``count`` distinct values in normal form.

    Raises:
        NotEnoughValues: If ``t`` has fewer than ``count`` distinct values or
            synthetic generation cannot produce enough distinct values.
    """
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
