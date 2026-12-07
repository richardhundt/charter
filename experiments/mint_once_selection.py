"""Section 5 witnesses. No repository changes. Ten-second alarm, 600-state cap."""
from collections import deque
from itertools import product
import json
import signal

from charter.ail import Charters
from charter.engine import Engine

TWO = """protocol TwoCandidates {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings {
    id: "I" @key; r: "0" | "1" @key; quote: "low" | "high";
    veto: "V" @nilable; go: "G"; chosen: "P" @nilable;
  }
  messages {
    a -> c.Open  { out id; }
    a -> c.Round { in id; out r; out quote; }
    a -> b.Veto  { in id; in r; in quote; out veto; }
    b -> a.Ready { in id; out go; }
    a -> c.Pick  { in id; in r; in quote; in go; nil veto; out chosen; }
  }
}"""
INFINITE = TWO.replace('protocol TwoCandidates', 'protocol MoreCandidates').replace(
    'r: "0" | "1" @key', 'r: String @key')
CHOSEN = """protocol ChosenRound {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; r: String @key; pick: String @key; result: String; }
  messages {
    a -> b.Open  { out id; }
    a -> b.Whole { out id; out pick; }
    a -> b.Round { in id; out r; }
    b -> a.Pick  { in id; in r; out pick; }
    a -> b.Close { in id; in pick; out result; }
  }
}"""


def setup(source):
    p, = Charters().compile(source).values()
    e = Engine(p)
    return e, e.initial_record({})


def request(s, name, keys, out):
    return dict(protocol=s['protocol'], message=name, keys=keys, out=out)


def accept(e, s, x):
    assert len(s['slots']) < 12
    ans = e.decide(s, x)
    assert ans['outcome'] == 'accepted', (x, ans)
    return e.apply(s, ans), ans


def event(s, name, r=None, quote=None):
    keys = {'id': 'I'}
    if name == 'Open':
        return request(s, name, {}, keys)
    if name == 'Round':
        return request(s, name, keys, {'r':r, 'quote':quote})
    if name == 'Ready':
        return request(s, name, keys, {'go':'G'})
    return request(s, name, {**keys, 'r':r}, {'veto':'V'} if name == 'Veto' else {'chosen':'P'})


def finite():
    e, initial = setup(TWO)
    assert e.rules.entry == {'id'}
    s = initial
    for x in (event(s,'Open'), event(s,'Round','0','low'), event(s,'Round','1','high')):
        s, _ = accept(e,s,x)
    for r, other, quote in [('0','1','low'), ('1','0','high')]:
        branch = s
        assert all(e.decide(branch,event(branch,'Pick',j))['outcome'] == 'refused' for j in ('0','1'))
        for x in (event(s,'Veto',other), event(s,'Ready'), event(s,'Pick',r)):
            branch, answer = accept(e,branch,x)
        assert answer['in'] == {'quote':quote, 'go':'G'}
        assert e.decide(branch,event(s,'Pick',other))['outcome'] == 'refused'
    # Exhaust all declared values and all reachable slot sets; every branch is also covered by the hand proof.
    txs = [event(s,'Open'),event(s,'Ready')]
    txs += [event(s,'Round',r,q) for r,q in product(('0','1'), ('low','high'))]
    txs += [event(s,m,r) for m,r in product(('Veto','Pick'), ('0','1'))]
    def sig(rec):
        return tuple(sorted(json.dumps(slot,sort_keys=True) for slot in rec['slots']))
    todo, seen = deque([initial]), {sig(initial)}
    picked = set()
    while todo:
        rec = todo.popleft()
        rows = [slot for slot in rec['slots'] if slot['message'] == 'Pick']
        assert len(rows) <= 1
        if rows:
            picked.add(rows[0]['keys']['r'])
        for x in txs:
            ans = e.decide(rec,x)
            if ans['outcome'] == 'accepted':
                extended = e.apply(rec,ans)
                key = sig(extended)
                if key not in seen:
                    seen.add(key)
                    assert len(seen) <= 600
                    todo.append(extended)
    assert picked == {'0','1'}
    print(f'TwoCandidates: {len(seen)} reachable slot sets; either existing round may be chosen after the common prefix, at most one Pick.')


def clone():
    e, s = setup(INFINITE)
    word = [event(s,'Open'),event(s,'Round','0','low'),event(s,'Round','1','high'),
            event(s,'Veto','0'),event(s,'Ready'),event(s,'Pick','1')]
    for x in word:
        s, _ = accept(e,s,x)
        for member in ('keys','out'):
            if x[member].get('r') == '1':
                other = {**x,member:{**x[member],'r':'2'}}
                s, _ = accept(e,s,other)
    assert [slot['keys']['r'] for slot in s['slots'] if slot['message']=='Pick'] == ['1','2']
    print('MoreCandidates: copying r=1 to unused r=2 gives two legal Pick sends, even with a task-level gate.')


def chosen():
    e, s = setup(CHOSEN)
    i = {'id':'I'}
    p = {'pick':'P'}
    for x in (request(s,'Open',{},i), request(s,'Round',i,{'r':'1'}),request(s,'Round',i,{'r':'2'}),
              request(s,'Pick',{**i,'r':'2'},p)):
        s, _ = accept(e,s,x)
    retry = request(s,'Pick',{**i,'r':'1'},p)
    assert e.decide(s,retry) == {'outcome':'refused','reasons':[{'parameter':'pick','reason':'already minted'}]}
    close = request(s,'Close',{**i,**p},{'result':'R'})
    s, _ = accept(e,s,close)
    assert e.done(s)
    assert e.decide(s,retry) == {'outcome':'refused','reasons':[{'parameter':'pick','reason':'already known'}]}
    assert e.decide(s,close)['outcome'] == 'duplicate'
    assert e.decide(s,{**close,'out':{'result':'other'}})['outcome'] == 'refused'
    print('ChosenRound: a different r is already minted before Close and already known after Close; both rounds are done.')


if __name__ == '__main__':
    signal.alarm(10)
    finite()
    clone()
    chosen()
