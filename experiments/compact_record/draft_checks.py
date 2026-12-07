"""The draft of the record as cells (docs/record-as-cells.md), run.

``Cells`` is a reading of the draft's rules, written from the text of the
draft and not from the engine.  The script holds it to the records that the
reference engine makes:

1. each record of the engine, turned into cells, keeps each rule of the
   draft, and the slots that are read from the cells are the slots of the
   record;
2. the engine gives equal answers (done, and the message templates of each
   role) for the record and for the slots that are read from its cells;
3. the next record of the draft, applied to the accepted messages in three
   orders, gives the same cells each time;
4. each rule of the draft is broken by a record that is written here, and
   the reading names the rule;
5. the sizes of the two forms;
6. three cases of the proof reader's answer of 2026-12-01.  She found a
   defect of this reading as it was sent to her: it compared the values of
   keys with the host's equality, under which ``true`` is equal to ``1``.
   The reading compares the canonical JSON now.  Her packet, with the
   reading as it was, is in ``proof_reader/``.

The records: the records of the engine's vectors that the engine does not
refuse; the three recorded runs of the returns desk; a negotiation with
rounds; and each record of each agent in the walks of
``tests/verdict/test_peer_verdict.py``, for its 51 protocols and for six
protocols whose keys are not a tree.

Bounded: a time limit and a cap on the records.  Run from the root of the
repository:

    PYTHONPATH=src:. PYTHONHASHSEED=0 _venv/bin/python -B experiments/compact_record/draft_checks.py
"""

from __future__ import annotations

import copy
import json
import random
import sys
import time
from pathlib import Path
from typing import Any

from charter.ail import Charters
from charter.engine import Engine
from charter.engine.errors import InvalidRecord
from charter.model.identity import canonical_json
from charter.model.models import Adornment
from charter.model.names import code_units, sorted_names
from charter.model.protocol import Protocol

ROOT = Path(__file__).parents[2]
SECONDS = 150.0
RECORDS = 20000
START = time.monotonic()


def _order(keys: dict[str, Any]) -> tuple[int, bytes]:
    """The place of a cell among the cells: a cell with fewer keys comes
    first; two cells with the same number of keys are in the order of the
    canonical JSON of their keys, compared as section 7.3 compares names."""
    return len(keys), code_units(canonical_json(keys).decode("utf-8"))


