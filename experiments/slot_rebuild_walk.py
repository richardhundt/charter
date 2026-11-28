"""Compare slots plus home values with double-free one-line histories at fixed palettes.

Run with _venv/bin/python -B experiments/slot_rebuild_walk.py.
The fixtures use scalar payloads and string keys. Tuple keys in this experiment
use native Python equality. Nothing in it identifies different wire spellings.
"""

import signal
from collections import Counter, deque
from dataclasses import dataclass
from itertools import product
from pathlib import Path

from flint.ail import Charters
from flint.verifier.history import (
    History,
    Instance,
    Refused,
    blockers,
    enactments,
    entry_keys,
    insert,
    is_complete,
    is_done,
    is_enabled,
    tasks,
    unextended,
)
from flint.model.integrity import KeyIntegrity
from flint.model.models import Adornment as D
from flint.verifier.synthetic import synthetic_value

from binding_mint_checks import PROJECT, SAME_BINDINGS
from fork_order_checks import LEARNED, STOP
from line_seed_checks import LOST_HOME, charter

CAP = 1_000
ROOT = Path(__file__).resolve().parents[1]
CARRY = """protocol CarryOnly {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; e: String @external; r: String @key; p: String?; }
  messages {
    a -> b.Make { in id; out p; }
    a -> b.Start { in id; out r; }
    b -> a.M { in id; in r; in p; }
    b -> a.External { in id; in r; in e; }
    b -> a.ByKeys { in id; in r; }
    b -> a.ByNil { in id; in r; nil p; }
  }
}"""


def coord(values, names):
    return tuple((k, values[k]) for k in sorted(names))


@dataclass
class Sigma:
    seed: dict
    values: dict
    slots: frozenset


class Trial:
    def __init__(self, source, width):
        self.p, = Charters().compile(source).values()
        assert not KeyIntegrity(self.p).violations
        self.keys = {p.name for p in self.p.key_parameters()}
        self.schemas = {m.name: m for m in self.p.messages}
        self.roles = [r.name for r in self.p.roles]
        self.keys_of = {m.name: self.keys & {a.name for a in m.parameters} for m in self.p.messages}
        self.outs = {m.name: {a.name for a in m.parameters if a.adornment == D.OUT} for m in self.p.messages}
        self.home = {p.name: frozenset(KeyIntegrity(self.p).place(p.name)) for p in self.p.parameters if not p.key and not p.external}
        self.domains = {}
        for p in self.p.parameters:
            size = (1 if p.name in entry_keys(self.p) else width) if p.key else 2
            values = [synthetic_value(p.type, p.name, i) for i in range(size)]
            if self.p.name == 'CarryOnly' and p.name == 'p':
                values[0] = None
            self.domains[p.name] = values
        self.seed = {p.name: self.domains[p.name][0] for p in self.p.parameters if p.external}
        self.transactions = []
        for m in self.p.messages:
            names = sorted(self.keys_of[m.name] | self.outs[m.name])
            nonkey_inputs = [a.name for a in m.parameters if a.adornment == D.IN and a.name not in self.keys]
            for values in product(*(self.domains[p] for p in names)):
                tx = dict(zip(names, values, strict=True))
                completions = [Instance(m.name, tx | dict(zip(nonkey_inputs, ins, strict=True)))
                               for ins in product(*(self.domains[p] for p in nonkey_inputs))]
                # Vary inputs and proposed outputs when testing. Restrict the values
                # actually produced to one per name, except for the null fixture.
                ordinary = all(p in self.keys or (self.p.name == 'CarryOnly' and p == 'p')
                               or tx[p] == self.domains[p][0] for p in self.outs[m.name])
                self.transactions.append((m, tx, completions, ordinary))

    def slot(self, t):
        return t.message, coord(t.values, self.keys_of[t.message])

    def add(self, state, t):
        values = state.values.copy()
        for p in self.outs[t.message] - self.keys:
            address = p, coord(t.values, self.home[p])
            assert address not in values
            values[address] = t.values[p]
        return Sigma(state.seed, values, state.slots | {self.slot(t)})

    def inputs(self, state, name, tx):
        values = dict(tx)
        for a in self.schemas[name].parameters:
            p = a.name
            if p in self.keys or a.adornment != D.IN:
                continue
            if p in state.seed:
                values[p] = state.seed[p]
            else:
                address = p, coord(tx, self.home[p])
                if address not in state.values:
                    return None
                values[p] = state.values[address]
        return Instance(name, values)

    def row(self, state, slot):
        name, position = slot
        transaction = dict(position)
        for p in self.outs[name] - self.keys:
            transaction[p] = state.values[p, coord(transaction, self.home[p])]
        t = self.inputs(state, name, transaction)
        assert t is not None
        return t

    def views(self, rows):
        return {role: History(tuple(t for t in rows if role in (self.schemas[t.message].sender,
                                                                 self.schemas[t.message].receiver)), self.seed)
                for role in self.roles}

    def compare_doubles(self, line, state, t):
        # On a double-free prefix the only prior producer at any colliding
        # address of an exact repeat is itself. The membership check handles it.
        if t in line:
            return set()
        actual = set()
        for u in line:
            common = self.keys_of[u.message] & self.keys_of[t.message]
            if all(t.values[k] == u.values[k] for k in common):
                actual |= self.outs[t.message] & self.outs[u.message]
        result = {p for p in self.outs[t.message] - self.keys
                  if (p, coord(t.values, self.home[p])) in state.values}
        for k in self.outs[t.message] & self.keys:
            if any(k in self.outs[m] and all(t.values[n] == value for n, value in other if n in t.values)
                   for m, other in state.slots):
                result.add(k)
        assert actual == result
        return actual

    def completion(self, histories):
        def bindings(items):
            return frozenset(tuple(sorted(b.items())) for b in items)
        task_data = {}
        for task in tasks(self.p, histories):
            task_data[tuple(sorted(task.items()))] = (
                bindings(enactments(self.p, histories, task)), bindings(unextended(self.p, histories, task)),
                is_done(self.p, histories, task),
            )
        keys = sorted(self.keys)
        complete = [is_complete(self.p, histories, dict(zip(keys, vals, strict=True)))
                    for vals in product(*(self.domains[k] for k in keys))]
        return task_data, is_done(self.p, histories), complete


