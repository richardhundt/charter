"""Directed checks against Spall fdc099a. Use that checkout's Python.
Ten seconds total, a fixed list of runs, at most six accepted slots per run.
No production rule or comparator is replaced.
"""

import signal
from types import MappingProxyType

from flint import engine
from flint.ail import compile_charter
from flint.model.integrity import check_key_integrity
from flint.model.models import Designation as D
from flint.model.values import same_value


# No JSON object can have a null *member name*. This Mapping is recognized
# by same_value, is rejected by the JSON input type checker, and compares
# equal to itself and unequal to all JSON data. It stays in process.
SEALED = MappingProxyType({None: None})
STATE_CAP = 6

RELAY = """protocol Relay {
  roles { a: Agent; b: Agent; c: Agent; d: Agent; }
  bindings { id: String @key; x: String; y: String; z: String; w: String; }
  messages {
    a -> b.M      { out id; out x; }
    a -> d.Secret { in id; out w; }
    b -> c.N      { in id; in x; out y; }
    c -> b.O      { in id; in x; out z; }
  }
}"""
EXTERNAL = """protocol ExternalRead {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; p: String @external; }
  messages { a -> b.Read { in id; in p; } }
}"""
HOMES = """protocol HomeCodes {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key @external; r: String @key; code: JSON; e: String @external; }
  messages {
    a -> b.Make  { in id; out r; out code; }
    b -> c.Tell  { in id; in r; in code; }
    b -> c.Show  { in id; in r; }
    c -> b.Read  { in code; in r; in id; in e; }
    c -> b.Remint { in code; out r; in id; }
  }
}"""
STOP_ABOVE = """protocol StopAbove {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; r: String @key; ask: String; bid: String;
    counter: String; stop: String; }
  messages {
    a -> b.Open    { out id; out ask; }
    b -> a.Round   { in id; out r; in ask; out bid; }
    a -> b.Counter { in id; in r; in bid; out counter; nil stop; }
    a -> b.Stop    { in id; out stop; }
  }
}"""


def protocol(source):
    p, = compile_charter(source).values()
    assert not check_key_integrity(p)
    return p


def projection(p, s, roles, token=SEALED):
    """Locate source cells from actual schema/tuple incidence. Never read payloads to decide which to mask."""
    schemas = {m.name: m for m in p.messages}
    slots = []
    for slot in s['slots']:
        out = {}
        for name, value in slot['out'].items():
            def teaches(other):
                schema = schemas[other['message']]
                return (bool(roles & {schema.sender, schema.receiver})
                        and any(a.name == name and a.is_ != D.NIL for a in schema.parameters)
                        and all(k in other['keys'] and same_value(other['keys'][k], v)
                                for k, v in slot['keys'].items()))
            out[name] = value if any(teaches(other) for other in s['slots']) else token
        slots.append({**slot, 'out': out})
    return {**s, 'slots': slots}


def view(p, s, role):
    return engine._view(engine._Rules(p), s['seed'], s['slots'], role)


def transaction(p, m, keys, out):
    return {'protocol': p.content_hash, 'message': m, 'keys': keys, 'out': out}


def append(p, s, x):
    assert len(s['slots']) < STATE_CAP
    result = engine.step(p, s, x)
    assert result['outcome']['outcome'] == 'accepted', result
    return result['record']


def relay():
    p = protocol(RELAY)
    i = {'id': 'I'}
    m = transaction(p, 'M', {}, {**i, 'x': 'X'})
    secret = transaction(p, 'Secret', i, {'w': 'W'})
    n = transaction(p, 'N', i, {'y': 'Y'})
    o = transaction(p, 'O', i, {'z': 'Z'})
    before = append(p, append(p, engine.initial_record(p, {}), m), secret)
    after = append(p, before, n)
    raw_outcome = engine.decide(p, before, n)
    for roles in ({'b'}, {'a', 'b'}):
        # Party projection may leave W readable while projection for b hides it.
        prior = projection(p, before, roles)
        assert same_value(view(p, prior, 'b'), view(p, before, 'b'))
        assert engine.decide(p, prior, n) == raw_outcome
        assert same_value(append(p, prior, n), projection(p, after, roles))
    assert projection(p, before, {'b'})['slots'][1]['out']['w'] is SEALED
    assert projection(p, before, {'a', 'b'})['slots'][1]['out']['w'] == 'W'
    assert not view(p, before, 'c')
    assert view(p, after, 'c') == [{**i, 'x': 'X', 'y': 'Y'}]
    for roles in ({'c'}, {'c', 'd'}):
        prior = projection(p, before, roles)
        target = projection(p, after, roles)
        # Apply the sender's completed outcome to the receiver's old copy:
        # accepted, but 'in' is discarded and the original producer stays sealed.
        local = engine.apply(prior, raw_outcome)
        assert view(p, local, 'c')[0]['x'] is SEALED
        assert target['slots'][0]['out']['x'] == 'X'
        # Open exactly that source. The new output Y already came with the slot.
        opened = {**local, 'slots': [{**local['slots'][0], 'out': {'x': raw_outcome['message']['in']['x']}},
                                     *local['slots'][1:]]}
        assert same_value(opened, target)
        assert engine.decide(p, target, o) == engine.decide(p, after, o)
        assert engine.enabled(p, target, 'c') == engine.enabled(p, after, 'c')
        assert same_value(append(p, target, o), projection(p, append(p, after, o), roles))
        # O repeats knowledge of x and only newly gives z to receiver b.
        assert any(row.get('x') == 'X' for row in view(p, after, 'b'))
    print('Relay: sender/party updates commute; receiver/party must open M.x learned via N; O rereads x.')


