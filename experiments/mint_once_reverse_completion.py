"""An optional converse for completion; run with each real engine.
A ten-second alarm; fixed traces of at most nine slots. No model patch.
"""

import signal
import sys

from charter.ail import Charters
from charter.engine import Engine

CHARTER = """protocol SaveOneFinisher {
  roles { a: Agent; b: Agent; c: Agent; d: Agent; }
  bindings {
    t: "T" @key @external; k: "K" @key; r: "0" | "1" @key;
    g: "G"; p: "P";
  }
  messages {
    a -> d.Root { out k; }
    a -> d.Start { in t; out r; }
    a -> d.Source { in t; out g; }
    a -> b.Left { in t; in r; in g; out k; }
    a -> c.Right { in t; in r; in g; out k; }
    a -> d.Link { in t; in k; }
    b -> c.FinB { in t; nil g; out p; }
    c -> b.FinC { in t; nil g; out p; }
  }
}"""


def check(old):
    protocol, = Charters().compile(CHARTER).values()
    engine = Engine(protocol)
    t = {"t": "T"}
    record = engine.initial_record(t)

    def submit(name, keys, out, expected="accepted"):
        nonlocal record
        assert len(record["slots"]) < 9
        x = dict(protocol=record["protocol"], message=name, keys=keys, out=out)
        result = engine.decide(record, x)
        assert result["outcome"] == expected, (name, result)
        if expected == "accepted":
            record = engine.apply(record, result)
        return result

    for r in ("0","1"):
        submit("Start", t, {"r":r})
    submit("Source", t, {"g":"G"})
    submit("Left", t | {"r":"0"}, {"k":"K"})
    submit("Right", t | {"r":"1"}, {"k":"K"}, "accepted" if old else "refused")
    submit("Link", t | {"k":"K"}, {})
    assert not engine.done(record)
    assert submit("FinB", t, {"p":"P"}, "refused")["reasons"] == [{"parameter":"g","reason":"must be unknown"}]
    if old:
        assert submit("FinC", t, {"p":"P"}, "refused")["reasons"] == [{"parameter":"g","reason":"must be unknown"}]
        print("SaveOneFinisher: both finishers permanently see g; E cannot produce p.")
    else:
        submit("FinC", t, {"p":"P"})
        assert engine.done(record)
        print("SaveOneFinisher: OUT-11 keeps the other finisher clear of g, the record reaches done.")


if __name__ == "__main__":
    signal.alarm(10)
    # Added by Claude, 2026-11-30, and nothing else in this function: with no argument the engine on the
    # import path is taken to be E' (the engine with OUT-11), which is what this repository has.  The
    # proof reader ran the script once with E, from the source at edcc0f3, and once with Eprime.
    if len(sys.argv) == 1:
        sys.argv.append("Eprime")
    assert len(sys.argv) == 2 and sys.argv[1] in {"E", "Eprime"}
    check(sys.argv[1] == "E")