class Cells:
    """The draft's record, for one protocol."""

    def __init__(self, protocol: Protocol) -> None:
        self.protocol = protocol
        self.keys = {p.name for p in protocol.parameters if p.key}
        self.external = {p.name for p in protocol.parameters if p.external}
        self.entry = set(protocol.entry_keys())
        self.minted_entry = self.entry - self.external
        self.messages = {m.name: m for m in protocol.messages}
        self.home = {name: set(keys) for name, keys in protocol.key_integrity().places.items()}

    # ---- the terms of the draft

    def cell_keys_of_message(self, name: str) -> set[str]:
        return {p.name for p in self.messages[name].parameters if p.name in self.keys} - self.entry

    def cell_keys_of_parameter(self, name: str) -> set[str]:
        return self.home[name] - self.entry

    def carried(self, name: str, adornment: Adornment) -> list[str]:
        """The inputs, or the outputs, of a message that are not keys."""
        return sorted_names(p.name for p in self.messages[name].parameters if p.adornment is adornment and p.name not in self.keys)

    def placed(self, name: str) -> list[str]:
        """The inputs and outputs of a message that have a place in a cell."""
        both = self.carried(name, Adornment.IN) + self.carried(name, Adornment.OUT)
        return [p for p in both if p not in self.external]

    @staticmethod
    def cell_at(record: dict[str, Any], keys: dict[str, Any]) -> dict[str, Any] | None:
        """The cell at *keys*.  Two sets of values of keys are the same
        place when their canonical JSON is the same text: the equality of
        section 6, and the one that the order of ``REC-22`` uses.  The
        host's own equality is not that one: it has ``true`` equal to ``1``
        (the proof reader's ``JsonRound``)."""
        for cell in record["cells"]:
            if canonical_json(cell["keys"]) == canonical_json(keys):
                return cell
        return None

    def value_at(self, record: dict[str, Any], parameter: str, keys: dict[str, Any]) -> Any:
        """The value of *parameter* at *keys*, or ``KeyError``."""
        cell = self.cell_at(record, {k: keys[k] for k in self.cell_keys_of_parameter(parameter)})
        if cell is None:
            raise KeyError(parameter)
        return cell["values"][parameter]

    def slots(self, record: dict[str, Any]) -> list[dict[str, Any]]:
        """The slots of the record, in the order of the draft, each with its row."""
        found = []
        outside = {k: record["seed"][k] for k in self.entry & self.external}
        for cell in record["cells"]:
            for name in cell["messages"]:
                keys = {**outside, **record["entry"], **cell["keys"]}
                found.append({
                    "message": name, "keys": keys,
                    "in": {p: self._read(record, p, keys) for p in self.carried(name, Adornment.IN)},
                    "out": {p: self._read(record, p, keys) for p in self.carried(name, Adornment.OUT)},
                })
        return found

    def _read(self, record: dict[str, Any], parameter: str, keys: dict[str, Any]) -> Any:
        return record["seed"][parameter] if parameter in self.external else self.value_at(record, parameter, keys)

    # ---- the next record of the draft (ENG-2)

    def first(self, protocol_hash: str, seed: dict[str, Any]) -> dict[str, Any]:
        return {"protocol": protocol_hash, "seed": seed, "entry": {}, "cells": []}

    def next_record(self, record: dict[str, Any], accepted: dict[str, Any]) -> dict[str, Any]:
        """The record with the accepted message: its name in the cell of its
        keys, and each of its values at its place."""
        grown = copy.deepcopy(record)
        keys = accepted["keys"]
        grown["entry"] = {k: keys[k] for k in sorted_names(self.minted_entry)}
        self._cell(grown, {k: keys[k] for k in self.cell_keys_of_message(accepted["message"])})["messages"].append(accepted["message"])
        for member in ("in", "out"):
            for parameter, value in accepted[member].items():
                if parameter not in self.external:
                    self._cell(grown, {k: keys[k] for k in self.cell_keys_of_parameter(parameter)})["values"][parameter] = value
        for cell in grown["cells"]:
            cell["messages"] = sorted_names(cell["messages"])
        grown["cells"].sort(key=lambda cell: _order(cell["keys"]))
        return grown

    def _cell(self, record: dict[str, Any], keys: dict[str, Any]) -> dict[str, Any]:
        cell = self.cell_at(record, keys)
        if cell is None:
            cell = {"keys": keys, "values": {}, "messages": []}
            record["cells"].append(cell)
        return cell

    def from_slots(self, record: dict[str, Any]) -> dict[str, Any]:
        """The cells of a record of section 9.1 as it is now."""
        cells = self.first(record["protocol"], record["seed"])
        for slot in record["slots"]:
            cells = self.next_record(cells, slot)
        return cells

    # ---- the rules of the draft

    def broken(self, record: Any) -> list[str]:
        """The rules of the draft that the record breaks.  The rules of the
        form come first; a record of a wrong form is not read further."""
        form = self._form(record)
        if form:
            return form
        found = []
        slots = [(cell, name) for cell in record["cells"] for name in cell["messages"]]
        want_entry = self.minted_entry if record["cells"] else set()
        if set(record["entry"]) != want_entry:
            found.append("REC-15")
        for cell in record["cells"]:
            names = set(cell["keys"])
            if any(name not in self.messages or self.cell_keys_of_message(name) != names for name in cell["messages"]):
                found.append("REC-17")
            if any(p not in self.home or p in self.external or self.cell_keys_of_parameter(p) != names for p in cell["values"]):
                found.append("REC-18")
            if not cell["messages"] and not cell["values"]:
                found.append("REC-19")
        if found:
            return sorted(set(found))
        for cell, name in slots:
            for parameter in self.placed(name):
                home = self.cell_at(record, {k: cell["keys"][k] for k in self.cell_keys_of_parameter(parameter)})
                if home is None or parameter not in home["values"]:
                    found.append("REC-20")
        for cell in record["cells"]:
            for parameter in cell["values"]:
                if not any(self._has(cell, parameter, other, name) for other, name in slots):
                    found.append("REC-21")
        orders = [_order(cell["keys"]) for cell in record["cells"]]
        if any(a >= b for a, b in zip(orders, orders[1:])):
            found.append("REC-22")
        for cell in record["cells"]:
            units = [code_units(name) for name in cell["messages"]]
            if any(a >= b for a, b in zip(units, units[1:])):
                found.append("REC-22")
        return sorted(set(found))

    def _has(self, cell: dict[str, Any], parameter: str, other: dict[str, Any], name: str) -> bool:
        """Whether the slot *name* of the cell *other* has the value of
        *parameter* that is in *cell*."""
        if parameter not in self.placed(name):
            return False
        return all(k in other["keys"] and canonical_json(other["keys"][k]) == canonical_json(v) for k, v in cell["keys"].items())

    def _form(self, record: Any) -> list[str]:
        if not isinstance(record, dict) or set(record) != {"protocol", "seed", "entry", "cells"}:
            return ["REC-1"]
        if record["protocol"] != self.protocol.content_hash:
            return ["REC-2"]
        if not isinstance(record["seed"], dict) or set(record["seed"]) != self.external:
            return ["REC-3"]
        if not isinstance(record["entry"], dict):
            return ["REC-15"]
        if not isinstance(record["cells"], list):
            return ["REC-4"]
        for cell in record["cells"]:
            if not isinstance(cell, dict) or set(cell) != {"keys", "values", "messages"}:
                return ["REC-16"]
            if not isinstance(cell["keys"], dict) or not isinstance(cell["values"], dict) or not isinstance(cell["messages"], list):
                return ["REC-16"]
        return []


