"""The cells of a record: where a value and a message are, and the record
with one more message.

A record has each value once.  A **cell** is for one set of values of the
keys that are not entry keys.  It has the values that live at those keys,
each under the name of its parameter, and the names of the messages that
the record has at those keys (the specification's section 9.1).

Two sets of values of keys are the same **place** when their canonical JSON
is the same text.  That is the equality of the specification's section 6,
and it is the one that the order of the cells uses (``REC-22``).  Every
lookup of a cell goes through :func:`place`; none uses the equality of the
host language, which has ``true`` equal to ``1``.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from flint.engine.errors import InvalidOutcome
from flint.engine.rules import Rules
from flint.engine.types import Cell, Record, Slot, Values
from flint.model.identity import canonical_json
from flint.model.names import code_units
from flint.model.values import same_value


def place(keys: Mapping[str, Any]) -> bytes:
    """The place of a cell with these *keys*: their canonical JSON."""
    return canonical_json(dict(keys))


def order(keys: Mapping[str, Any]) -> tuple[int, bytes]:
    """Where a cell with these *keys* comes among the cells (``REC-22``): a
    cell with fewer keys comes first; two cells with the same number are in
    the order of the canonical JSON of their keys, compared as the
    specification's section 7.3 compares names."""
    return len(keys), code_units(place(keys).decode("utf-8"))


def part(keys: Mapping[str, Any], names: Iterable[str]) -> Values:
    """The values that *keys* has under *names*.  It has each of them."""
    return {name: keys[name] for name in names}


def with_slot(rules: Rules, record: Record, slot: Slot) -> Record:
    """The record that has the slots of *record* and one more, *slot*
    (``ENG-2``): the name of its message in the cell of its keys, and each
    of its values that is not external in the cell of the keys of its home.
    *record* is not changed.

    The engine accepted the message for this record, so the record does
    not have the message at these keys, and it has no other value at a
    place where the message has one.  A *slot* for which that is not so is
    an error (:class:`~flint.engine.errors.InvalidOutcome`)."""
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
    """A cell with the content of *cell*, to add to."""
    return {"keys": cell["keys"], "values": dict(cell["values"]), "messages": list(cell["messages"])}


def _cell_at(cells: list[Cell], keys: Values) -> Cell:
    """The cell of *cells* at *keys*.  When there is none, a cell with no
    content is put there, at its place in the order of the cells."""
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
    """Put the message *name* in the cell at *keys*, at its place in the
    order of names."""
    names = _cell_at(cells, keys)["messages"]
    if name in names:
        raise InvalidOutcome(f"the record already has the message '{name}' at these keys")
    at = 0
    while at < len(names) and code_units(names[at]) < code_units(name):
        at += 1
    names.insert(at, name)


def _put_value(cells: list[Cell], keys: Values, parameter: str, value: Any) -> None:
    """Put the value of *parameter* in the cell at *keys*.  A value that
    the cell already has is equal to it, and is not written again."""
    values = _cell_at(cells, keys)["values"]
    if parameter not in values:
        values[parameter] = value
    elif not same_value(values[parameter], value):
        raise InvalidOutcome(f"the record has another value for '{parameter}' at these keys")


__all__ = ["order", "part", "place", "with_slot"]
