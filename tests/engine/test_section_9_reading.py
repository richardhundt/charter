"""The specification's section 9, read literally, gives what the engine gives.

``Reading9`` is the text of sections 9.1 (REC-15 to REC-22), 9.3, 9.4
(OUT-5, OUT-7, OUT-8, OUT-10, OUT-12), 9.5 (ENG-2), 9.6, 9.7 and 9.9
(RCV-5) of ``docs/specification.md`` written out as it reads, from the
protocol model alone.  It imports nothing of ``charter.engine``.  The test
walks records of every charter fixture, and of four small protocols that are
not safe or that have a required external parameter, with the reference
engine, and compares at each record: the message templates of each role,
the outcome of many transactions, the outcome of each message of the walk
when it is received, the next record, and whether the record is done.  A
walked record is one record for every role.

So a change of the engine that the text does not have, or a change of the
text that the engine does not have, fails here.  The engine itself is held
to the verifier's reference rules by ``tests/engine/test_engine.py``.

A record has cells (section 9.1, since 2026-12-01).  The reading finds the
cell of a value with the equality of section 6, cell by cell; the engine
finds it by the canonical JSON of the keys.  The two are held together
here.

A second test does the same on records that are written by hand: cells made
from random messages, and one record in four with something wrong in it (a
value or a name taken out, a value or a name in another cell, two cells in
the other order, a value under ``entry``).  An engine refuses a record that
breaks one of the rules ``REC-15`` to ``REC-22``, and the text says that the
record breaks that rule.  For each other record the text and the engine
give the same answers, for transactions and for sent messages.  So the two
are held together for every record of the right form, and not only for a
record that an engine made.

Bounded: at most 40 records and 400 transactions for a protocol, and 100
seconds in all; for the records written by hand, 150 a protocol and 100
seconds.
"""

from __future__ import annotations

import itertools
import json
import random
import time
from pathlib import Path
from typing import Any

from charter.ail import Charters
from charter.document import ProtocolDocument
from charter.engine import Engine, InvalidRecord
from charter.model.identity import canonical_json
from charter.model.models import Adornment
from charter.model.names import sorted_names
from charter.model.normal_form import normalize_value
from charter.model.values import among, same_value
from charter.verifier.synthetic import synthetic_value

ROOT = Path(__file__).parents[2]
RECORDS = 40
TRANSACTIONS = 400
SECONDS = 100