def size(value: Any) -> int:
    return len(canonical_json(value))


def text(slot: dict[str, Any]) -> str:
    return json.dumps(slot, sort_keys=True)


class Tally:
    def __init__(self) -> None:
        self.records = 0
        self.slots = 0
        self.now = 0
        self.cells = 0
        self.failures: list[str] = []

    def hold(self, where: str, engine: Engine, cells: Cells, record: dict[str, Any], rng: random.Random) -> None:
        """Checks 1 to 3 for one record of the engine."""
        compact = cells.from_slots(record)
        broken = cells.broken(compact)
        if broken:
            self.failures.append(f"{where}: the cells break {broken}")
            return
        read = cells.slots(compact)
        if sorted(map(text, read)) != sorted(map(text, record["slots"])):
            self.failures.append(f"{where}: the slots that are read from the cells are not the slots of the record")
            return
        again = {"protocol": record["protocol"], "seed": record["seed"], "slots": read}
        if engine.done(again) != engine.done(record):
            self.failures.append(f"{where}: done differs")
        for role in engine.rules.protocol.roles:
            one = sorted(text(t) for t in engine.enabled(record, role.name))
            two = sorted(text(t) for t in engine.enabled(again, role.name))
            if one != two:
                self.failures.append(f"{where}: the message templates of {role.name} differ")
        for order in (list(reversed(record["slots"])), rng.sample(record["slots"], len(record["slots"]))):
            other = cells.first(record["protocol"], record["seed"])
            for slot in order:
                other = cells.next_record(other, slot)
            if canonical_json(other) != canonical_json(compact):
                self.failures.append(f"{where}: another order of the messages gives other cells")
        self.records += 1
        self.slots += len(record["slots"])
        self.now += size(record)
        self.cells += size(compact)


