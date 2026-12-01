"""The specification's section 9, read literally, gives what the engine gives.

``Reading9`` is the text of sections 9.1 (REC-11, REC-13, REC-14), 9.3, 9.4
(OUT-5, OUT-7, OUT-8, OUT-10, OUT-12), 9.6, 9.7 and 9.9 (RCV-5) of
``docs/specification.md`` written out as it reads, from the protocol model
alone.  It imports nothing of ``flint.engine``.  The test walks records of
every charter fixture, and of seven small protocols that are not safe, that
have a required external parameter, or in which a message of a round mints
an entry key, with the reference engine, and compares at each record: the
message templates of each role, the outcome of many transactions, the
outcome of each message of the walk when it is received, and whether the
record is done.  A walked record is one record for every role.

So a change of the engine that the text does not have, or a change of the
text that the engine does not have, fails here.  The engine itself is held
to the verifier's reference rules by ``tests/engine/test_engine.py``.

A second test does the same on records that are written by hand: random
slots, most of which no engine makes.  An engine refuses a record that has
two values for an entry key (``REC-11``), two values for a parameter under
the keys of its home (``REC-13``) or a slot twice (``REC-14``), and the text
says the same of that record.  For each other record the text and the engine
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

from flint.ail import Charters
from flint.document import ProtocolDocument
from flint.engine import Engine, InvalidRecord
from flint.model.models import Adornment
from flint.model.names import sorted_names
from flint.model.normal_form import normalize_value
from flint.model.values import among, same_value
from flint.verifier.synthetic import synthetic_value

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
    def keeps_rec_11(self, record):
        """REC-11: for each entry key, the values that the record has for the key are equal: the value in the seed, when the
        key is external, and the value in ``keys`` of each slot that has the key."""
        for key in self.entry:
            values = [record["seed"][key]] if key in self.external else []
            values += [slot["keys"][key] for slot in record["slots"] if key in slot["keys"]]
            if not all(same_value(a, b) for a, b in itertools.combinations(values, 2)):
                return False
        return True

    def keeps_rec_13(self, record):
        """REC-13: one value at most for a parameter under the keys of its home.  For a non-key that is not external: two
        rows that each have a value for it, and equal values for each key of its home, have equal values for it.  For an
        external non-key: each row that has a value for it has the value of the seed."""
        rows = [self.row_of(record, slot) for slot in record["slots"]]
        for row in rows:
            for parameter in row:
                if parameter in self.keys:
                    continue
                if parameter in self.external:
                    if not same_value(row[parameter], record["seed"][parameter]):
                        return False
                    continue
                for other in rows:
                    if parameter in other and all(same_value(other[k], row[k]) for k in self.home[parameter]):
                        if not same_value(other[parameter], row[parameter]):
                            return False
        return True

    def keeps_rec_14(self, record):
        """REC-14: two slots are not equal: the same message and equal values under ``keys``, ``in`` and ``out``."""
        return not any(self.equal_slots(a, b) for a, b in itertools.combinations(record["slots"], 2))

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
        rows = [record["seed"]] if self.external else []
        return rows + [self.row_of(record, slot) for slot in record["slots"]]

    def seen(self, record, role):
        rows = [record["seed"]] if self.external else []
        for slot in record["slots"]:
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
        if key in record["seed"]:
            return True, record["seed"][key]
        for slot in record["slots"]:
            if key in slot["keys"]:
                return True, slot["keys"][key]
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
        # OUT-5: duplicate
        for slot in record["slots"]:
            if slot["message"] == name and same_value(slot["keys"], keys) and same_value(slot["out"], out):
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
        for slot in record["slots"]:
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
        # duplicate: the record has a slot that is equal to the sent message (REC-14)
        if any(self.equal_slots(held, slot) for held in record["slots"]):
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
protocol GivenMint {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; g: String @external; t: String @key; w: String; }
  messages { a -> b.Start { out t; out w; } b -> a.Tie { in id; in t; in g; in w; } }
}
protocol Opens {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; r: String @key; x: String; y: String; given: String; }
  messages { a -> c.A { out id; out x; } b -> c.B { out id; out y; } c -> a.Round { in id; out r; out given; } }
}
protocol HeldEntryStamp {
  roles { a: Agent; b: Agent; }
  bindings { t: String @key; k: String @key; r: String @key; }
  messages { a -> b.Seed { out t; } a -> b.Both { out t; out k; } a -> b.Start { in t; out r; } a -> b.Stamp { in t; in r; out k; } }
}
protocol OneRoundWins {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; r: String @key; pick: String @key; result: String; }
  messages {
    a -> b.Open { out id; } c -> b.Whole { out id; out pick; } a -> b.Round { in id; out r; }
    b -> a.Pick { in id; in r; out pick; } a -> b.Close { in id; in pick; out result; }
  }
}
"""


