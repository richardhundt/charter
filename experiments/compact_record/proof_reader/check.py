"""Bounded checks against Spall's S engine and the pre-existing experimental Cells.

Run using the checkout's Python interpreter with -B and src on PYTHONPATH.
The supplied draft_checks.py is alongside this file. Direct C enumeration
does not run a protocol to make its inputs.
"""
from collections import Counter
import itertools
from pathlib import Path
import signal
import sys

HERE = Path(__file__).parent
from draft_checks import Cells
from charter.ail import Charters
from charter.engine import Engine
from charter.model.identity import canonical_json as canon
from charter.model.models import Adornment
from charter.model.names import code_units
from charter.model.values import same_value

signal.signal(signal.SIGALRM, lambda *_: sys.exit("50-second time limit"))
signal.alarm(50)
LIMIT = 1500
count = Counter()
protos = Charters().compile((HERE / "cases.charter").read_text())


def subset(items):
    return [s for k in range(len(items)+1) for s in itertools.combinations(items,k)]


def only(record, field):
    return [tuple(x[field]) for x in record["cells"]]


def live_slot(protocol, m, data):
    return {"message": m.name, "keys": {p.name:data[p.name] for p in m.parameters if p.name in
             {k.name for k in protocol.parameters if k.key}},
            **{group: {p.name:data[p.name] for p in m.parameters if p.adornment is adorn and
                 p.name not in {k.name for k in protocol.parameters if k.key}}
               for group,adorn in (("in",Adornment.IN),("out",Adornment.OUT))}}


def identity(record, slots):
    return {"protocol":record["protocol"], "seed":record["seed"], "slots":slots}


def c_cell(keys, names, values=None):
    return {"keys":keys,"messages":sorted(names,key=code_units),"values":values or {}}


def make_form(c, cells, *, seed=None):
    outside = {x:x.upper() for x in c.external} if seed is None else seed
    return {"protocol":c.protocol.content_hash, "seed":outside,
            "entry":{x:x.upper() for x in c.minted_entry} if cells else {},
            "cells":sorted(cells,key=lambda x:(len(x["keys"]),code_units(canon(x["keys"]).decode())))}


def rows_from_raw(c,q):
    # Independent decoder; each named slot projects its schema. Use the specified
    # value equality at home-address lookup, including bool/integer JSON keys.
    by_place = {canon(cell["keys"]):cell["values"] for cell in q["cells"]}
    decoded = []
    for cell in q["cells"]:
        keys = {k:v for k,v in q["seed"].items() if k in c.keys}
        keys.update(q["entry"])
        keys.update(cell["keys"])
        for name in cell["messages"]:
            m = c.messages[name]
            data = dict(keys)
            for p in m.parameters:
                if p.adornment is Adornment.NIL or p.name in keys:
                    continue
                if p.name in q["seed"]:
                    data[p.name] = q["seed"][p.name]
                else:
                    addr = {k:keys[k] for k in c.home[p.name] - c.entry}
                    data[p.name] = by_place[canon(addr)][p.name]
            decoded.append(live_slot(c.protocol,m,data))
    return decoded


def norm_answer(a):
    if "collisions" in a:
        return canon({**a,"collisions":sorted(a["collisions"],key=canon)})
    return canon(a)


def check_record(c,q):
    count["checked"]+=1
    assert count["checked"]<=LIMIT
    assert not c.broken(q),(c.protocol.name,c.broken(q))
    e = Engine(c.protocol)
    decoded = rows_from_raw(c,q)
    assert canon(decoded)==canon(c.slots(q))
    original = identity(q,list(reversed(decoded)))
    read = identity(q,decoded)
    assert canon(c.from_slots(original))==canon(q)
    assert e.done(original)==e.done(read)
    for role in c.protocol.roles:
        assert sorted(map(canon,e.enabled(original,role.name)))==sorted(map(canon,e.enabled(read,role.name)))
        count["template pairs"]+=1
    for m in c.protocol.messages:
        # Base reading, then change each carried parameter separately. This
        # tests alternate entries, injected inputs, key and payload mismatches.
        fields=[p.name for p in m.parameters if p.adornment is not Adornment.NIL]
        vals={k:k.upper() for k in fields}
        tests=[vals,*[{**vals,k:k.upper()+"2"} for k in fields]]
        envelopes=set()
        for v in tests:
            s=live_slot(c.protocol,m,v)
            tx={"protocol":q["protocol"],"message":m.name,
                "keys":{k:x for k,x in s["keys"].items() if k not in
                        {f.name for f in m.parameters if f.adornment is Adornment.OUT}},
                "out":{f.name:v[f.name] for f in m.parameters if f.adornment is Adornment.OUT}}
            for method,data in (("decide",tx),("receive",{"protocol":q["protocol"],**s})):
                token=method,canon(data)
                if token in envelopes: continue
                envelopes.add(token)
                op=getattr(e,method)
                a,b=op(original,data),op(read,data)
                assert norm_answer(a)==norm_answer(b),(c.protocol.name,method,data,a,b)
                count[method+" "+a["outcome"]]+=1
                if a["outcome"]=="conflict" and canon(a)!=canon(b): count["collision lists reordered"]+=1
                if a["outcome"]=="accepted":
                    nxt=c.next_record(q,a)
                    assert not c.broken(nxt)
                    assert canon(nxt)==canon(c.from_slots(e.apply(original,a)))
                    assert sorted(map(canon,rows_from_raw(c,nxt)))==sorted(map(canon,e.apply(original,a)["slots"]))
                    if q["cells"]: assert q["entry"]==nxt["entry"]
                    count["accepted next records"]+=1
    for f in (e.decide,e.receive):
        assert norm_answer(f(original,{}))==norm_answer(f(read,{}))
        count["malformed pairs"]+=1


