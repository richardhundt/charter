"""Record validation and row-oriented query view for engine rule evaluation.

Records store values deduplicated across cells (:mod:`charter.engine.cells`),
whereas execution rules evaluate **rows**—one per recorded message with all of
its carried keys, read values, and produced values. :class:`Reading` validates a
record against the protocol rules, materializes its slots from cells, and
exposes ephemeral lookup helpers for a single engine call.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from charter.engine.cells import order, part, place
from charter.engine.errors import InvalidRecord
from charter.engine.rules import MessageRules, Rules, has_all
from charter.engine.types import Cell, Slot, Values
from charter.model.names import code_units, sorted_names
from charter.model.values import same_value

RECORD_MEMBERS = frozenset({"protocol", "seed", "entry", "cells"})
CELL_MEMBERS = frozenset({"keys", "values", "messages"})
"""Required top-level keys for record and cell objects."""

Row = Mapping[str, Any]
"""Parameter-value mapping for either the seed or a slot's combined ``keys``, ``in``, and ``out``."""


@dataclass(frozen=True)
class Looked:
    """Result of a parameter lookup distinguishing absent values from ``None``."""

    found: bool
    value: Any


NOT_FOUND = Looked(False, None)


def same_at(a: Mapping[str, Any], b: Mapping[str, Any], names: Iterable[str]) -> bool:
    """Return whether ``a`` and ``b`` have equal values for every name in ``names``."""
    for name in names:
        if not same_value(a[name], b[name]):
            return False
    return True


