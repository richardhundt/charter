"""Directed checks for shorter-home role knowledge and fork locality."""

import signal

if __name__ == "__main__":
    signal.alarm(12)

from flint.ail import Charters
from flint.verifier.history import History, Instance, blockers, insert, is_enabled, known_for
from flint.model.integrity import KeyIntegrity

from fork_line_certificate import uncertified
from fork_order_checks import STOP, event, fork_prefix, view


SHORTER = """protocol Shorter {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key @external; r: String @key; p: String; }
  messages {
    a -> b.Make { in id; out p; }
    b -> c.Tag  { in id; in p; out r; }
  }
}"""

MASK = """protocol RoundMask {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key @external; r: String @key; p: String; }
  messages {
    a -> b.Make  { in id; out p; }
    b -> c.Tag   { in id; in p; out r; }
    c -> b.Plain { in id; out r; nil p; }
  }
}"""

CARRIER = """protocol RoundCarrier {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key @external; r: String @key; p: String; }
  messages {
    a -> b.Make  { in id; out p; }
    b -> c.Tag   { in id; in p; out r; }
    b -> c.Plain { in id; out r; }
    c -> a.Use   { in id; in r; in p; }
  }
}"""


def protocol(source):
    p, = Charters().compile(source).values()
    assert not KeyIntegrity(p).violations
    return p


def held(p, events):
    assert len(events) <= 4
    h = {r.name: History(initial={"id": "I"}) for r in p.roles}
    for row in events:
        m = next(m for m in p.messages if m.name == row.message)
        assert is_enabled(p, h[m.sender], row)
        for role in (m.sender, m.receiver):
            h[role] = insert(p, h[role], row)
    return h


def marginals(p, histories):
    """Return each role's actual tuples and its fact and key bindings separately."""
    keys = {k.name for k in p.key_parameters()}
    summary = {}
    for role, history in histories.items():
        tuples = set()
        facts = set()
        for values in [history.initial, *(t.values for t in history.instances)]:
            coord = frozenset((k, values[k]) for k in keys if k in values)
            tuples.add(coord)
            for name, value in values.items():
                if name not in keys:
                    home = frozenset(KeyIntegrity(p).place(name))
                    facts.add((name, frozenset((k, values[k]) for k in home), value))
        summary[role] = (tuples, facts)
    return summary


def shorter():
    p = protocol(SHORTER)
    make = event("Make", p="P")
    h = held(p, [make])
    target = event("Tag", r="0", p="P")
    assert not any("r" in t.values for t in h["b"].instances)
    assert known_for(p, h["b"], target, "p") and is_enabled(p, h["b"], target)
    h = held(p, [make, target])
    assert known_for(p, h["c"], target, "p")
    assert not known_for(p, h["c"], event("Tag", r="1", p="P"), "p")
    print("Shorter: Tag enabled from a shorter tuple; at receiver c, p is known for r0 only")


def round_carriers(source):
    p = protocol(source)
    make = event("Make", p="P")
    left = held(p, [make, event("Tag", r="0", p="P"), event("Plain", r="1")])
    right = held(p, [make, event("Plain", r="0"), event("Tag", r="1", p="P")])
    assert marginals(p, left) == marginals(p, right)
    # The sole non-key production on each line is Make(I,P).
    if p.name == "RoundMask":
        target = event("Plain", r="0")
        assert [[x.parameter for x in blockers(p, h["c"], target)] for h in (left, right)] == [
            ["r", "p"], ["r"]
        ]
    else:
        target = event("Use", r="0", p="P")
        assert all(target not in h["c"].instances for h in (left, right))
        assert is_enabled(p, left["c"], target) and not is_enabled(p, right["c"], target)
        assert [x.parameter for x in blockers(p, right["c"], target)] == ["p"]
        for who in ("c", "a"):
            insert(p, left[who], target)
    assert known_for(p, left["c"], target, "p") and not known_for(p, right["c"], target, "p")
    print(p.name, "identical role marginals, same candidate, p known only on the left")


def fork():
    p = protocol(STOP)
    assert ("Counter", "stop", "Stop") in uncertified(p)
    prefix = [event("Open", ask="A"), event("Round", r="R", ask="A", bid="B"), event("Stop", stop="S")]
    lines = fork_prefix(p, prefix)
    target = event("Counter", r="R", bid="B", counter="C")
    child = (("id", "I"), ("r", "R"))
    assert is_enabled(p, view(p, lines[child], "a"), target)
    assert [x.parameter for x in blockers(p, view(p, prefix, "a"), target)] == ["stop"]
    print("StopAbove: child enables Counter, cumulative line blocks it on stop")


if __name__ == "__main__":
    shorter()
    round_carriers(MASK)
    round_carriers(CARRIER)
    fork()
