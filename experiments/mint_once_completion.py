"""HeldEntryStamp, ChosenRound and LaterMint under the 2026-11-30 rules.

Run with the protocol checkout's _venv/bin/python -B. Bound: 15 seconds,
729 L states (three positions per each of six possible instances) and
twelve slots on a directed engine run. No verifier cutoff in the L walk.
"""

import signal
from collections import deque
from itertools import product

from charter.ail import Charters
from charter.engine import Engine
from charter.model.models import Adornment
from charter.verifier.history import History, Instance, insert, is_done, is_enabled


STAMP = """protocol HeldEntryStamp {
  roles { a: Agent; b: Agent; }
  bindings { t: "T" @key; k: "K" @key; r: "0" | "1" @key; }
  messages {
    a -> b.Seed  { out t; }
    a -> b.Both  { out t; out k; }
    a -> b.Start { in t; out r; }
    a -> b.Stamp { in t; in r; out k; }
  }
}"""

CHOSEN = """protocol ChosenRound {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; r: String @key; pick: String @key; result: String; }
  messages {
    a -> b.Open  { out id; }
    a -> b.Whole { out id; out pick; }
    a -> b.Round { in id; out r; }
    b -> a.Pick  { in id; in r; out pick; }
    a -> b.Close { in id; in pick; out result; }
  }
}"""

LATER = """protocol LaterMint {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { u: String @key @external; r: String @key; t: String @key; p: String; z: String @nilable; }
  messages {
    a -> b.Round { in u; out r; } a -> b.Make { in u; in r; out t; out p; }
    a -> b.Root { out t; in z; } b -> c.Z { in t; out z; }
  }
}"""


def compile_one(source):
    protocol, = Charters().compile(source).values()
    return protocol


def transaction(record, name, keys, out):
    return {"protocol": record["protocol"], "message": name, "keys": keys, "out": out}


def ask(engine, record, name, keys, out):
    return engine.decide(record, transaction(record, name, keys, out))


def accept(engine, record, name, keys, out):
    assert len(record["slots"]) < 12
    outcome = ask(engine, record, name, keys, out)
    assert outcome["outcome"] == "accepted", outcome
    return Engine.apply(record, outcome)


def l_stamp():
    p = compile_one(STAMP)
    rows = [Instance("Seed", {"t":"T"}), Instance("Both", {"t":"T","k":"K"})]
    for r in ("0","1"):
        rows.append(Instance("Start", {"t":"T","r":r}))
        rows.append(Instance("Stamp", {"t":"T","r":r,"k":"K"}))
    outputs = {m.name: {a.name for a in m.parameters if a.adornment is Adornment.OUT}
               for m in p.messages}

    def views(sent, delivered):
        return {role: History(tuple(x for j, x in enumerate(rows) if j in ids))
                for role, ids in (("a",sent),("b",delivered))}

    # Trace with a pending prefix, both stamps, then all receipts in reverse.
    h = {"a":History(), "b":History()}
    order = (0, 2, 4, 3, 5)
    for j in order:
        row = rows[j]
        assert is_enabled(p, h["a"], row)
        h["a"] = insert(p, h["a"], row)
    for j in reversed(order):
        h["b"] = insert(p, h["b"], rows[j])
    assert is_done(p, h)

    empty = (frozenset(),frozenset())
    queue = deque([empty])
    reached = {empty}
    reverse = {}
    good = set()
    sends = receipts = 0
    while queue:
        state = queue.popleft()
        sent, delivered = state
        h = views(sent, delivered)
        if is_done(p, h):
            good.add(state)
        successors = []
        for j, row in enumerate(rows):
            if j not in sent and is_enabled(p, h["a"], row):
                # Every field is a key; an actual shared mint counts only
                # when the two instances agree on every jointly carried key.
                for previous in sent:
                    earlier = rows[previous]
                    if outputs[row.message] & outputs[earlier.message]:
                        assert any(row.values[k] != earlier.values[k] for k in row.values.keys() & earlier.values.keys())
                assert row in insert(p, h["a"], row).instances
                successors.append((sent | {j}, delivered))
                sends += 1
            if j in sent - delivered:
                assert row in insert(p, h["b"], row).instances
                successors.append((sent, delivered | {j}))
                receipts += 1
        for following in successors:
            reverse.setdefault(following, set()).add(state)
            if following not in reached:
                reached.add(following)
                assert len(reached) <= 3**6
                queue.append(following)
    done_count = len(good)
    queue = deque(good)
    while queue:
        for previous in reverse.get(queue.popleft(), ()):
            if previous not in good:
                good.add(previous)
                queue.append(previous)
    assert reached == good
    print(f"HeldEntryStamp L: {len(reached)} history-vector sets, {sends} send edges, "
          f"{receipts} receipt edges, {done_count} done sets; every set reaches done.")


def chosen():
    p = compile_one(CHOSEN)
    e = Engine(p)
    key = {"id": "I"}
    pick = {**key, "pick":"P"}
    rec = e.initial_record({})
    rec = accept(e, rec, "Open", {}, key)
    for r in ("1","2"):
        rec = accept(e, rec, "Round", key, {"r":r})
    rec = accept(e, rec, "Pick", {**key, "r":"2"}, {"pick":"P"})
    other = ( "Pick", {**key,"r":"1"}, {"pick":"P"})
    assert ask(e, rec, *other)["reasons"] == [{"parameter":"pick","reason":"already minted"}]
    assert not e.done(rec)
    rec = accept(e, rec, "Close", pick, {"result":"R"})
    assert e.done(rec)
    assert ask(e, rec, *other)["reasons"] == [{"parameter":"pick","reason":"already known"}]
    assert ask(e, rec, "Pick", {**key,"r":"2"}, {"pick":"P"})["outcome"] == "duplicate"
    assert ask(e, rec, "Close", pick, {"result":"R"})["outcome"] == "duplicate"
    for k in ("1","2","3"):
        if k == "3":
            rec = accept(e, rec, "Round", key, {"r":"3"})
        assert e.done(rec)
    rec = accept(e, e.initial_record({}), "Whole", {}, pick)
    rec = accept(e, rec, "Close", pick, {"result":"R"})
    assert not e.done(rec)
    rec = accept(e, rec, "Round", key, {"r":"1"})
    assert e.done(rec)
    print("ChosenRound: both initial branches, unchosen and later rounds completed,"
          " OUT-11 before Close and OUT-8 after, exact repeats duplicate.")


def later():
    p = compile_one(LATER)
    e = Engine(p)
    root = {"u":"U"}
    s = e.initial_record(root)
    for r in ("1","2"):
        s = accept(e,s,"Round",root,{"r":r})
    s = accept(e,s,"Make",{**root,"r":"1"},{"t":"T","p":"P"})
    assert not e.done(s)
    attempt = ("Make", {**root,"r":"2"}, {"t":"T","p":"P"})
    expected = [{"parameter":"t","reason":"already minted"}]
    assert ask(e,s,*attempt)["reasons"] == expected
    s = accept(e,s,"Z",{"t":"T"},{"z":"Z"})
    assert not e.done(s)
    assert ask(e,s,*attempt)["reasons"] == expected
    print("LaterMint: the other round cannot acquire its required p, before or after Z.")


if __name__ == "__main__":
    signal.alarm(15)
    l_stamp()
    chosen()
    later()
