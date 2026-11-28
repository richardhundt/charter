"""The one order of names.

Wherever names are put in an order, it is this one: the lists of a protocol
in the model, the lists of the canonical form, the members of an object in
canonical JSON, and every list that the engine returns by name.

The order is that of RFC 8785 for the members of an object (section 3.2.3):
by the UTF-16 code units of the names.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any


def code_units(name: str) -> bytes:
    """The UTF-16 code units of *name*, as bytes that compare as the code
    units do: two bytes for each unit, the high byte first.  A character
    above U+FFFF is two units, a surrogate pair.  Half of a pair that stands
    alone is kept as the one unit it is, so that every string has a place in
    the order.

    Where strings are held as UTF-16 (JavaScript, Java, C#), this is the
    language's own comparison of two strings and no function is needed.
    Python compares strings by code point, which differs when a character
    above U+FFFF meets one from U+E000 to U+FFFF."""
    return name.encode("utf-16-be", "surrogatepass")


def sorted_names(names: Iterable[str]) -> list[str]:
    """*names* in the one order of names: by UTF-16 code units, as RFC 8785
    orders the members of an object (section 3.2.3); the shorter first when
    one name begins the other."""
    return sorted(names, key=code_units)


def _units_of_name(item: Any) -> bytes:
    return code_units(item.name)


def sorted_by_name(items: Iterable[Any]) -> list[Any]:
    """*items*, each of which has a ``name``, in the order of
    :func:`sorted_names`.  Two items with one name keep the order in which
    they were given."""
    return sorted(items, key=_units_of_name)


def first_name(names: Iterable[str]) -> str | None:
    """The first of *names* in the order of names, or ``None`` when there is
    none.  Where several names are at fault, a refusal reports this one."""
    ordered = sorted_names(names)
    if len(ordered) == 0:
        return None
    return ordered[0]


__all__ = ["code_units", "first_name", "sorted_by_name", "sorted_names"]
