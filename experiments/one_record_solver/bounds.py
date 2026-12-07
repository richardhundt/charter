"""Decide the two-width test on I/II masks; optional real-engine check of every edge/done.
Run with the pinned root argument. Each graph <= 20,000 sets, each execution <= 55 seconds.
Times are elapsed for this script, including preparation and optional cross-checks.
"""
from collections import Counter
from pathlib import Path
from time import perf_counter
import argparse
import runpy
import signal
from charter.ail import Charters
from charter.engine import Engine
from charter.verifier.constraints.autonomy import disturbance
from charter.verifier.constraints.machine import Machine
from charter.verifier.constraints.sets import Sets, Budget
from charter.verifier.synthetic import domain_size, synthetic_value
from corpus import shape

HERE=Path(__file__).parent

def evaluate(p, check=False, integer_check=False):
    start=perf_counter()
    engine=Engine(p)
    rules=engine.rules
    kind,r=shape(rules)
    assert kind=='II'
    local=[s for s in rules.messages.values() if r in s.carried_keys]
    pairs={(param,s.receiver) for s in local for param in s.read+s.taken if param not in rules.external and
           (param in rules.entry or (param in rules.home and set(rules.home[param])<=rules.entry))}
    D=len(pairs)
    # The integer fixtures have a finite normalized domain. Both are certified
    # autonomous, so (1,1) is exact; optional larger runs are comparisons only.
    dtype=rules.types[r]
    scalar=getattr(dtype,'name',None)
    assert getattr(dtype,'values',None) is not None or scalar in ('String','Boolean','Integer'),dtype
    n=(2**54-1) if scalar=='Integer' else domain_size(dtype)
    autonomous=disturbance(p,r) is None
    if scalar=='Integer':
        assert autonomous
        a,b=(1+D,1+2*D) if integer_check else (1,1)
        ground='bounded comparison' if integer_check else 'finite autonomy'
    else:
        a=n if n is not None else 1+D
        b=n if n is not None else 1+2*D
        ground='exhausted' if n is not None else 'infinite cutoff'
    m=Machine(p,r,b)
    sets=Sets(m,cut=False,budget=Budget(20000))
    occupied=[m.copy(j) for j in range(b)]
    nks=[slot.outs-m.keys for slot in m.slots]
    take=[sum(1<<j for j,s in enumerate(m.slots) if s.position==slot.position and nks[i]&nks[j])
          for i,slot in enumerate(m.slots)]
    producers={q:sum(1<<j for j,names in enumerate(nks) if q in names)
               for q in set(rules.required)-rules.external}
    task_needs=[v for q,v in producers.items() if r not in rules.home[q]]
    local_needs=[v for q,v in producers.items() if r in rules.home[q]]
    txs=[]
    labels=[synthetic_value(rules.types[r],r,j) for j in range(b)]
    assert len(set(labels))==b
    for slot in m.slots:
        s=rules.messages[slot.message.name]
        fields={f: (labels[slot.copy] if f==r else synthetic_value(m.types[f],f,0)) for f in s.carried_keys+s.produced}
        txs.append(dict(protocol=rules.hash,message=s.name,keys={k:fields[k] for k in s.taken},out={k:fields[k] for k in s.supplied}))
    reached={0}
    raw={0:engine.initial_record(m.initial)} if check else {}
    stack=[0]
    successors={}
    done_width={}
    widths={}
    all_queries=0
    while stack:
        c=stack.pop()
        used=[axis for axis in occupied if axis&c]
        width=widths[c]=len(used)
        done=bool(used) and all(c&prod for prod in task_needs) and all(c&axis&prod for axis in used for prod in local_needs)
        if done:
            done_width[c]=width
        if check:
            assert done==engine.done(raw[c]) and done==sets.done(c),(p.name,c)
        legal={i for i,immediate in sets.choices(c) if immediate and not take[i]&c}
        if check:
            for i,x in enumerate(txs):
                reply=engine.decide(raw[c],x)
                assert (reply['outcome']=='accepted')==(i in legal),(p.name,c,i,reply)
                all_queries+=1
        children=set()
        for i in legal:
            nxt=c|1<<i
            canonical=sets.renamed(nxt,0)
            children.add(canonical)
            if canonical not in reached:
                reached.add(canonical)
                assert len(reached)<=20000,(p.name,len(reached))
                stack.append(canonical)
                if check:
                    x=txs[i]
                    after=engine.apply(raw[c],engine.decide(raw[c],x))
                    order=sorted(range(b),key=lambda j:m.profile(nxt,j),reverse=True)
                    rename={labels[old]:labels[new] for new,old in enumerate(order)}
                    rows=[{**row,'keys':{**row['keys'],r:rename[row['keys'][r]]}} if r in row['keys'] else row for row in after['slots']]
                    raw[canonical]={**after,'slots':rows}
        successors[c]=children
    best={}
    for c in sorted(reached,key=int.bit_count,reverse=True):
        best[c]=min([done_width.get(c,b+1),*(best[v] for v in successors[c])])
    failed=[c for c in reached if widths[c]<=a and best[c]>min(b,max(1,widths[c])+D)]
    return dict(name=p.name,basis=ground,D=D,report=a,search=b,orbits=len(reached),queries=all_queries,
                completes=not failed,autonomy=autonomous,seconds=round(perf_counter()-start,3))

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('pinned_root',type=Path)
    ap.add_argument('--engine',action='store_true')
    ap.add_argument('--integer-comparison',action='store_true')
    ap.add_argument('--only')
    opts=ap.parse_args()
    suite=runpy.run_path(str(opts.pinned_root/'tests/verdict/test_section_8_safety.py'))
    fixtures=[(name,p) for name,p in suite['PROTOCOLS'] if shape(Engine(p).rules)[0]=='II']
    extras=[(p.stem,next(iter(Charters().compile(p.read_text()).values()))) for p in
            [HERE/'FiniteLessons.charter',HERE/'TwoLessons.charter',HERE/'TwoTeachers.charter']]
    for batch in (fixtures,extras):
        rows=[evaluate(p,opts.engine,opts.integer_comparison) for name,p in batch if not opts.only or opts.only==p.name]
        for row in rows: print(row,flush=True)
        if rows:
            print('total',len(rows),sum(x['orbits'] for x in rows),sum(x['queries'] for x in rows),round(sum(x['seconds'] for x in rows),3),flush=True)

if __name__=='__main__':
    signal.alarm(55)
    main()
