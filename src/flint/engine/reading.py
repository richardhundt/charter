"""One record, as the rules read it.

A record holds a seed, the values of the entry keys, and cells.  A cell has
values, each once, and the names of messages (:mod:`flint.engine.cells`).
The rules ask of a record what a role has seen and which value it has seen
for a parameter, and they ask it of **rows**: one for each message of the
record, with each of its values.  :class:`Reading` holds one record with
the rules of its protocol.  It checks the form of the record, reads the row
of each message from the cells, and answers those questions.  It is made
for one call of the engine and kept by nobody.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from flint.engine.cells import order, part, place
from flint.engine.errors import InvalidRecord
from flint.engine.rules import MessageRules, Rules, has_all
from flint.engine.types import Cell, Slot, Values
from flint.model.names import code_units, sorted_names
from flint.model.values import same_value

RECORD_MEMBERS = frozenset({"protocol", "seed", "entry", "cells"})
CELL_MEMBERS = frozenset({"keys", "values", "messages"})
"""The members of a record and of a cell: exactly these."""

Row = Mapping[str, Any]
"""A row: the value of each parameter that one message carries, or the
seed.  The row of a slot is the members of its ``keys``, of its ``in`` and
of its ``out``."""


@dataclass(frozen=True)
class Looked:
    """The answer of a lookup: whether there is a value, and the value."""

    found: bool
    value: Any


NOT_FOUND = Looked(False, None)


def same_at(a: Mapping[str, Any], b: Mapping[str, Any], names: Iterable[str]) -> bool:
    """Whether *a* and *b* have the same value under each of *names*.  Both
    have every one of them."""
    for name in names:
        if not same_value(a[name], b[name]):
            return False
    return True


class Reading:
    """A record whose form was checked, with the rules of its protocol and
    with its slots.

    A record is the caller's to hand in whole.  What is wrong with its form
    is not an outcome of a transaction: the constructor refuses it with
    :class:`~flint.engine.errors.InvalidRecord`, which names the rule that
    the record breaks (``REC-1`` to ``REC-4`` and ``REC-15`` to ``REC-22``
    of the specification).  Whether a value is a value of its type is not
    looked at (``REC-9``).

    A **slot** is one message of the record with its row: the keys of the
    message, what it read and what it produced.  The record has the name of
    the message in a cell, and each value once in a cell; the constructor
    reads each slot from them (the specification's section 9.3).  The slots
    are in the order of their cells, and the slots of one cell in the order
    of its names.
    """

    rules: Rules
    seed: Values
    entry: Values
    """The value of each entry key that is not external, when the record
    has a message; empty when it has none."""
    slots: list[Slot]

    def __init__(self, rules: Rules, record: object) -> None:
        self._check_rec_1(record)
        self._check_rec_2(rules, record)    # type: ignore[arg-type]  # REC-1 holds
        seed, entry, cells = record["seed"], record["entry"], record["cells"]    # type: ignore[index]
        self._check_rec_3(rules, seed)
        self._check_rec_4(cells)
        self._check_rec_15(rules, entry, cells)
        for cell in cells:
            self._check_rec_16(cell)
            self._check_rec_17(rules, cell)
            self._check_rec_18(rules, cell)
            self._check_rec_19(cell)
        self._check_rec_22(cells)
        by_place = {place(cell["keys"]): cell for cell in cells}
        self._check_rec_20(rules, cells, by_place)
        self._check_rec_21(rules, cells)
        self.rules = rules
        self.seed = seed
        self.entry = entry
        self.slots = self._slots(rules, seed, entry, cells, by_place)

    # -- the rules of a record's form, one check for each ------------------------

    @staticmethod
    def _check_rec_1(record: object) -> None:
        """REC-1: a record has exactly ``protocol``, ``seed``, ``entry`` and
        ``cells``."""
        if not isinstance(record, Mapping) or set(record) != RECORD_MEMBERS:
            raise InvalidRecord("REC-1", "the record: an object with exactly 'protocol', 'seed', 'entry' and 'cells' is expected")

    @staticmethod
    def _check_rec_2(rules: Rules, record: Mapping[str, Any]) -> None:
        """REC-2: ``protocol`` is the hash of the protocol."""
        if record["protocol"] != rules.hash:
            raise InvalidRecord(
                "REC-2", f"the record is of protocol {record['protocol']!r}, and this is protocol '{rules.protocol.name}' ({rules.hash})"
            )

    @staticmethod
    def _check_rec_3(rules: Rules, seed: object) -> None:
        """REC-3: the seed has a member for each external parameter and no
        other."""
        if not isinstance(seed, Mapping) or set(seed) != rules.external:
            raise InvalidRecord(
                "REC-3", f"the record: the seed has a value for each external parameter and no other: {sorted_names(rules.external)}"
            )

    @staticmethod
    def _check_rec_4(cells: object) -> None:
        """REC-4: ``cells`` is a list."""
        if not isinstance(cells, list):
            raise InvalidRecord("REC-4", "the record: 'cells' is a list")

    @staticmethod
    def _check_rec_15(rules: Rules, entry: object, cells: list[Any]) -> None:
        """REC-15: ``entry`` is an object.  With no cell it has no member.
        Otherwise it has a member for each entry key that is not external,
        and no other."""
        expected = set(rules.minted_entry) if len(cells) > 0 else set()
        if not isinstance(entry, Mapping) or set(entry) != expected:
            raise InvalidRecord(
                "REC-15", f"the record: 'entry' has a value for each of these entry keys and no other: {sorted_names(expected)}"
            )

    @staticmethod
    def _check_rec_16(cell: object) -> None:
        """REC-16: a cell has exactly ``keys``, ``values`` and ``messages``;
        the first two are objects and the third is a list."""
        if not isinstance(cell, Mapping) or set(cell) != CELL_MEMBERS or not Reading._has_cell_parts(cell):
            raise InvalidRecord(
                "REC-16",
                "the record: a cell is an object with exactly 'keys' and 'values', which are objects, and 'messages', which is a list",
            )

    @staticmethod
    def _has_cell_parts(cell: Mapping[str, Any]) -> bool:
        """Whether the ``keys`` and the ``values`` of *cell* are objects and
        its ``messages`` is a list."""
        return isinstance(cell["keys"], Mapping) and isinstance(cell["values"], Mapping) and isinstance(cell["messages"], list)

    @staticmethod
    def _check_rec_17(rules: Rules, cell: Cell) -> None:
        """REC-17: each item of ``messages`` is the name of a message, and
        the names under ``keys`` are the cell keys of that message."""
        for name in cell["messages"]:
            if not Reading._is_message_of_cell(rules, cell, name):
                raise InvalidRecord("REC-17", f"the record: {name!r} is not a message of the protocol whose cell keys are the keys of its cell")

    @staticmethod
    def _is_message_of_cell(rules: Rules, cell: Cell, name: object) -> bool:
        """Whether *name* is the name of a message whose cell keys are the
        names under the ``keys`` of *cell*."""
        if not isinstance(name, str) or name not in rules.messages:
            return False
        return set(cell["keys"]) == set(rules.messages[name].cell_keys)

    @staticmethod
    def _check_rec_18(rules: Rules, cell: Cell) -> None:
        """REC-18: each name under ``values`` is a parameter that is not a
        key and not external, and the names under ``keys`` are the cell
        keys of that parameter."""
        for parameter in cell["values"]:
            if parameter not in rules.cell_keys or set(cell["keys"]) != set(rules.cell_keys[parameter]):
                raise InvalidRecord("REC-18", f"the record: a cell has a value for '{parameter}', and its keys are not the cell keys of that parameter")

    @staticmethod
    def _check_rec_19(cell: Cell) -> None:
        """REC-19: a cell has a message or a value."""
        if len(cell["messages"]) == 0 and len(cell["values"]) == 0:
            raise InvalidRecord("REC-19", "the record: a cell has no message and no value")

    @staticmethod
    def _check_rec_20(rules: Rules, cells: list[Cell], by_place: Mapping[bytes, Cell]) -> None:
        """REC-20: the record has each value of each of its messages.  For
        each message of a cell, and each non-key that it reads or produces
        and that is not external: the cell at the place of the parameter
        has a value for it."""
        for cell in cells:
            for name in cell["messages"]:
                for parameter in rules.messages[name].placed:
                    home = by_place.get(place(part(cell["keys"], rules.cell_keys[parameter])))
                    if home is None or parameter not in home["values"]:
                        raise InvalidRecord("REC-20", f"the record: it has the message '{name}' and not its value of '{parameter}'")

    @staticmethod
    def _check_rec_21(rules: Rules, cells: list[Cell]) -> None:
        """REC-21: each value of the record is a value of one of its
        messages.  A message has the value when it reads or produces the
        parameter and its keys have the keys of the cell of the value: that
        is when the place of the parameter, for the message, is that cell."""
        had: set[tuple[bytes, str]] = set()
        for cell in cells:
            for name in cell["messages"]:
                for parameter in rules.messages[name].placed:
                    had.add((place(part(cell["keys"], rules.cell_keys[parameter])), parameter))
        for cell in cells:
            for parameter in cell["values"]:
                if (place(cell["keys"]), parameter) not in had:
                    raise InvalidRecord("REC-21", f"the record: it has a value of '{parameter}' that none of its messages has")

    @staticmethod
    def _check_rec_22(cells: list[Cell]) -> None:
        """REC-22: each cell comes before the next, and in a cell each name
        comes before the next.  So no two cells are at one place, and no
        name is twice in a cell."""
        if not Reading._cells_in_order(cells) or not Reading._names_in_order(cells):
            raise InvalidRecord("REC-22", "the record: its cells, or the messages of a cell, are not in their order, each once")

    @staticmethod
    def _cells_in_order(cells: list[Cell]) -> bool:
        """Whether each cell comes before the next."""
        for i in range(1, len(cells)):
            if not order(cells[i - 1]["keys"]) < order(cells[i]["keys"]):
                return False
        return True

    @staticmethod
    def _names_in_order(cells: list[Cell]) -> bool:
        """Whether, in each cell, each name comes before the next."""
        for cell in cells:
            names = cell["messages"]
            for i in range(1, len(names)):
                if not code_units(names[i - 1]) < code_units(names[i]):
                    return False
        return True

    # -- the slots, read from the cells --------------------------------------------

    @staticmethod
    def _slots(rules: Rules, seed: Values, entry: Values, cells: list[Cell], by_place: Mapping[bytes, Cell]) -> list[Slot]:
        """The slot of each message of each cell, in the order of the cells
        and, in a cell, of its names."""
        outside = {key: seed[key] for key in rules.entry if key in seed}
        slots: list[Slot] = []
        for cell in cells:
            every_key = {**outside, **entry, **cell["keys"]}
            for name in cell["messages"]:
                slots.append(Reading._slot(rules, seed, by_place, rules.messages[name], every_key))
        return slots

    @staticmethod
    def _slot(rules: Rules, seed: Values, by_place: Mapping[bytes, Cell], message: MessageRules, every_key: Values) -> Slot:
        """The slot of *message* in a cell: its keys, from the seed, from
        ``entry`` and from the cell (*every_key* has them); and each non-key
        that it reads or produces, from the seed when it is external, and
        otherwise from the cell at the place of the parameter (``REC-20``)."""
        keys = part(every_key, message.carried_keys)
        read: Values = {}
        for parameter in message.read:
            read[parameter] = Reading._value(rules, seed, by_place, parameter, keys)
        out: Values = {}
        for parameter in message.produced:
            out[parameter] = Reading._value(rules, seed, by_place, parameter, keys)
        return {"message": message.name, "keys": keys, "in": read, "out": out}

    @staticmethod
    def _value(rules: Rules, seed: Values, by_place: Mapping[bytes, Cell], parameter: str, keys: Values) -> Any:
        """The value of the non-key *parameter* for a message with *keys*."""
        if parameter in rules.external:
            return seed[parameter]
        return by_place[place(part(keys, rules.cell_keys[parameter]))]["values"][parameter]

    def seen_value(self, view: list[Row], parameter: str, keys: Mapping[str, Any]) -> Looked:
        """The value that a role has seen for the non-key *parameter* at
        *keys*, where *view* is what the role has seen: the seed's for an
        external parameter; otherwise the value in a row of the view that
        has the parameter and has the value of *keys* for each key of its
        home.  The record has one such value at most: it has each value
        once, in one cell."""
        if parameter in self.rules.external:
            return Looked(True, self.seed[parameter])
        home = self.rules.home[parameter]
        if not has_all(keys, home):
            return NOT_FOUND    # its home has a key that this message has yet to mint
        for row in view:
            if parameter in row and same_at(row, keys, home):
                return Looked(True, row[parameter])
        return NOT_FOUND

    def read_values(self, view: list[Row], message: str, keys: Mapping[str, Any]) -> Values:
        """The value of each non-key that *message* reads at *keys*, for
        those that the role whose *view* this is has seen a value for."""
        read: Values = {}
        for parameter in self.rules.messages[message].read:
            looked = self.seen_value(view, parameter, keys)
            if looked.found:
                read[parameter] = looked.value
        return read

    @staticmethod
    def row(slot: Slot) -> Row:
        """The row of *slot*: its keys, what it read and what it produced."""
        return {**slot["keys"], **slot["in"], **slot["out"]}

    def rows(self) -> list[Row]:
        """Every row in the record: the seed, when the protocol has an
        external parameter, and the row of each slot."""
        rows: list[Row] = []
        if len(self.rules.external) > 0:
            rows.append(self.seed)
        for slot in self.slots:
            rows.append(self.row(slot))
        return rows

    def view(self, role: str) -> list[Row]:
        """What *role* has seen: the seed, and the rows of the messages it
        sent or received.  With no external parameter the seed is empty and
        is left out."""
        view: list[Row] = []
        if len(self.rules.external) > 0:
            view.append(self.seed)
        for slot in self.slots:
            message = self.rules.messages[slot["message"]]
            if role == message.sender or role == message.receiver:
                view.append(self.row(slot))
        return view

    def held(self, key: str) -> Looked:
        """The value of the entry key *key* that the record holds, if it
        holds one: the seed's, or the one under ``entry``."""
        if key in self.seed:
            return Looked(True, self.seed[key])
        if key in self.entry:
            return Looked(True, self.entry[key])
        return NOT_FOUND

    def has_slot(self, message: str, keys: Mapping[str, Any], out: Mapping[str, Any]) -> bool:
        """Whether a slot of the record is this message with these keys and
        these produced values (``OUT-5``, for a transaction)."""
        for slot in self.slots:
            if slot["message"] == message and same_value(slot["keys"], keys) and same_value(slot["out"], out):
                return True
        return False

    def has_equal_slot(self, slot: Slot) -> bool:
        """Whether a slot of the record is equal to *slot*: the same
        message, and equal ``keys``, ``in`` and ``out`` (``RCV-5``)."""
        for held in self.slots:
            if same_value(held, slot):
                return True
        return False


__all__ = ["NOT_FOUND", "Looked", "Reading", "Row", "same_at"]
