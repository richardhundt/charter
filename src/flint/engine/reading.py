"""One record, as the rules read it.

A record holds a seed and slots.  The rules ask more of it than it writes
down: the value that a message read, the row that a slot stands for, what a
role has seen.  :class:`Reading` holds one record with the rules of its
protocol and answers those questions.  It is made for one call of the engine
and kept by nobody.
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
SLOT_MEMBERS = frozenset({"message", "keys", "out"})
"""The members of a record and of a slot: exactly these."""

Row = Mapping[str, Any]
"""A row: the value of each parameter that one message carries, or the
seed.  A slot stands for a row: its keys, what it produced, and what it
read."""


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
    the record breaks (``REC-1`` to ``REC-8`` of the specification).  A
    record has one value for each entry key: a slot that has another value
    is a slot of another enactment, and the record is refused in the same
    way (``REC-11``).  Whether a value is a value of its type is not looked
    at (``REC-9``).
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
            self._check_rec_8(rules, slot)
        self._check_rec_11(rules, seed, slots)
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
        """REC-5: a slot has exactly ``message``, ``keys`` and ``out``."""
        if not isinstance(slot, Mapping) or set(slot) != SLOT_MEMBERS:
            raise InvalidRecord("REC-5", "the record: a slot is an object with exactly 'message', 'keys' and 'out'")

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

    def lookup(self, parameter: str, keys: Mapping[str, Any]) -> Looked:
        """Whether the non-key *parameter* has a value for a message at
        *keys*, and the value: the seed's for an external parameter,
        otherwise the one produced at the same values of the keys of its
        home."""
        if parameter in self.rules.external:
            return Looked(True, self.seed[parameter])
        home = self.rules.home[parameter]
        if not has_all(keys, home):
            return NOT_FOUND    # its home has a key that this message has yet to mint
        for slot in self.slots:
            if parameter in slot["out"] and same_at(slot["keys"], keys, home):
                return Looked(True, slot["out"][parameter])
        return NOT_FOUND

    def read_values(self, message: str, keys: Mapping[str, Any]) -> Values:
        """The value of each non-key that *message* reads at *keys*, for
        those that have a value."""
        read: Values = {}
        for parameter in self.rules.messages[message].read:
            looked = self.lookup(parameter, keys)
            if looked.found:
                read[parameter] = looked.value
        return read

    def row(self, slot: Slot) -> Row:
        """The row that *slot* stands for: its keys, what it produced, and
        what it read.  A value that it read is looked up.  In a record that
        the engine made it is found, since the message was accepted.  In a
        record made some other way it can be missing, and the row then has
        null for it."""
        row = {**slot["keys"], **slot["out"]}
        for parameter in self.rules.messages[slot["message"]].read:
            row[parameter] = self.lookup(parameter, slot["keys"]).value
        return row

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

    def keys_held(self) -> set[str]:
        """The name of every key that the record has a value of."""
        held = set(self.seed)
        for slot in self.slots:
            held |= set(slot["keys"])
        return held

    def has_slot(self, message: str, keys: Mapping[str, Any], out: Mapping[str, Any]) -> bool:
        """Whether a slot of the record is exactly this message with these
        keys and these produced values."""
        for slot in self.slots:
            if slot["message"] == message and same_value(slot["keys"], keys) and same_value(slot["out"], out):
                return True
        return False


__all__ = ["NOT_FOUND", "Looked", "Reading", "Row", "same_at"]
