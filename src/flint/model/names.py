"""Canonical UTF-16 code-unit name ordering.

Used consistently wherever protocol or engine artifacts are ordered by name:
model collections, canonical protocol serialization, RFC 8785 JSON object keys,
and engine output lists. Matches RFC 8785 section 3.2.3.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any


def code_units(name: str) -> bytes:
    """Encode ``name`` as big-endian UTF-16 code-unit bytes for RFC 8785 comparison.

    Encodes supplementary characters (above U+FFFF) as surrogate pairs and
    preserves lone surrogates via ``surrogatepass`` so every Python string has
    a total sort key. Unlike UTF-16 runtimes (JavaScript, Java, C#), Python's
    default string comparison orders by Unicode code point, which diverges when
    code points above U+FFFF compare against U+E000–U+FFFF.
    """
    return name.encode("utf-16-be", "surrogatepass")


def sorted_names(names: Iterable[str]) -> list[str]:
    """Return ``names`` sorted by UTF-16 code units per RFC 8785 section 3.2.3."""
    return sorted(names, key=code_units)


def _units_of_name(item: Any) -> bytes:
    return code_units(item.name)


def sorted_by_name(items: Iterable[Any]) -> list[Any]:
    """Return ``items`` stably sorted by ``item.name`` using :func:`sorted_names`."""
    return sorted(items, key=_units_of_name)


def first_name(names: Iterable[str]) -> str | None:
    """Return the minimum name in ``names`` under canonical order, or ``None`` if empty.

    Used by refusal diagnostics to report a deterministic name when multiple
    names violate a rule.
    """
    ordered = sorted_names(names)
    if len(ordered) == 0:
        return None
    return ordered[0]


__all__ = ["code_units", "first_name", "sorted_by_name", "sorted_names"]
