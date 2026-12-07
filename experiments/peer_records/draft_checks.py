"""Run the eleventh answer's counterexamples against a scratch reading of the draft's rules.

Bounded: an alarm of 240 seconds, and at most CAP states for each walk.
Run from the repository root:
    PYTHONPATH=src:experiments/peer_records _venv/bin/python -B experiments/peer_records/draft_checks.py experiments/peer_records/cases.charter

Claude's, 2026-12-01.  The charters are the proof reader's (cases.charter).  draft_checks.txt is what it printed.
"""
from __future__ import annotations

import json
import signal
import sys
import time
from itertools import product
from pathlib import Path

signal.signal(signal.SIGALRM, lambda *_: sys.exit("240-second limit"))
signal.alarm(240)

from charter.ail import Charters
from charter.verifier.synthetic import domain_size, synthetic_value

from draft_rules import Peer

PROTOCOLS = Charters().compile(Path(sys.argv[1]).read_text())
CAP = 20_000


class World:
    """Agents with records, one for each role, or one for a group of roles."""

    def __init__(self, name: str, seed: dict | None = None, groups: tuple[tuple[str, ...], ...] = ()) -> None:
        self.p = PROTOCOLS[name]
        self.e = Peer(self.p)
        self.holder = {r.name: r.name for r in self.p.roles}
        for group in groups:
            for role in group:
                self.holder[role] = "+".join(group)
        self.rec = {h: Peer.first(seed or {}) for h in set(self.holder.values())}
        self.sent: list[dict] = []

    def probe(self, message: str, **values) -> dict:
        m = self.e.r.messages[message]
        keys = {k: values[k] for k in m.taken}
        out = {k: values[k] for k in m.supplied}
        return self.e.decide(self.rec[self.holder[m.sender]], message, keys, out)

    def send(self, message: str, **values) -> dict:
        m = self.e.r.messages[message]
        outcome = self.probe(message, **values)
        if outcome["outcome"] == "accepted":
            h = self.holder[m.sender]
            self.rec[h] = Peer.apply(self.rec[h], outcome)
            self.sent.append({part: outcome[part] for part in ("message", "keys", "in", "out")})
        return outcome

    def deliver(self, sent: dict, to: str | None = None) -> dict:
        h = to or self.holder[self.e.r.messages[sent["message"]].receiver]
        outcome = self.e.receive(self.rec[h], sent)
        self.rec[h] = Peer.apply(self.rec[h], outcome)
        return outcome

    def both(self, message: str, **values) -> dict:
        outcome = self.send(message, **values)
        assert outcome["outcome"] == "accepted", (message, values, outcome)
        delivered = self.deliver(self.sent[-1])
        assert delivered["outcome"] in ("accepted", "duplicate"), (message, values, delivered)
        return self.sent[-1]

    def templates(self, role: str) -> list[dict]:
        return self.e.templates(self.rec[self.holder[role]], role)

    def k(self, holder: str, key: str):
        return self.e.entry_value(self.rec[holder], key)[1]


def word(outcome: dict) -> str:
    if outcome["outcome"] == "refused":
        return "refused: " + ", ".join(f"{p} {why}" for p, why in outcome["reasons"])
    if outcome["outcome"] == "conflict":
        return "conflict: " + ", ".join(f"{p} with {m}" for p, m, _ in outcome["collisions"])
    return outcome["outcome"]


def expect(got: dict, text: str) -> None:
    assert word(got) == text, (word(got), text)


print("== directed cases, by the draft's rules")

# ForkEntry (claim 6)
w = World("ForkEntry", {"t": "T"})
left = w.both("Left", t="T", r="L")
right = w.both("Right", t="T", r="R")
blue = w.both("Blue", r="L", k="I")
red = w.both("Red", r="R", k="J")
held = {h: w.k(h, "k") for h in sorted(w.rec)}
assert held == {"a": "J", "b": "I", "c": "J", "d": "I"}, held
assert not w.e.second_productions(w.sent)
union_cd = [*w.rec["c"]["slots"], *[s for s in w.rec["d"]["slots"] if s not in w.rec["c"]["slots"]]]
assert w.e.breaks_rec_11({"t": "T"}, union_cd) == ["k"] and not w.e.breaks_rec_13({"t": "T"}, union_cd)
expect(w.deliver(blue, to="c"), "refused: k another enactment")
expect(w.deliver(red, to="d"), "refused: k another enactment")
assert all(t["message"] != "Declare" for t in w.templates("a"))
print("ForkEntry: four sends and four deliveries accepted; k held:", held, "; no second production; the list of c and d breaks REC-11 on k and keeps REC-13; giving Blue to c, or Red to d: another enactment")

