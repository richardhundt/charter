"""Directed observations of the existing L history and search. No peer engine."""
from pathlib import Path
import signal
import sys
from charter.ail import Charters
from charter.verifier.history import (
    History, Instance, Refused, blockers, enabled_candidates, insert, is_done, is_enabled,
)
from charter.verifier.search import safety_under_lost, search

signal.signal(signal.SIGALRM, lambda *_: sys.exit("45-second limit"))
signal.alarm(45)
PROTOCOLS = Charters().compile(Path(__file__).with_name("cases.charter").read_text())
CAP = 3_000
assert len(PROTOCOLS) == 20
print("compiled", len(PROTOCOLS), "charters")


class Trace:
    """Drive existing history.py operations on the enumerated trace."""
    def __init__(self, name, **seed):
        self.p = PROTOCOLS[name]
        self.h = {r.name: History((), seed) for r in self.p.roles}
        self.msg = {m.name: m for m in self.p.messages}
        self.n = 0

    def send(self, message, **vals):
        role = self.msg[message].sender
        t = Instance(message, vals)
        assert is_enabled(self.p, self.h[role], t), (self.p.name, t)
        self.h[role] = insert(self.p, self.h[role], t)
        self.n += 1
        assert self.n <= 64
        return t

    def deliver(self, t):
        receiver = self.msg[t.message].receiver
        self.h[receiver] = insert(self.p, self.h[receiver], t)

    def both(self, message, **vals):
        t = self.send(message, **vals)
        self.deliver(t)
        return t

    def refused(self, t):
        try:
            self.deliver(t)
        except Refused as failure:
            assert failure.code.value == "Inconsistent"
            return failure.detail
        raise AssertionError(t)

    def enabled(self, role, message, **vals):
        return is_enabled(self.p, self.h[role], Instance(message, vals))


for v in ("P", "Q"):
    w = Trace("Order")
    w.both("Place", id="I", item="book")
    x = w.send("Cancel", id="I", item="book", outcome="P")
    y = w.send("Ship", id="I", item="book", outcome=v)
    if v == "P":
        w.deliver(x)
        w.deliver(y)
    else:
        assert w.refused(x) == "Ship" and w.refused(y) == "Cancel"
print("Order: same-value inserts succeed, both different-value inserts refused in L")
for name, q in [("SplitReceivers","Q"), ("ThirdProducer","Q"), ("ThirdProducer","P"), ("OneValue","P")]:
    w = Trace(name, id="I")
    x = w.both("X", id="I", p="P")
    y = w.send("Y", id="I", p=q)
    if name == "ThirdProducer" and q == "Q":
        assert w.refused(y) == "X"
    else:
        w.deliver(y)
print("disjoint receivers, common receiver, equal values and singleton checked")

w = Trace("TwoCarriers", id="I")
w.send("X", id="I", p="1")
w.send("Y", id="I", p="2")
w.both("Ca", id="I", r="A", p="1")
w.both("Cb", id="I", r="B", p="2")
assert [x.values["p"] for x in w.h["d"].instances] == ["1", "2"]
print("TwoCarriers: L inserted both at d", list(w.h['d'].instances))

w = Trace("Relay")
w.both("M", id="I", x="X")
w.both("N", id="I", x="X", y="Y")
assert [x.message for x in w.h["c"].instances] == ["N"]
w.send("O", id="I", x="X", z="Z")
w = Trace("EarlyFunds")
o = w.send("Order", id="I", price="5")
w.both("Pay", id="I", price="5", ref="R")
w.both("Funds", id="I", price="5", ref="R")
w.deliver(o)
assert [x.message for x in w.h["s"].instances] == ["Funds","Order"]
print("relay input, and Funds delivered before Order, accepted in L")

for j,q in [("J","Q"), ("I","P"), ("I","Q")]:
    w = Trace("EitherOpens")
    x = w.send("Bid", id="I", price="P")
    y = w.send("Ask", id=j, price=q)
    if j == "I" and q != "P":
        assert w.refused(y) == "Bid"
    else:
        w.deliver(x)
        w.deliver(y)
print("EitherOpens: L allows differing ids, same-price coincidence; rejects unequal prices at one id")

w = Trace("HeldEntryStamp")
w.both("Seed", t="T")
w.both("Start", t="T", r="0")
w.both("Start", t="T", r="1")
w.both("Stamp", t="T", r="0", k="K")
assert w.enabled("a","Stamp",t="T",r="1",k="K") and not w.enabled("a","Both",t="T",k="K")
w.both("Stamp", t="T", r="1", k="K")
print("HeldEntryStamp: concrete reuse enabled at other r; Both blocked")

w = Trace("SplitSeed", id="I", x="X")
w.h["b"] = History((), dict(id="I", x="Y"))
assert w.refused(w.send("See", id="I", x="X")) == "initial knowledge"
print("SplitSeed: L refused at seed relation")

w = Trace("Purchase")
base = dict(ID="I",item="book")
w.both("rfq", **base)
w.both("quote", **base, price="5")
w.both("accept", **base, price="5", address="A", response="yes")
w.both("ship", **base, address="A")
w.both("deliver", **base, address="A", outcome="O")
assert is_done(w.p, w.h) and not is_done(w.p, {"S": w.h["S"]})
w = Trace("UnseenRound")
w.both("Open", t="T", g="G")
assert not is_done(w.p, {"b":w.h["b"]})
w.both("StartB", t="T", r="B")
w.both("EndB", t="T", r="B", v="V")
w.both("StartC", t="T", r="C")
assert is_done(w.p, {"b": w.h["b"]}) and not is_done(w.p,w.h)
print("after all deliveries: Purchase S=false/all=true; UnseenRound b=true/all=false")

