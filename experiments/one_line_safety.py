"""Walk distinct concrete line states up to their first double production.

Run from the repo with _venv/bin/python -B experiments/one_line_safety.py.
Each nonkey has one legal representative. Each key gets the indicated palette.
"""

import signal
from collections import deque
from itertools import combinations, product
from pathlib import Path

from flint.ail import Charters
from flint.verifier.history import History, Instance, Refused, insert, is_done, is_enabled
from flint.model.integrity import check_key_integrity
from flint.model.models import Designation
from flint.verifier.search import verdicts
from flint.model.synthetic import synthetic_value

from line_copy_checks import EITHER
from line_pair_checks import MIXED
from line_seed_checks import CO_OUTPUT, SPLIT_SEED, charter


CAP = 3_000
THIRD = """protocol ThirdProducer {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key @external; p: String; }
  messages { a -> b.X { in id; out p; } c -> b.Y { in id; out p; } }
}"""
ONE_WAY = THIRD.replace("ThirdProducer", "OneWay").replace("c -> b.Y", "b -> c.Y")
OPEN_ONLY = """protocol OpenOnly {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; }
  messages { a -> b.Open { out id; } }
}"""
TOKEN = """protocol TokenChoice {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; tok: String @nilable; p: String; }
  messages {
    a -> b.Open { out id; }
    a -> c.Give { in id; out tok; nil p; }
    a -> b.X { in id; out p; nil tok; }
    c -> b.Y { in id; in tok; out p; }
  }
}"""


def walk(protocol, sizes):
    keys = {p.name for p in protocol.key_parameters()}
    domains = {p.name: [synthetic_value(p.datatype, p.name, i) for i in range(sizes.get(p.name, 1))]
               for p in protocol.parameters}
    seed = {p.name: domains[p.name][0] for p in protocol.parameters if p.is_ == Designation.IN}
    rows = []
    owners = []
    outputs = {}
    for msg in protocol.messages:
        outputs[msg.name] = {a.name for a in msg.parameters if a.is_ == Designation.OUT}
        carried = [a.name for a in msg.parameters if a.is_ != Designation.NIL]
        for values in product(*(domains[p] for p in carried)):
            rows.append(Instance(msg.name, dict(zip(carried, values, strict=True))))
            owners.append((msg.sender, msg.receiver))

    visible = all(
        a.sender == b.sender or (a.sender == b.receiver and b.sender == a.receiver)
        for a, b in combinations(protocol.messages, 2) if outputs[a.name] & outputs[b.name]
    )
    rivals = []
    for t in rows:
        rivals.append(sum(
            1 << j for j, u in enumerate(rows)
            if u != t and outputs[t.message] & outputs[u.message]
            and all(u.values[k] == t.values[k] for k in keys.intersection(u.values, t.values))
        ))
    queue = deque([0])
    edges = {0: []}
    good = set()
    conflicts = set()
    while queue:
        state = queue.popleft()
        views = {r.name: History(tuple(row for i, row in enumerate(rows)
                                       if state >> i & 1 and r.name in owners[i]), seed)
                 for r in protocol.roles}
        if is_done(protocol, views):
            good.add(state)
        for i, t in enumerate(rows):
            bit = 1 << i
            sender, receiver = owners[i]
            if state & bit or not is_enabled(protocol, views[sender], t):
                continue
            doubles = state & rivals[i]
            for who in (sender, receiver):
                try:
                    insert(protocol, views[who], t)
                except Refused:
                    assert doubles, (state, t, who)
            if doubles:
                conflicts.update((u.message, t.message) for j, u in enumerate(rows) if doubles >> j & 1)
                continue
            following = state | bit
            edges[state].append(following)
            if following not in edges:
                assert len(edges) < CAP, (protocol.name, sizes)
                edges[following] = []
                queue.append(following)
    for state in sorted(edges, key=int.bit_count, reverse=True):
        if any(s in good for s in edges[state]):
            good.add(state)
    return visible, len(edges), conflicts, len(edges) - len(good)


def main():
    root = Path(__file__).resolve().parents[1]
    canonical = Charters().compile((root / "tests/bspl/protocols/canonical.charter").read_text())
    programs = [EITHER, THIRD, ONE_WAY, TOKEN, MIXED, SPLIT_SEED, CO_OUTPUT,
                charter("rounds.json", "TwoParents"),
                charter("safety.json", "SeenFirst").replace("c -> b.Y", "c -> a.Y")]
    protocols = [next(iter(Charters().compile(source).values())) for source in programs]
    protocols.insert(1, canonical["BuyerOrSellerOffer"])
    for p in protocols:
        assert not check_key_integrity(p)
        safe, life = verdicts(p, max_states=CAP)
        base = walk(p, {})
        # Exercise multiple entries on flat protocols and both minted keys on
        # the irregular ones, keeping the outer task fixed for the latter.
        varied = {k.name: 2 for k in p.key_parameters() if k.is_ != Designation.IN}
        if len(p.key_parameters()) > 1:
            varied.pop("t", None)
            varied.pop("id", None)
        wider = walk(p, varied)
        for visible, _, hits, _ in (base, wider):
            assert visible == (p.name not in {"MixedPairs", "ThirdProducer", "OneWay", "TokenChoice"})
            assert bool(hits) == (p.name in {"ThirdProducer", "OneWay"})
        print(p.name, "L", safe.verdict, safe.reason or "-", life.verdict, life.reason or "-", "V", base[0],
              "wider", varied, "states", base[1], wider[1], "first pairs", sorted(wider[2]),
              "cannot reach done", (base[3], wider[3]) if not wider[2] else "unjudged")
    p = protocols[0]
    past = History((Instance("Bid", {"id": "I", "price": "10"}),))
    symbolic = Instance("Ask", {"price": "10"})
    assert is_enabled(p, past, symbolic)
    try:
        insert(p, past, symbolic)
    except Refused as error:
        assert error.code.value == "MissingValue" and error.detail == "id"
    else:
        raise AssertionError("a missing output key was inserted")
    print("EitherOpens symbolic Ask enabled, insert refused on missing id")
    p, = Charters().compile(OPEN_ONLY).values()
    for size in (1, 2, 3):
        assert walk(p, {"id": size}) == (True, 2**size, set(), 0)
    print("OpenOnly at 1, 2, 3 entry values: 2, 4, 8 states; one instance per task")


if __name__ == "__main__":
    signal.alarm(45)
    main()