# ForkEntry with b and c in one record (claim 7)
w = World("ForkEntry", {"t": "T"}, groups=(("b", "c"),))
w.both("Left", t="T", r="L")
w.both("Right", t="T", r="R")
expect(w.send("Blue", r="L", k="I"), "accepted")
shared = w.probe("Red", r="R", k="J")
v = World("ForkEntry", {"t": "T"})
v.both("Left", t="T", r="L"); v.both("Right", t="T", r="R"); v.send("Blue", r="L", k="I")
expect(v.probe("Red", r="R", k="J"), "accepted")
expect(shared, "refused: k another enactment")
print("ForkEntry, b and c in one record: Red(R, J) is accepted for c alone and refused (another enactment) for the shared record")

# EarlyKnowledge (claim 7)
w = World("EarlyKnowledge", {"t": "T"})
expect(w.send("M", t="T", x="X"), "accepted")
assert not w.templates("b")
expect(w.probe("N", t="T"), "refused: x unknown")
g = World("EarlyKnowledge", {"t": "T"}, groups=(("a", "b"),))
expect(g.send("M", t="T", x="X"), "accepted")
assert [t["message"] for t in g.templates("b")] == ["N"]
expect(g.probe("N", t="T"), "accepted")
print("EarlyKnowledge: before delivery, b alone has no template and N is refused (x unknown); in one record with a, b has the template and N is accepted")

# OnlyOpen (claim 7)
w = World("OnlyOpen")
expect(w.send("Open", k="I"), "accepted")
expect(w.probe("Read", k="J"), "refused: k unknown")
g = World("OnlyOpen", groups=(("a", "b"),))
expect(g.send("Open", k="I"), "accepted")
expect(g.probe("Read", k="J"), "refused: k another enactment")
print("OnlyOpen: Read(J) by b alone: k unknown; in one record with a: another enactment")

# Again (claim 4 b)
w = World("Again", {"t": "T"})
expect(w.send("Open", k=False), "accepted")
expect(w.probe("Again", t="T", k=True), "refused: k another enactment")
print("Again: Open(false) accepted; Again(T, true) refused, another enactment")

# TwoCarriers (claim 4 c)
w = World("TwoCarriers", {"id": "I"})
expect(w.send("X", id="I", p="1"), "accepted")
expect(w.send("Y", id="I", p="2"), "accepted")
w.both("Ca", id="I", r="A")
expect(w.send("Cb", id="I", r="B"), "accepted")
expect(w.deliver(w.sent[-1]), "conflict: p with Ca")
print("TwoCarriers: d accepts Ca(p=1) and gives conflict on p for Cb(p=2)")

# ThirdProducer (claims 5 and 7), OneValue, SplitReceivers (claim 5 b)
for q, second in (("Q", "conflict: p with X"), ("P", "accepted")):
    w = World("ThirdProducer", {"id": "I"})
    w.both("X", id="I", p="P")
    expect(w.send("Y", id="I", p=q), "accepted")
    expect(w.deliver(w.sent[-1]), second)
    assert w.e.second_productions(w.sent)
    g = World("ThirdProducer", {"id": "I"}, groups=(("a", "c"),))
    expect(g.send("X", id="I", p="P"), "accepted")
    expect(g.send("Y", id="I", p=q), second)
print("ThirdProducer: separate records, the second delivery is a conflict when the values differ and accepted when equal; a and c in one record, the same at the send")
for name, q in (("SplitReceivers", "Q"), ("OneValue", "P")):
    w = World(name, {"id": "I"})
    w.both("X", id="I", p="P")
    w.both("Y", id="I", p=q)
    assert w.e.second_productions(w.sent) == [("p", "X", "Y")]
print("SplitReceivers, OneValue: a second production of p, and every delivery accepted")

# HeldEntryStamp (claim 8)
w = World("HeldEntryStamp")
w.both("Seed", t="T"); w.both("Start", t="T", r="0"); w.both("Start", t="T", r="1"); w.both("Stamp", t="T", r="0", k="K")
stamps = [t for t in w.templates("a") if t["message"] == "Stamp"]
assert [t["keys"] for t in stamps] == [{"r": "1", "t": "T"}] or [t["keys"] for t in stamps] == [{"t": "T", "r": "1"}], stamps
assert all(t["message"] != "Both" for t in w.templates("a"))
expect(w.send("Stamp", t="T", r="1", k="K"), "accepted")
print("HeldEntryStamp: one template for Stamp at round 1, none for Both, and Stamp(T, 1, K) is accepted")

