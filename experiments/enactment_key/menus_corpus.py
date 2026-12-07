"""Bounded differential check of the corrected template formula on private stores.

Run with the same PYTHONPATH as check.py and pass the pinned wire/protocols directory.
Nonexternal keys get up to two legal representatives; other fields get one.
"""
import json
import signal
import sys
from collections import deque
from itertools import product
from pathlib import Path
from draft_rules import Peer
from charter.ail import Charters
from charter.verifier.domain import distinct_values, domain
from charter.verifier.history import History, Instance, enabled_candidates

signal.signal(signal.SIGALRM, lambda *_: sys.exit("45-second limit"))
signal.alarm(45)
HERE = Path(__file__).parent
FILES = [HERE/"cases.charter", HERE/"way1_candidates.charter", *sorted(Path(sys.argv[1]).glob("*.charter"))]
BUDGET = 72
protocols = {}
for path in FILES:
    for p in Charters().compile(path.read_text()).values():
        protocols[p.content_hash] = p


def freeze(v):
    return json.dumps(v,sort_keys=True)


class Whole(Peer):
    def another_enactment(self, record, m, keys):
        return []


def rowmenus(p, e, full, role):
    h = History(tuple(Instance(s["message"],e.row(s)) for s in full["slots"]),full["seed"])
    out = set()
    for c in enabled_candidates(p,h,role):
        m=e.r.messages[c.message]
        out.add(freeze(dict(message=c.message,keys={k:c.inputs[k] for k in m.taken},
                            **{"in":{k:c.inputs[k] for k in m.read}}, supply=list(m.supplied))))
    return out


def walk(p):
    e=Peer(p)
    flat=Whole(p)
    entry=p.entry_keys()
    external={f.name for f in p.parameters if f.external}
    palette={}
    for f in p.parameters:
        size=domain(f.type,2).values
        n=2 if f.key and not f.external and (size is None or len(size)>1) else 1
        palette[f.name]=distinct_values(f.type,f.name,n)
    seed={k:palette[k][0] for k in external}
    zero=e.first(seed)
    roles=[x.name for x in p.roles]
    senders=[[] for _ in roles]
    for name,m in e.r.messages.items():
        fields=[*m.taken,*m.supplied]
        for vals in product(*(palette[k] for k in fields)):
            v=dict(zip(fields,vals))
            senders[roles.index(m.sender)].append((name,{k:v[k] for k in m.taken},
                                                  {k:v[k] for k in m.supplied},freeze([v[k] for k in entry])))
    initial=tuple(() for _ in roles)
    todo=deque([initial]); seen={initial}; slots={}
    closed=True
    count=queries=menus=multis=receipts=0
    while todo:
        state=todo.popleft()
        count+=1
        def extend(i, key):
            nonlocal closed
            successor=list(state)
            successor[i]=tuple(sorted((*state[i],key)))
            target=tuple(successor)
            if target not in seen:
                if len(seen)==BUDGET:
                    closed=False
                else:
                    seen.add(target); todo.append(target)
        allsent=set().union(*state)
        for i,role in enumerate(roles):
            full={"seed":seed,"slots":[slots[k] for k in state[i]]}
            parts={}
            for s in full["slots"]:
                tag=freeze([s["keys"][k] for k in entry])
                parts.setdefault(tag,e.first(seed))["slots"].append(s)
            if len(parts)>1:
                multis+=1
            if set(entry)&external:
                bucket=parts.get(freeze([seed[k] for k in entry]),zero)
                expected={freeze(t) for t in e.templates(bucket,role)}
            elif entry:
                expected={freeze(t) for t in e.templates(zero,role)}
                for rec in parts.values():
                    expected.update(freeze(t) for t in e.templates(rec,role))
            else:
                expected=set()
            assert rowmenus(p,e,full,role)==expected,(p.name,role,full,expected)
            menus+=1
            for name,keys,out,tag in senders[i]:
                actual=e.decide(parts.get(tag,zero),name,keys,out)
                assert actual==flat.decide(full,name,keys,out),(p.name,actual)
                queries+=1
                if actual["outcome"]=="accepted":
                    slot={k:actual[k] for k in ("message","keys","in","out")}
                    key=freeze(slot)
                    slots[key]=slot
                    assert key not in state[i]
                    extend(i,key)
            for key in sorted(allsent):
                s=slots[key]
                if e.r.messages[s["message"]].receiver!=role:
                    continue
                tag=freeze([s["keys"][k] for k in entry])
                actual=e.receive(parts.get(tag,zero),s)
                assert actual==flat.receive(full,s),(p.name,actual)
                receipts+=1
                if actual["outcome"]=="accepted":
                    extend(i,key)
    return (count,menus,multis,queries,receipts),closed


totals=[0]*5
num=closed=0
for p in sorted(protocols.values(),key=lambda x:x.name):
    entry=set(p.entry_keys())
    if any(entry-{f.name for f in m.parameters} for m in p.messages):
        continue
    counts,done=walk(p)
    totals=[a+b for a,b in zip(totals,counts)]
    num+=1; closed+=done
    print(p.name,*counts,"closed" if done else "capped")
print("protocols / finite walks closed",num,closed)
print("states / menus / multi-record menus / transactions / receipts",*totals)

