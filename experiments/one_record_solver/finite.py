"""Check rule (iii) and a finite Decimal round key on Charter 2d1e85c.

A directed engine run, bounded to 64 accepted slots and ten seconds.
"""
import signal

from charter.ail import Charters
from charter.engine import Engine
from charter.verifier.rounds import Way, rounds
from charter.verifier.synthetic import domain_size, synthetic_value

DECIMAL = """protocol DecimalLessons {
  roles { a: Agent; b: Agent; c: Agent; d: Agent; }
  bindings { t: String @key @external; r: Decimal(1, 0) @key;
    p1: String; p2: String; x1: String @nilable; x2: String @nilable; q: String; }
  messages {
    a -> b.P1 { in t; out p1; }
    a -> b.P2 { in t; out p2; }
    a -> b.Round { in t; out r; }
    a -> c.Tell1 { in t; in r; in p1; nil x2; out x1; }
    a -> c.Tell2 { in t; in r; in p2; nil x1; out x2; }
    c -> d.Result { in t; in p1; in p2; out q; }
  }
}"""

BEFORE_FIRST = """protocol BeforeFirst {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { t: String @key @external; r: String @key; p: String; q: String; }
  messages {
    a -> b.Supply { in t; out p; }
    b -> a.Start  { in t; in p; out r; }
    a -> c.Use    { in t; in p; out q; }
  }
}"""

def setup(charter):
    protocol, = Charters().compile(charter).values()
    e = Engine(protocol)
    return protocol,e,e.initial_record({"t":"T"})

def ask(engine,record,name,keys,out):
    return engine.decide(record,dict(protocol=record["protocol"],message=name,keys=keys,out=out))

def send(engine,record,name,keys,out):
    answer = ask(engine,record,name,keys,out)
    assert answer["outcome"] == "accepted",(name,answer)
    assert len(record["slots"]) < 64
    return engine.apply(record,answer)

def decimal():
    protocol,engine,record = setup(DECIMAL)
    t = {"t":"T"}
    dtype = next(p.type for p in protocol.parameters if p.name=="r")
    assert domain_size(dtype) is None
    assert synthetic_value(dtype,"r",0)==synthetic_value(dtype,"r",9)=="1"
    for j in (1,2):
        record=send(engine,record,"P"+str(j),t,{"p"+str(j):str(j)})
    for v in range(-9,10):
        r={"r":str(v)}
        record=send(engine,record,"Round",t,r)
        if v==9:
            good=send(engine,record,"Tell2",t|r,{"x2":"X"})
            good=send(engine,good,"Result",t,{"q":"Q"})
            assert engine.done(good)
        record=send(engine,record,"Tell1",t|r,{"x1":"X"})
    assert not engine.done(record)
    assert ask(engine,record,"Result",t,{"q":"Q"})["outcome"]=="refused"
    for v in range(-9,10):
        r={"r":str(v)}
        assert ask(engine,record,"Round",t,r)["outcome"]=="duplicate"
        assert ask(engine,record,"Tell2",t|r,{"x2":"X"})["outcome"]=="refused"
    print("DecimalLessons: 19 different normalized rounds accepted; no unused name left, last Tell1 sticks, alternative last Tell2 completes. Inherited domain_size=None and synthetic values 0 and 9 coincide.")

def before_first():
    protocol,engine,record = setup(BEFORE_FIRST)
    count,=rounds(protocol).keys
    assert count.count==0
    p,=[pair for pair in count.pairs if pair.value=="p"]
    assert p.role=="a" and p.way==Way.SENDS_EVERY_BINDING
    t={"t":"T"}
    assert ask(engine,record,"Start",t,{"r":"R"})["outcome"]=="refused"
    record=send(engine,record,"Supply",t,{"p":"P"})
    assert ask(engine,record,"Use",t,{"q":"Q"})["outcome"]=="accepted"
    record=send(engine,record,"Start",t,{"r":"R"})
    record=send(engine,record,"Use",t,{"q":"Q"})
    assert engine.done(record)
    print("BeforeFirst: (p,a) removed only by (iii); before any round, a's own Supply already lets a send Use. After one round completing Use is accepted.")

if __name__=="__main__":
    signal.alarm(10)
    before_first()
    decimal()
