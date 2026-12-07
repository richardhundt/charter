"""Finite templates and OUT-2 priority in the Charter (formerly Spall) reference.
Use the checkout's Python. Alarm 12 seconds, graphs at most 150 ordered records each.
"""
from collections import deque
import json
import signal

from charter.ail import Charters
from charter.engine import Engine


STAMP = '''protocol HeldEntryStamp {
 roles { a: Agent; b: Agent; }
 bindings { t: "T" @key; k: "K" @key; r: "0" | "1" @key; }
 messages {
   a -> b.Seed { out t; }
   a -> b.Both { out t; out k; }
   a -> b.Start { in t; out r; }
   a -> b.Stamp { in t; in r; out k; }
 }
}'''
TWO_ROOTS = '''protocol RivalRoot {
 roles { a: Agent; b: Agent; c: Agent; }
 bindings { k: "K" @key; }
 messages { a -> b.X { out k; } c -> b.Y { out k; } }
}'''
SEEN_MINT = '''protocol SeenMint {
 roles { a: Agent; b: Agent; c: Agent; }
 bindings { t: String @key @external; r: "0" @key; v: String; }
 messages {
   a -> b.Mint { in t; out r; }
   b -> c.Use { in t; in r; out v; }
   c -> a.Start { in t; out r; }
   a -> b.Echo { in t; }
 }
}'''
SPELLING = '''protocol KeySpelling {
 roles { a: Agent; b: Agent; }
 bindings { time: DateTime @key @external; }
 messages { a -> b.Echo { in time; } }
}'''


def open_line(source, seed):
    [protocol] = Charters().compile(source).values()
    engine = Engine(protocol)
    return engine, engine.initial_record(seed)


def tx(record, m, keys, out):
    return dict(protocol=record['protocol'], message=m, keys=keys, out=out)


def templates(engine, record, role):
    return [(t['message'], t['keys']) for t in engine.enabled(record, role)]


def accepted(engine, record, transaction):
    result = engine.decide(record, transaction)
    assert result['outcome'] == 'accepted', result
    return engine.apply(record, result)


def check_all_stamps(engine, initial, transactions, filtered):
    def signature(record):
        return json.dumps(record, sort_keys=True)

    pending = deque([initial])
    seen = {signature(initial)}
    terminals = set()
    edges = {}
    while pending:
        record = pending.popleft()
        key = signature(record)
        if engine.done(record):
            terminals.add(key)
        found = templates(engine, record, 'a') if filtered else []
        successors = set()
        for transaction in transactions:
            if filtered and (transaction['message'], transaction['keys']) not in found:
                continue
            outcome = engine.decide(record, transaction)
            assert outcome['outcome'] != 'conflict'
            if outcome['outcome'] == 'accepted':
                after = engine.apply(record, outcome)
                successor = signature(after)
                successors.add(successor)
                if successor not in seen:
                    assert len(seen) < 150
                    seen.add(successor)
                    pending.append(after)
        edges[key] = successors
    good = terminals.copy()
    # Each accepted edge adds exactly one slot, so a reverse-size pass suffices.
    for key in sorted(seen, key=lambda s: len(json.loads(s)['slots']), reverse=True):
        if edges[key] & good:
            good.add(key)
    return seen, good


def stamp():
    e, initial = open_line(STAMP, {})
    seed = tx(initial, 'Seed', {}, {'t':'T'})
    both = tx(initial, 'Both', {}, {'t':'T', 'k':'K'})
    starts = [tx(initial, 'Start', {'t':'T'}, {'r':r}) for r in ('0','1')]
    stamps = [tx(initial, 'Stamp', {'t':'T','r':r}, {'k':'K'}) for r in ('0','1')]
    record = initial
    for x in (seed, *starts, stamps[0]):
        assert (x['message'], x['keys']) in templates(e, record, 'a')
        record = accepted(e, record, x)
    assert not e.done(record)
    assert (stamps[1]['message'], stamps[1]['keys']) not in templates(e, record, 'a')
    # Changed by Claude, 2026-11-30.  The proof reader's script asserted here that the engine
    # accepts this Stamp and that the next record is done: her counterexample to claim 8, at
    # 9fc5280.  Since OUT-11 the engine refuses it: a record mints an entry key once.
    assert e.decide(record, stamps[1]) == {'outcome': 'refused', 'reasons': [{'parameter': 'k', 'reason': 'already minted'}]}
    inputs = [seed, both, *starts, *stamps]
    full, completable = check_all_stamps(e, initial, inputs, False)
    by_template, template_completable = check_all_stamps(e, initial, inputs, True)
    # At 9fc5280 this was: full == completable and by_template > template_completable, and the
    # line printed 25/25 and 11/19.  Since OUT-11 the two walks are one walk.
    assert full == by_template and completable == template_completable and full > completable
    print(f'HeldEntryStamp: {len(completable)}/{len(full)} unrestricted records can reach done; '
          f'{len(template_completable)}/{len(by_template)} template-reached records can reach done by templates.')


def examples():
    e, state = open_line(TWO_ROOTS,{})
    state = accepted(e, state, tx(state,'X',{}, {'k':'K'}))
    assert templates(e,state,'c') == []
    assert e.decide(state,tx(state,'Y',{}, {'k':'K'}))['outcome'] == 'conflict'
    print('RivalRoot: held entry suppresses the only template; same-key transaction conflicts.')

    e, state = open_line(SEEN_MINT, {'t':'T'})
    root = {'t':'T'}
    state = accepted(e,state,tx(state,'Mint',root,{'r':'0'}))
    start = tx(state,'Start',root,{'r':'0'})
    assert ('Start',root) in templates(e,state,'c')
    assert e.decide(state,start)['outcome'] == 'conflict'
    state = accepted(e,state,tx(state,'Use',{'t':'T','r':'0'},{'v':'V'}))
    assert ('Start',root) in templates(e,state,'c')
    assert e.decide(state,start) == {'outcome':'refused','reasons':[{'parameter':'r','reason':'already known'}]}
    echo = tx(state,'Echo',root,{})
    state = accepted(e,state,echo)
    assert ('Echo',root) in templates(e,state,'a') and e.decide(state,echo)['outcome'] == 'duplicate'
    print('SeenMint: singleton fills conflict, then refuse on a relayed mint; used input-only template only duplicates.')

    e,state = open_line(SPELLING, {'time':'2026-11-29T12:00:00Z'})
    x = tx(state,'Echo',{'time':'2026-11-29T13:00:00+01:00'}, {})
    out = e.decide(state,x)
    assert out['outcome'] == 'accepted'
    [t] = e.enabled(state,'a')
    assert t['keys'] == out['keys'] and t['keys'] != x['keys']
    print('KeySpelling: template and normalized transaction keys agree; raw JSON strings differ.')


if __name__ == '__main__':
    signal.alarm(12)
    stamp()
    examples()
