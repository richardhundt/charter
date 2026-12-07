"""Pinned-engine controls for claims 1-4 and 7. 25 seconds and 3,000 slot sets per graph."""
from collections import defaultdict, deque
import json
from pathlib import Path
import signal

from charter.ail import Charters
from charter.engine import Engine
from trees import moves

HERE = Path(__file__).parent
SOURCE = """protocol ReadShape {
 roles { a: Agent; b: Agent; }
 bindings { t: String @key @external; r: String @key; p: String; }
 messages {
  a -> b.Echo { in t; } a -> b.Round { in t; out r; }
  a -> b.Write { in t; in r; out p; } b -> a.Read { in t; in r; in p; }
 }
}"""

def controls():
    p, = Charters().compile(SOURCE).values()
    e = Engine(p)
    first = e.initial_record({"t":"I"})
    other = e.initial_record({"t":"J"})
    def query(s,name,keys,out):
        return e.decide(s,dict(protocol=s['protocol'],message=name,keys=keys,out=out))
    assert query(first,'Echo',{'t':'I'}, {})['outcome']=='accepted'
    assert query(other,'Echo',{'t':'I'}, {})['outcome']=='refused'
    def run(t, rs, ps):
        s = e.initial_record({'t':t})
        for r,payload in zip(rs,ps):
            for name,keys,out in [('Round',{'t':t},{'r':r}),('Write',{'t':t,'r':r},{'p':payload}),('Read',{'t':t,'r':r},{})]:
                answer=query(s,name,keys,out)
                assert answer['outcome']=='accepted'
                if name=='Read':
                    assert answer['in']=={'p':payload}
                s=e.apply(s,answer)
        assert e.done(s)
        return s
    s = run('I',['Z','A'],['same','same'])
    t = run('J',['M','Q'],['first','second'])
    names = [x['keys']['r'] for x in e.enabled(s,'b') if x['message']=='Read']
    swapped = [x['keys']['r'] for x in e.enabled(t,'b') if x['message']=='Read']
    assert names==['Z','A'] and swapped==['M','Q']
    assert query(s,'Write',{'t':'I','r':'Z'},{'p':'same'})['outcome']=='duplicate'
    assert query(s,'Write',{'t':'I','r':'Z'},{'p':'changed'})['outcome']=='refused'
    a=query(first,'Round',{'t':'I'},{'r':'fresh1'})
    b=query(first,'Round',{'t':'I'},{'r':'fresh2'})
    assert a['outcome']==b['outcome']=='accepted' and a!=b
    print('ReadShape: missing seed key, template order, payload collapse, duplicate/refused, and fresh-key output controls passed.')

def compare(name,width):
    proto, = Charters().compile((HERE / (name+'.charter')).read_text()).values()
    e = Engine(proto)
    first = e.initial_record({'id':'I'})
    def key(rec):
        return tuple(sorted(json.dumps(row,sort_keys=True) for row in rec['slots']))
    palette={p.name:[p.name] for p in proto.parameters}
    palette['r'] = [str(i) for i in range(width)]
    todo=deque([first])
    counts={key(first):0}
    good=set()
    parents=defaultdict(set)
    while todo:
        rec=todo.popleft()
        start=key(rec)
        if e.done(rec):
            good.add(start)
        for nxt in moves(e,rec,palette):
            node=key(nxt)
            parents[node].add(start)
            if node not in counts:
                counts[node]=len({s['keys']['r'] for s in nxt['slots'] if 'r' in s['keys']})
                assert len(counts)<=3000
                todo.append(nxt)
    todo=deque(good)
    while todo:
        for prior in parents[todo.popleft()]:
            if prior not in good:
                good.add(prior)
                todo.append(prior)
    answers={a:all(node in good for node,n in counts.items() if n<=a) for a in range(1,width+1)}
    expected={a:(a<2 if name=='TwoTeachers' else a<width) for a in answers}
    assert answers==expected,(name,width,answers,expected)
    print(name, 'search width',width,'reachable slot sets',len(counts),'T by report width',answers)

if __name__=='__main__':
    signal.alarm(25)
    controls()
    for name in ('TwoTeachers','TwoLessons'):
        for b in (1,2,3):
            compare(name,b)
