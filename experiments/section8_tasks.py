"""Directed comparisons of section 9 and S, with bounded forward walks.

Run with the Charter protocol repository's _venv/bin/python -B. Ten seconds in
total; at most 100 records in any walk and at most twelve rows on a line.
"""
from collections import deque
from itertools import product
import json
import signal

from charter.ail import Charters
from charter.engine import Engine
from charter.verifier.history import History, Instance, blockers, is_done


SPLIT = """protocol SplitOpen {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { i: String @key; j: String @key; p: String; }
  messages {
    a -> b.Left  { out i; out j; }
    a -> c.Right { out i; out j; }
    b -> a.B { in j; out p; }
    c -> a.C { in j; out p; }
  }
}"""

BOTH = """protocol BothNeeded {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key @external; p: String; u: String; v: String; }
  messages {
    a -> b.X { in id; out p; out u; }
    c -> b.Y { in id; out p; out v; }
  }
}"""

LATER_MINT = """protocol LaterMint {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings {
    u: String @key @external; r: String @key; t: String @key;
    p: String; z: String @nilable;
  }
  messages {
    a -> b.Round { in u; out r; }
    a -> b.Make  { in u; in r; out t; out p; }
    a -> b.Root  { out t; in z; }
    b -> c.Z     { in t; out z; }
  }
}"""


def compile_one(source):
    p, = Charters().compile(source).values()
    return p


def tx(p, name, keys, out):
    return {"protocol": p.content_hash, "message": name, "keys": keys, "out": out}


def views(p, seed, rows):
    assert len(rows) <= 12
    schemas = {m.name: m for m in p.messages}
    return {r.name: History(tuple(row for row in rows if r.name in (
        schemas[row.message].sender, schemas[row.message].receiver)), seed) for r in p.roles}


def guard(p, seed, rows, candidate):
    sender = next(m.sender for m in p.messages if m.name == candidate.message)
    return blockers(p, views(p, seed, rows)[sender], candidate)


def s_run(p, seed, rows):
    for i, row in enumerate(rows):
        assert row not in rows[:i] and not guard(p, seed, rows[:i], row)


def closed_walk(engine, seed, transactions):
    start = engine.initial_record(seed)
    queue = deque([start])
    seen = {json.dumps(start, sort_keys=True)}
    all_records = []
    while queue:
        record = queue.popleft()
        all_records.append(record)
        for x in transactions:
            step = engine.step(record, x)
            if step["outcome"]["outcome"] != "accepted":
                continue
            encoded = json.dumps(step["record"], sort_keys=True)
            if encoded not in seen:
                seen.add(encoded)
                assert len(seen) <= 100
                queue.append(step["record"])
    return all_records


def split_open():
    p = compile_one(SPLIT)
    engine = Engine(p)
    left = Instance("Left", {"i": "I", "j": "J"})
    right = Instance("Right", {"i": "I2", "j": "J"})
    b = Instance("B", {"j": "J", "p": "same"})
    c = Instance("C", {"j": "J", "p": "same"})
    s_run(p, {}, [left, right, b, c])
    missing = guard(p, {}, [left, b], c)
    assert [reason.parameter for reason in missing] == ["j"]
    record = engine.step(engine.initial_record({}), tx(p, "Left", {}, dict(left.values)))["record"]
    assert engine.decide(record, tx(p, "Right", {}, dict(right.values)))["reasons"] == [
        {"parameter": "i", "reason": "another enactment"}]
    entries = ("I", "I2", "I3"), ("J", "J2", "J3")
    transactions = [tx(p, name, {}, {"i": i, "j": j})
                    for name, i, j in product(("Left", "Right"), *entries)]
    transactions.extend(tx(p, name, {"j": j}, {"p": payload})
                        for name, j, payload in product(("B", "C"), entries[1], ("same", "other")))
    records = closed_walk(engine, {}, transactions)
    assert len(records) == 55
    assert not any(engine.decide(r, x)["outcome"] == "conflict" for r in records for x in transactions)
    print(f"SplitOpen: projected C loses j; multitask S doubles p; {len(records)} engine records, 0 conflicts.")


def both_needed():
    p = compile_one(BOTH)
    engine = Engine(p)
    for ident in ("I", "J", "K"):
        seed = {"id": ident}
        x = tx(p, "X", seed, {"p": "same", "u": "U"})
        y = tx(p, "Y", seed, {"p": "same", "v": "V"})
        for first, second in ((x, y), (y, x)):
            history = [Instance(e["message"], e["keys"] | e["out"]) for e in (first, second)]
            s_run(p, seed, history)
            assert is_done(p, views(p, seed, history))
            prefix = engine.step(engine.initial_record(seed), first)
            assert prefix["outcome"]["outcome"] == "accepted"
            collides = engine.decide(prefix["record"], second)
            assert collides["outcome"] == "conflict"
            assert [detail["parameter"] for detail in collides["collisions"]] == ["p"]
        records = closed_walk(engine, seed, [x, y])
        assert len(records) == 3 and not any(engine.done(rec) for rec in records)
    print("BothNeeded: three seeds, both S orders complete; all 3 records per seed fail done.")