def direct_enum(name):
    c=Cells(protos[name])
    # Grammar of possible cell addresses for this finite palette. Generate homes
    # and raw name/value occupancy independently before C-20/C-21 validation.
    addresses={}
    for m in c.messages:
        addr=tuple(sorted(c.cell_keys_of_message(m)))
        addresses.setdefault(addr,[[],[]])[0].append(m)
    for p in c.home:
        if p in c.external or p in c.keys: continue
        addresses.setdefault(tuple(sorted(c.cell_keys_of_parameter(p))),[[],[]])[1].append(p)
    options=[]
    for field_names,(messages,fields) in addresses.items():
        keys={k:k.upper() for k in field_names}
        local=[None]
        for names in subset(messages):
            for values in itertools.product((0,1,2),repeat=len(fields)):
                bound={k:(k.upper() if i==1 else k.upper()+"2") for k,i in zip(fields,values) if i}
                if names or bound: local.append(c_cell(keys,names,bound))
        options.append(local)
    passed=total=0
    for choices in itertools.product(*options):
        count["raw C candidates"]+=1
        assert count["raw C candidates"]<=LIMIT
        total+=1
        q=make_form(c,[x for x in choices if x is not None])
        if c.broken(q): continue
        passed+=1
        check_record(c,q)
    print(name,"raw C valid / considered",passed,total)
    return c


def call(c,record,method,m,keys,payload,inp=None):
    if method=="receive":
        env={"protocol":c.protocol.content_hash,"message":m,"keys":keys,"in":inp or {},"out":payload}
    else:
        env={"protocol":c.protocol.content_hash,"message":m,"keys":keys,"out":payload}
    return getattr(Engine(c.protocol),method)(record,env)


for name in protos:
    if name!="JsonRound":
        direct_enum(name)


def fixture(name,cells):
    c=Cells(protos[name])
    q=make_form(c,cells)
    assert not c.broken(q)
    return c,q,identity(q,rows_from_raw(c,q))


c,q,r=fixture("ThirdReader",[c_cell({},[],{"p":"P"}),c_cell({"r":"R"},["Read"])])
assert r["slots"]==[{"message":"Read","keys":{"t":"T","r":"R"},"in":{"p":"P"},"out":{}}]
c,q,r=fixture("Siblings",[c_cell({"r":"R"},[],{"p":"P"}),c_cell({"r":"R","s":"S"},["Pair"])])
assert r["slots"][0]["in"]=={"p":"P"} and len(r["slots"])==1
c,q,r=fixture("TwoParents",[c_cell({"r":"R"},["Top"]),c_cell({"r":"R","s":"S"},["Deep"])])
assert [s["keys"]["r"] for s in r["slots"]]==["R","R"]
c,q,r=fixture("NilBeside",[c_cell({},["Make","Skip"],{"p":"P"})])
assert r["slots"][1]["message"]=="Skip" and r["slots"][1]["in"]=={}
a=call(c,r,"decide","After",{"t":"T"},{})
assert a["outcome"]=="refused" and "p" in str(a["reasons"])
c,q,r=fixture("SameValueTwice",[c_cell({},["Left"],{"p":"P"})])
a=call(c,r,"decide","Right",{"t":"T"},{"p":"P"})
assert a["outcome"]=="accepted"
grown=c.next_record(q,a)
assert only(grown,"messages")==[("Left","Right")] and grown["cells"][0]["values"]=={"p":"P"}
assert call(c,r,"decide","Right",{"t":"T"},{"p":"Q"})["outcome"]=="conflict"
c,q,r=fixture("KeysOnly",[c_cell({},["Trace"])])
assert q["cells"][0]["values"]=={}
c,q,r=fixture("OutsideValue",[c_cell({},["Mark"])])
assert q["seed"]["ext"]=="EXT" and q["cells"][0]["values"]=={} and r["slots"][0]["in"]=={"ext":"EXT"}
for name,m,keys in (("MintedEntryLate","Later",{"x":"X","y":"Y"}),("KeysOnly","Trace",{"t":"T"})):
    c,q,r=fixture(name,[])
    got=call(c,r,"receive",m,keys,{})
    assert got["outcome"]=="accepted" and q["entry"]=={}
    assert c.next_record(q,got)["entry"]=={k:keys[k] for k in c.minted_entry}