def out_of_time() -> bool:
    return time.monotonic() - START > SECONDS


def vector_records(tally: Tally, rng: random.Random) -> None:
    data = json.loads((ROOT / "tests/engine/vectors/engine.json").read_text(encoding="utf-8"))
    before = tally.records
    seen: set[bytes] = set()
    for vector in data["vectors"]:
        protocol = Protocol.from_body(data["protocols"][vector["protocol"]])
        engine, cells = Engine(protocol), Cells(protocol)
        record = vector.get("record")
        if not isinstance(record, dict) or canonical_json(record) in seen:
            continue
        seen.add(canonical_json(record))
        try:
            engine.done(record)
        except InvalidRecord:
            continue
        tally.hold(f"vector '{vector['name']}'", engine, cells, record, rng)
    print(f"the engine's vectors: {tally.records - before} records that the engine does not refuse")


def example_records(tally: Tally, rng: random.Random) -> None:
    protocol = Charters().compile((ROOT / "examples/returns-desk/refund.charter").read_text())["Refund"]
    engine, cells = Engine(protocol), Cells(protocol)
    for path in sorted((ROOT / "examples/returns-desk/runs").glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))["record"]
        before = tally.now, tally.cells
        tally.hold(path.name, engine, cells, record, rng)
        print(f"returns desk, {path.stem}: {len(record['slots'])} messages, {tally.now - before[0]} bytes now, {tally.cells - before[1]} in cells")


HAGGLE = """protocol Haggle { roles { buyer: Agent; seller: Agent; }
  bindings { id: String @key; item: String; terms: String; round: String @key; price: String; answer: String; deal: String; }
  messages {
    buyer -> seller.Open   { out id; out item; out terms; }
    seller -> buyer.Offer  { in id; in item; in terms; out round; out price; }
    buyer -> seller.Answer { in id; in round; in item; in terms; in price; out answer; }
    buyer -> seller.Close  { in id; in item; out deal; }
  } }
"""


def haggle(engine: Engine, rounds: int) -> dict[str, Any]:
    """A record of the two roles of ``Haggle``, made with the engine."""
    record = engine.initial_record({})
    sends = [("Open", {}, {"id": "haggle-000017", "item": "A brass desk lamp, 1930s, rewired",
                           "terms": "Collection in person; payment on collection; no returns after seven days."})]
    for n in range(rounds):
        sends.append(("Offer", {"id": "haggle-000017"}, {"round": f"round-{n:04d}", "price": f"{140 - n % 50}.00"}))
        sends.append(("Answer", {"id": "haggle-000017", "round": f"round-{n:04d}"}, {"answer": "too high"}))
    sends.append(("Close", {"id": "haggle-000017"}, {"deal": "none"}))
    for message, keys, out in sends:
        outcome = engine.decide(record, {"protocol": engine.rules.hash, "message": message, "keys": keys, "out": out})
        assert outcome["outcome"] == "accepted", outcome
        record = engine.apply(record, outcome)
    return record


def haggle_records(tally: Tally, rng: random.Random) -> dict[str, Any]:
    protocol = Charters().compile(HAGGLE)["Haggle"]
    engine, cells = Engine(protocol), Cells(protocol)
    for rounds in (2, 10, 100):
        record = haggle(engine, rounds)
        before = tally.now, tally.cells
        tally.hold(f"Haggle, {rounds} rounds", engine, cells, record, rng)
        print(f"Haggle, {rounds} rounds: {len(record['slots'])} messages, {tally.now - before[0]} bytes now, {tally.cells - before[1]} in cells")
    return cells.from_slots(haggle(engine, 2))