def already_known():
    p = protocol(EXTERNAL)
    s = engine.initial_record(p, {'id': 'I', 'p': 'P'})
    x = transaction(p, 'Read', {'id': 'I'}, {})
    t = append(p, s, x)
    assert view(p, s, 'b') == [s['seed']]
    assert view(p, t, 'b') == [s['seed'], s['seed']]
    print('ExternalRead: one send carries p with no new nonkey address for the receiver.')


def same_raw_at_two_homes():
    p = protocol(HOMES)
    i = {'id': 'I'}
    s = engine.initial_record(p, {**i, 'e': 'E'})
    for r in ('0', '1'):
        s = append(p, s, transaction(p, 'Make', i, {'r': r, 'code': [1]}))
    s = append(p, s, transaction(p, 'Tell', {**i, 'r': '0'}, {}))
    s = append(p, s, transaction(p, 'Show', {**i, 'r': '1'}, {}))
    masked = projection(p, s, {'c'})
    assert masked['slots'][0]['out']['code'] == [1]
    assert masked['slots'][1]['out']['code'] is SEALED
    assert same_value(view(p, s, 'c'), view(p, masked, 'c'))
    assert engine.enabled(p, masked, 'c') == engine.enabled(p, s, 'c')
    assert all(t['message'] != 'Remint' for t in engine.enabled(p, s, 'c'))
    for r in ('0', '1'):
        for name, keys, out in [('Read', {**i, 'r': r}, {}), ('Remint', i, {'r': r})]:
            x = transaction(p, name, keys, out)
            result = engine.decide(p, s, x)
            assert engine.decide(p, masked, x) == result
            if name == 'Read' and r == '0':
                assert result['message']['in'] == {'code': [1], 'e': 'E'}
            elif r == '1':
                assert {'parameter': 'code', 'reason': 'unknown'} in result['reasons']
    x = transaction(p, 'Read', {**i, 'r': '1'}, {})
    # At r=1 the first schema parameter is code, before r. For a bare
    # object placeholder same_value([1], token) falls off its case list.
    try:
        engine.decide(p, projection(p, s, {'c'}, object()), x)
    except TypeError as error:
        assert 'not both JSON values' in str(error)
    else:
        raise AssertionError('bare object unexpectedly compared with a JSON array')
    print('HomeCodes: equal arrays at separate homes, concrete/symbolic mints, and external input checked; raw object raises.')


def above():
    p = protocol(STOP_ABOVE)
    i = {'id': 'I'}
    s = append(p, engine.initial_record(p, {}), transaction(p, 'Open', {}, {**i, 'ask': 'A'}))
    for r in ('0', '1'):
        s = append(p, s, transaction(p, 'Round', i, {'r': r, 'bid': r}))
    t = append(p, s, transaction(p, 'Stop', i, {'stop': 'S'}))
    for old in (s, t):
        masked = {'protocol': old['protocol'], 'seed': old['seed'],
                  'slots': [{**slot, 'out': {p: SEALED for p in slot['out']}} for slot in old['slots']]}
        assert engine.done(p, old) == engine.done(p, masked)
        for r in ('0', '1'):
            x = transaction(p, 'Counter', {**i, 'r': r}, {'counter': 'C'})
            clear = engine.decide(p, old, x)
            opaque = engine.decide(p, masked, x)
            if old is s:
                assert clear['message']['in'] == {'bid': r}
                assert opaque['message']['in']['bid'] is SEALED
            else:
                assert clear == opaque == {'outcome': 'refused',
                                            'reasons': [{'parameter': 'stop', 'reason': 'must be unknown'}]}
    print('StopAbove: both rounds retain task-home ask, and a present erased task-home stop blocks both counters.')


if __name__ == '__main__':
    signal.alarm(10)
    relay()
    already_known()
    same_raw_at_two_homes()
    above()
