"""Small controls for blocker lists, duplicate identity, and key-only receipts."""

import signal
from itertools import combinations

from flint.ail import compile_charter
from flint.verifier.history import History, Instance, blockers, insert, is_enabled

from binding_state_walk import Summary, tuple_of
from line_copy_checks import EITHER


JOIN = """protocol JoinEcho {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; r: String @key; s: String @key; }
  messages { a -> b.R { in id; out r; } a -> b.S { in id; out s; }
             a -> b.Both { in id; in r; in s; } }
}"""
SEED_ECHO = """protocol SeedEcho {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; q: String @external; }
  messages { a -> b.Test { in id; in q; } a -> b.Echo { in id; } }
}"""


def observe(source, seed, events):
    protocol, = compile_charter(source).values()
    keys = {p.name for p in protocol.key_parameters()}
    histories = {r.name: History(initial=seed) for r in protocol.roles}
    state = Summary()
    if seed:
        state.observe(seed, histories, keys)
    for event in events:
        m = next(m for m in protocol.messages if m.name == event.message)
        assert is_enabled(protocol, histories[m.sender], event)
        assert event not in histories[m.sender].instances
        for who in (m.sender, m.receiver):
            histories[who] = insert(protocol, histories[who], event)
        state = state.after(event, m, keys)
    return protocol, state, histories


def main():
    seed = {"id": "I", "q": "Q"}
    p, before, h0 = observe(SEED_ECHO, seed, [])
    _, after, h1 = observe(SEED_ECHO, seed, [Instance("Echo", {"id": "I"})])
    wrong = Instance("Test", {**seed, "q": "other"})
    assert before == after
    assert [b.parameter for b in blockers(p, h0["a"], wrong)] == ["id", "q"]
    assert [b.parameter for b in blockers(p, h1["a"], wrong)] == ["q"]
    print("SeedEcho: B unchanged; rows return [id,q] before Echo and [q] after")

    seed = {"id": "I"}
    past = [Instance("R", {**seed, "r": "R"}), Instance("S", {**seed, "s": "S"})]
    join = Instance("Both", {**seed, "r": "R", "s": "S"})
    p, before, histories = observe(JOIN, seed, past)
    _, after, _ = observe(JOIN, seed, [*past, join])
    assert all(is_enabled(p, h, join) for h in histories.values())
    coord = frozenset(join.values.items())
    assert all(coord not in coords for coords in before.tuples.values())
    assert all(coord in coords for coords in after.tuples.values())
    print("JoinEcho: both roles know every input separately; Both adds a tuple to both")

    names = [f"E{i}" for i in range(5)]
    source = ("protocol EchoBits { roles { a: Agent; b: Agent; } bindings { id: String @key @external; } messages { "
              + " ".join(f"a -> b.{name} {{ in id; }}" for name in names) + " } }")
    _, empty, _ = observe(source, seed, [])
    subsets = 0
    for length in range(len(names) + 1):
        for subset in combinations(names, length):
            _, state, h = observe(source, seed, [Instance(name, seed) for name in subset])
            assert state == empty
            assert [name for name in names if Instance(name, seed) in h["a"].instances] == list(subset)
            subsets += 1
    assert subsets == 32
    print("EchoBits: all 32 occupancy patterns reachable with identical B")

    bid = Instance("Bid", {"id": "I", "price": "10"})
    ask = Instance("Ask", bid.values)
    _, b_bid, h_bid = observe(EITHER, {}, [bid])
    _, b_ask, h_ask = observe(EITHER, {}, [ask])
    assert b_bid == b_ask and bid in h_bid["buyer"].instances and bid not in h_ask["buyer"].instances
    slots = {("Bid", tuple_of(bid.values, {"id"}))}
    assert b_bid.matches_slot(bid, slots, {"id"}, {})
    assert not b_bid.matches_slot(Instance("Bid", {"id": "I", "price": "11"}), slots, {"id"}, {})
    print("EitherOpens: Bid-only and Ask-only have identical B; changed price is not an identical Bid")


if __name__ == "__main__":
    signal.alarm(10)
    main()