def protocols():
    from flint.ail import Compiler, parse_charter
    for name in ("Race", "TwoMints", "Given", "GivenMint", "Opens", "HeldEntryStamp", "OneRoundWins"):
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
                    values = {name: synthetic_value(protocol.parameter(name).type, name, n + len(record["slots"])) for name in template["supply"]}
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
                for n in (0, 1, len(record["slots"]) + 2):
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
    assert count.get("protocols with a required external parameter", 0) >= 3
    for outcome in ("accepted", "refused", "duplicate"):
        assert outcomes.get(outcome, 0) >= 30, (outcome, outcomes)
    # A transaction has the outcome conflict only when its sender has not seen the other value: it is rare.
    assert outcomes.get("conflict", 0) >= 15, outcomes
    assert count["sent messages compared"] >= 9000
    for outcome in ("accepted", "refused", "duplicate", "conflict"):
        assert received.get(outcome, 0) >= 100, (outcome, received)
    for reason in ("unknown", "already known", "must be unknown", "another enactment", "another seed"):
        assert reasons_given.get(reason, 0) >= 5, (reason, reasons_given)


def _transaction(protocol, message, keys, out):
    return {"protocol": protocol.content_hash, "message": message, "keys": keys, "out": out}


def test_the_text_gives_what_the_engine_gives_for_a_message_that_mints_an_entry_key_again() -> None:
    """The walk above gives a new value to each key that a message mints.
    Here a message of a second round mints the entry key ``pick`` with the
    value that the record has, and with another value.  No rule says that a
    record mints an entry key once: the rule ``OUT-11`` went on 2026-12-01.
    A role that has not seen the first mint can mint the same value again,
    in one record for every role."""
    from flint.ail import Compiler, parse_charter
    protocol = Compiler().compile_one(parse_charter(UNSAFE), "OneRoundWins", UNSAFE)
    engine, reading = Engine(protocol), Reading9(protocol)
    record = engine.initial_record({})
    opening = [("Open", {}, {"id": "I"}), ("Round", {"id": "I"}, {"r": "1"}), ("Round", {"id": "I"}, {"r": "2"}),
               ("Pick", {"id": "I", "r": "2"}, {"pick": "P"})]
    for message, keys, out in opening:
        outcome = engine.decide(record, _transaction(protocol, message, keys, out))
        assert outcome["outcome"] == "accepted" and reading.outcome(record, _transaction(protocol, message, keys, out)) == outcome
        record = engine.apply(record, outcome)
    rows = [
        (("Pick", {"id": "I", "r": "1"}, {"pick": "Q"}), "refused", "another enactment"),
        (("Pick", {"id": "I", "r": "2"}, {"pick": "P"}), "duplicate", None),
        (("Whole", {}, {"id": "I", "pick": "P"}), "accepted", None),
        (("Pick", {"id": "I", "r": "1"}, {"pick": "P"}), "accepted", None),
        (("Pick", {"id": "I", "r": "3"}, {"pick": "P"}), "refused", "unknown"),
    ]
    closed = engine.apply(record, engine.decide(record, _transaction(protocol, "Close", {"id": "I", "pick": "P"}, {"result": "ok"})))
    assert len(closed["slots"]) == 5
    for (message, keys, out), word, reason in rows:
        ours = reading.outcome(record, _transaction(protocol, message, keys, out))
        assert ours == engine.decide(record, _transaction(protocol, message, keys, out))
        assert ours["outcome"] == word and [r["reason"] for r in ours.get("reasons", [])] == ([reason] if reason else [])
    known = reading.outcome(closed, _transaction(protocol, "Pick", {"id": "I", "r": "1"}, {"pick": "P"}))
    assert known == engine.decide(closed, _transaction(protocol, "Pick", {"id": "I", "r": "1"}, {"pick": "P"}))
    assert known == {"outcome": "refused", "reasons": [{"parameter": "pick", "reason": "already known"}]}
    for role in ("a", "b", "c"):
        assert reading.templates(record, role) == engine.enabled(record, role)
    # b is offered Pick for the round that has none; c, which has seen nothing, is offered Whole
    assert [(o["message"], o["keys"]) for o in reading.templates(record, "b")] == [("Pick", {"id": "I", "r": "1"})]
    assert [o["message"] for o in reading.templates(record, "c")] == ["Whole"]
    assert reading.done(closed) and engine.done(closed)


