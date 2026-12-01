"""One record, as the rules read it.

A record holds a seed and slots.  A slot is one message with each of its
values: its keys, what it read and what it produced.  The rules ask of a
record what a role has seen and which value it has seen for a parameter.
:class:`Reading` holds one record with the rules of its protocol and answers
those questions.  It is made for one call of the engine and kept by nobody.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from flint.engine.errors import InvalidRecord
from flint.engine.rules import Rules, has_all
from flint.engine.types import Slot, Values
from flint.model.names import sorted_names
from flint.model.values import same_value

RECORD_MEMBERS = frozenset({"protocol", "seed", "slots"})
SLOT_MEMBERS = frozenset({"message", "keys", "in", "out"})
"""The members of a record and of a slot: exactly these."""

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
    """A record whose form was checked, with the rules of its protocol.

    A record is the caller's to hand in whole.  What is wrong with its form
    is not an outcome of a transaction: the constructor refuses it with
    :class:`~flint.engine.errors.InvalidRecord`, which names the rule that
    the record breaks (``REC-1`` to ``REC-8`` and ``REC-11`` to ``REC-14``
    of the specification).  A record has one value for each entry key
    (``REC-11``), one value for a parameter under the keys of its home
    (``REC-13``), and no slot twice (``REC-14``).  Whether a value is a
    value of its type is not looked at (``REC-9``).
    """

    rules: Rules
    seed: Values
    slots: list[Slot]

    def __init__(self, rules: Rules, record: object) -> None:
        self._check_rec_1(record)
        self._check_rec_2(rules, record)    # type: ignore[arg-type]  # REC-1 holds
        seed, slots = record["seed"], record["slots"]    # type: ignore[index]
        self._check_rec_3(rules, seed)
        self._check_rec_4(slots)
        for slot in slots:
            self._check_rec_5(slot)
            self._check_rec_6(rules, slot)
            self._check_rec_7(rules, slot)
            self._check_rec_12(rules, slot)
            self._check_rec_8(rules, slot)
        self._check_rec_11(rules, seed, slots)
        self._check_rec_13(rules, seed, slots)
        self._check_rec_14(slots)
        self.rules = rules
        self.seed = seed
        self.slots = slots

    # -- the rules of a record's form, one check for each ------------------------

    @staticmethod
    def _check_rec_1(record: object) -> None:
        """REC-1: a record has exactly ``protocol``, ``seed`` and ``slots``."""
        if not isinstance(record, Mapping) or set(record) != RECORD_MEMBERS:
            raise InvalidRecord("REC-1", "the record: an object with exactly 'protocol', 'seed' and 'slots' is expected")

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
    def _check_rec_4(slots: object) -> None:
        """REC-4: ``slots`` is a list."""
        if not isinstance(slots, list):
            raise InvalidRecord("REC-4", "the record: 'slots' is a list")

    @staticmethod
    def _check_rec_5(slot: object) -> None:
        """REC-5: a slot has exactly ``message``, ``keys``, ``in`` and
        ``out``."""
        if not isinstance(slot, Mapping) or set(slot) != SLOT_MEMBERS:
            raise InvalidRecord("REC-5", "the record: a slot is an object with exactly 'message', 'keys', 'in' and 'out'")

    @staticmethod
    def _check_rec_6(rules: Rules, slot: Mapping[str, Any]) -> None:
        """REC-6: the ``message`` of a slot is a message of the protocol."""
        name = slot["message"]
        if not isinstance(name, str) or name not in rules.messages:
            raise InvalidRecord("REC-6", f"the record: a slot names {name!r}, which is not a message of the protocol")

    @staticmethod
    def _check_rec_7(rules: Rules, slot: Mapping[str, Any]) -> None:
        """REC-7: the ``keys`` of a slot has a member for each key of the
        message and no other."""
        name, keys = slot["message"], slot["keys"]
        if not isinstance(keys, Mapping) or set(keys) != set(rules.messages[name].carried_keys):
            raise InvalidRecord("REC-7", f"the record: a slot of '{name}' has a value for each key the message carries and no other")

    @staticmethod
    def _check_rec_8(rules: Rules, slot: Mapping[str, Any]) -> None:
        """REC-8: the ``out`` of a slot has a member for each non-key that
        the message produces and no other."""
        name, out = slot["message"], slot["out"]
        if not isinstance(out, Mapping) or set(out) != set(rules.messages[name].produced):
            raise InvalidRecord(
                "REC-8", f"the record: a slot of '{name}' has a value for each non-key the message produces and no other"
            )

    @staticmethod
    def _check_rec_12(rules: Rules, slot: Mapping[str, Any]) -> None:
        """REC-12: the ``in`` of a slot has a member for each non-key that
        the message reads and no other."""
        name, read = slot["message"], slot["in"]
        if not isinstance(read, Mapping) or set(read) != set(rules.messages[name].read):
            raise InvalidRecord(
                "REC-12", f"the record: a slot of '{name}' has a value for each non-key the message reads and no other"
            )

    @staticmethod
    def _check_rec_11(rules: Rules, seed: Mapping[str, Any], slots: list[Mapping[str, Any]]) -> None:
        """REC-11: the record has one value for each entry key.  The value
        is the seed's, for an external key, or else that of the first slot
        that has the key; each later slot that has the key has an equal
        value.  One pass over the slots."""
        first: dict[str, Any] = {key: seed[key] for key in rules.entry if key in seed}
        for slot in slots:
            for key, value in slot["keys"].items():
                if key not in rules.entry:
                    continue
                if key not in first:
                    first[key] = value
                elif not same_value(value, first[key]):
                    raise InvalidRecord(
                        "REC-11", f"the record: a slot of '{slot['message']}' has another value for the entry key '{key}' than the record has"
                    )

    @staticmethod
    def _check_rec_13(rules: Rules, seed: Mapping[str, Any], slots: list[Mapping[str, Any]]) -> None:
        """REC-13: the record has one value at most for a parameter under
        the keys of its home."""
        found = Reading._second_value(rules, seed, slots)
        if found is not None:
            raise InvalidRecord("REC-13", f"the record: {found}")

    @staticmethod
    def _second_value(rules: Rules, seed: Mapping[str, Any], slots: list[Mapping[str, Any]]) -> str | None:
        """What breaks REC-13 in these slots, in words, or nothing.  A row
        that has an external non-key has the seed's value.  Two rows that
        have another non-key, with equal values for each key of its home,
        have equal values for it.  Each slot is compared with each slot
        before it."""
        rows = [{**slot["keys"], **slot["in"], **slot["out"]} for slot in slots]
        for i in range(len(rows)):
            row = rows[i]
            for parameter in row:
                if parameter in rules.keys:
                    continue
                if parameter in rules.external:
                    if not same_value(row[parameter], seed[parameter]):
                        return f"a slot of '{slots[i]['message']}' has another value for '{parameter}' than the seed"
                    continue
                home = rules.home[parameter]
                for j in range(i):
                    earlier = rows[j]
                    if parameter in earlier and same_at(earlier, row, home) and not same_value(earlier[parameter], row[parameter]):
                        return f"two slots have two values for '{parameter}' under the same keys of its home"
        return None

    @staticmethod
    def _check_rec_14(slots: list[Mapping[str, Any]]) -> None:
        """REC-14: no two slots of the record are equal."""
        for i in range(len(slots)):
            for j in range(i):
                if same_value(slots[i], slots[j]):
                    raise InvalidRecord("REC-14", f"the record: two slots of '{slots[i]['message']}' are equal")

    def seen_value(self, view: list[Row], parameter: str, keys: Mapping[str, Any]) -> Looked:
        """The value that a role has seen for the non-key *parameter* at
        *keys*, where *view* is what the role has seen: the seed's for an
        external parameter; otherwise the value in a row of the view that
        has the parameter and has the value of *keys* for each key of its
        home.  The record has one such value at most (``REC-13``)."""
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
        holds one: the seed's, or that of the first slot that carries the
        key."""
        if key in self.seed:
            return Looked(True, self.seed[key])
        for slot in self.slots:
            if key in slot["keys"]:
                return Looked(True, slot["keys"][key])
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
        message, and equal ``keys``, ``in`` and ``out`` (``REC-14``)."""
        for held in self.slots:
            if same_value(held, slot):
                return True
        return False


__all__ = ["NOT_FOUND", "Looked", "Reading", "Row", "same_at"]
