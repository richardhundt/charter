"""What the tests of the engine ask of a record in cells.

A record has each value once, and its messages as names (the
specification's section 9.1).  A test that speaks of the messages of a
record with their values reads them as the engine reads them
(:class:`charter.engine.reading.Reading`), and a test that needs a record with
given messages makes it with the engine's own function of the next record.
"""

from __future__ import annotations

from typing import Any

from charter.engine import Engine
from charter.engine.reading import Reading


def slots_of(engine: Engine, record: Any) -> list[dict[str, Any]]:
    """The slots of *record*, as the engine reads them: each message with its
    keys, what it read and what it produced, in the order of the cells."""
    return Reading(engine.rules, record).slots


def record_of(engine: Engine, seed: dict[str, Any], slots: list[dict[str, Any]]) -> dict[str, Any]:
    """The record with *seed* that has *slots*, each an accepted message
    with its values: the next record of each, from the first record."""
    record = engine.initial_record(seed)
    for slot in slots:
        record = engine.apply(record, {"outcome": "accepted", **slot})
    return record


def count_of_messages(record: Any) -> int:
    """How many messages *record* has."""
    return sum(len(cell["messages"]) for cell in record["cells"])