HAND_WRITTEN = 150
"""Records written by hand for one protocol, at most."""


def _value(protocol, name, n):
    kind = protocol.parameter(name).type
    return normalize_value(synthetic_value(kind, name, n), kind)


def _records_written_by_hand(protocol, reading, chance):
    """Records of the right form (REC-1 to REC-9, REC-12) with one to four
    slots: each a message of the protocol, one of two values for each key,
    and a value for each input and each output that is not a key.  Three
    records of four have one value for each entry key and one value for
    each non-key, so that an engine answers for most of them; in the fourth
    each entry key and each non-key has one of two values, so that it can
    break REC-11 or REC-13.  A record can have a slot twice (REC-14).  Each
    record once."""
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
                keys[key] = _value(protocol, key, which)
            which_value = 0 if of_one_enactment else chance.choice((0, 0, 1))
            read = {name: _value(protocol, name, which_value) for name in reading.of(message.name, Adornment.IN, False)}
            out = {name: _value(protocol, name, which_value) for name in reading.of(message.name, Adornment.OUT, False)}
            slot = {"message": message.name, "keys": keys, "in": read, "out": out}
            if slot in slots and chance.randint(1, 6) > 1:
                continue    # most records have no slot twice
            slots.append(slot)
        if len(slots) == 0:
            continue
        record = {"protocol": protocol.content_hash, "seed": seed, "slots": slots}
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
                kept = {"REC-11": reading.keeps_rec_11, "REC-13": reading.keeps_rec_13, "REC-14": reading.keeps_rec_14}[rule](record)
                assert not kept, (where, rule)
                add("records refused")
                add(rule)
                continue
            assert reading.keeps_rec_11(record) and reading.keeps_rec_13(record) and reading.keeps_rec_14(record), where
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
    # Something of each kind was compared, and records of the two kinds were met.
    assert seen["records"] >= 6500 and seen["records refused"] >= 1500 and seen["role views"] >= 8000
    assert seen["done"] >= 1000 and seen["not done"] >= 1500
    for rule in ("REC-11", "REC-13", "REC-14"):
        assert seen.get(rule, 0) >= 300, (rule, seen)
    for outcome in ("accepted", "refused", "duplicate"):
        assert seen.get(outcome, 0) >= 30, (outcome, seen)
    assert seen.get("conflict", 0) >= 10, seen
    for outcome in ("accepted", "refused", "duplicate", "conflict"):
        assert seen.get("received " + outcome, 0) >= 300, (outcome, seen)
