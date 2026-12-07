"""Replay a safe, completing protocol with one infinite lower key and D=1.
Bound: 15s, at most 2000 continuation slot sets, one seed and one payload.
"""
import json
import signal
from collections import deque
from charter.ail import Charters
from charter.engine import Engine

CHARTER = """protocol SealTask {
  roles { a: Agent; b: Agent; c: Agent; x: Agent; }
  bindings { t: String @external @key; u: String @key; r: String @key; mark: String @nilable; }
  messages {
    a -> c.Open       { out u; }
    b -> a.TeachRound { in t; out r; out mark; }
    b -> c.Dead       { in t; out r; out mark; }
    b -> c.Blank      { in t; out r; }
    a -> x.Tell       { in u; in r; }
    x -> b.Relay      { in u; }
    b -> x.Seal       { in t; in u; in r; nil mark; }
  }
}"""
def options(e, rec, names):
    for role in ("a", "b", "c", "x"):
        for template in e.enabled(rec, role):
            for value in names if "r" in template["supply"] else [None]:
                outputs = {"mark": "M", "u": "U", "r": value}
                out = e.decide(rec, e.fill(template, {k: outputs[k] for k in template["supply"]}))
                if out["outcome"] == "accepted":
                    yield e.apply(rec, out)

def shape(rec):
    return tuple(sorted(json.dumps(slot, sort_keys=True) for slot in rec["slots"]))

def main():
    signal.alarm(15)
    proto, = Charters().compile(CHARTER).values()
    e = Engine(proto)
    rec = e.initial_record({"t": "T"})
    assert e.rules.entry == {"t","u"}
    def step(rec, name, keys, out):
        x = {"protocol": rec["protocol"], "message": name, "keys": keys, "out": out}
        answer = e.decide(rec,x)
        assert answer["outcome"] == "accepted", answer
        return e.apply(rec,answer)
    rec = step(rec, "Open", {}, {"u":"U"})
    for value in ["0","1"]:
        rec = step(rec, "Dead", {"t":"T"}, {"r":value,"mark":"M"})
    for width in (2,3,4):
        queue = deque([rec])
        seen = {shape(rec)}
        done_count = 0
        while queue:
            here = queue.popleft()
            done_count += int(e.done(here))
            for nxt in options(e, here, [str(v) for v in range(width)]):
                key = shape(nxt)
                if key not in seen:
                    assert len(seen) < 2000
                    seen.add(key)
                    queue.append(nxt)
        assert (done_count > 0) == (width >= 4)
        print(f"SealTask: width {width} after two dead rounds, closed {len(seen)} continuation slot sets, {done_count} done")
    rec = step(rec, "TeachRound", {"t":"T"}, {"r":"2","mark":"M"})
    rec = step(rec, "Tell", {"u":"U","r":"2"}, {})
    rec = step(rec, "Relay", {"u":"U"}, {})
    rec = step(rec, "Blank", {"t":"T"}, {"r":"3"})
    rec = step(rec, "Seal", {"u":"U","r":"3","t":"T"}, {})
    assert e.done(rec)
    print("SealTask: four values suffice via TeachRound(2), Tell(2), Relay, Blank(3), Seal(3)")
if __name__ == "__main__":
    main()