# PartialPick: a template with no accepted filling (claim 8)
w = World("PartialPick", {"t": "T"})
expect(w.send("H", t="T", h="H"), "accepted")
assert [t["message"] for t in w.templates("b")] == ["Both", "H"] or "Both" in [t["message"] for t in w.templates("b")]
expect(w.probe("Both", t="T", h="H", k="K"), "refused: h already known")
print("PartialPick: after H, b still has a template for Both, and its only filling is refused (h already known)")

# SplitSeed (claim 5 a)
w = World("SplitSeed", {"id": "I", "x": "X"})
w.rec["b"] = Peer.first({"id": "I", "x": "Y"})
expect(w.send("See", id="I"), "accepted")
expect(w.deliver(w.sent[-1]), "refused: x another seed")
print("SplitSeed: the delivery is refused, another seed")

# Order (claims 5 and 6)
for v_, each in (("Q", "conflict"), ("P", "accepted")):
    w = World("Order")
    w.both("Place", id="I", item="book")
    expect(w.send("Cancel", id="I", outcome="P"), "accepted")
    cancel = w.sent[-1]
    expect(w.send("Ship", id="I", outcome=v_), "accepted")
    ship = w.sent[-1]
    assert word(w.deliver(cancel)).startswith(each) and word(w.deliver(ship)).startswith(each)
print("Order: two values, each delivery is a conflict; equal values, each is accepted")

# CollisionOrder (claim 3)
orders = []
for first_two in (("X", "F"), ("F", "X")):
    w = World("CollisionOrder", {"id": "I"})
    expect(w.send("X", id="I", p="P"), "accepted"); x = w.sent[-1]
    expect(w.send("F", id="I"), "accepted"); f = w.sent[-1]
    expect(w.send("Y", id="I", p="Q"), "accepted"); y = w.sent[-1]
    for name in first_two:
        expect(w.deliver({"X": x, "F": f}[name]), "accepted")
    orders.append([m for _, m, _ in w.deliver(y)["collisions"]])
assert orders == [["X", "F"], ["F", "X"]], orders
print("CollisionOrder: the same two collisions, in the order of the slots:", orders)

# ReadTwice, DeliveryOrder (claims 1 and 3)
w = World("ReadTwice", {"t": "T"})
read = w.both("Read", t="T")
expect(w.send("Read", t="T"), "duplicate"); expect(w.deliver(read), "duplicate")
orders = []
for sequence in ((0, 1), (1, 0)):
    w = World("DeliveryOrder", {"t": "T"})
    w.send("Start", t="T", r="A"); w.send("Start", t="T", r="B")
    for i in sequence:
        expect(w.deliver(w.sent[i]), "accepted")
    orders.append([t["keys"]["r"] for t in w.templates("b")])
assert orders == [["A", "B"], ["B", "A"]], orders
print("ReadTwice: a second send and a second delivery are duplicates. DeliveryOrder: the same templates in two orders:", orders)

# EitherOpens (claims 4 c, 5 c)
w = World("EitherOpens")
expect(w.send("Bid", id="I", price="P"), "accepted"); bid = w.sent[-1]
expect(w.send("Ask", id="J", price="Q"), "accepted")
expect(w.deliver(bid), "refused: id another enactment")
for q, each in (("P", "accepted"), ("Q", "conflict: price with ")):
    w = World("EitherOpens")
    w.send("Bid", id="I", price="P"); w.send("Ask", id="I", price=q)
    assert word(w.deliver(w.sent[0])).startswith(each) and word(w.deliver(w.sent[1])).startswith(each)
print("EitherOpens: two ids, another enactment at delivery; one id and equal prices, accepted; one id and two prices, conflict")

# Relay and EarlyFunds (claim 4 b)
w = World("Relay")
w.both("M", id="I", x="X"); w.both("N", id="I", y="Y")
assert [s["message"] for s in w.rec["c"]["slots"]] == ["N"] and w.rec["c"]["slots"][0]["in"] == {"x": "X"}
expect(w.send("O", id="I", z="Z"), "accepted")
assert w.sent[-1]["in"] == {"x": "X"}
w = World("EarlyFunds")
expect(w.send("Order", id="I", price="5"), "accepted"); order = w.sent[-1]
w.both("Pay", id="I", ref="R"); w.both("Funds", id="I")
expect(w.deliver(order), "accepted")
assert [s["message"] for s in w.rec["s"]["slots"]] == ["Funds", "Order"]
print("Relay: c reads x from the slot of N. EarlyFunds: s accepts Funds and then Order")


