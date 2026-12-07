"""Two finite witnesses. Run once per engine from its own source path.

    PYTHONPATH=/path/to/edcc0f3/src python -B safety.py E
    PYTHONPATH=/path/to/working/tree/src python -B safety.py Eprime

Uses Charter's published Engine and Charters APIs. Each run is capped at 160
ordered records in the graph and an internal ten-second alarm.
"""

from collections import deque
from itertools import product
import json
import signal
import sys

from charter.ail import Charters
from charter.engine import Engine


EXCLUSIVE = """protocol ExclusiveMint {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { t: "T" @key @external; k: "K" @key; r: "0" | "1" @key; p: "P"; }
  messages {
    a -> b.Root  { out k; }
    a -> b.Left  { in t; out r; out k; }
    a -> c.Right { in t; out r; out k; }
    b -> a.X     { in t; in k; out p; }
    c -> a.Y     { in t; in k; out p; }
  }
}"""

PRIORITY = """protocol EarlierCollision {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { t: "T" @key @external; k: "K" @key; r: "0" | "1" @key; }
  messages {
    a -> b.Root  { out k; }
    a -> b.Left  { in t; out r; out k; }
    a -> c.Right { in t; out r; out k; }
    b -> c.Other { in t; out r; }
  }
}"""


def setup(source):
    protocol, = Charters().compile(source).values()
    engine = Engine(protocol)
    return engine, engine.initial_record({"t": "T"})


def tx(record, message, keys, out):
    return {"protocol": record["protocol"], "message": message, "keys": keys, "out": out}


def accept(engine, record, transaction):
    result = engine.decide(record, transaction)
    assert result["outcome"] == "accepted", (result, transaction)
    assert len(record["slots"]) < 5
    return engine.apply(record, result)


def signature(record):
    return json.dumps(record, sort_keys=True)


def check_exclusive(old):
    engine, first = setup(EXCLUSIVE)
    fixed = {"t": "T"}
    root = tx(first, "Root", {}, {"k": "K"})
    sides = {(m, r): tx(first, m, fixed, {"r": r, "k": "K"})
             for m, r in product(("Left", "Right"), ("0", "1"))}
    receivers = {m: tx(first, m, {"t": "T", "k": "K"}, {"p": "P"}) for m in ("X", "Y")}
    record = accept(engine, first, sides["Left", "0"])
    if old:
        record = accept(engine, record, sides["Right", "1"])
        record = accept(engine, record, receivers["X"])
        assert engine.decide(record, receivers["Y"]) == {
            "outcome": "conflict",
            "collisions": [{"parameter": "p", "message": "X", "keys": {"t": "T", "k": "K"}}],
        }
    else:
        assert engine.decide(record, sides["Right", "1"]) == {
            "outcome": "refused", "reasons": [{"parameter": "k", "reason": "already minted"}],
        }

    all_transactions = [root, *sides.values(), *receivers.values()]
    pending = deque([first])
    seen = {signature(first)}
    conflict_count = 0
    while pending:
        record = pending.popleft()
        for submission in all_transactions:
            result = engine.decide(record, submission)
            if result["outcome"] == "conflict":
                conflict_count += 1
            if result["outcome"] == "accepted":
                after = engine.apply(record, result)
                key = signature(after)
                if key not in seen:
                    assert len(seen) < 160
                    seen.add(key)
                    pending.append(after)
    assert (conflict_count > 0) == old
    print(f"ExclusiveMint: {len(seen)} ordered records, {len(seen)*len(all_transactions)} "
          f"transactions, {conflict_count} conflicts (closed, full declared domains).")


def check_priority():
    engine, record = setup(PRIORITY)
    record = accept(engine, record, tx(record, "Other", {"t": "T"}, {"r": "1"}))
    record = accept(engine, record, tx(record, "Left", {"t": "T"}, {"r": "0", "k": "K"}))
    rival = tx(record, "Right", {"t": "T"}, {"r": "1", "k": "K"})
    assert engine.decide(record, rival) == {
        "outcome": "conflict",
        "collisions": [{"parameter": "r", "message": "Other", "keys": {"t": "T", "r": "1"}}],
    }
    print("EarlierCollision: the first k differs on r and the sender has no agreeing k-row;"
          " an unrelated r collision wins.")


if __name__ == "__main__":
    signal.alarm(10)
    # Added by Claude, 2026-11-30, and nothing else in this function: with no argument the engine on the
    # import path is taken to be E' (the engine with OUT-11), which is what this repository has.  The
    # proof reader ran the script once with E, from the source at edcc0f3, and once with Eprime.
    if len(sys.argv) == 1:
        sys.argv.append("Eprime")
    if len(sys.argv) != 2 or sys.argv[1] not in {"E", "Eprime"}:
        raise SystemExit("provide E or Eprime for the engine on the import path")
    check_exclusive(sys.argv[1] == "E")
    check_priority()