class Reading:
    """Validated record paired with its protocol rules and materialized slots.

    Constructing :class:`Reading` validates record structure and invariants
    ``REC-1``–``REC-4`` and ``REC-15``–``REC-22``, raising
    :class:`~charter.engine.errors.InvalidRecord` on the first violation. Value
    types inside a record are not checked (``REC-9``).

    Slots are reconstructed from cells per specification section 9.3 in cell
    order, and by message name within each cell.

    Attributes:
        rules: Protocol rule tables.
        seed: External parameter values from the record.
        entry: Non-external entry key values (empty when the record has no cells).
        slots: Canonically ordered materialized slots.
    """

    rules: Rules
    seed: Values
    entry: Values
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

    # -- Record schema validation checks (REC-1..REC-4, REC-15..REC-22) ---------

    @staticmethod
    def _check_rec_1(record: object) -> None:
        """Enforce REC-1: record is a mapping with exact keys ``protocol``, ``seed``, ``entry``, ``cells``."""
        if not isinstance(record, Mapping) or set(record) != RECORD_MEMBERS:
            raise InvalidRecord("REC-1", "the record: an object with exactly 'protocol', 'seed', 'entry' and 'cells' is expected")

    @staticmethod
    def _check_rec_2(rules: Rules, record: Mapping[str, Any]) -> None:
        """Enforce REC-2: ``protocol`` matches this engine's protocol hash."""
        if record["protocol"] != rules.hash:
            raise InvalidRecord(
                "REC-2", f"the record is of protocol {record['protocol']!r}, and this is protocol '{rules.protocol.name}' ({rules.hash})"
            )

    @staticmethod
    def _check_rec_3(rules: Rules, seed: object) -> None:
        """Enforce REC-3: ``seed`` is a mapping containing exactly the external parameters."""
        if not isinstance(seed, Mapping) or set(seed) != rules.external:
            raise InvalidRecord(
                "REC-3", f"the record: the seed has a value for each external parameter and no other: {sorted_names(rules.external)}"
            )

    @staticmethod
    def _check_rec_4(cells: object) -> None:
        """Enforce REC-4: ``cells`` is a list."""
        if not isinstance(cells, list):
            raise InvalidRecord("REC-4", "the record: 'cells' is a list")

    @staticmethod
    def _check_rec_15(rules: Rules, entry: object, cells: list[Any]) -> None:
        """Enforce REC-15: ``entry`` is empty if there are no cells, else maps all non-external entry keys."""
        expected = set(rules.minted_entry) if len(cells) > 0 else set()
        if not isinstance(entry, Mapping) or set(entry) != expected:
            raise InvalidRecord(
                "REC-15", f"the record: 'entry' has a value for each of these entry keys and no other: {sorted_names(expected)}"
            )

    @staticmethod
    def _check_rec_16(cell: object) -> None:
        """Enforce REC-16: cell has exact keys ``keys``, ``values`` (mappings) and ``messages`` (list)."""
        if not isinstance(cell, Mapping) or set(cell) != CELL_MEMBERS or not Reading._has_cell_parts(cell):
            raise InvalidRecord(
                "REC-16",
                "the record: a cell is an object with exactly 'keys' and 'values', which are objects, and 'messages', which is a list",
            )

    @staticmethod
    def _has_cell_parts(cell: Mapping[str, Any]) -> bool:
        """Return whether ``cell`` has mapping ``keys``/``values`` and list ``messages``."""
        return isinstance(cell["keys"], Mapping) and isinstance(cell["values"], Mapping) and isinstance(cell["messages"], list)

    @staticmethod
    def _check_rec_17(rules: Rules, cell: Cell) -> None:
        """Enforce REC-17: each message name is declared and its cell keys match ``cell["keys"]``."""
        for name in cell["messages"]:
            if not Reading._is_message_of_cell(rules, cell, name):
                raise InvalidRecord("REC-17", f"the record: {name!r} is not a message of the protocol whose cell keys are the keys of its cell")

    @staticmethod
    def _is_message_of_cell(rules: Rules, cell: Cell, name: object) -> bool:
        """Return whether ``name`` is a declared message whose cell keys match ``cell["keys"]``."""
        if not isinstance(name, str) or name not in rules.messages:
            return False
        return set(cell["keys"]) == set(rules.messages[name].cell_keys)

    @staticmethod
    def _check_rec_18(rules: Rules, cell: Cell) -> None:
        """Enforce REC-18: each parameter in ``values`` is non-key, non-external, and homed at ``cell["keys"]``."""
        for parameter in cell["values"]:
            if parameter not in rules.cell_keys or set(cell["keys"]) != set(rules.cell_keys[parameter]):
                raise InvalidRecord("REC-18", f"the record: a cell has a value for '{parameter}', and its keys are not the cell keys of that parameter")

    @staticmethod
    def _check_rec_19(cell: Cell) -> None:
        """Enforce REC-19: a cell contains at least one message or value."""
        if len(cell["messages"]) == 0 and len(cell["values"]) == 0:
            raise InvalidRecord("REC-19", "the record: a cell has no message and no value")

    @staticmethod
    def _check_rec_20(rules: Rules, cells: list[Cell], by_place: Mapping[bytes, Cell]) -> None:
        """Enforce REC-20: every placed parameter of every recorded message is present in its home cell."""
        for cell in cells:
            for name in cell["messages"]:
                for parameter in rules.messages[name].placed:
                    home = by_place.get(place(part(cell["keys"], rules.cell_keys[parameter])))
                    if home is None or parameter not in home["values"]:
                        raise InvalidRecord("REC-20", f"the record: it has the message '{name}' and not its value of '{parameter}'")

    @staticmethod
    def _check_rec_21(rules: Rules, cells: list[Cell]) -> None:
        """Enforce REC-21: every stored value is referenced by at least one recorded message at its home cell."""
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
        """Enforce REC-22: cells and per-cell message lists are strictly ascending (no duplicates)."""
        if not Reading._cells_in_order(cells) or not Reading._names_in_order(cells):
            raise InvalidRecord("REC-22", "the record: its cells, or the messages of a cell, are not in their order, each once")

    @staticmethod
    def _cells_in_order(cells: list[Cell]) -> bool:
        """Return whether ``cells`` are in strictly ascending cell order."""
        for i in range(1, len(cells)):
            if not order(cells[i - 1]["keys"]) < order(cells[i]["keys"]):
                return False
        return True

    @staticmethod
    def _names_in_order(cells: list[Cell]) -> bool:
        """Return whether every cell's ``messages`` list is in strictly ascending name order."""
        for cell in cells:
            names = cell["messages"]
            for i in range(1, len(names)):
                if not code_units(names[i - 1]) < code_units(names[i]):
                    return False
        return True

    # -- Slot materialization from cells ----------------------------------------

    @staticmethod
    def _slots(rules: Rules, seed: Values, entry: Values, cells: list[Cell], by_place: Mapping[bytes, Cell]) -> list[Slot]:
        """Materialize slots for all recorded messages in cell order, then message name order."""
        outside = {key: seed[key] for key in rules.entry if key in seed}
        slots: list[Slot] = []
        for cell in cells:
            every_key = {**outside, **entry, **cell["keys"]}
            for name in cell["messages"]:
                slots.append(Reading._slot(rules, seed, by_place, rules.messages[name], every_key))
        return slots

    @staticmethod
    def _slot(rules: Rules, seed: Values, by_place: Mapping[bytes, Cell], message: MessageRules, every_key: Values) -> Slot:
        """Materialize one slot for ``message`` using ``every_key``, ``seed``, and ``by_place`` (``REC-20``)."""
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
        """Look up the non-key ``parameter`` value from ``seed`` or its home cell."""
        if parameter in rules.external:
            return seed[parameter]
        return by_place[place(part(keys, rules.cell_keys[parameter]))]["values"][parameter]

    def seen_value(self, view: list[Row], parameter: str, keys: Mapping[str, Any]) -> Looked:
        """Look up the value a role has observed for non-key ``parameter`` at ``keys``.

        Returns the seed value for external parameters; otherwise searches
        ``view`` for a row carrying ``parameter`` that matches ``keys`` on the
        parameter's home keys. Because each value is stored once per home cell,
        at most one distinct value exists.
        """
        if parameter in self.rules.external:
            return Looked(True, self.seed[parameter])
        home = self.rules.home[parameter]
        if not has_all(keys, home):
            return NOT_FOUND    # home includes a key not yet minted by this message
        for row in view:
            if parameter in row and same_at(row, keys, home):
                return Looked(True, row[parameter])
        return NOT_FOUND

    def read_values(self, view: list[Row], message: str, keys: Mapping[str, Any]) -> Values:
        """Return all non-key ``in`` parameter values of ``message`` visible in ``view`` at ``keys``."""
        read: Values = {}
        for parameter in self.rules.messages[message].read:
            looked = self.seen_value(view, parameter, keys)
            if looked.found:
                read[parameter] = looked.value
        return read

    @staticmethod
    def row(slot: Slot) -> Row:
        """Flatten ``slot`` into a single parameter-value row (``keys``, ``in``, ``out``)."""
        return {**slot["keys"], **slot["in"], **slot["out"]}

    def rows(self) -> list[Row]:
        """Return all rows in the record: the seed (if non-empty) followed by every slot row."""
        rows: list[Row] = []
        if len(self.rules.external) > 0:
            rows.append(self.seed)
        for slot in self.slots:
            rows.append(self.row(slot))
        return rows

    def view(self, role: str) -> list[Row]:
        """Return the LoST view for ``role``: the seed (if non-empty) plus rows sent or received by ``role``."""
        view: list[Row] = []
        if len(self.rules.external) > 0:
            view.append(self.seed)
        for slot in self.slots:
            message = self.rules.messages[slot["message"]]
            if role == message.sender or role == message.receiver:
                view.append(self.row(slot))
        return view

    def held(self, key: str) -> Looked:
        """Look up the record's bound value for entry key ``key`` from ``seed`` or ``entry``."""
        if key in self.seed:
            return Looked(True, self.seed[key])
        if key in self.entry:
            return Looked(True, self.entry[key])
        return NOT_FOUND

    def has_slot(self, message: str, keys: Mapping[str, Any], out: Mapping[str, Any]) -> bool:
        """Return whether the record already contains a slot with ``message``, ``keys``, and ``out`` (``OUT-5``)."""
        for slot in self.slots:
            if slot["message"] == message and same_value(slot["keys"], keys) and same_value(slot["out"], out):
                return True
        return False

    def has_equal_slot(self, slot: Slot) -> bool:
        """Return whether the record contains a slot value-equal to ``slot`` (``RCV-5``)."""
        for held in self.slots:
            if same_value(held, slot):
                return True
        return False


__all__ = ["NOT_FOUND", "Looked", "Reading", "Row", "same_at"]
