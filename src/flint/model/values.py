"""Equality of two values.

The rules compare values in many places: a key of a candidate against a key
of a row, a value read against the value produced, an instance against the
instances already held.  This is the one meaning of "equal" for all of
them: two values are equal when they are of the same JSON type and are the
same value.

* ``true`` and ``false`` are equal only to themselves; ``true`` is not ``1``.
* Two numbers are equal when they are the same number: ``1`` and ``1.0`` are.
* Two strings are equal when they are the same string.
* ``null`` is equal only to ``null``.
* Two arrays are equal when they have the same length and equal items, in
  order.
* Two objects are equal when they have the same member names and equal
  values for each, whatever the order of the members.
* Values of two different JSON types are never equal.

The host language's own equality is not used: Python's takes ``True`` for
``1``, and an engine written in another language would not.  A value is
compared as it is held, after it was normalised on the way in
(:func:`flint.model.schema.normalize_value`); nothing is normalised here.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from numbers import Number
from typing import Any


def same_value(a: Any, b: Any) -> bool:
    """Whether *a* and *b* are equal as JSON values (the module's doc)."""
    kind = type(a)
    if kind is type(b) and (kind is str or kind is int or kind is float):
        # A shortcut, for speed only: two strings, or two numbers of one plain
        # type.  ``True`` is of type ``bool``, so it is not here.  It decides
        # nothing that the cases below would decide another way, and a port
        # can leave it out.
        return a == b
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a is b
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, Number) or isinstance(b, Number):
        return isinstance(a, Number) and isinstance(b, Number) and a == b
    if isinstance(a, str) or isinstance(b, str):
        return isinstance(a, str) and isinstance(b, str) and a == b
    if isinstance(a, Mapping) or isinstance(b, Mapping):
        return (
            isinstance(a, Mapping) and isinstance(b, Mapping)
            and a.keys() == b.keys() and all(same_value(a[k], b[k]) for k in a)
        )
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(same_value(x, y) for x, y in zip(a, b, strict=True))
    raise TypeError(f"{a!r} and {b!r} are not both JSON values")


def kind_of(value: Any) -> str:
    """The JSON kind of *value*, in the words a refusal uses: ``null``, ``a
    boolean``, ``a number``, ``a string``, ``a list`` or ``an object``.  A
    refusal names the kind this way and never by the host's name for a
    type."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "a boolean"
    if isinstance(value, Number):
        return "a number"
    if isinstance(value, str):
        return "a string"
    if isinstance(value, (list, tuple)):
        return "a list"
    if isinstance(value, Mapping):
        return "an object"
    return "a value that is not JSON"


def among(value: Any, values: Iterable[Any]) -> bool:
    """Whether *value* is equal (:func:`same_value`) to one of *values*."""
    return any(same_value(value, v) for v in values)


def _no_member_twice(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    seen: dict[str, Any] = {}
    for name, value in pairs:
        if name in seen:
            raise ValueError(f"the member '{name}' is written twice in one object")
        seen[name] = value
    return seen


def _no_constant(name: str) -> Any:
    raise ValueError(f"{name} is not a JSON value")


def parse_json_text(text: str) -> Any:
    """The JSON value that *text* writes, or a ``ValueError``.  Two things
    that many JSON parsers let through are refused here, and a port has to
    ask the same of its parser: a member written twice in one object, and
    the words ``NaN``, ``Infinity`` and ``-Infinity``, which are not JSON."""
    return json.loads(text, object_pairs_hook=_no_member_twice, parse_constant=_no_constant)


__all__ = ["among", "kind_of", "parse_json_text", "same_value"]