def accepts(p, view, row):
    try:
        insert(p, view, row)
    except Refused:
        return False
    return True


def walk(trial):
    empty = Sigma(trial.seed, {}, frozenset())
    queue = deque([((), empty)])
    reached = {frozenset(): empty}
    counts = Counter()
    while queue:
        line, state = queue.popleft()
        # Deliberately ignore the order of issuance when materialising slots.
        rebuilt = [trial.row(state, slot) for slot in sorted(state.slots, reverse=True)]
        assert len(line) == len(rebuilt) and all(t in rebuilt for t in line)
        actual = trial.views(line)
        stores = trial.views(rebuilt)
        assert trial.completion(actual) == trial.completion(stores)
        for m, tx, candidates, ordinary in trial.transactions:
            raw = trial.inputs(state, m.name, tx)
            inferred = raw if raw is not None and is_enabled(trial.p, stores[m.sender], raw) else None
            enabled = []
            for t in candidates:
                key = trial.slot(t)
                repeat = key in state.slots and trial.row(state, key) == t
                assert repeat == (t in line)
                doubles = trial.compare_doubles(line, state, t)
                for who in trial.roles:
                    assert blockers(trial.p, actual[who], t) == blockers(trial.p, stores[who], t)
                    counts['role probes'] += 1
                for who in (m.sender, m.receiver):
                    accepted = accepts(trial.p, actual[who], t)
                    assert accepted == accepts(trial.p, stores[who], t)
                    counts['endpoint probes'] += 1
                    counts['refused'] += not accepted
                if not is_enabled(trial.p, actual[m.sender], t):
                    continue
                enabled.append(t)
                if repeat or doubles or not ordinary:
                    continue
                assert all(accepts(trial.p, actual[who], t) for who in (m.sender, m.receiver))
                forward = trial.add(state, t)
                signature = frozenset((u.message, tuple(sorted(u.values.items()))) for u in (*line, t))
                counts['edges'] += 1
                if signature in reached:
                    assert forward == reached[signature]
                    continue
                assert len(reached) < CAP, trial.p.name
                reached[signature] = forward
                queue.append(((*line, t), forward))
            assert enabled == ([inferred] if inferred is not None else [])
            counts['transactions'] += 1
    counts['states'] = len(reached)
    return counts


