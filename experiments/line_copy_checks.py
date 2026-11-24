"""Check the two readings of own-send retention, and concurrent V producers.

Run with _venv/bin/python -B experiments/key_shapes/line_copy_checks.py.
"""

import signal

if __name__ == "__main__":
    signal.alarm(20)

from flint.wire import compile_charter
from flint.wire.history import Block, Blocker, History, Instance, blockers, insert
from flint.wire.integrity import check_key_integrity
from flint.wire.models import Protocol
from flint.wire.search import verdicts


FORGET = """protocol Forget {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; e: String; p: String; mark: String; }
  messages {
    a -> b.R    { in id; out e; out p; }
    b -> a.Mark { in id; in e; out mark; }
    b -> a.Y    { in id; in mark; out p; }
  }
}"""

EITHER = """protocol EitherOpens {
  roles { buyer: Agent; seller: Agent; }
  bindings { id: String @key; price: String; deal: String; }
  messages {
    buyer  -> seller.Bid  { out id; out price; }
    seller -> buyer.Ask   { out id; out price; }
    buyer  -> seller.Take { in id; in price; out deal; }
    seller -> buyer.Sell  { in id; in price; out deal; }
  }
}"""

SAME_SENDER = """protocol TwoRecipients {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key @external; p: String; }
  messages { a -> b.X { in id; out p; } a -> c.Y { in id; out p; } }
}"""

CAP = 300


def protocol(source: str, expected: str) -> Protocol:
    p, = compile_charter(source).values()
    assert not check_key_integrity(p)
    safety, life = verdicts(p, max_states=CAP)
    assert safety.verdict == expected, safety
    print(p.name, safety.verdict, life.verdict)
    return p


def forget() -> None:
    """The projection [Mark] keeps every own send of b, but loses its provenance."""
    p = protocol(FORGET, "safe")
    seed = History(initial={"id": "I"})
    r = Instance("R", {"id": "I", "e": "E", "p": "P"})
    mark = Instance("Mark", {"id": "I", "e": "E", "mark": "M"})
    y = Instance("Y", {"id": "I", "mark": "M", "p": "P"})
    assert not blockers(p, seed, r)
    with_r = insert(p, seed, r)
    assert blockers(p, seed, mark) == [Blocker("e", Block.UNSATISFIED_INPUT)]
    assert not blockers(p, with_r, mark)
    with_both = insert(p, with_r, mark)
    assert blockers(p, with_both, y) == [Blocker("p", Block.UNEXPECTED_OUTPUT)]
    just_own = History((mark,), seed.initial)
    assert not blockers(p, just_own, y)
    # Equal proposed values: even an insert on the full receiver view accepts.
    assert y in insert(p, just_own, y).instances
    assert y in insert(p, with_both, y).instances
    # Copy/append/union cannot extract [Mark] from the copy that emitted Mark.
    lines = {frozenset(), frozenset({"R"}), frozenset({"R", "Mark"})}
    assert all(a | b in lines for a in lines for b in lines)
    assert all("R" in line for line in lines if "Mark" in line)


def concurrent() -> None:
    p = protocol(EITHER, "unsafe")
    empty = History()
    bid = Instance("Bid", {"id": "I", "price": "10"})
    ask = Instance("Ask", bid.values)
    assert not blockers(p, empty, bid) and not blockers(p, empty, ask)
    with_bid = insert(p, empty, bid)
    with_ask = insert(p, empty, ask)
    blocked = [
        Blocker("id", Block.UNEXPECTED_OUTPUT), Blocker("price", Block.UNEXPECTED_OUTPUT)
    ]
    assert blockers(p, with_bid, ask) == blocked
    assert blockers(p, with_ask, bid) == blocked
    # The two copies join without a value disagreement, still producing twice.
    assert ask in insert(p, with_bid, ask).instances
    assert bid in insert(p, with_ask, bid).instances

    p = protocol(SAME_SENDER, "safe")
    given = History(initial={"id": "I"})
    x = Instance("X", {"id": "I", "p": "P"})
    y = Instance("Y", x.values)
    assert not blockers(p, given, x) and not blockers(p, given, y)
    assert blockers(p, insert(p, given, x), y) == [Blocker("p", Block.UNEXPECTED_OUTPUT)]


if __name__ == "__main__":
    forget()
    concurrent()
    print("Own-send projection, receipt provenance and pair-order controls passed.")
