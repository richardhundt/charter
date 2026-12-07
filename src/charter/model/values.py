"""Canonical JSON value equality, IEEE 754 number handling, and strict JSON parsing.

All protocol and engine comparisons use :func:`same_value`, which compares
values by JSON type and value rather than Python equality (where ``True == 1``):

* Booleans equal only themselves (``True`` does not equal ``1``).
* Numbers are compared as IEEE 754 binary64 doubles (``1`` equals ``1.0``).
* Strings equal only identical strings; ``null`` equals only ``null``.
* Arrays compare element-by-element in order; objects compare by key set and
  value equality regardless of key order.
* Values of distinct JSON types are never equal.

Values are assumed already normalized via
:func:`charter.model.normal_form.normalize_value`.

Number model
    Every JSON number is modeled as the nearest finite IEEE 754 binary64 double
    per RFC 8785 sections 3.1 and 3.2.2.3 (and RFC 8259 section 6):

    * ``1``, ``1.0``, and ``1e0`` represent the same number.
    * Integers are exact within ±(2^53 − 1) (:data:`MAX_SAFE_INTEGER`); larger
      integers round to the nearest double (e.g., ``9007199254740993`` becomes
      ``9007199254740992``).
    * Non-finite numbers (``NaN``, ``±Infinity``, or overflowing literals such
      as ``1e400``) are rejected.
    * Arbitrary-precision numbers (such as ``Decimal``) are carried as strings.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable, Mapping
from enum import StrEnum
from typing import Any

MAX_SAFE_INTEGER = 2**53 - 1
"""Largest integer exactly representable in IEEE 754 binary64 (2^53 - 1)."""


def is_number(value: Any) -> bool:
    """Return whether ``value`` is an ``int`` or ``float`` (excluding ``bool``)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def double_of(value: Any) -> float | None:
    """Convert ``value`` to its nearest finite IEEE 754 double, or ``None`` if invalid."""
    if not is_number(value):
        return None
    try:
        double = float(value)
    except OverflowError:
        return None
    if not math.isfinite(double):
        return None
    return double


def number_form(double: float) -> int | float:
    """Represent a finite ``double`` as ``int`` if integral within ±(2^53 − 1), else ``float``.

    Normalizes ``-0.0`` to ``0`` so Python serialization matches RFC 8785 for
    integral values.
    """
    if double.is_integer() and -MAX_SAFE_INTEGER <= double <= MAX_SAFE_INTEGER:
        return int(double)
    return double


def same_value(a: Any, b: Any) -> bool:
    """Return whether ``a`` and ``b`` are equal under JSON value semantics.

    Raises:
        TypeError: If either argument is not a valid JSON value (including
            non-finite numbers).
    """
    if type(a) is str and type(b) is str:
        # Fast path for the common string-to-string comparison.
        return a == b
    # Match each JSON kind paired with itself, then paired with any other kind
    # (always False). Booleans must precede ints because bool subclasses int.
    match a, b:
        case bool(), bool():
            return a is b
        case (bool(), _) | (_, bool()):
            return False
        case None, None:
            return True
        case (None, _) | (_, None):
            return False
        case (int() | float()), (int() | float()):
            # Compare as IEEE 754 doubles, not arbitrary-precision Python ints.
            first, second = double_of(a), double_of(b)
            if first is None or second is None:
                raise TypeError(f"{a!r} and {b!r} are not both JSON values")
            return first == second
        case ((int() | float()), _) | (_, (int() | float())):
            return False
        case str(), str():
            return a == b
        case (str(), _) | (_, str()):
            return False
        case Mapping(), Mapping():
            return a.keys() == b.keys() and all(same_value(a[name], b[name]) for name in a)
        case (Mapping(), _) | (_, Mapping()):
            return False
        case (list() | tuple()), (list() | tuple()):
            return len(a) == len(b) and all(same_value(x, y) for x, y in zip(a, b, strict=True))
        case _:
            raise TypeError(f"{a!r} and {b!r} are not both JSON values")


def kind_of(value: Any) -> str:
    """Return the diagnostic JSON type phrase for ``value`` (e.g. ``'a string'``, ``'an object'``)."""
    match value:
        case None:
            return "null"
        case bool():
            return "a boolean"
        case int() | float():
            return "a number"
        case str():
            return "a string"
        case list() | tuple():
            return "a list"
        case Mapping():
            return "an object"
        case _:
            return "a value that is not JSON"


def among(value: Any, values: Iterable[Any]) -> bool:
    """Return whether ``value`` matches any element of ``values`` under :func:`same_value`."""
    return any(same_value(value, v) for v in values)


class TextFault(StrEnum):
    """Failure categories reported by :func:`parse_json_text`."""

    NOT_JSON = "the text is not JSON"
    MEMBER_TWICE = "a member is written twice in one object"
    NO_NUMBER = "a number is not a finite double"
    HALF_OF_A_PAIR = "a string holds half of a surrogate pair"
    TOO_DEEP = "the text is nested too deep"