c,qa,ra=fixture("NameOnly",[c_cell({},["A"])])
_,qb,rb=fixture("NameOnly",[c_cell({},["B"])])
assert ra["slots"][0]["keys"]==rb["slots"][0]["keys"] and qa!=qb
assert call(c,ra,"decide","A",{"t":"T"},{})["outcome"]=="duplicate"
assert call(c,rb,"decide","A",{"t":"T"},{})["outcome"]=="accepted"
c,q,r=fixture("NextSeed",[])
a=call(c,r,"decide","A",{"t":"T"},{})
assert a["outcome"]=="accepted"
next1=c.next_record(q,a)
next2={**next1,"seed":{**next1["seed"],"q":"different"}}
assert not c.broken(next2) and canon(rows_from_raw(c,next1))==canon(rows_from_raw(c,next2))
c,q,r=fixture("NeitherFirst",[c_cell({},["M"],{"x":"X","y":"Y"})])
initial=Engine(c.protocol).initial_record({"t":"T"})
assert all(not Engine(c.protocol).enabled(initial,role.name) for role in c.protocol.roles)
assert canon(c.from_slots(r))==canon(q)
print("All nine proposed candidate situations checked; Left/Right accept equal shared value and report a different one.")
print("NameOnly: the same bare data row, cells A vs B, with duplicate vs accepted on submitting A.")
print("NextSeed: two valid headers if fixed-seed condition is dropped; the named slots are identical.")
print("NeitherFirst: initial menus empty; all 12 nonempty valid cases in that family are unreachable from the start.")

c=Cells(protos["JsonRound"])
e=Engine(c.protocol)
initial=e.initial_record({"t":"T"})
r=initial
for v in (True,1):
    a=call(c,r,"decide","Start",{"t":"T"},{"r":v})
    assert a["outcome"]=="accepted",a
    r=e.apply(r,a)
assert not same_value(True,1)
wrong=c.from_slots(r)
assert c.broken(wrong)==["REC-22"] and len(wrong["cells"])==1
correct=make_form(c,[c_cell({"r":True},["Start"]),c_cell({"r":1},["Start"])])
assert canon(rows_from_raw(c,correct))==canon(list(reversed(r["slots"])))
print("JsonRound: native engine accepted r=true and r=1. Experimental Cells.from_slots grouped both names in one cell and broke REC-22. The written rule puts them in separate cells.")
misplaced=make_form(c,[c_cell({"r":1},[],{"p":"P"}),c_cell({"r":True},["Report"])])
assert c.broken(misplaced)==[]
assert c.slots(misplaced)[0]["out"]=={"p":"P"}
try:
    rows_from_raw(c,misplaced)
except KeyError:
    pass
else:
    raise AssertionError("the slot at true has no value there")
print("JsonRound: placing Report at r=true and its only p at r=1 breaks C-20 and C-21. The scratch validator reports no broken rule and reads P across the two keys.")
# A slot-order change can reorder complete templates of one and the same schema.
r = initial
for v in (2, 1):
    a = call(c, r, "decide", "Start", {"t":"T"}, {"r":v})
    assert a["outcome"] == "accepted"
    r = e.apply(r, a)
read = identity(r, rows_from_raw(c, c.from_slots(r)))
def offer_order(record):
    return [t["keys"]["r"] for t in e.enabled(record, "b") if t["message"] == "Report"]
assert offer_order(r) == [2, 1] and offer_order(read) == [1, 2]
print("ORD-5: Report templates offered at r=2,1 in arrival order and r=1,2 in cell order.")
print("Totals",dict(sorted(count.items())))
print("All stated checks passed; the expected scratch-code discrepancy was observed.")