class Reading9:
    """The draft of section 9, read literally, for one protocol."""

    def __init__(self, protocol):
        self.protocol = protocol
        self.keys = [p.name for p in protocol.parameters if p.key]
        self.external = [p.name for p in protocol.parameters if p.external]
        self.types = {p.name: p.type for p in protocol.parameters}
        self.messages = {m.name: m for m in protocol.messages}
        self.home = protocol.key_integrity().homes    # section 5.5: the home of a parameter
        # section 5.5: an entry key is an external key, or a key that is an output of a message with no key among its inputs
        self.entry = set(k for k in self.keys if k in self.external)
        for m in protocol.messages:
            if not any(mp.name in self.keys and mp.adornment is Adornment.IN for mp in m.parameters):
                self.entry |= {mp.name for mp in m.parameters if mp.name in self.keys and mp.adornment is Adornment.OUT}
        # section 5.5: a required parameter is a non-key that is not private and not nilable
        self.required = [p.name for p in protocol.parameters if not (p.key or p.private or p.nilable)]

    # -- the parts of a message (section 5.5) ---------------------------------
    def of(self, message, adornment, are_keys):
        return sorted_names(mp.name for mp in self.messages[message].parameters if mp.adornment is adornment and (mp.name in self.keys) == are_keys)

    def keys_of(self, message):
        return sorted_names(mp.name for mp in self.messages[message].parameters if mp.name in self.keys)

    # -- 9.1 ---------------------------------------------------------------------
    def cell_keys_of_message(self, message):
        """The cell keys of a message: the keys of the message that are not entry keys."""
        return [k for k in self.keys_of(message) if k not in self.entry]

    def cell_keys_of_parameter(self, parameter):
        """The cell keys of a non-key that is not external: the keys of its home that are not entry keys."""
        return [k for k in self.home[parameter] if k not in self.entry]

    def placed(self, message):
        """The inputs and outputs of a message that are not keys and not external."""
        both = self.of(message, Adornment.IN, False) + self.of(message, Adornment.OUT, False)
        return [p for p in both if p not in self.external]

    def keys_of_slot(self, record, cell, message):
        """The keys of a slot: the value in the seed, for an external key; the value under ``entry``, for another entry
        key; the value under ``keys`` of the cell, for each other key."""
        keys = {}
        for key in self.keys_of(message):
            if key in self.external:
                keys[key] = record["seed"][key]
            elif key in self.entry:
                keys[key] = record["entry"][key]
            else:
                keys[key] = cell["keys"][key]
        return keys

    def cell_with_value(self, record, parameter, keys):
        """REC-20: the record has a value for a parameter at keys *K* when it has a cell whose ``keys`` has, for each
        cell key of the parameter, a value that is equal to the value of *K* (section 6), and no other member, and that
        cell has the parameter under ``values``.  The cell, or nothing."""
        wanted = self.cell_keys_of_parameter(parameter)
        for cell in record["cells"]:
            if set(cell["keys"]) == set(wanted) and all(same_value(cell["keys"][k], keys[k]) for k in wanted):
                if parameter in cell["values"]:
                    return cell
        return None

    def named(self, record):
        """Each slot of the record as (cell, name), in the order of the cells and of their names."""
        return [(cell, name) for cell in record["cells"] for name in cell["messages"]]

    def slots(self, record):
        """Each slot with its row (section 9.3): the keys of the slot, and for each input and each output that is not a
        key, the value in the seed when it is external, and otherwise the value of the record at the keys of the slot."""
        found = []
        for cell, name in self.named(record):
            keys = self.keys_of_slot(record, cell, name)
            slot = {"message": name, "keys": keys, "in": {}, "out": {}}
            for part, adornment in (("in", Adornment.IN), ("out", Adornment.OUT)):
                for parameter in self.of(name, adornment, False):
                    if parameter in self.external:
                        slot[part][parameter] = record["seed"][parameter]
                    else:
                        slot[part][parameter] = self.cell_with_value(record, parameter, keys)["values"][parameter]
            found.append(slot)
        return found

    def comes_before(self, a, b):
        """REC-22: a cell with fewer members under ``keys`` comes first; two cells with the same number are in the order
        of the canonical JSON of their ``keys``, the two texts compared as section 7.3 compares names (by UTF-16 code
        units)."""
        if len(a["keys"]) != len(b["keys"]):
            return len(a["keys"]) < len(b["keys"])
        return canonical_json(a["keys"]).decode("utf-8").encode("utf-16-be") < canonical_json(b["keys"]).decode("utf-8").encode("utf-16-be")

    def broken(self, record):
        """The rules REC-15 to REC-22 that a record of the form of REC-1 to REC-4 breaks.  The rules that speak of a
        slot (REC-20, REC-21) are read only for a record that keeps REC-15 to REC-19."""
        found = set()
        cells = record["cells"]
        # REC-15: with no cell, entry has no member; otherwise one for each entry key that is not external, and no other
        expected = {k for k in self.entry if k not in self.external} if cells else set()
        if not isinstance(record["entry"], dict) or set(record["entry"]) != expected:
            found.add("REC-15")
        for cell in cells:
            # REC-16: exactly keys, values and messages; two objects and a list
            if not isinstance(cell, dict) or set(cell) != {"keys", "values", "messages"}:
                return found | {"REC-16"}
            if not isinstance(cell["keys"], dict) or not isinstance(cell["values"], dict) or not isinstance(cell["messages"], list):
                return found | {"REC-16"}
            # REC-17: each item is the name of a message, and the names under keys are its cell keys
            for name in cell["messages"]:
                if name not in self.messages or set(cell["keys"]) != set(self.cell_keys_of_message(name)):
                    found.add("REC-17")
            # REC-18: each name under values is a non-key that is not external, and the names under keys are its cell keys
            for parameter in cell["values"]:
                if parameter not in self.home or parameter in self.external or set(cell["keys"]) != set(self.cell_keys_of_parameter(parameter)):
                    found.add("REC-18")
            # REC-19: one or more message, or one or more value
            if not cell["messages"] and not cell["values"]:
                found.add("REC-19")
        # REC-22: each cell comes before the next, and each name comes before the next
        if any(not self.comes_before(a, b) for a, b in zip(cells, cells[1:])):
            found.add("REC-22")
        for cell in cells:
            names = cell["messages"]
            if any(not a.encode("utf-16-be") < b.encode("utf-16-be") for a, b in zip(names, names[1:]) if isinstance(a, str) and isinstance(b, str)):
                found.add("REC-22")
        if found:
            return found
        # REC-20: for each slot and each input and output that is not a key and not external, the record has a value
        for cell, name in self.named(record):
            keys = self.keys_of_slot(record, cell, name)
            if any(self.cell_with_value(record, parameter, keys) is None for parameter in self.placed(name)):
                found.add("REC-20")
        # REC-21: for each cell and each parameter under its values, a slot has the value: its message has the parameter
        # as an input or as an output, and its keys have an equal value for each name under keys of the cell
        for cell in cells:
            for parameter in cell["values"]:
                has = False
                for other, name in self.named(record):
                    keys = self.keys_of_slot(record, other, name)
                    if parameter in self.placed(name) and all(k in keys and same_value(keys[k], cell["keys"][k]) for k in cell["keys"]):
                        has = True
                if not has:
                    found.add("REC-21")
        return found

    def next_record_is(self, record, accepted, after):
        """ENG-2: *after* keeps the rules of section 9.1, has the slots of *record* and one more, the slot of the
        accepted message with its row, and the same protocol and seed."""
        if self.broken(after) or after["protocol"] != record["protocol"] or after["seed"] != record["seed"]:
            return False
        one_more = {part: accepted[part] for part in ("message", "keys", "in", "out")}
        wanted = sorted(json.dumps(slot, sort_keys=True) for slot in [*self.slots(record), one_more])
        return sorted(json.dumps(slot, sort_keys=True) for slot in self.slots(after)) == wanted

    @staticmethod
    def equal_slots(a, b):
        return a["message"] == b["message"] and all(same_value(a[part], b[part]) for part in ("keys", "in", "out"))

    # -- 9.3 ---------------------------------------------------------------------
    def seen_value(self, record, seen, parameter, keys):
        """The value that a role has seen for a non-key at keys, where *seen* is what the role has seen: (found, value)."""
        if parameter in self.external:
            return True, record["seed"][parameter]
        home = self.home[parameter]
        if not all(k in keys for k in home):
            return False, None
        for row in seen:
            if parameter in row and all(k in row and same_value(row[k], keys[k]) for k in home):
                return True, row[parameter]
        return False, None

    def row_of(self, record, slot):
        """The row of a slot: the members of ``keys``, of ``in`` and of ``out``."""
        return {**slot["keys"], **slot["in"], **slot["out"]}

    def rows(self, record):
        """The rows of the record: the row of the seed, and then the row of each slot, in the order of their cells and,
        in one cell, of its ``messages``."""
        rows = [record["seed"]] if self.external else []
        return rows + [self.row_of(record, slot) for slot in self.slots(record)]

    def seen(self, record, role):
        rows = [record["seed"]] if self.external else []
        for slot in self.slots(record):
            m = self.messages[slot["message"]]
            if role in (m.sender, m.receiver):
                rows.append(self.row_of(record, slot))
        return rows

    def agrees(self, row, message, candidate):
        for mp in self.messages[message].parameters:
            if mp.name not in row:
                continue
            if mp.adornment is Adornment.NIL or (mp.adornment is Adornment.OUT and mp.name not in self.keys):
                continue
            if mp.name not in candidate or not same_value(row[mp.name], candidate[mp.name]):
                return False
        return True

    def knows(self, seen, message, candidate, parameter):
        return any(parameter in row and self.agrees(row, message, candidate) for row in seen)

    def reasons(self, seen, message, candidate):
        found = []
        for name in sorted_names(mp.name for mp in self.messages[message].parameters):
            [mp] = [x for x in self.messages[message].parameters if x.name == name]
            known = self.knows(seen, message, candidate, name)
            if mp.adornment is Adornment.IN and not known:
                found.append({"parameter": name, "reason": "unknown"})
            elif mp.adornment is Adornment.OUT and known:
                found.append({"parameter": name, "reason": "already known"})
            elif mp.adornment is Adornment.NIL and known:
                found.append({"parameter": name, "reason": "must be unknown"})
        return found

    # -- 9.4: the outcome of a transaction whose form is right -----------------------
    def held(self, record, key):
        """OUT-7: the value that the record has for a key is the value in the seed, or else the value under ``entry``."""
        if key in record["seed"]:
            return True, record["seed"][key]
        if key in record["entry"]:
            return True, record["entry"][key]
        return False, None

    def outcome(self, record, transaction):
        name = transaction["message"]
        message = self.messages[name]
        given = {**transaction["keys"], **transaction["out"]}
        keys = {k: normalize_value(given[k], self.types[k]) for k in self.keys_of(name)}
        out = {p: normalize_value(given[p], self.types[p]) for p in self.of(name, Adornment.OUT, False)}
        # OUT-7: another enactment
        reasons = []
        for key in self.keys_of(name):
            if key in self.entry:
                found, value = self.held(record, key)
                if found and not same_value(value, keys[key]):
                    reasons.append({"parameter": key, "reason": "another enactment"})
        if reasons:
            return {"outcome": "refused", "reasons": reasons}
        # OUT-5: duplicate: a slot of the same message whose row has an equal value for each key and each output that is not a key
        for slot in self.slots(record):
            row = self.row_of(record, slot)
            if slot["message"] == name and all(same_value(row[n], {**keys, **out}[n]) for n in {**keys, **out}):
                return {"outcome": "duplicate"}
        # OUT-8: what the sender knows.  The candidate has the value that the sender has seen for each input.
        seen = self.seen(record, message.sender)
        read = {}
        for parameter in self.of(name, Adornment.IN, False):
            found, value = self.seen_value(record, seen, parameter, keys)
            if found:
                read[parameter] = value
        candidate = {**keys, **out, **read}
        reasons = self.reasons(seen, name, candidate)
        if reasons:
            return {"outcome": "refused", "reasons": reasons}
        # OUT-10: collisions
        collisions = self.collisions(record, candidate)
        if collisions:
            return {"outcome": "conflict", "collisions": collisions}
        return {"outcome": "accepted", "message": name, "keys": keys, "in": read, "out": out}

    def collisions(self, record, values):
        """OUT-10: a slot collides with a message on a parameter when (1) the parameter is not a key and is not external,
        (2) the message has a value for it, (3) the row of the slot has a value for it, (4) for each key of its home the
        row and the message have equal values, and (5) the two values of the parameter are not equal."""
        collisions = []
        for slot in self.slots(record):
            row = self.row_of(record, slot)
            for parameter in sorted_names(values):
                if parameter in self.keys or parameter in self.external or parameter not in row:
                    continue
                if all(same_value(row[k], values[k]) for k in self.home[parameter]) and not same_value(row[parameter], values[parameter]):
                    collisions.append({"parameter": parameter, "message": slot["message"], "keys": dict(slot["keys"])})
        return collisions

    # -- 9.9: the outcome of a sent message whose form is right ----------------------
    def received(self, record, sent):
        name = sent["message"]
        slot = {
            "message": name,
            "keys": {k: normalize_value(sent["keys"][k], self.types[k]) for k in self.keys_of(name)},
            "in": {p: normalize_value(sent["in"][p], self.types[p]) for p in self.of(name, Adornment.IN, False)},
            "out": {p: normalize_value(sent["out"][p], self.types[p]) for p in self.of(name, Adornment.OUT, False)},
        }
        # OUT-7 and OUT-12: another enactment, another seed; the reasons by the name of the parameter (ORD-1)
        reasons = {}
        for key in self.keys_of(name):
            if key in self.entry:
                found, value = self.held(record, key)
                if found and not same_value(value, slot["keys"][key]):
                    reasons[key] = "another enactment"
        for parameter in slot["in"]:
            if parameter in self.external and not same_value(slot["in"][parameter], record["seed"][parameter]):
                reasons[parameter] = "another seed"
        if reasons:
            return {"outcome": "refused", "reasons": [{"parameter": n, "reason": reasons[n]} for n in sorted_names(reasons)]}
        # duplicate: a slot of the message whose row has an equal value for each key, each input and each output
        if any(self.equal_slots(held, slot) for held in self.slots(record)):
            return {"outcome": "duplicate"}
        collisions = self.collisions(record, self.row_of(record, slot))
        if collisions:
            return {"outcome": "conflict", "collisions": collisions}
        return {"outcome": "accepted", "message": name, "keys": slot["keys"], "in": slot["in"], "out": slot["out"]}

    # -- 9.6 ---------------------------------------------------------------------
    def templates(self, record, role):
        seen = self.seen(record, role)
        found = []
        for name in sorted_names(self.messages):
            if self.messages[name].sender != role:
                continue
            taken = self.of(name, Adornment.IN, True)
            choices = []
            for key in taken:
                values = []
                for row in seen:
                    if key in row and not among(row[key], values):
                        values.append(row[key])
                choices.append(values)
            for chosen in itertools.product(*choices):
                keys = dict(zip(taken, chosen))
                read = {}
                for parameter in self.of(name, Adornment.IN, False):
                    ok, value = self.seen_value(record, seen, parameter, keys)
                    if ok:
                        read[parameter] = value
                if len(read) != len(self.of(name, Adornment.IN, False)):
                    continue
                # statement 4: for each entry key that the message mints and that the record has a value for, that value
                held = {}
                for key in self.of(name, Adornment.OUT, True):
                    if key in self.entry:
                        has, value = self.held(record, key)
                        if has:
                            held[key] = value
                if self.reasons(seen, name, {**keys, **read, **held}):
                    continue
                supply = sorted_names(mp.name for mp in self.messages[name].parameters if mp.adornment is Adornment.OUT)
                found.append({"protocol": record["protocol"], "message": name, "keys": keys, "in": read, "supply": supply})
        return found

    # -- 9.7 ---------------------------------------------------------------------
    def done(self, record):
        rows = self.rows(record)
        # the record has a task: one row has a value for each entry key
        if not any(all(k in row for k in self.entry) for row in rows):
            return False
        # a binding: the values that one row has for the keys, for a row that has a value for one or more entry keys
        bindings = []
        for row in rows:
            if any(k in row for k in self.entry):
                binding = {k: row[k] for k in self.keys if k in row}
                if not among(binding, bindings):
                    bindings.append(binding)
        # the joined bindings: the smallest set with each binding and the union of each two members that are equal on the keys both have
        joined = list(bindings)
        grew = True
        while grew:
            grew = False
            for a, b in itertools.combinations(list(joined), 2):
                if all(same_value(a[k], b[k]) for k in a if k in b):
                    union = {**a, **b}
                    if not among(union, joined):
                        joined.append(union)
                        grew = True
        whole = [w for w in joined if all(k in w for k in self.keys)]
        if not whole:
            return False
        for w in whole:
            for parameter in self.required:
                if not self.bound(record, rows, parameter, w):
                    return False
        for binding in bindings:
            if not any(all(same_value(w[k], binding[k]) for k in binding) for w in whole):
                return False
        return True

    def bound(self, record, rows, parameter, whole):
        """The draft: an external parameter is bound, since the seed has its value.  Any other required parameter is
        bound when a row has a value for it and is equal to the whole binding on each key of its home."""
        if parameter in self.external:
            return True
        home = self.home[parameter]
        return any(parameter in row and all(k in row and same_value(row[k], whole[k]) for k in home) for row in rows)