class TextRefused(ValueError):
    """Raised when :func:`parse_json_text` rejects invalid JSON input.

    Attributes:
        fault: Structured :class:`TextFault` category for rule mapping.
    """

    fault: TextFault

    def __init__(self, fault: TextFault, sentence: str) -> None:
        super().__init__(sentence)
        self.fault = fault


def _no_member_twice(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    seen: dict[str, Any] = {}
    for name, value in pairs:
        if name in seen:
            raise TextRefused(TextFault.MEMBER_TWICE, f"the member '{name}' is written twice in one object")
        seen[name] = value
    return seen


def _no_constant(name: str) -> Any:
    raise TextRefused(TextFault.NO_NUMBER, f"{name} is not a JSON value")


def _number_of_text(text: str) -> int | float:
    """Parse a JSON numeric literal into its nearest finite double via :func:`number_form`."""
    double = float(text)
    if not math.isfinite(double):
        raise TextRefused(TextFault.NO_NUMBER, f"the number {text} is not a JSON value here: no finite double is nearest to it")
    return number_form(double)


HALF_OF_A_PAIR = "a string holds half of a surrogate pair, which is no character"
"""Default diagnostic message for a lone UTF-16 surrogate code point."""

TOO_DEEP = "the text is nested deeper than this reader reads"
"""Default diagnostic message when JSON nesting exceeds the parser recursion limit."""


def has_half_of_a_pair(text: str) -> bool:
    """Return whether ``text`` contains a lone UTF-16 surrogate (U+D800–U+DFFF).

    Valid surrogate pairs in JSON escape sequences decode to a single scalar
    code point, so any remaining surrogate code unit is unpaired and invalid in
    UTF-8.
    """
    for character in text:
        if 0xD800 <= ord(character) <= 0xDFFF:
            return True
    return False


def holds_half_of_a_pair(value: Any) -> bool:
    """Return whether any string value or object key in ``value`` contains a lone surrogate."""
    match value:
        case str():
            return has_half_of_a_pair(value)
        case list() | tuple():
            for item in value:
                if holds_half_of_a_pair(item):
                    return True
            return False
        case Mapping():
            for name, member in value.items():
                if isinstance(name, str) and has_half_of_a_pair(name):
                    return True
                if holds_half_of_a_pair(member):
                    return True
            return False
        case _:
            return False


def nests_deeper_than(value: Any, limit: int) -> bool:
    """Return whether the container nesting depth of ``value`` exceeds ``limit``.

    Scalars have depth 0; empty containers have depth 1; non-empty containers
    have depth ``1 + max(child depths)``. Short-circuits once depth exceeds
    ``limit``.
    """
    match value:
        case list() | tuple():
            members: Iterable[Any] = value
        case Mapping():
            members = value.values()
        case _:
            return False
    if limit == 0:
        return True
    for member in members:
        if nests_deeper_than(member, limit - 1):
            return True
    return False


def parse_json_text(text: str) -> Any:
    """Parse ``text`` under strict Charter JSON rules.

    Enforces IEEE 754 binary64 number conversion (rejecting overflowing or
    non-finite numbers), rejects duplicate object keys, rejects non-standard
    constants (``NaN``, ``Infinity``, ``-Infinity``), rejects lone UTF-16
    surrogates in strings or object keys, and converts parser ``RecursionError``
    into :class:`TextRefused` with ``TextFault.TOO_DEEP``. Document-level depth
    limits are enforced separately via :func:`nests_deeper_than`.

    Args:
        text: Raw JSON string to parse.

    Returns:
        Parsed JSON value with numbers normalized via :func:`number_form`.

    Raises:
        TextRefused: If ``text`` violates JSON syntax or strict value rules.
    """
    try:
        value = json.loads(
            text, object_pairs_hook=_no_member_twice, parse_constant=_no_constant,
            parse_int=_number_of_text, parse_float=_number_of_text,
        )
        broken = holds_half_of_a_pair(value)
    except RecursionError:
        raise TextRefused(TextFault.TOO_DEEP, TOO_DEEP) from None
    except json.JSONDecodeError as err:
        raise TextRefused(TextFault.NOT_JSON, f"the text is not JSON: {err}") from None
    if broken:
        raise TextRefused(TextFault.HALF_OF_A_PAIR, HALF_OF_A_PAIR)
    return value


__all__ = [
    "HALF_OF_A_PAIR", "MAX_SAFE_INTEGER", "TOO_DEEP", "TextFault", "TextRefused", "among", "double_of", "has_half_of_a_pair",
    "holds_half_of_a_pair", "is_number", "kind_of", "nests_deeper_than", "number_form", "parse_json_text", "same_value",
]
