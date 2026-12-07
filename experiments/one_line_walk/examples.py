"""Declaration counts and directed walks, limited to 12 seconds and 25 slots per walk."""
import signal
from pathlib import Path
from charter.ail import Charters
from charter.engine import Engine

HERE = Path(__file__).parent
COUNTS = {"TwoTeachers":2, "TwoLessons":2, "HeldEntryStamp":1, "ThreePicks":5,
          "SealTask":1, "NestedLessons":0, "GuardedBridge":0}
def engine(name):
    p, = Charters().compile((HERE/(name+'.charter')).read_text()).values()
    return Engine(p)

def counts(rules):
    rounds=[m for m in rules.messages.values() if set(m.carried_keys)-rules.entry]
    bits={(p,m.receiver) for m in rounds for p in m.read+m.taken
          if p not in rules.external and
          (p in rules.entry or (p in rules.home and set(rules.home[p]) <= rules.entry))}
    return len(bits),len(rounds)

def run(name, values, schedule, outcome=False):
    e=engine(name)
    s=e.initial_record({k:values[k] for k in e.rules.external})
    for action, r in schedule:
        schema=e.rules.messages[action]
        given=values|{'r':r}
        x=dict(protocol=s['protocol'],message=action,keys={k:given[k] for k in schema.taken},
               out={p:given.get(p,p) for p in schema.supplied})
        result=e.decide(s,x)
        assert result['outcome']=='accepted',(name,x,result)
        assert len(s['slots'])<25
        s=e.apply(s,result)
    assert e.done(s)==outcome
    return e,s

def offered(e,s):
    return {t['message'] for role in e.protocol.roles for t in e.enabled(s,role.name)}

if __name__=='__main__':
    signal.alarm(12)
    for name, expected in COUNTS.items():
        d,s=counts(engine(name).rules)
        assert d==expected,(name,expected,d)
        print(f'{name} D={d} S={s}')
    v=dict(id='I',k1='1',k2='2',k3='3',k4='4')
    schedule=[('Open',None)]+[('Round',i) for i in 'ABC']+[(f'P{j}',i) for j,i in enumerate('ABC',1)]
    e,s=run('ThreePicks',v,schedule)
    assert offered(e,s)=={'Round'}
    e,s=run('HeldEntryStamp',{'t':'T','k':'K'},[('Seed',None),('Start','0'),('Start','1'),('Stamp','0')])
    assert 'Stamp' not in offered(e,s)
    e,s=run('QuotesItemAtOpening',{'rfq':'I','order':'O'},[('Direct',None)])
    assert 'Ask' not in offered(e,s)
    e,s=run('RetryCross',{'t':'T'},[('Open',None),('Start','0'),('E','0')])
    assert all(t['message']!='Win' for role in e.protocol.roles for t in e.enabled(s,role.name))
    print('ThreePicks, HeldEntryStamp, QuotesItemAtOpening and RetryCross directed prefixes passed.')
