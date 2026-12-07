"""Directed checks for §§8–9. Ten-second alarm, at most five slots per history."""
import signal

from charter.ail import CharterError, Charters
from charter.engine import Engine
from charter.engine.reading import Reading
from charter.verifier.history import History, Instance, is_enabled

RELAY = """protocol Relay {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; x: String?; y: String; z: String; }
  messages {
    a -> b.M { out id; out x; }
    b -> c.N { in id; in x; out y; }
    c -> b.O { in id; in x; out z; }
  }
}"""
STOP = """protocol StopAbove {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; r: String @key; ask: String; bid: String; counter: String; stop: String; }
  messages {
    a -> b.Open { out id; out ask; }
    b -> a.Round { in id; out r; in ask; out bid; }
    a -> b.Counter { in id; in r; in bid; out counter; nil stop; }
    a -> b.Stop { in id; out stop; }
  }
}"""
MINTS = """protocol CoMint {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { t: String @key @external; r: String @key; k: String @key; }
  messages { a -> b.Make { in t; out r; out k; } c -> a.Rival { in t; out r; out k; } }
}"""
SOURCES = """protocol Sources {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { t: String @key @external; q: String; p: String; }
  messages {
    a -> b.First { in t; out q; }
    a -> b.Old { in t; out q; out p; }
    a -> b.New { in t; in q; out p; }
    b -> c.Read { in t; in q; }
  }
}"""
TWO_HOMES = """protocol TwoHomes {
  roles { a: Agent; b: Agent; }
  bindings { t: String @key @external; r: String @key; p: String; }
  messages { a -> b.X { in t; out p; } a -> b.Y { in t; out r; out p; } }
}"""


def setup(source, seed):
    protocol, = Charters().compile(source).values()
    engine = Engine(protocol)
    return engine, engine.initial_record(seed)


def query(engine, record, name, keys, out):
    return engine.decide(record, dict(protocol=record["protocol"], message=name, keys=keys, out=out))


def append(engine, record, name, keys, out):
    assert len(record["slots"]) < 5
    outcome = query(engine, record, name, keys, out)
    assert outcome["outcome"] == "accepted", outcome
    after = engine.apply(record, outcome)
    row = {**outcome["keys"], **outcome["in"], **outcome["out"]}
    reading = Reading(engine.rules, after)
    assert reading.row(after["slots"][-1]) == row
    old = Reading(engine.rules, record).rows()
    assert reading.rows() == old + [row]
    return after


def stable():
    i = {"id": "I"}
    e, s = setup(RELAY, {})
    assert not e.done(s)
    s = append(e, s, "M", {}, {**i, "x": None})
    s = append(e, s, "N", i, {"y": "Y"})
    assert Reading(e.rules, s).view("c") == [{**i, "x": None, "y": "Y"}]
    o = Instance("O", {**i, "x": None, "z": "Z"})
    assert is_enabled(e.protocol, History((Instance("N", {**i, "x": None, "y": "Y"}),)), o)
    s = append(e, s, "O", i, {"z": "Z"})
    assert e.done(s)
    e, s = setup(STOP, {})
    s = append(e, s, "Open", {}, {**i, "ask": "A"})
    for r in ("0","1"):
        s = append(e, s, "Round", i, {"r": r, "bid": r})
    s = append(e, s, "Stop", i, {"stop": "S"})
    for r in ("0","1"):
        assert query(e, s, "Counter", {**i,"r":r}, {"counter":"C"})["reasons"] == [
            {"parameter":"stop","reason":"must be unknown"}]
    print("Relay and StopAbove: accepted inputs stay fixed, including present null and shorter-home reads.")


def remints():
    for parent in ("I","J"):
        t = {"t":parent}
        e, s = setup(MINTS, t)
        s = append(e, s, "Make", t, {"r":"R","k":"0"})
        assert query(e, s, "Make", t, {"r":"R","k":"0"})["outcome"] == "duplicate"
        assert query(e, s, "Rival", t, {"r":"R","k":"0"})["outcome"] == "conflict"
        s = append(e, s, "Make", t, {"r":"R","k":"1"})
        assert e.done(s)
    print("CoMint: equal r and different k can be accepted twice; both equal at an unseen rival collide.")


def invented():
    e, s = setup(SOURCES, {"t":"I"})
    root = {"t":"I"}
    clear = append(e, s, "First", root, {"q":"Q0"})
    assert query(e, clear, "Old", root, {"q":"Q1","p":"P0"})["outcome"] == "refused"
    forged = {**clear, "slots":[*clear["slots"], {"message":"Old","keys":root,"out":{"p":"P0","q":"Q1"}}]}
    assert query(e, forged, "New", root, {"p":"P1"})["outcome"] == "conflict"
    ghost = {**s, "slots":[{"message":"Read","keys":root,"out":{}}]}
    assert not Reading(e.rules, ghost).lookup("q", root).found
    assert Reading(e.rules, ghost).row(ghost["slots"][0])["q"] is None
    real = query(e, ghost, "First", root, {"q":"actual"})
    assert real["outcome"] == "accepted"
    filled = e.apply(ghost, real)
    assert Reading(e.rules, filled).row(filled["slots"][0])["q"] == "actual"
    # Changed in this copy on 2026-11-29.  As the proof reader wrote it, at commit 9fc5280, the
    # charter compiled and the engine refused to be made for it.  Key integrity became a rule of
    # the model the same day (MSG-8), so the compiler refuses the charter and no engine is asked.
    try:
        Charters().compile(TWO_HOMES)
    except CharterError as refused:
        assert refused.rules == ["MSG-8"]
    else:
        raise AssertionError("TwoHomes compiled")
    print("Hand-written records: V alone does not protect incoherent producers; an ungrounded old read can change."
          " TwoHomes is refused by the model (MSG-8).")


if __name__ == "__main__":
    signal.alarm(10)
    stable()
    remints()
    invented()