def walk_records(tally: Tally, rng: random.Random) -> None:
    """Each record of each agent in the walks of the test of the verdict."""
    from tests.verdict.test_peer_verdict import PROTOCOLS, PeerWalk

    walked = 0
    before = tally.records
    shapes = json.loads((ROOT / "tests/wire/vectors/rounds.json").read_text(encoding="utf-8"))["protocols"]
    not_trees = [
        (f"rounds.json:{name}", Charters().compile("\n".join(shapes[name]["charter"]) + "\n")[name])
        for name in NOT_TREES
    ]
    for where, protocol in [*not_trees, *PROTOCOLS]:
        if out_of_time() or tally.records >= RECORDS:
            break
        walk = PeerWalk(protocol)
        engine, cells = Engine(protocol), Cells(protocol)
        walked += 1
        seen: set[frozenset[str]] = set()
        for records, _sent in walk.states:
            for slots in records:
                if slots in seen or out_of_time() or tally.records >= RECORDS:
                    continue
                seen.add(slots)
                tally.hold(where, engine, cells, walk.record(slots), rng)
    print(f"the walks: {walked} of {len(PROTOCOLS) + len(NOT_TREES)} protocols, {tally.records - before} records of agents")


NOT_TREES = ("Sib", "SibTwo", "Grid", "TwoParents", "UnderItself", "MiddleKeyLeftOut")
"""Protocols of ``tests/wire/vectors/rounds.json`` whose keys are not a tree:
a message with two keys of which neither is above the other, a key minted
under two sets of keys, a key minted under itself, and a message that has a
key and not the key above it."""


def broken_records(base: dict[str, Any]) -> list[tuple[str, str, dict[str, Any]]]:
    """For each rule of the draft, a record of ``Haggle`` that breaks it.
    *base* has two rounds: the cell of the task and one cell for each round."""
    def changed(change: Any) -> dict[str, Any]:
        record = copy.deepcopy(base)
        change(record)
        return record

    def swap(record: dict[str, Any]) -> None:
        record["cells"][1], record["cells"][2] = record["cells"][2], record["cells"][1]

    return [
        ("REC-1", "a member more", changed(lambda r: r.update(extra=1))),
        ("REC-1", "the member slots of the form of now", {"protocol": base["protocol"], "seed": {}, "slots": []}),
        ("REC-15", "no value for the entry key", changed(lambda r: r.update(entry={}))),
        ("REC-15", "a value for the entry key and no cell", changed(lambda r: r.update(cells=[]))),
        ("REC-16", "a cell with a member more", changed(lambda r: r["cells"][0].update(extra=1))),
        ("REC-16", "the messages of a cell are not a list", changed(lambda r: r["cells"][0].update(messages={}))),
        ("REC-17", "a message of a round in the cell of the task", changed(lambda r: r["cells"][0]["messages"].append("Offer"))),
        ("REC-17", "a name that is not the name of a message", changed(lambda r: r["cells"][0]["messages"].append("Shout"))),
        ("REC-18", "a value of a round in the cell of the task", changed(lambda r: r["cells"][0]["values"].update(price="1.00"))),
        ("REC-18", "a key among the values of a cell", changed(lambda r: r["cells"][1]["values"].update(round="round-0000"))),
        ("REC-19", "a cell with no message and no value", changed(lambda r: r["cells"].append({"keys": {"round": "round-9999"}, "values": {}, "messages": []}))),
        ("REC-20", "a message without one of its values", changed(lambda r: r["cells"][1]["values"].pop("price"))),
        ("REC-21", "a value that no message has", changed(lambda r: r["cells"][0]["messages"].remove("Close"))),
        ("REC-22", "two cells in the other order", changed(swap)),
        ("REC-22", "a message twice in a cell", changed(lambda r: r["cells"][1]["messages"].insert(0, "Answer"))),
    ]


