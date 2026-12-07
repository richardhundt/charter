"""Section 7: bounded executable witnesses for fixed and unrestricted entry values.

Run with the Python of the checkout (29 November 2026).  Alarm 10 seconds,
two direct traces of length at most six, 19 fixed-palette transaction probes.
No repository, runtime, or verdict files are changed.
"""
import signal
from itertools import product

from charter.ail import Charters
from charter.engine import Engine, InvalidRecord
from charter.verifier.history import History, Instance, insert, is_done, is_enabled
from charter.verifier.rounds import round_keys
from charter.verifier.verdict import forbidden_receipts
from charter.verifier.search import verdicts


RESCUE = """protocol EntryRescue {
  roles { a: Agent; b: Agent; c: Agent; d: Agent; }
  bindings { x: String @key; r: String @key; p: String @nilable; g: String; }
  messages {
    a -> b.Open { out x; }
    a -> b.Ticket { out r; }
    a -> b.Bad { in x; in r; out p; }
    a -> c.Good { in x; in r; nil p; }
    c -> d.Finish { in x; out g; }
  }
}"""

SEEDS = """protocol ExternalWhole {
  roles { a: Agent; b: Agent; }
  bindings { x: String @key @external; y: String @key @external; e: String @external; }
  messages { a -> b.Echo { in x; in y; } a -> b.Read { in x; in y; in e; } }
}"""


def compiled(text):
    p, = Charters().compile(text).values()
    return p


def tx(p, name, keys, out):
    return dict(protocol=p.content_hash, message=name, keys=keys, out=out)


def unrestricted_send(p, histories, event):
    m = next(m for m in p.messages if m.name == event.message)
    assert len(histories[m.sender].instances) < 7
    assert is_enabled(p, histories[m.sender], event)
    histories[m.sender] = insert(p, histories[m.sender], event)
    histories[m.receiver] = insert(p, histories[m.receiver], event)


def rescue():
    p = compiled(RESCUE)
    eng = Engine(p)
    record = eng.initial_record({})
    histories = {r.name: History() for r in p.roles}
    assert not round_keys(p)
    assert not forbidden_receipts(p)
    assert not eng.done(record) and not is_done(p, histories)
    prefix = [('Open', {}, {'x':'I'}), ('Ticket', {}, {'r':'J'}),
              ('Bad', {'x':'I', 'r':'J'}, {'p':'P'})]
    for m, keys, out in prefix:
        answer = eng.decide(record, tx(p, m, keys, out))
        assert answer['outcome'] == 'accepted', answer
        record = Engine.apply(record, answer)
        unrestricted_send(p, histories, Instance(m, keys | out))
    assert not is_done(p, histories) and not eng.done(record)
    # One representative of the established value and one different value
    # for each key. p gets the original value and one different value.
    probes = []
    for x in ('I','I2'):
        probes.extend([('Open',{}, {'x':x}), ('Finish', {'x':x}, {'g':'G'})])
    for r in ('J','J2'):
        probes.append(('Ticket',{}, {'r':r}))
    for x, r in product(('I','I2'), ('J','J2')):
        probes.append(('Good',{'x':x, 'r':r}, {}))
        for v in ('P','different'):
            probes.append(('Bad', {'x':x, 'r':r}, {'p':v}))
    assert len(probes) == 18
    kinds = [eng.decide(record, tx(p,*parts))['outcome'] for parts in probes]
    assert set(kinds) == {'duplicate', 'refused'}, kinds
    assert eng.decide(record, tx(p, 'Ticket', {}, {'r':'J2'}))['outcome'] == 'refused'
    for e in [Instance('Ticket', {'r':'J2'}),
              Instance('Good', {'x':'I', 'r':'J2'}),
              Instance('Finish', {'x':'I', 'g':'G'})]:
        unrestricted_send(p, histories, e)
    assert is_done(p, histories)
    safety, liveness = verdicts(p, max_states=100)
    print('EntryRescue: engine has no accepted continuation on 18 probes; '
          'unrestricted L/S complete via J2. Borrowed L result:',
          safety.verdict.value, liveness.verdict.value)


def external():
    p = compiled(SEEDS)
    eng = Engine(p)
    for values in ({'x':'I','y':'J','e':'E'}, {'x':'K','y':'H','e':'Z'}):
        s = eng.initial_record(values)
        h = {r.name: History(initial=values) for r in p.roles}
        assert eng.done(s) and is_done(p, h)
        bad = tx(p, 'Echo', {'x':'foreign','y':values['y']}, {})
        assert eng.decide(s,bad)['outcome'] == 'refused'
        # Not reachable. In the literal DON-1 for this charter only e is
        # required and it is external, so both full-key tasks are done.
        forged = dict(s, slots=[{'message':'Echo','keys':bad['keys'],'out':{}}])
        row = Instance('Echo', bad['keys'])
        views = {r.name: History((row,), values) for r in p.roles}
        # Changed on 30 November 2026: an engine refuses the forged record,
        # because its slot has another value for an external key than the
        # seed (REC-11).  Before that rule the line was
        # `assert not eng.done(forged) and not is_done(p, views)`.  The rule
        # of the verifier is not changed.
        try:
            eng.done(forged)
        except InvalidRecord as refused:
            assert refused.rules == ['REC-11']
        else:
            raise AssertionError('the engine did not refuse the forged record')
        assert not is_done(p, views)
    print('ExternalWhole: seed alone is done for two seeds; a foreign external key is refused. '
          'The engine refuses the forged record (REC-11); the rule of the verifier requires its external e at each task.')


if __name__ == '__main__':
    signal.alarm(10)
    rescue()
    external()
