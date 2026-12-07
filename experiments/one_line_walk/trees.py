"""Directed engine replays and small fixed-palette graphs. 15-second alarm,
2,000 reached slot sets per walk and 64 accepted slots per directed trace.
Use the checkout's Python with its src on PYTHONPATH. No verifier calls."""
import json
import signal
from collections import defaultdict, deque
from itertools import product

from charter.ail import Charters
from charter.engine import Engine

LESSONS = """protocol FiniteLessons {
 roles { a: Agent; b: Agent; c: Agent; d: Agent; }
 bindings { t: "I" @external @key; r: "0" | "1" | "2" | "3" | "4" @key;
            p1: "P"; p2: "P"; x1: "X" @nilable; x2: "X" @nilable; q: "Q"; }
 messages {
  a -> b.P1 { in t; out p1; } a -> b.P2 { in t; out p2; }
  a -> b.Round { in t; out r; }
  a -> c.Tell1 { in t; in r; in p1; nil x2; out x1; }
  a -> c.Tell2 { in t; in r; in p2; nil x1; out x2; }
  c -> d.T { in t; in p1; in p2; out q; }
 }
}"""
TREE = """protocol NestedLessons {
 roles { a: Agent; b: Agent; c: Agent; d: Agent; }
 bindings { t: "I" @external @key; r: String @key; s: String @key;
            p1: "P"; p2: "P"; x1: "X" @nilable; x2: "X" @nilable; q: "Q"; }
 messages {
  a -> b.Round { in t; out r; }
  a -> b.P1 { in t; in r; out p1; } a -> b.P2 { in t; in r; out p2; }
  a -> b.Child { in t; in r; out s; }
  a -> c.Tell1 { in t; in r; in s; in p1; nil x2; out x1; }
  a -> c.Tell2 { in t; in r; in s; in p2; nil x1; out x2; }
  c -> d.T { in t; in r; in p1; in p2; out q; }
 }
}"""
HELD = """protocol GuardedBridge {
 roles { a: Agent; b: Agent; }
 bindings { t: "I" @external @key; r: String @key; k: "K" @key; h: "H" @nilable; }
 messages {
  a -> b.H { out k; out h; }
  a -> b.Start { in t; out r; }
  a -> b.Stamp { in t; in r; out k; }
  a -> b.Bridge { in t; in k; in h; }
 }
}"""
REUSE = """protocol ReusedChild {
 roles { a: Agent; b: Agent; c: Agent; }
 bindings { t: "I" @external @key; r: String @key; s: String @key; q: "Q"; }
 messages {
  a -> b.R { in t; out r; }
  a -> b.M { in t; in r; out s; }
  b -> c.Tag { in t; in s; out q; }
 }
}"""

def engine(charter):
    p, = Charters().compile(charter).values()
    e = Engine(p)
    return e,e.initial_record({"t":"I"})

def send(e,rec,m,keys,out):
    assert len(rec['slots']) < 64
    result=e.decide(rec,dict(protocol=rec['protocol'],message=m,keys=keys,out=out))
    assert result['outcome']=='accepted',(m,result)
    return e.apply(rec,result)

def moves(e,rec,palette):
    for role in e.protocol.roles:
        for template in e.enabled(rec,role.name):
            supplied=template['supply']
            for vs in product(*(palette[k] for k in supplied)):
                x=e.fill(template,dict(zip(supplied,vs)))
                ans=e.decide(rec,x)
                if ans['outcome']=='accepted':
                    yield e.apply(rec,ans)

def walk(e,rec,palette):
    def sig(record):
        return tuple(sorted(json.dumps(s,sort_keys=True) for s in record['slots']))
    root=sig(rec)
    q=deque([rec])
    seen={root}
    done=set()
    rev=defaultdict(set)
    while q:
        rec=q.popleft()
        key=sig(rec)
        if e.done(rec):
            done.add(key)
        for after in moves(e,rec,palette):
            z=sig(after)
            rev[z].add(key)
            if z not in seen:
                seen.add(z)
                assert len(seen)<=2000
                q.append(after)
    q=deque(done)
    good=set(done)
    while q:
        for p in rev[q.popleft()]:
            if p not in good:
                good.add(p)
                q.append(p)
    return len(seen),len(done),len(good)

if __name__=='__main__':
    signal.alarm(15)
    t={'t':'I'}
    rq=t|{'r':'0'}
    p={'p1':['P'],'p2':['P'],'x1':['X'],'x2':['X'],'q':['Q'],'k':['K'],'h':['H']}
    e,z=engine(TREE)
    seen,done,good=walk(e,z,p|{'r':['0'],'s':['0']})
    assert good==done==0
    for name, keys, out in [('Round',t,{'r':'0'}),('P1',rq,{'p1':'P'}),('P2',rq,{'p2':'P'}),
                            ('Child',rq,{'s':'0'}),('Tell1',rq|{'s':'0'},{'x1':'X'}),
                            ('Child',rq,{'s':'1'}),('Tell2',rq|{'s':'1'},{'x2':'X'}),('T',rq,{'q':'Q'})]:
        z=send(e,z,name,keys,out)
    assert e.done(z)
    print('NestedLessons: one-by-one palette',seen,'slot sets, none done; two-child repair accepted.')

    e,z=engine(HELD)
    counts=[]
    for n in [1,2]:
        counts.append(walk(e,z,p|{'r':list(map(str,range(n))) }))
    assert counts[0][0]==counts[0][2] and counts[1][0]>counts[1][2]
    for name,keys,out in [('Start',t,{'r':'0'}),('Stamp',rq,{'k':'K'}),('Start',t,{'r':'1'})]:
        z=send(e,z,name,keys,out)
    assert not e.done(z) and {k['message'] for k in e.enabled(z,'a')}=={'Start'}
    print('GuardedBridge: (slot sets, done, can reach done) at 1 and 2:',counts)

    e,z=engine(LESSONS)
    for j in (1,2):
        z=send(e,z,'P'+str(j),t,{'p'+str(j):'P'})
    finite_palette=p|{'r':list('01234')}
    for i in '01234':
        z=send(e,z,'Round',t,{'r':i})
        k=t|{'r':i}
        if i=='4':
            repair=send(e,z,'Tell2',k,{'x2':'X'})
            repair=send(e,repair,'T',t,{'q':'Q'})
            assert e.done(repair)
        z=send(e,z,'Tell1',k,{'x1':'X'})
    assert not e.done(z) and not list(moves(e,z,finite_palette))
    print('FiniteLessons: 5 occupied, all Tell1, no accepted edge; other last lesson repairs.')

    e,z=engine(REUSE)
    for i in '01':
        z=send(e,z,'R',t,{'r':i})
    z=send(e,z,'M',rq,{'s':'S'})
    z=send(e,z,'Tag',t|{'s':'S'},{'q':'Q'})
    answers=[]
    for s in ('S','F'):
        after=send(e,z,'M',t|{'r':'1'},{'s':s})
        answers.append(e.done(after))
    assert answers==[True,False]
    print('ReusedChild: both mints accepted, done with used S, incomplete with fresh F.')