w = Trace("ReadTwice", t="T")
x = w.both("Read",t="T")
for role in ("a","b"):
    assert insert(w.p,w.h[role],x) == w.h[role]
assert w.enabled("a","Read",t="T")
w = Trace("DeliveryOrder",t="T")
first = w.send("Start",t="T",r="A")
second = w.send("Start",t="T",r="B")
orders = []
for seq in [(first,second),(second,first)]:
    w.h["b"] = History((),dict(t="T"))
    for t in seq:
        w.deliver(t)
    orders.append([c.inputs["r"] for c in enabled_candidates(w.p,w.h["b"],"b") if c.message == "Read"])
assert orders == [["A","B"],["B","A"]]
print("outputless retry and ordered query checked",orders)

w = Trace("ForkEntry", t="T")
w.both("Left",t="T",r="L")
w.both("Right",t="T",r="R")
w.both("Blue",r="L",k="I")
w.both("Red",r="R",k="J")
def values(rows,key):
    return {s.values[key] for s in rows if key in s.values}
assert all(len(values(h.instances,"k")) <= 1 for h in w.h.values())
assert values(w.h["d"].instances,"k")=={"I"} and values(w.h["c"].instances,"k")=={"J"}
print("ForkEntry: all four honest deliveries succeeded in L; each incident history has at most one k; union has I,J")

w = Trace("PartialPick", t="T")
w.both("H",t="T",h="H")
w.both("G",h="H",u="U")
w.send("K",u="U",k="K")
assert w.enabled("b","Both",t="T") and w.enabled("b","Both",t="T",k="K")
assert not w.enabled("b","Both",t="T",k="K",h="H")
print("PartialPick: bare and coincidence enabled; only full fill blocked", blockers(w.p,w.h["b"],Instance("Both",dict(t="T",k="K",h="H"))))
w = Trace("PartialPick",t="T")
w.both("Both",t="T",h="H",k="K")
assert not w.enabled("b","H",t="T",h="H") and not w.enabled("a","G",h="H",u="U")

w = Trace("EarlyKnowledge",t="T")
x = w.send("M",t="T",x="X")
assert not w.enabled("b","N",t="T",x="X")
w.deliver(x)
assert w.enabled("b","N",t="T",x="X")
w = Trace("OnlyOpen")
w.send("Open",k="I")
assert not w.enabled("b","Read",k="J")
w = Trace("Again",t="T")
w.both("Open",k=False)
w.send("Again",t="T",k=True)
print("EarlyKnowledge: receiver view changes on delivery. Again: L adds a second entry value on a nonopening schema.")

w = Trace("CollisionOrder", id="I")
x = w.send("X",id="I",p="P")
f = w.send("F",id="I",p="P")
y = w.send("Y",id="I",p="Q")
for seq in [(x,f),(f,x)]:
    w.h["b"] = History((),dict(id="I"))
    for t in seq:
        w.deliver(t)
    assert w.refused(y) == seq[0].message
print("two delivery orders checked with two disagreeing slots")

for name in ["PartialPick","SplitReceivers","ThirdProducer","OneValue","TwoCarriers","EitherOpens","Order","Relay","EarlyFunds","Purchase","UnseenRound","ForkEntry"]:
    p = PROTOCOLS[name]
    result = safety_under_lost(p, max_states=CAP)
    pair = result.conflict
    print("safety_under_lost", name, result.verdict, result.reason or "-", "via",result.by,
          ("between "+pair.first.message+" and "+pair.second.message) if pair else "-")
raw = search(PROTOCOLS["PartialPick"], rounds=1, max_states=CAP, reduced=False)
assert raw.conflict is not None
print("raw PartialPick",raw.states,raw.conflict)

# For this all-key singleton charter the four complete concrete instances
# exhaust the types. Use the existing L operations with actual values.
def full_partial_pick():
    p = PROTOCOLS["PartialPick"]
    seed = {"t": "T"}
    vals = {**seed, "h": "H", "u": "U", "k": "K"}
    roles = [r.name for r in p.roles]
    instances = [Instance(m.name, {f.name: vals[f.name] for f in m.parameters}) for m in p.messages]
    starts = tuple(0 for _ in roles)
    todo = [starts]
    seen = {starts}
    emissions = 0
    def holds(mask, i):
        return bool(mask & (1 << i))

    while todo:
        state = todo.pop()
        histories = [History(tuple(v for j,v in enumerate(instances) if holds(mask,j)),seed) for mask in state]
        for i, (schema, value) in enumerate(zip(p.messages, instances, strict=True)):
            sender, receiver = roles.index(schema.sender), roles.index(schema.receiver)
            if not holds(state[sender], i):
                if not is_enabled(p,histories[sender],value):
                    continue
                endpoint = sender
                minted = {f.name for f in schema.parameters if f.adornment.value == "out"}
                for j, prior in enumerate(p.messages):
                    if holds(state[roles.index(prior.sender)],j):
                        # Every possible common key agrees in a singleton domain.
                        assert not minted & {f.name for f in prior.parameters if f.adornment.value == "out"}
                emissions += 1
            elif not holds(state[receiver],i):
                endpoint = receiver
            else:
                continue
            insert(p,histories[endpoint],value)
            target = list(state)
            target[endpoint] |= 1 << i
            key = tuple(target)
            if key not in seen:
                assert len(seen) < 256
                seen.add(key)
                todo.append(key)
    return len(seen), emissions

print("all singleton instances in PartialPick, reached states / enabled novel send edges / doubles:",
      *full_partial_pick(), 0)
print("all assertions passed")

