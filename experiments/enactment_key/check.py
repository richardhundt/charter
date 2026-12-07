"""Directed checks for the proof, using the existing draft_rules.Peer and pinned L code.

PYTHONPATH="$PIN/src:$SPALL/experiments/peer_records" python -B check.py
Optional argument: directory of the pinned tests/wire/protocols/*.charter.
"""
import json
import signal
import sys
from itertools import permutations
from pathlib import Path

from draft_rules import Peer
from charter.ail import Charters
from charter.verifier.history import History, Instance, enabled_candidates, insert, is_enabled
from charter.verifier.search import safety_under_lost, search

signal.signal(signal.SIGALRM, lambda *_: sys.exit("45-second limit"))
signal.alarm(45)
HERE = Path(__file__).parent
protocols = {}
for path in sorted(HERE.glob("*.charter")):
    protocols.update(Charters().compile(path.read_text()))


def missing(p):
    entry = set(p.entry_keys())
    return [m.name for m in p.messages if entry - {f.name for f in m.parameters}]


old = Charters().compile((HERE / "cases.charter").read_text())
print("prior charters outside W", {n: missing(p) for n, p in old.items() if missing(p)})
if len(sys.argv) > 1:
    corpus = dict(old)
    corpus.update(Charters().compile((HERE / "way1_candidates.charter").read_text()))
    for path in sorted(Path(sys.argv[1]).glob("*.charter")):
        corpus.update(Charters().compile(path.read_text()))
    print("original corpus (distinct hashes, W)", len({p.content_hash for p in corpus.values()}),
          len({p.content_hash for p in corpus.values() if not missing(p)}))


class Whole(Peer):
    """The brief removes the OUT-7 reasons and retains all other concrete gates."""
    def another_enactment(self, record, m, keys):
        return []


def model(name):
    p = protocols[name]
    assert not missing(p)
    return Peer(p)


def append(e, rec, name, keys, out):
    ans = e.decide(rec, name, keys, out)
    assert ans["outcome"] == "accepted", (name, ans, rec)
    return e.apply(rec, ans), {k: ans[k] for k in ("message","keys","in","out")}


def receive(e, rec, slot):
    ans = e.receive(rec, slot)
    assert ans["outcome"] in ("accepted","duplicate"), ans
    return e.apply(rec, ans)


def names(items):
    return [t["message"] for t in items]


def ident(x):
    return json.dumps(x, sort_keys=True)


def history(e, rec, role):
    instances = []
    for slot in rec["slots"]:
        m = e.r.messages[slot["message"]]
        if role in (m.sender,m.receiver):
            instances.append(Instance(slot["message"],e.row(slot)))
    return History(tuple(instances),rec["seed"])


def symbolic(p, e, rec, role):
    # L's existing blank-mint query enumerates all supplied reads. MSG-8 and
    # local home consistency identify each accepted teacher's home at the taken keys.
    result = []
    for c in enabled_candidates(p, history(e,rec,role),role):
        m = e.r.messages[c.message]
        result.append(dict(message=c.message,keys={k:c.inputs[k] for k in m.taken},
                           **{"in":{k:c.inputs[k] for k in m.read}},supply=list(m.supplied)))
    return result


e = model("FirstReceipt")
zero = e.first({})
a, opening = append(e, zero, "Open", {}, {"id":"I"})
a, use = append(e, a, "Use", {"id":"I"}, {})
b = receive(e, zero, use)   # Open still in flight
assert names(b["slots"]) == ["Use"]
merge_orders = 0
for base, source in ((a,b),(b,a)):
    for order in permutations(source["slots"]):
        merged = base
        for slot in order:
            merged = receive(e,merged,slot)
        assert {ident(s) for s in merged["slots"]} == {ident(opening),ident(use)}
        assert not e.breaks_rec_11({},merged["slots"]) and not e.breaks_rec_13({},merged["slots"])
        merge_orders += 1
print("first slot at b:",b["slots"],"; successful merge orders:",merge_orders)

e = model("MixedMint")
a, start = append(e,e.first({}),"Start",{},{"id":"I"})
b = receive(e,e.first({}), start)
b, pong = append(e,b,"Pong",{"id":"I"},{"r":"R"})
a = receive(e,a,pong)
assert e.decide(a,"Ping",{"r":"R"},{"id":"I"})["outcome"] == "refused"
assert e.decide(e.first({}),"Ping",{"r":"R"},{"id":"J"})["outcome"] == "refused"
e = model("TwoEntryKeys")
a, start = append(e,e.first({}),"Open",{},{"x":"I","y":"J"})
b = receive(e,e.first({}), start)
ans = e.decide(b,"Half",{"x":"I"},{"y":"J","v":"V"})
assert ans["outcome"] == "refused" and "Half" not in names(e.templates(b,"b"))
e = model("NoEntryKey")
assert not e.r.entry and all(not e.templates(e.first({}),r) for r in ("a","b"))
print("mixed mints blocked; no-entry cycle has no initial candidate")