THE_ANSWER = """
protocol JsonRound {
 roles { a: Agent; b: Agent; }
 bindings { t: String @external @key; r: JSON @key; p: String; }
 messages { a -> b.Start { in t; out r; } b -> a.Report { in t; in r; out p; } }
}
protocol NameOnly {
 roles { a: Agent; b: Agent; }
 bindings { t: String @external @key; }
 messages { a -> b.A { in t; } b -> a.B { in t; } }
}
"""
"""Two protocols of the proof reader's answer of 2026-12-01
(``docs/theory/compact_record_proofs.md``)."""


def cases_of_the_answer() -> list[str]:
    """Three cases of the proof reader's answer, each against this reading.
    The first two failed in the reading as it was sent to her: it compared
    the values of keys with the host's equality."""
    wrong = []
    protocols = Charters().compile(THE_ANSWER)

    round_ = protocols["JsonRound"]
    engine, cells = Engine(round_), Cells(round_)
    record = engine.initial_record({"t": "T"})
    for value in (True, 1):
        outcome = engine.decide(record, {"protocol": engine.rules.hash, "message": "Start", "keys": {"t": "T"}, "out": {"r": value}})
        assert outcome["outcome"] == "accepted", outcome
        record = engine.apply(record, outcome)
    compact = cells.from_slots(record)
    places = [canonical_json(cell["keys"]).decode() for cell in compact["cells"]]
    print(f"  JsonRound, a round at true and a round at 1: cells at {places}, broken {cells.broken(compact)}")
    if places != ['{"r":1}', '{"r":true}'] or cells.broken(compact):
        wrong.append("JsonRound: two rounds are not two cells")

    apart = {"protocol": round_.content_hash, "seed": {"t": "T"}, "entry": {}, "cells": [
        {"keys": {"r": 1}, "values": {"p": "P"}, "messages": []},
        {"keys": {"r": True}, "values": {}, "messages": ["Report"]},
    ]}
    found = cells.broken(apart)
    print(f"  JsonRound, Report at true and its value at 1: broken {found}")
    if found != ["REC-20", "REC-21"]:
        wrong.append("JsonRound: a value at another place is read")

    names = protocols["NameOnly"]
    cells = Cells(names)
    row = {"keys": {"t": "T"}, "in": {}, "out": {}}
    one = cells.next_record(cells.first(names.content_hash, {"t": "T"}), {"message": "A", **row})
    two = cells.next_record(cells.first(names.content_hash, {"t": "T"}), {"message": "B", **row})
    same_rows = [(s["keys"], s["in"], s["out"]) for s in cells.slots(one)] == [(s["keys"], s["in"], s["out"]) for s in cells.slots(two)]
    print(f"  NameOnly, A alone and B alone: equal rows {same_rows}, equal records {one == two}")
    if not same_rows or one == two:
        wrong.append("NameOnly: the rows without the names tell the two records apart")
    return wrong


def main() -> int:
    rng = random.Random(20261201)
    tally = Tally()
    vector_records(tally, rng)
    example_records(tally, rng)
    base = haggle_records(tally, rng)
    walk_records(tally, rng)
    print(f"in all: {tally.records} records, {tally.slots} messages; {tally.now} bytes now, {tally.cells} bytes in cells ({100 * tally.cells // tally.now}%)")
    print(f"failures of checks 1 to 3: {len(tally.failures)}")
    for failure in tally.failures[:20]:
        print("  " + failure)

    cells = Cells(Charters().compile(HAGGLE)["Haggle"])
    assert cells.broken(base) == [], cells.broken(base)
    wrong = 0
    print("each rule of the draft, broken:")
    for rule, what, record in broken_records(base):
        found = cells.broken(record)
        mark = "ok" if found == [rule] else "WRONG"
        wrong += mark == "WRONG"
        print(f"  {rule}: {what}: the reading names {found} {mark}")
    print("three cases of the proof reader's answer:")
    answer = cases_of_the_answer()
    for line in answer:
        print("  WRONG " + line)
    print(f"seconds: {time.monotonic() - START:.0f}")
    return 1 if tally.failures or wrong or answer else 0


if __name__ == "__main__":
    sys.exit(main())
