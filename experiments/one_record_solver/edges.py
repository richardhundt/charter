"""Two direct specification controls and the shipped empty-record judgement.
Fifteen seconds, 100 states for the inherited verdict, at most four slots in a trace.
"""
from pathlib import Path
import signal

from charter.ail import Charters
from charter.engine import Engine
from charter.verifier.verdict import verdict

PERSIST="""protocol MoreWork {
 roles { a: Agent; b: Agent; }
 bindings { t: String @key @external; r: String @key; q: String; stop: String @nilable; }
 messages {
   a -> b.Start  { in t; out r; }
   a -> b.Finish { in t; in r; nil stop; out q; }
   a -> b.Stop   { in t; out stop; }
 }
}"""

def main():
    signal.alarm(15)
    charter=Path(__file__).with_name('NothingToSend.charter').read_text()
    p,=Charters().compile(charter).values()
    e=Engine(p)
    first=e.initial_record({'id':'I'})
    assert not e.done(first)
    assert all(not e.enabled(first,role.name) for role in p.roles)
    shipped=verdict(p,max_states=100)['completes']
    assert shipped['verdict']=='proved'
    print('NothingToSend: sole, non-done first record; inherited verdict',shipped)
    p,=Charters().compile(PERSIST).values()
    e=Engine(p)
    s=e.initial_record({'t':'T'})
    for msg,r,expect in [('Start','0',False),('Finish','0',True),('Stop',None,True),('Start','1',False)]:
        values={'r':r,'t':'T','stop':'S','q':'Q'}
        m=e.rules.messages[msg]
        x=dict(protocol=s['protocol'],message=msg,keys={k:values[k] for k in m.taken},out={k:values[k] for k in m.supplied})
        result=e.decide(s,x)
        assert result['outcome']=='accepted', result
        s=e.apply(s,result)
        assert len(s['slots'])<=4 and e.done(s)==expect
    print('MoreWork: DON-1 false, true, true, false as rounds are opened and work is stopped.')

if __name__=='__main__':
    main()