p = protocols["SeedKey"]
e, flat = model("SeedKey"),Whole(p)
rec = e.first({"t":"T"})
args = ("Make",{"t":"foreign"},{"k":"K"})
print("foreign external",e.decide(rec,*args),flat.decide(rec,*args))
assert e.decide(rec,*args)["reasons"] == [("t","another enactment")]
assert flat.decide(rec,*args)["reasons"] == [("t","unknown")]
assert e.decide(rec,"Make",{"t":"T"},{"k":"K"})["outcome"] == "accepted"

p = protocols["TwoStarts"]
e = model("TwoStarts")
zero = e.first({})
one, fast = append(e,zero,"Fast",{},{"id":"I","p":"P"})
assert "Slow" in names(e.templates(zero,"a")) and "Slow" not in names(e.templates(one,"a"))
assert "Slow" in names(symbolic(p,e,one,"a"))
assert e.decide(one,"Fast",{},{"id":"I","p":"P"})["outcome"] == "duplicate"
assert e.decide(one,"Slow",{},{"id":"I","q":"Q"})["outcome"] == "refused"
assert e.decide(zero,"Slow",{},{"id":"J","q":"Q"})["outcome"] == "accepted"
print("TwoStarts, literal and blank-mint menus at I",names(e.templates(one,"a")),names(symbolic(p,e,one,"a")))

p = protocols["ExternalLimit"]
e = model("ExternalLimit")
zero = e.first({"t":"T","limit":"max"})
one, _ = append(e,zero,"Open",{"t":"T"},{"p":"P"})
assert "Open" in names(e.templates(zero,"a")) and "Open" not in names(e.templates(one,"a"))
assert not symbolic(p,e,one,"a")
print("external entry: extra seed-only menu would reintroduce Open")

p = protocols["SameRoundName"]
e, flat = model("SameRoundName"),Whole(p)
parts = {}
whole = e.first({})
for k in ("I","J"):
    mine, o = append(e,e.first({}),"Open",{},{"id":k})
    mine, s = append(e,mine,"Start",{"id":k},{"r":"R","p":"p"+k})
    parts[k] = receive(e,receive(e,e.first({}),o),s)
    whole = receive(flat,receive(flat,whole,o),s)
for k in parts:
    args = ("Close",{"id":k,"r":"R"},{"q":"Q"})
    right = e.decide(parts[k],*args)
    assert right == flat.decide(whole,*args) and right["in"] == {"p":"p"+k}
menu = symbolic(p,e,whole,"b")
assert {ident(x) for x in menu} == {ident(x) for rec in parts.values() for x in e.templates(rec,"b")}
print("same r at I,J, correct accepted input payloads; both Close templates grounded by entry")

e = model("NilCase")
records = {}
flat = Whole(protocols["NilCase"])
whole = e.first({})
for k in ("I","J"):
    a, o = append(e,e.first({}),"Open",{},{"id":k,"p":"P"})
    whole = receive(flat,whole,o)
    if k == "I":
        b, answer = append(e,receive(e,e.first({}),o),"Answer",{"id":k},{"q":"bound"})
        a = receive(e,a,answer)
        whole = receive(flat,whole,answer)
    records[k] = a
for k in records:
    args = ("Cancel",{"id":k},{"c":"C"})
    right = e.decide(records[k],*args)
    assert right == flat.decide(whole,*args)
    assert right["outcome"] == ("refused" if k == "I" else "accepted")
print("nil guard: I blocked, J accepted")

for name,seed,msg,keys,out in [
    ("FiniteRound",{"t":"T"},"Start",{"t":"T"},{"r":"R"}),
    ("ReadTwice",{"t":"T"},"Read",{"t":"T"},{}),
    ("OneValueId",{},"Open",{},{"id":"I","p":"P"}),
]:
    p = protocols[name]; e = model(name)
    one, _ = append(e,e.first(seed),msg,keys,out)
    assert msg in names(symbolic(p,e,one,"a")) and e.decide(one,msg,keys,out)["outcome"] == "duplicate"
    if name == "OneValueId":
        assert msg not in names(e.templates(one,"a"))
        assert e.decide(one,msg,keys,{"id":"I","p":"Q"})["outcome"] == "refused"
print("outputless retry, exhausted local mint, occupied singleton entry: offered blank templates, no accepting fill")