UNSAFE = """protocol Race {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key @external; p: String; q: String; }
  messages { a -> c.Left { in id; out p; } b -> c.Right { in id; out p; out q; } }
}
protocol TwoMints {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key @external; r: String @key; x: String; y: String; }
  messages { a -> c.First { in id; out r; out x; } b -> c.Second { in id; out r; out y; } }
}
protocol Given {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; g: String @external; unused: String @external; r: String @key; p: String; }
  messages { a -> b.Open { in id; in g; out r; out p; } b -> a.More { in id; in r; in g; in p; } }
}
protocol Opens {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; r: String @key; x: String; y: String; given: String; }
  messages { a -> c.A { out id; out x; } b -> c.B { out id; out y; } c -> a.Round { in id; out r; out given; } }
}
"""


def protocols():
    from charter.ail import Compiler, parse_charter
    for name in ("Race", "TwoMints", "Given", "Opens"):
        yield f"inline:{name}", Compiler().compile_one(parse_charter(UNSAFE), name, UNSAFE)
    for folder in ("tests", "examples", "specs"):
        for path in sorted((ROOT / folder).rglob("*.charter")):
            try:
                documents = Charters().documents(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            for name, document in documents.items():
                yield f"{path.relative_to(ROOT)}:{name}", ProtocolDocument.from_json(document).protocol


count: dict[str, int] = {}
outcomes: dict[str, int] = {}
received: dict[str, int] = {}
reasons_given: dict[str, int] = {}
differences: list[list[Any]] = []
_started = [0.0]


def _deadline() -> float:
    return _started[0] + SECONDS


def note(kind, where, a, b):
    differences.append([kind, where, json.dumps(a)[:300], json.dumps(b)[:300]])


def _other(protocol, name):
    """A value of the parameter that the walk gives to no message."""
    kind = protocol.parameter(name).type
    return normalize_value(synthetic_value(kind, name, 99), kind)


def walk(where, protocol):
    engine = Engine(protocol)
    count["protocols"] = count.get("protocols", 0) + 1
    reading = Reading9(protocol)
    if any(p in reading.external for p in reading.required):
        count["protocols with a required external parameter"] = count.get("protocols with a required external parameter", 0) + 1
    seed = {p.name: normalize_value(synthetic_value(p.type, p.name, 0), p.type) for p in protocol.parameters if p.external}
    start = engine.initial_record(seed)
    queue, seen_records, tried = [start], [json.dumps(start, sort_keys=True)], 0
    while queue and len(seen_records) <= RECORDS and time.time() < _deadline():
        record = queue.pop(0)
        count["records"] = count.get("records", 0) + 1
        count["done compared"] = count.get("done compared", 0) + 1
        count["records that are done"] = count.get("records that are done", 0) + (1 if engine.done(record) else 0)
        if reading.done(record) != engine.done(record):
            note("done", where, reading.done(record), engine.done(record))
        candidates = []
        for role in [r.name for r in protocol.roles]:
            count["role views compared"] = count.get("role views compared", 0) + 1
            theirs, ours = engine.enabled(record, role), reading.templates(record, role)
            if theirs != ours:
                note("templates", f"{where} {role}", ours, theirs)
            for template in theirs:
                for n in (0, 1):
                    values = {name: synthetic_value(protocol.parameter(name).type, name, n + len(reading.named(record))) for name in template["supply"]}
                    candidates.append(Engine.fill(template, values))
        # transactions that a role was not offered: every message, with keys taken from the values in the record
        values_of = {}
        for row in reading.rows(record):
            for k in reading.keys:
                if k in row and not among(row[k], values_of.setdefault(k, [])):
                    values_of[k].append(row[k])
        for m in protocol.messages:
            taken = reading.of(m.name, Adornment.IN, True)
            pools = [values_of.get(k, [])[:2] + [synthetic_value(protocol.parameter(k).type, k, 7)] for k in taken]
            for chosen in itertools.islice(itertools.product(*pools), 6):
                for n in (0, 1, len(reading.named(record)) + 2):
                    out = {mp.name: synthetic_value(protocol.parameter(mp.name).type, mp.name, n) for mp in m.parameters if mp.adornment is Adornment.OUT}
                    candidates.append({"protocol": record["protocol"], "message": m.name, "keys": dict(zip(taken, chosen)), "out": out})
                # a key that the message mints, with the value that the record has for it
                again = {mp.name: values_of[mp.name][0] for mp in m.parameters if mp.adornment is Adornment.OUT and mp.name in values_of}
                if again:
                    out = {mp.name: synthetic_value(protocol.parameter(mp.name).type, mp.name, 0) for mp in m.parameters if mp.adornment is Adornment.OUT}
                    candidates.append({"protocol": record["protocol"], "message": m.name, "keys": dict(zip(taken, chosen)), "out": {**out, **again}})
        for transaction in candidates:
            if tried >= TRANSACTIONS or time.time() > _deadline():
                break
            tried += 1
            theirs = engine.decide(record, transaction)
            if theirs["outcome"] == "malformed":
                continue
            count["transactions compared"] = count.get("transactions compared", 0) + 1
            outcomes[theirs["outcome"]] = outcomes.get(theirs["outcome"], 0) + 1
            for reason in theirs.get("reasons", []):
                reasons_given[reason["reason"]] = reasons_given.get(reason["reason"], 0) + 1
            ours = reading.outcome(record, transaction)
            if ours != theirs:
                note("outcome", f"{where} {transaction['message']}", ours, theirs)
            if theirs["outcome"] == "accepted":
                after = engine.apply(record, theirs)
                count["next records compared"] = count.get("next records compared", 0) + 1
                if not reading.next_record_is(record, theirs, after):
                    note("next record", f"{where} {transaction['message']}", theirs, after)
                key = json.dumps(after, sort_keys=True)
                if key not in seen_records and len(seen_records) <= RECORDS:
                    seen_records.append(key)
                    queue.append(after)
                # the same message as a sent message: for the record before it, for the record after it, for the first
                # record, and with another value for each non-key, which can be a second value
                sent = {"protocol": record["protocol"], **{part: theirs[part] for part in ("message", "keys", "in", "out")}}
                other = {**sent, "in": {n: _other(protocol, n) for n in sent["in"]}, "out": {n: _other(protocol, n) for n in sent["out"]}}
                for target, message in ((record, sent), (after, sent), (start, sent), (after, other), (record, other)):
                    count["sent messages compared"] = count.get("sent messages compared", 0) + 1
                    given = engine.receive(target, message)
                    received[given["outcome"]] = received.get(given["outcome"], 0) + 1
                    for reason in given.get("reasons", []):
                        reasons_given[reason["reason"]] = reasons_given.get(reason["reason"], 0) + 1
                    if reading.received(target, message) != given:
                        note("received", f"{where} {message['message']}", reading.received(target, message), given)


def test_the_text_of_section_9_read_literally_gives_what_the_engine_gives() -> None:
    count.clear()
    outcomes.clear()
    received.clear()
    reasons_given.clear()
    differences.clear()
    _started[0] = time.time()
    for where, protocol in protocols():
        assert time.time() < _deadline(), "the walk did not end within its time"
        walk(where, protocol)
    assert differences == [], differences[:3]
    # The walk compared something of each kind, and each outcome that has a rule.
    assert count["protocols"] >= 50 and count["records"] >= 600
    assert count["role views compared"] >= 2000 and count["transactions compared"] >= 9000
    assert count.get("records that are done", 0) >= 250 and count["done compared"] > count["records that are done"]
    assert count.get("protocols with a required external parameter", 0) >= 2    # 3 until ``GivenMint`` went with ``MSG-9``
    for outcome in ("accepted", "refused", "duplicate"):
        assert outcomes.get(outcome, 0) >= 30, (outcome, outcomes)
    # A transaction has the outcome conflict only when its sender has not seen the other value: it is rare.
    assert outcomes.get("conflict", 0) >= 15, outcomes
    assert count["sent messages compared"] >= 9000 and count["next records compared"] >= 1500
    for outcome in ("accepted", "refused", "duplicate", "conflict"):
        assert received.get(outcome, 0) >= 100, (outcome, received)
    for reason in ("unknown", "already known", "must be unknown", "another enactment", "another seed"):
        assert reasons_given.get(reason, 0) >= 5, (reason, reasons_given)


def _transaction(protocol, message, keys, out):
    return {"protocol": protocol.content_hash, "message": message, "keys": keys, "out": out}


HAND_WRITTEN = 150
"""Records written by hand for one protocol, at most."""


def _value(protocol, name, n):
    kind = protocol.parameter(name).type
    return normalize_value(synthetic_value(kind, name, n), kind)


def _in_cells(protocol, reading, seed, slots):
    """A record written by hand from *slots*, each a message with a value
    for each of its parameters: the name of each message in the cell of its
    keys, and each value in the cell of the keys of its home.  A place has
    one value: where two of the slots have two, the later one stays.  The
    values of the entry keys are those of the first slot."""
    cells: dict[str, dict[str, Any]] = {}

    def cell_at(keys):
        return cells.setdefault(json.dumps(keys, sort_keys=True), {"keys": keys, "values": {}, "messages": []})

    entry = {key: slots[0]["keys"][key] for key in reading.entry if key not in reading.external}
    for slot in slots:
        names = cell_at({key: slot["keys"][key] for key in reading.cell_keys_of_message(slot["message"])})["messages"]
        if slot["message"] not in names:
            names.append(slot["message"])
        for part in ("in", "out"):
            for parameter, value in slot[part].items():
                if parameter not in reading.external:
                    cell_at({key: slot["keys"][key] for key in reading.cell_keys_of_parameter(parameter)})["values"][parameter] = value
    ordered: list[dict[str, Any]] = []
    for cell in cells.values():
        cell["messages"].sort(key=lambda name: name.encode("utf-16-be"))
        at = 0
        while at < len(ordered) and reading.comes_before(ordered[at], cell):
            at += 1
        ordered.insert(at, cell)
    return {"protocol": protocol.content_hash, "seed": seed, "entry": entry, "cells": ordered}


def _made_wrong(record, chance):
    """*record* with one thing changed by hand.  Most changes break a rule
    of section 9.1; some leave a record that keeps each rule."""
    cells = record["cells"]
    cell = chance.choice(cells)
    other = chance.choice(cells)
    match chance.randint(1, 9):
        case 1:
            if cell["values"]:
                del cell["values"][chance.choice(sorted(cell["values"]))]      # a message without a value, or a cell with nothing
        case 2:
            if cell["messages"]:
                cell["messages"].remove(chance.choice(cell["messages"]))        # a value that no message has, or a cell with nothing
        case 3:
            cells.reverse()                                                     # the cells in the other order
        case 4:
            cell["messages"].reverse()                                          # the names in the other order
        case 5:
            record["entry"]["made up"] = 1                                      # a member more under entry
        case 6:
            if cell["messages"] and other is not cell:
                other["messages"].insert(0, cell["messages"][0])                # a message in another cell of the record
            elif cell["messages"]:
                cells.append({"keys": {**cell["keys"], "made up": 1}, "values": {}, "messages": [cell["messages"][0]]})   # in a cell with a key more
        case 7:
            if cell["values"] and other is not cell:
                name = chance.choice(sorted(cell["values"]))
                other["values"].setdefault(name, cell["values"][name])          # a value in another cell of the record
            elif cell["values"]:
                name = chance.choice(sorted(cell["values"]))
                cells.append({"keys": {**cell["keys"], "made up": 1}, "values": {name: cell["values"][name]}, "messages": []})   # in a cell with a key more
        case 8:
            cells.append({"keys": dict(cell["keys"]), "values": {}, "messages": []})   # a cell with nothing, at the keys of another
        case _:
            record["entry"] = {}                                                # no value for an entry key
    return record


def _records_written_by_hand(protocol, reading, chance):
    """Records in cells that are written by hand, from one to five random
    messages: each a message of the protocol, one of two values for each
    key, and a value for each input and each output that is not a key.
    Three records of four have one value for each entry key and one value
    for each non-key.  One record in four has one thing changed after it is
    written (:func:`_made_wrong`), so that it can break one of the rules
    REC-15 to REC-22.  Each record once."""
    seed = {p.name: _value(protocol, p.name, 0) for p in protocol.parameters if p.external}
    made: set[str] = set()
    for _ in range(HAND_WRITTEN * 4):
        slots = []
        of_one_enactment = chance.randint(1, 4) > 1
        for _ in range(chance.randint(1, 5)):
            message = chance.choice(protocol.messages)
            keys = {}
            for key in reading.keys_of(message.name):
                which = 0 if of_one_enactment and key in reading.entry else chance.choice((0, 0, 1))
                keys[key] = seed[key] if key in reading.external else _value(protocol, key, which)
            which_value = 0 if of_one_enactment else chance.choice((0, 0, 1))
            read = {name: _value(protocol, name, which_value) for name in reading.of(message.name, Adornment.IN, False)}
            out = {name: _value(protocol, name, which_value) for name in reading.of(message.name, Adornment.OUT, False)}
            slots.append({"message": message.name, "keys": keys, "in": read, "out": out})
        record = _in_cells(protocol, reading, seed, slots)
        if chance.randint(1, 4) == 1:
            record = _made_wrong(record, chance)
        written = json.dumps(record, sort_keys=True)
        if written not in made:
            made.add(written)
            yield record
        if len(made) >= HAND_WRITTEN:
            return


def test_the_text_gives_what_the_engine_gives_for_a_record_written_by_hand() -> None:
    chance = random.Random(0)
    seen: dict[str, int] = {}
    different: list[list[Any]] = []
    deadline = time.time() + SECONDS

    def add(name: str) -> None:
        seen[name] = seen.get(name, 0) + 1

    for where, protocol in protocols():
        assert time.time() < deadline, "the records were not all read within the time"
        engine, reading = Engine(protocol), Reading9(protocol)
        for record in _records_written_by_hand(protocol, reading, chance):
            add("records")
            try:
                done = engine.done(record)
            except InvalidRecord as refused:
                [rule] = refused.rules
                assert rule in reading.broken(record), (where, rule, record)
                add("records refused")
                add(rule)
                continue
            assert reading.broken(record) == set(), (where, reading.broken(record), record)
            add("done" if done else "not done")
            if done != reading.done(record):
                different.append(["done", where, record])
            for role in [r.name for r in protocol.roles]:
                add("role views")
                if engine.enabled(record, role) != reading.templates(record, role):
                    different.append(["templates", where, role, record])
            for message in protocol.messages[:4]:
                for n in (0, 1):
                    keys = {key: _value(protocol, key, n) for key in reading.of(message.name, Adornment.IN, True)}
                    out = {mp.name: _value(protocol, mp.name, n) for mp in message.parameters if mp.adornment is Adornment.OUT}
                    transaction = _transaction(protocol, message.name, keys, out)
                    theirs = engine.decide(record, transaction)
                    if theirs["outcome"] == "malformed":
                        continue
                    add(theirs["outcome"])
                    if theirs != reading.outcome(record, transaction):
                        different.append(["outcome", where, transaction, record])
                    # the same message as a sent message, with one of two values for each non-key
                    sent = {
                        "protocol": protocol.content_hash, "message": message.name,
                        "keys": {key: _value(protocol, key, n) for key in reading.keys_of(message.name)},
                        "in": {name: _value(protocol, name, n) for name in reading.of(message.name, Adornment.IN, False)},
                        "out": {name: _value(protocol, name, n) for name in reading.of(message.name, Adornment.OUT, False)},
                    }
                    given = engine.receive(record, sent)
                    add("received " + given["outcome"])
                    if given != reading.received(record, sent):
                        different.append(["received", where, sent, record])
    assert different == [], different[:3]
    # Something of each kind was compared, and records of the two kinds were met.  Fewer records are met than before
    # 2026-12-01: two lists of the same messages in two orders are one record in cells.
    assert seen["records"] >= 5500 and seen["records refused"] >= 1500 and seen["role views"] >= 8000
    assert seen["done"] >= 1000 and seen["not done"] >= 1500
    for rule in ("REC-15", "REC-17", "REC-18", "REC-19", "REC-20", "REC-21", "REC-22"):
        assert seen.get(rule, 0) >= 250, (rule, seen)
    for outcome in ("accepted", "refused", "duplicate"):
        assert seen.get(outcome, 0) >= 30, (outcome, seen)
    assert seen.get("conflict", 0) >= 10, seen
    for outcome in ("accepted", "refused", "duplicate", "conflict"):
        assert seen.get("received " + outcome, 0) >= 300, (outcome, seen)
