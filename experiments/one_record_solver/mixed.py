"""A safe shape II declaration the pinned LoST shape gate leaves uncovered."""
import signal
from charter.ail import Charters
from charter.engine import Engine
from charter.verifier.constraints.machine import Machine, coverage, Uncovered
from charter.verifier.constraints.sets import Sets, Budget

CHARTER = """protocol MixedEntry {
 roles { a: Agent; b: Agent; }
 bindings { i: "I" @key; j: "J" @key; r: "R" @key; }
 messages {
   a -> b.Open  { out i; out j; }
   a -> b.Mixed { in i; out j; }
   a -> b.Start { in i; in j; out r; }
 }
}"""
def main():
    signal.alarm(5)
    p,=Charters().compile(CHARTER).values()
    assert coverage(p) == Uncovered.KEY_SHAPE
    e=Engine(p)
    assert e.rules.entry=={'i','j'}
    m=Machine(p,'r',1)
    sets=Sets(m,cut=False,budget=Budget(30))
    records={0:e.initial_record({})}
    q=[0]
    values={'i':'I','j':'J','r':'R'}
    while q:
        s=q.pop()
        choices={i for i,instant in sets.choices(s) if instant}
        accepted=set()
        for i,slot in enumerate(m.slots):
            schema=e.rules.messages[slot.message.name]
            payload=dict(protocol=records[s]['protocol'],message=schema.name,
                         keys={k:values[k] for k in schema.taken},out={k:values[k] for k in schema.supplied})
            result=e.decide(records[s],payload)
            if result['outcome']!='accepted':
                continue
            accepted.add(i)
            nxt=s|1<<i
            if nxt not in records:
                records[nxt]=e.apply(records[s],result)
                q.append(nxt)
                assert len(records)<=8
        assert choices==accepted
        assert sets.done(s)==e.done(records[s])
    assert len(records)==3
    print('MixedEntry: inherited coverage returns uncovered; direct shape-II machine agrees with the engine at all 3 reached cell sets.')
if __name__=='__main__':
    main()