# -- bounded walks -------------------------------------------------------------
def domain(p) -> list:
    size = domain_size(p.type)
    return [synthetic_value(p.type, p.name, n) for n in range(min(size or 2, 2))]


def ident(slot: dict) -> str:
    return json.dumps(slot, sort_keys=True)


def walk(name: str) -> dict:
    """Every peer state reached with two values of each parameter (one, for a type of one value),
    one record for each role, any order of deliveries.  Checks claims 1, 2, 5 (a) and 8 at each step."""
    p = PROTOCOLS[name]
    e = Peer(p)
    roles = [r.name for r in p.roles]
    values = {q.name: domain(q) for q in p.parameters}
    seed = {q.name: values[q.name][0] for q in p.parameters if q.external}
    start = (tuple(() for _ in roles), frozenset())
    slots: dict[str, dict] = {}
    seen = {start}
    todo = [start]
    tally = {"states": 1, "accepted sends": 0, "send conflicts": 0, "delivery conflicts": 0, "states with a second production": 0,
             "clean states whose list of all agents breaks REC-11": 0, "closed": True}

    def record(ids: tuple[str, ...]) -> dict:
        return {"seed": seed, "slots": [slots[i] for i in ids]}

    def push(state) -> None:
        key = (tuple(tuple(sorted(r)) for r in state[0]), state[1])
        if key in seen:
            return
        if len(seen) >= CAP:
            tally["closed"] = False
            return
        seen.add(key)
        todo.append(state)
        tally["states"] += 1
        sent = [slots[i] for i in state[1]]
        for ids in state[0]:
            assert not e.breaks_rec_11(seed, [slots[i] for i in ids]) and not e.breaks_rec_13(seed, [slots[i] for i in ids]), name
        doubles = e.second_productions(sent)
        if doubles:
            tally["states with a second production"] += 1
        else:
            everything = [slots[i] for i in sorted({i for ids in state[0] for i in ids})]
            assert not e.breaks_rec_13(seed, everything), name
            if e.breaks_rec_11(seed, everything):
                tally["clean states whose list of all agents breaks REC-11"] += 1

    while todo:
        records, sent = todo.pop()
        for at, role in enumerate(roles):
            mine = record(records[at])
            offered = e.templates(mine, role)
            for m in e.r.messages.values():
                if m.sender != role:
                    continue
                for chosen in product(*[values[k] for k in m.taken], *[values[k] for k in m.supplied]):
                    keys = dict(zip(m.taken, chosen[:len(m.taken)], strict=True))
                    out = dict(zip(m.supplied, chosen[len(m.taken):], strict=True))
                    outcome = e.decide(mine, m.name, keys, out)
                    if outcome["outcome"] == "conflict":
                        tally["send conflicts"] += 1
                    if outcome["outcome"] != "accepted":
                        continue
                    matching = [t for t in offered if t["message"] == m.name and t["keys"] == keys]
                    assert len(matching) == 1 and matching[0]["in"] == outcome["in"], (name, m.name, keys, matching)
                    tally["accepted sends"] += 1
                    slot = {part: outcome[part] for part in ("message", "keys", "in", "out")}
                    slots[ident(slot)] = slot
                    grown = list(records)
                    grown[at] = (*records[at], ident(slot))
                    push((tuple(grown), sent | {ident(slot)}))
        clean = not e.second_productions([slots[i] for i in sent])
        for i in sent:
            at = roles.index(e.r.messages[slots[i]["message"]].receiver)
            outcome = e.receive(record(records[at]), slots[i])
            if outcome["outcome"] == "conflict":
                tally["delivery conflicts"] += 1
                assert not clean, name
            if outcome["outcome"] == "refused":
                assert all(why != "another seed" for _, why in outcome["reasons"]), name
            if outcome["outcome"] == "accepted":
                grown = list(records)
                grown[at] = (*records[at], i)
                push((tuple(grown), sent))
    return tally


print("== bounded walks: two values of each parameter, at most", CAP, "states each")
started = time.monotonic()
for name in sorted(PROTOCOLS):
    t = walk(name)
    assert t["send conflicts"] == 0, name
    print(f"{name:15} states {t['states']:6}{'' if t['closed'] else ' (not closed)'}  accepted sends {t['accepted sends']:6}  delivery conflicts {t['delivery conflicts']:5}"
          f"  states with a second production {t['states with a second production']:6}  clean states whose whole list breaks REC-11 {t['clean states whose list of all agents breaks REC-11']:5}")
print(f"walks: {time.monotonic() - started:.0f} s; all assertions passed")
