"""Check that atomically blocking both endpoint events can strictly improve the certificate.
No patched code. Fifteen seconds, 3,000 slot sets per fixed-width walk.
"""
import signal
from collections import deque

from charter.ail import Charters
from charter.engine import Engine
from charter.verifier.constraints.autonomy import disturbance
from charter.verifier.constraints.machine import Machine

CHARTER = """protocol PairedLesson {
 roles { a: Agent; b: Agent; x: Agent; }
 bindings { t: String @external @key; r: String @key; p: String; q: String @nilable;
            z: String @nilable; result: String; }
 messages {
    a -> b.Source { in t; out p; out q; }
    a -> b.Round  { in t; out r; }
    a -> x.Flag   { in t; in r; in q; out z; }
    a -> x.Lesson { in t; in r; in z; in p; }
    x -> b.Use    { in t; in p; nil q; out result; }
 }
}"""

def paired(machine):
    n = len(machine.slots)
    task_mask = sum(3 << (2*i) for i,s in enumerate(machine.slots) if not s.position)
    for i,d in enumerate(machine.slots):
        if d.position or d.outs & machine.keys or machine.impossible >> i & 1:
            continue
        for p in d.ins | d.outs | d.nils:
            if p in machine.initial:
                continue
            recv = 0
            task_p = 0
            for j,s in enumerate(machine.slots):
                if s.position and d.message.sender == s.message.receiver and p in s.ins:
                    recv |= 2 << (2*j)
                if not s.position and p in s.ins | s.outs:
                    if d.message.sender == s.message.sender: task_p |= 1 << (2*j)
                    if d.message.sender == s.message.receiver: task_p |= 2 << (2*j)
            if not recv:
                continue
            teacher_side = (1 << (2*n))-1 if p in d.ins else task_mask
            blocked = 3 << (2*i) | task_p | machine.forbid[i] & teacher_side
            reached = 0
            while True:
                prev = reached
                for j in range(n):
                    both = 3 << (2*j)
                    if not both & blocked and not (machine.impossible >> j & 1) and all(t & reached for t in machine.need[j]):
                        reached |= both
                if prev == reached:
                    break
            if recv & reached and all(t & reached & teacher_side for t in machine.need[i]):
                return (d.message.name,p)
    return None

def run():
    p, = Charters().compile(CHARTER).values()
    old = disturbance(p,'r')
    assert (old.message,old.parameter)==('Use','p'), old
    assert paired(Machine(p,'r',1)) is None
    print('PairedLesson: inherited closure inconclusive on (Use,p); paired observation closure certifies.')
    e=Engine(p)
    base=e.initial_record({'t':'T'})
    def sig(rec):
        return frozenset((s['message'],s['keys'].get('r')) for s in rec['slots'])
    def put(rec, name, r=None):
        sch=e.rules.messages[name]
        vals={'t':'T','r':r,'z':'Z','q':'Q','p':'P','result':'R'}
        tx=dict(protocol=rec['protocol'],message=name,keys={k:vals[k] for k in sch.taken},out={k:vals[k] for k in sch.supplied})
        return e.decide(rec,tx)
    rec=base
    for m,r in [('Source',None),('Round','0'),('Flag','0'),('Lesson','0')]:
        ans=put(rec,m,r)
        assert ans['outcome']=='accepted',ans
        rec=e.apply(rec,ans)
    assert put(rec,'Use')['reasons']==[{'parameter':'q','reason':'must be unknown'}]
    for width in (1,2):
        todo=deque([base])
        seen={sig(base)}
        while todo:
            rec=todo.popleft()
            assert not e.done(rec)
            assert put(rec,'Use')['outcome']=='refused'
            for m in e.rules.messages:
                for r in (map(str,range(width)) if 'r' in e.rules.messages[m].carried_keys else [None]):
                    ans=put(rec,m,r)
                    if ans['outcome']=='accepted':
                        nxt=e.apply(rec,ans)
                        k=sig(nxt)
                        if k not in seen:
                            seen.add(k)
                            assert len(seen)<=3000
                            todo.append(nxt)
        print(f'PairedLesson width {width}: {len(seen)} reachable slot sets, none can Use, none done.')
if __name__=='__main__':
    signal.alarm(15)
    run()
