"""Fixed-palette comparison at every engine-reached set in each selected protocol.
Use the 2d1e85c src on PYTHONPATH and pass the path to its repository root.
Each graph is capped at 12,000 sets and the process at 55 seconds.
"""
from collections import Counter
import argparse
import json
from pathlib import Path
import runpy
import signal

from charter.ail import Charters
from charter.engine import Engine
from charter.verifier.constraints.autonomy import disturbance
from charter.verifier.constraints.machine import Machine
from charter.verifier.constraints.sets import Budget, Sets
from charter.verifier.synthetic import domain_size, synthetic_value

HERE = Path(__file__).resolve().parent
MIXED = """protocol Mixed {
 roles { a: Agent; b: Agent; }
 bindings { i: String @key; j: String @key; r: String @key; }
 messages { a -> b.Open { out i; out j; } b -> a.MixedEntry { in i; out j; }
            a -> b.Start { in i; in j; out r; } }
}"""
SEEDED = """protocol Given {
 roles { a: Agent; b: Agent; }
 bindings { t: String @key @external; p: String? @external; q: String; }
 messages { a -> b.Use { in t; in p; out q; } }
}"""

def shape(rules):
    E = rules.entry
    keysets = [set(m.carried_keys) for m in rules.messages.values()]
    if all(k==rules.keys for k in keysets) and all(not(m.taken and m.minted) for m in rules.messages.values()):
        return "I",None
    extra = rules.keys-E
    if len(extra)==1 and all(E<=k for k in keysets) and all(not((set(m.carried_keys)&extra) and set(m.minted)&E) for m in rules.messages.values()):
        return "II",next(iter(extra))
    return None,None

def compare(protocol, limit, null_seed=False):
    e=Engine(protocol)
    rules=e.rules
    kind,inner=shape(rules)
    if kind is None:
        return None
    m=Machine(protocol,inner,limit if inner else 1)
    solver=Sets(m,cut=False,budget=Budget(12000))
    seed=m.initial if not null_seed else {**m.initial,'p':None}
    first=e.initial_record(seed)
    txs=[]
    requirements=[]
    for i,slot in enumerate(m.slots):
        keys={p:synthetic_value(m.types[p],p,slot.copy if p==inner else 0) for p in rules.keys if p in slot.ins|slot.outs}
        txs.append(dict(protocol=first['protocol'],message=slot.message.name,
                        keys={p:keys[p] for p in keys if p in slot.ins},
                        out={p:keys[p] if p in keys else synthetic_value(m.types[p],p,0) for p in slot.outs}))
        requirements.append(sum(1<<j for j,s in enumerate(m.slots) if s.position==slot.position and (s.outs&slot.outs)-m.keys))
    # Distinct rounds must denote distinct normalized values on these test inputs.
    if inner:
        vals=[json.dumps(synthetic_value(m.types[inner],inner,i),sort_keys=True) for i in range(limit)]
        assert len(set(vals))==limit
    reached={0:first}
    stack=[0]
    done=set()
    edges={}
    raw_extra=conflicts=queries=0
    while stack:
        c=stack.pop()
        r=reached[c]
        if e.done(r): done.add(c)
        assert solver.done(c)==(c in done),(protocol.name,c)
        immediate={i for i,im in solver.choices(c) if im}
        edges[c]=[]
        for i,tx in enumerate(txs):
            result=e.decide(r,tx)
            tag=result['outcome']
            queries+=1
            if tag=='conflict': conflicts+=1
            assert (tag=='accepted') == (i in immediate and not requirements[i]&c),(protocol.name,c,i,result)
            if i in immediate and tag!='accepted':
                assert tag=='conflict'
                raw_extra+=1
            if tag=='accepted':
                d=c|1<<i
                edges[c].append(d)
                if d not in reached:
                    assert len(reached)<12000
                    reached[d]=e.apply(r,result)
                    stack.append(d)
    good=set(done)
    for c in sorted(reached,key=int.bit_count,reverse=True):
        if any(d in good for d in edges[c]): good.add(c)
    cert= (disturbance(protocol,inner) is None) if inner else None
    return dict(shape=kind,width=limit if inner else 0,states=len(reached),queries=queries,
                accepted=sum(map(len,edges.values())),done=len(done),good=len(good),
                conflicts=conflicts,extra=raw_extra,cert=cert)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('pinned_root',type=Path)
    args=parser.parse_args()
    suite=runpy.run_path(str(args.pinned_root/'tests/verdict/test_section_8_safety.py'))
    rows=[]
    skipped=[]
    for name,p in suite['PROTOCOLS']:
        e=Engine(p)
        form,key=shape(e.rules)
        if not form:
            skipped.append(name)
            continue
        n=domain_size(e.rules.types[key]) if key else 1
        L=min(2,n) if n is not None else 2
        row=compare(p,L)
        rows.append(dict(protocol=name,**row))
    print('repository',len(rows),'of',len(suite['PROTOCOLS']),Counter(r['shape'] for r in rows),
          {k:sum(r[k] for r in rows) for k in ('states','queries','accepted','extra')})
    print('out of shape',skipped)
    print('extra raw choices',[(r['protocol'],r['extra']) for r in rows if r['extra']])
    print('shape II certs',sum(r['cert'] is True for r in rows),'of',sum(r['shape']=='II' for r in rows))
    controls = ('BothNeeded','EitherOpens','FiniteLessons','NothingToSend','PingPong','RetryCross','TwoLessons','TwoTeachers')
    for path in (HERE/(name+'.charter') for name in controls):
        p,=Charters().compile(path.read_text()).values()
        r=compare(p,2)
        print(path.stem,r)
    for chart in (MIXED,SEEDED):
        p,=Charters().compile(chart).values()
        print(p.name,compare(p,2,null_seed=chart==SEEDED))
    return rows

if __name__=='__main__':
    signal.alarm(55)
    main()