def lost_home():
    # Changed in this copy on 2026-11-26: the second variant also drops the declaration of p.
    # As the proof reader wrote it, p stayed declared with no message producing it, which the
    # compiler now refuses (BSPL section 3.3).  The check itself is unchanged.
    for source in (LOST_HOME, LOST_HOME.replace('in q; out p;', 'in q;').replace(' p: String;', '')):
        p, = Charters().compile(source).values()
        assert [(x.details['message'], x.details['parameter']) for x in KeyIntegrity(p).violations] == [('Use', 'q')]
        producer = Instance('Mint', {'id': 'I', 'r': 'R0', 'q': 'A'})
        other = Instance('Mint', {'id': 'I', 'r': 'R1', 'q': 'B'})
        with_outputs = any(a.adornment == D.OUT for a in p.messages[1].parameters)
        extra = {'p': 'P'} if with_outputs else {}
        used = Instance('Use', {'id': 'I', 'q': 'A', **extra})
        rival = Instance('Use', {'id': 'I', 'q': 'B', **extra})
        h = History(initial={'id': 'I'})
        for t in (producer, other):
            assert is_enabled(p, h, t)
            h = insert(p, h, t)   # Same two endpoints on all four events.
        assert is_enabled(p, h, used) and is_enabled(p, h, rival)
        left, right = insert(p, h, used), insert(p, h, rival)
        assert used != rival and frozenset(KeyIntegrity(p).place('q')) == {'id', 'r'} and 'r' not in used.values
        def attempted_state(history):
            slots, values = set(), {}
            for row in history.instances:
                msg = next(m for m in p.messages if m.name == row.message)
                slots.add((msg.name, coord(row.values, {'id', 'r'} & row.values.keys())))
                for a in msg.parameters:
                    if a.adornment == D.OUT and a.name not in {'id', 'r'}:
                        values[a.name, coord(row.values, frozenset(KeyIntegrity(p).place(a.name)))] = row.values[a.name]
            return history.initial, slots, values
        assert attempted_state(left) == attempted_state(right) and left.instances != right.instances
        assert is_enabled(p, left, rival) and is_enabled(p, right, used)
        assert not accepts(p, left, rival) and not accepts(p, right, used)
    print('LostHome: alternative equal-slot first Uses pass; the second distinct Use passes the guard and fails insertion.'
          ' Removing out p leaves the whole four-send line double-free.')


def input_only():
    trial = Trial(CARRY, 1)
    seed = trial.seed
    who = {r: History(initial=seed) for r in trial.roles}
    state = Sigma(seed, {}, frozenset())

    def send(name, **data):
        nonlocal state
        t = Instance(name, {'id': seed['id'], **data})
        msg = trial.schemas[name]
        assert is_enabled(trial.p, who[msg.sender], t)
        for role in (msg.sender, msg.receiver):
            who[role] = insert(trial.p, who[role], t)
        state = trial.add(state, t)
        assert trial.row(state, trial.slot(t)) == t
        return t

    send('Start', r='r0')
    missing = trial.inputs(state, 'M', {'id': seed['id'], 'r': 'r0'})
    assert missing is None
    send('Make', p=None)
    row = send('M', r='r0', p=None)
    supplied = send('External', r='r0', e=seed['e'])
    for t, changed in ((row, {'p': 'other'}), (supplied, {'e': 'other'})):
        other = Instance(t.message, {**t.values, **changed})
        assert trial.slot(t) == trial.slot(other)
        assert is_enabled(trial.p, who['b'], t) and t in who['b'].instances
        assert not is_enabled(trial.p, who['b'], other)
    print('CarryOnly: missing p prevents M; produced null supplies M in its larger slot.'
          ' Repeats match, changed input on M or External is disabled.')


if __name__ == '__main__':
    signal.alarm(55)
    lost_home()
    input_only()
    total = Counter()
    names = ['states', 'edges', 'transactions', 'role probes', 'endpoint probes', 'refused']
    print('protocol width', *names, sep=' | ')
    for source in (STOP, LEARNED, CARRY, charter('rounds.json', 'ThreeLevels'),
                   charter('history.json', 'SiblingKeys'), PROJECT, SAME_BINDINGS,
                   (ROOT / 'tests/bspl/protocols/refund.charter').read_text()):
        p, = Charters().compile(source).values()
        for width in ((1, 2) if len(p.key_parameters()) > len(entry_keys(p)) else (1,)):
            counts = walk(Trial(source, width))
            total.update(counts)
            print(p.name, width, *(counts[k] for k in names), sep=' | ', flush=True)
    print('total', *(total[k] for k in names), sep=' | ')