e = model("TwoCarriers")
seed = {"id":"I"}
d = e.first(seed)
l = History((),seed)
for origin,relay,r,v in [("X","Ca","A","1"),("Y","Cb","B","2")]:
    sender, _ = append(e,e.first(seed),origin,seed,{"p":v})
    _, t = append(e,sender,relay,seed,{"r":r})
    outcome = e.receive(d,t)
    assert outcome["outcome"] == ("accepted" if origin == "X" else "conflict")
    d = e.apply(d,outcome)
    l = insert(protocols["TwoCarriers"],l,Instance(relay,e.row(t)))
assert len(l.instances)==2 and len(d["slots"])==1
print("W-valid TwoCarriers: L inserted Cb; draft receive returned",outcome)

e = model("EarlyKnowledge")
zero=e.first({"t":"T"})
shared,_=append(e,zero,"M",{"t":"T"},{"x":"X"})
assert e.decide(zero,"N",{"t":"T"},{})["outcome"] == "refused"
assert e.decide(shared,"N",{"t":"T"},{})["outcome"] == "accepted"
assert "N" not in names(e.templates(zero,"b")) and "N" in names(e.templates(shared,"b"))
e = model("OnlyOpen")
I,_=append(e,e.first({}),"Open",{},{"k":"I"})
empty_J=e.first({})
assert e.decide(empty_J,"Read",{"k":"J"},{})["reasons"] == [("k","unknown")]
e = model("ThirdProducer")
zero=e.first({"id":"I"})
shared,_=append(e,zero,"X",{"id":"I"},{"p":"P"})
assert e.decide(zero,"Y",{"id":"I"},{"p":"Q"})["outcome"]=="accepted"
assert e.decide(shared,"Y",{"id":"I"},{"p":"Q"})["outcome"]=="conflict"
print("sharing: internal receiver learns early; OnlyOpen routed at J; unsafe shared-only output collision persists")
e = model("EitherOpens")
for j in ("J","I"):
    _,bid=append(e,e.first({}),"Bid",{},{"id":"I","price":"P"})
    _,ask=append(e,e.first({}),"Ask",{},{"id":j,"price":"P"})
    collisions=e.second_productions([bid,ask])
    assert {t[0] for t in collisions} == ({"id","price"} if j=="I" else set())
print("EitherOpens: doubles only at the same tuple")

p = protocols["PartialPickW"]; e = model("PartialPickW")
assert set(p.entry_keys()) == {"t"}
seed = {"t":"T"}
values = dict(t="T",h="H",u="U",k="K")
steps = []
for m in e.r.messages.values():
    steps.append((m,{k:values[k] for k in m.taken},{k:values[k] for k in m.supplied}))
roles = ["a","b","c"]
todo = [((0,0,0),frozenset())]
seen = set(todo)
sends=0
while todo:
    state,sent = todo.pop()
    slots=[]
    for m,keys,out in steps:
        slots.append(dict(message=m.name,keys={**keys,**out},**{"in":{}},out={}))
    recs=[{"seed":seed,"slots":[t for j,t in enumerate(slots) if mask & (1<<j)]} for mask in state]
    assert not e.second_productions([slots[i] for i in sent])
    for i,(m,keys,out) in enumerate(steps):
        if i not in sent:
            at=roles.index(m.sender)
            result=e.decide(recs[at],m.name,keys,out)
            if result["outcome"]!="accepted":
                continue
            assert is_enabled(p,history(e,recs[at],m.sender),Instance(m.name,e.row(slots[i])))
            assert e.apply(recs[at],result)["slots"][-1] == slots[i]
            sends+=1
            new_sent=sent | {i}
        else:
            at=roles.index(m.receiver)
            out_word=e.receive(recs[at],slots[i])["outcome"]
            if out_word=="duplicate":
                continue
            assert out_word=="accepted"
            new_sent=sent
        successor=list(state); successor[at] |= 1<<i
        target=(tuple(successor),new_sent)
        if target not in seen:
            assert len(seen)<256
            seen.add(target); todo.append(target)
print("PartialPickW concrete singleton walk",len(seen),"states",sends,"novel send edges, 0 doubles")
for p in (p,protocols["EitherOpens"],protocols["OneValueId"]):
    verdict=safety_under_lost(p,max_states=3000)
    print("safety_under_lost",p.name,verdict.verdict,verdict.by,
          verdict.conflict.second if verdict.conflict else None)
    if p.name=="PartialPickW":
        raw=search(p,rounds=1,max_states=3000,reduced=False)
        assert raw.conflict is not None and verdict.verdict.value=="unsafe"
        print("raw search",raw.states,raw.conflict)
print("all assertions passed")

