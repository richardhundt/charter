"""Run at 2d1e85c with src on PYTHONPATH. Scratch policies only.
No library patch. Five seconds, at most 32 sets per graph and 32 slots per run.
"""
import signal
from collections import deque
from charter.ail import Charters
from charter.engine import Engine
from charter.verifier.constraints.machine import Machine
from charter.verifier.constraints.sets import Sets, Budget

SEEN = """protocol SeenTrap {
 roles { a: Agent; b: Agent; }
 bindings { t: "T" @key @external; p: "P" @nilable; z: "Z" @nilable; g: "G"; }
 messages {
   a -> b.A  { in t; nil p; out z; }
   a -> b.B  { in t; out p; }
   a -> b.R1 { in t; nil p; out g; }
   a -> b.R2 { in t; nil z; out g; }
 }
}"""

ORDER = """protocol DelayedWitness {
 roles { a: Agent; b: Agent; }
 bindings { t: "T" @key @external; p: "P" @nilable; q: "Q"; }
 messages {
   a -> b.A { in t; out p; }
   b -> a.B { in t; nil p; out q; }
 }
}"""

OUTS = dict(p="P",z="Z",g="G",q="Q")

def setup(src):
    proto, = Charters().compile(src).values()
    machine = Machine(proto,None,1)
    return Engine(proto), Sets(machine,cut=False,budget=Budget(1000))

def begins(engine):
    return engine.initial_record({'t':'T'})

def ask(engine, state, name):
    schema = engine.rules.messages[name]
    return engine.decide(state,dict(protocol=state['protocol'],message=name,keys={'t':'T'},
                                    out={p:OUTS[p] for p in schema.produced}))

def accept(engine,state,*sequence):
    for name in sequence:
        result=ask(engine,state,name)
        assert result['outcome']=='accepted', (name,result)
        state=engine.apply(state,result)
        assert len(state['slots'])<=32
    return state

def engine_graph(engine, name_bit):
    first=begins(engine)
    states={0:first}
    q=deque([0])
    terminal=set()
    while q:
        key=q.popleft()
        state=states[key]
        accepted=False
        for name,bit in name_bit.items():
            result=ask(engine,state,name)
            if result['outcome']!='accepted':
                continue
            accepted=True
            nxt = key|bit
            if nxt not in states:
                states[nxt]=engine.apply(state,result)
                assert len(states)<=32
                q.append(nxt)
        if not accepted:
            terminal.add(key)
    return set(states),{key for key in terminal if not engine.done(states[key])}

def sync_sets(sets, early):
    # Copy of the flat DFS control flow in Sets.walk, using its real choices
    # function. Early means its current seen-before-admission order with
    # the late-order branch removed. Late marks after testing immediate.
    seen={0}
    held={0}
    stack=[0]
    while stack:
        state=stack.pop()
        for i,immediate in sets.choices(state):
            target=state|1<<i
            if target in seen:
                continue
            if early:
                seen.add(target)
            if not immediate:
                continue
            seen.add(target)
            held.add(target)
            assert len(seen)<=32
            stack.append(target)
    return held,{s for s in held if not sets.done(s) and not any(ok for _,ok in sets.choices(s))}

def main():
    signal.alarm(5)
    engine, sets=setup(SEEN)
    bits={slot.message.name:1<<i for i,slot in enumerate(sets.machine.slots)}
    ab=bits['A']|bits['B']
    actual,failed=engine_graph(engine,bits)
    wrong,missed=sync_sets(sets,True)
    right,terminal=sync_sets(sets,False)
    assert (actual,failed)==(right,terminal) and failed=={ab}
    assert wrong<=actual and ab not in wrong and not missed
    witness=accept(engine,begins(engine),'A','B')
    assert not engine.done(witness)
    assert all(ask(engine,witness,name)['outcome']!='accepted' for name in bits)
    print(f'SeenTrap: engine and immediate-first walk {len(actual)} reached, sole failing terminal A+B; '
          f'seen-first walk {len(wrong)} reached, no failing terminal.')

    engine,sets=setup(ORDER)
    names=[s.message.name for s in sets.machine.slots]
    events=sets.order((1<<len(names))-1)
    line=[names[k//2] for k in events if k%2==0]
    assert line==['A','B'] and events!=[0,1,2,3], events
    legal=accept(engine,begins(engine),'B','A')
    assert engine.done(legal)
    blocked=ask(engine,accept(engine,begins(engine),'A'),'B')
    assert blocked['outcome']=='refused'
    print(f'DelayedWitness: Sets.order {events} schedules sends {line}; immediate B,A accepted, immediate A,B gives {blocked}.')

if __name__=='__main__':
    main()