def later_mint():
    p = compile_one(LATER_MINT)
    engine = Engine(p)
    seed = {"u": "U"}
    start = engine.initial_record(seed)
    state = start
    for name, inputs, outputs in (("Round", seed, {"r": "R0"}),
                                  ("Make", seed | {"r": "R0"}, {"t": "T", "p": "P"}),
                                  ("Round", seed, {"r": "R1"})):
        assert any(t["message"] == name and t["keys"] == inputs for t in engine.enabled(state, "a"))
        result = engine.step(state, tx(p, name, inputs, outputs))
        assert result["outcome"]["outcome"] == "accepted"
        state = result["record"]
    assert not engine.done(state)
    for z in (False, True):
        cut = state
        if z:
            step = engine.step(cut, tx(p, "Z", {"t": "T"}, {"z": "Z"}))
            assert step["outcome"]["outcome"] == "accepted"
            cut = step["record"]
        assert not engine.done(cut)
        assert all(t["message"] != "Make" for t in engine.enabled(cut, "a"))
        result = engine.step(cut, tx(p, "Make", seed | {"r": "R1"}, {"t": "T", "p": "P"}))
        # Changed by Claude, 2026-11-30.  The proof reader's script asserted here that the engine
        # accepts this Make and that the next record is done (at 9fc5280).  Since OUT-11 the
        # engine refuses it: a record mints an entry key once.
        assert result["outcome"] == {"outcome": "refused", "reasons": [{"parameter": "t", "reason": "already minted"}]}
    print("LaterMint: template-reached prefix, Make(R1,T) refused (already minted), no Make template, with/without Z.")


HELP = """protocol HelpAcross {
  roles { a: Agent; b: Agent; c: Agent; d: Agent; }
  bindings { i: String @key; j: String @key; p: String; }
  messages {
    a -> b.Left  { out i; out j; }
    a -> c.Right { out i; out j; }
    c -> d.Help { in j; out p; }
  }
}"""


def help_across():
    p = compile_one(HELP)
    engine = Engine(p)
    first = Instance("Left", {"i": "I", "j": "J"})
    assist = Instance("Right", {"i": "I2", "j": "J"})
    help_row = Instance("Help", {"j": "J", "p": "done"})
    line = [first, assist, help_row]
    s_run(p, {}, line)
    assert is_done(p, views(p, {}, line))
    assert not is_done(p, views(p, {}, [first]))
    state = engine.step(engine.initial_record({}), tx(p, "Left", {}, first.values))["record"]
    same = engine.decide(state, tx(p, "Right", {}, first.values))
    different = engine.decide(state, tx(p, "Right", {}, assist.values))
    assert same["outcome"] == "refused" and all(r["reason"] == "already known" for r in same["reasons"])
    assert different == {"outcome":"refused", "reasons":[{"parameter":"i","reason":"another enactment"}]}
    assert not engine.done(state)
    assert engine.decide(state, tx(p, "Help", {"j":"J"}, {"p":"done"}))["reasons"] == [
        {"parameter": "j", "reason": "unknown"}]
    print("HelpAcross: global immediate-delivery continuation completes both tasks; Left alone is engine-stuck.")


ORPHAN = """protocol OrphanOpen {
  roles { a: Agent; b: Agent; c: Agent; d: Agent; }
  bindings { j: String @key @external; t: String @key; }
  messages {
    a -> b.Left { out t; }
    a -> c.Right { out t; }
    c -> d.Join { in j; in t; }
  }
}"""


def orphan_open():
    p = compile_one(ORPHAN)
    engine = Engine(p)
    seed = {"j": "J"}
    first = Instance("Left", {"t": "T"})
    new = Instance("Right", {"t": "fresh"})
    joined = Instance("Join", seed | new.values)
    s_run(p, seed, [first, new, joined])
    assert is_done(p, views(p, seed, [first, new, joined]))
    first_record = engine.step(engine.initial_record(seed), tx(p, "Left", {}, first.values))["record"]
    assert not engine.done(first_record)
    for x, reason in ((tx(p, "Right", {}, first.values), "already known"),
                      (tx(p, "Right", {}, new.values), "another enactment"),
                      (tx(p, "Join", seed | first.values, {}), "unknown")):
        outcome = engine.decide(first_record, x)
        assert outcome == {"outcome": "refused", "reasons": [{"parameter": "t", "reason": reason}]}, outcome
    print("OrphanOpen: all-entry protocol, one old orphan; only a fresh outer opening can get to global done.")


if __name__ == "__main__":
    signal.alarm(10)
    split_open()
    both_needed()
    later_mint()
    help_across()
    orphan_open()
