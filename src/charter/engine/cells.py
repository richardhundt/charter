"""Record cell addressing, canonical ordering, and slot insertion.

Each record stores every non-external value once in a **cell** keyed by a
distinct assignment of non-entry keys. A cell holds the parameter values homed
at those keys and the names of messages recorded there (specification section 9.1).

Cell identity uses canonical JSON bytes (:func:`place`), implementing section 6
value equality and ``REC-22`` ordering. All cell lookups go through :func:`place`
rather than Python equality, which conflates ``True`` and ``1``.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from charter.engine.errors import InvalidOutcome
from charter.engine.rules import Rules
from charter.engine.types import Cell, Record, Slot, Values
from charter.model.identity import canonical_json
from charter.model.names import code_units
from charter.model.values import same_value


def place(keys: Mapping[str, Any]) -> bytes:
    """Return the canonical JSON key bytes identifying the cell for ``keys``."""
    return canonical_json(dict(keys))


def order(keys: Mapping[str, Any]) -> tuple[int, bytes]:
    """Return the ``REC-22`` sort key for a cell with ``keys``.

    Cells sort by key count ascending, then by the UTF-16 code-unit order of
    their canonical JSON (specification section 7.3).
    """
    return len(keys), code_units(place(keys).decode("utf-8"))


def part(keys: Mapping[str, Any], names: Iterable[str]) -> Values:
    """Project ``keys`` onto ``names``; every name must be present in ``keys``."""
    return {name: keys[name] for name in names}


def with_slot(rules: Rules, record: Record, slot: Slot) -> Record:
    """Return a new record with ``slot`` inserted (``ENG-2``).

    Inserts the message name into its cell and each non-external value into the
    cell of its home keys without mutating ``record``.

    Args:
        rules: Precomputed protocol rules.
        record: Existing record to extend.
        slot: Accepted slot to insert.

    Returns:
        A new record containing ``slot``.

    Raises:
        InvalidOutcome: If ``record`` already contains the message at those keys
            or holds a conflicting value for any parameter of ``slot``.
    """
    message = rules.messages[slot["message"]]
    keys = slot["keys"]
    cells = [_copy(cell) for cell in record["cells"]]
    _put_name(cells, part(keys, message.cell_keys), message.name)
    for member in (slot["in"], slot["out"]):
        for parameter in member:
            if parameter not in rules.external:
                _put_value(cells, part(keys, rules.cell_keys[parameter]), parameter, member[parameter])
    entry = dict(record["entry"])
    if len(record["cells"]) == 0:
        entry = part(keys, rules.minted_entry)
    return {"protocol": record["protocol"], "seed": record["seed"], "entry": entry, "cells": cells}


def _copy(cell: Cell) -> Cell:
    """Return a shallow copy of ``cell`` suitable for mutation."""
    return {"keys": cell["keys"], "values": dict(cell["values"]), "messages": list(cell["messages"])}


def _cell_at(cells: list[Cell], keys: Values) -> Cell:
    """Return the cell at ``keys``, inserting an empty cell in canonical order if absent."""
    wanted = place(keys)
    for cell in cells:
        if place(cell["keys"]) == wanted:
            return cell
    made: Cell = {"keys": keys, "values": {}, "messages": []}
    at = 0
    while at < len(cells) and order(cells[at]["keys"]) < order(keys):
        at += 1
    cells.insert(at, made)
    return made


def _put_name(cells: list[Cell], keys: Values, name: str) -> None:
    """Insert message ``name`` into the cell at ``keys`` in canonical name order."""
    names = _cell_at(cells, keys)["messages"]
    if name in names:
        raise InvalidOutcome(f"the record already has the message '{name}' at these keys")
    at = 0
    while at < len(names) and code_units(names[at]) < code_units(name):
        at += 1
    names.insert(at, name)


def _put_value(cells: list[Cell], keys: Values, parameter: str, value: Any) -> None:
    """Store ``parameter``'s value in the cell at ``keys``; reject conflicting values."""
    values = _cell_at(cells, keys)["values"]
    if parameter not in values:
        values[parameter] = value
    elif not same_value(values[parameter], value):
        raise InvalidOutcome(f"the record has another value for '{parameter}' at these keys")


__all__ = ["order", "part", "place", "with_slot"]
