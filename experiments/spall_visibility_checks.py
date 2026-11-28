"""Fixed short lines for Spall fdc099a. Bound: four slots per state and 8 seconds."""
import signal
from types import MappingProxyType

from flint.ail import compile_charter
from flint.engine import Engine
from flint.model.integrity import check_key_integrity

SEALED = MappingProxyType({None: None})

CHARTER = """protocol Visibility {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key @external; r: String @key; p: String?; }
  messages {
    a -> b.X { in id; out p; }
    c -> b.Y { in id; out p; }
    c -> a.Probe { in id; nil p; }
    b -> c.Tell { in id; in p; }
    a -> b.Ping { in id; out r; }
  }
}"""


def main():
    p, = compile_charter(CHARTER).values()
    assert not check_key_integrity(p)
    root = {"id": "I"}

    def tx(name, **out):
        return {"protocol": p.content_hash, "message": name, "keys": root, "out": out}

    def append(state, event):
        outcome = Engine(p).decide(state, event)
        assert outcome["outcome"] == "accepted" and len(state["slots"]) < 4
        return Engine.apply(state, outcome)

    empty = Engine(p).initial_record(root)
    clear = append(empty, tx("X", p=None))
    hidden = {**clear, "slots": [{**clear["slots"][0], "out": {"p": SEALED}}]}
    for state in (clear, hidden):
        assert Engine(p).decide(state, tx("Probe"))["outcome"] == "accepted"
        assert Engine(p).decide(state, tx("Y", p="new")) == {
            "outcome": "conflict",
            "collisions": [{"parameter": "p", "slot": {"message": "X", "keys": root}}],
        }
        later = append(state, tx("Tell"))
        assert Engine(p).decide(later, tx("Probe")) == {"outcome": "refused", "reasons": [
            {"parameter": "p", "reason": "must be unknown"}]}
        ping = tx("Ping", r="0")
        final = append(later, ping)
        assert Engine(p).decide(final, ping) == {"outcome": "duplicate"}
    assert Engine(p).enabled(clear, "c") == Engine(p).enabled(hidden, "c")
    print("Visibility: an unseen null permits nil, a relay blocks it even after erasure,"
          " and the rival collision and the key-only repeat agree.")


if __name__ == "__main__":
    signal.alarm(8)
    main()
