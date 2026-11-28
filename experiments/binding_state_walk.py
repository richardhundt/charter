"""Compare the binding summary with S on small fixed-key palettes and one full seed.

Run with `_venv/bin/python -B experiments/binding_state_walk.py`.
For enumeration there is one payload value per name. Probes also offer incorrect
nonkey inputs and alternate outputs. Only novel, enabled, double-free sends advance.
"""

import signal
from collections import Counter, deque
from dataclasses import dataclass, field
from itertools import product

from flint.ail import Charters
from flint.verifier.history import (
    History,
    Instance,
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
from flint.model.models import Adornment

from line_copy_checks import EITHER
from line_seed_checks import CO_OUTPUT, charter
from line_serial_checks import DUPLICATE
from lookup_witnesses import SEEDED
from one_line_safety import THIRD

CAP = 1_000

KEY_ONLY = """protocol KeyOnly {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; r: String @key; v: String; }
  messages { a -> b.Open { out id; } a -> b.Round { in id; out r; }
    b -> a.Say { in id; in r; out v; } }
}"""
DEEP = """protocol DeepWitness {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; r: String @key; s: String @key; n: String; }
  messages { a -> b.Open { out id; } a -> b.Round { in id; out r; }
    b -> c.Sub { in id; in r; out s; } c -> a.Note { in id; in r; out n; } }
}"""
OTHER = """protocol OtherRound {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; r: String @key; w: String; }
  messages { a -> b.Open { out id; } a -> b.Round { in id; out r; }
    b -> c.Tell { in id; in r; out w; } c -> a.Mint { in id; out r; } }
}"""
EXTERNAL = """protocol ExternalInRound {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; spec: String @external; r: String @key; code: String; ok: String; }
  messages { a -> b.Brief { in id; in spec; }
    a -> b.Submit { in id; in spec; out r; out code; }
    b -> a.Review { in id; in r; in code; out ok; } }
}"""


def tuple_of(values, keys):
    return frozenset((p, v) for p, v in values.items() if p in keys)


def compatible(left, right):
    rhs = dict(right)
    return all(p not in rhs or rhs[p] == v for p, v in left)


@dataclass
class Summary:
    bind: dict = field(default_factory=dict)
    knows: dict = field(default_factory=dict)
    tuples: dict = field(default_factory=dict)

    def observe(self, values, roles, keys):
        coord = tuple_of(values, keys)
        for who in roles:
            seen = self.tuples.setdefault(who, set())
            if values:  # _carried omits an empty initial row.
                seen.add(coord)
        for name, value in values.items():
            if name not in keys:
                address = name, coord
                assert self.bind.setdefault(address, value) == value
                self.knows.setdefault(address, set()).update(roles)

    def after(self, row, message, keys):
        updated = Summary(self.bind.copy(), {a: set(roles) for a, roles in self.knows.items()},
                          {r: set(coords) for r, coords in self.tuples.items()})
        updated.observe(row.values, (message.sender, message.receiver), keys)
        return updated

    def missing(self, row, message, who, keys, seed):
        coord = tuple_of(row.values, keys)
        errors = []
        for mp in message.parameters:
            p = mp.name
            if p in keys:
                known = any((p, row.values[p]) in c and compatible(c, coord) for c in self.tuples[who])
            elif p in seed:
                known = seed[p] == row.values[p]
            else:
                addr = p, coord
                known = who in self.knows.get(addr, ()) and (
                    mp.adornment != Adornment.IN or self.bind[addr] == row.values[p]
                )
            if (mp.adornment == Adornment.IN) != known:
                errors.append(p)
        return errors

    def predicts_double(self, coord, outputs, keys, all_tuples):
        return any(any(pair in c and compatible(c, coord) for c in all_tuples)
                   for pair in coord if pair[0] in outputs) or any(
            (p, coord) in self.bind for p in outputs - keys
        )

    def matches_slot(self, row, occupied, keys, seed):
        coord = tuple_of(row.values, keys)
        return (row.message, coord) in occupied and all(
            row.values[p] == (seed[p] if p in seed else self.bind[p, coord])
            for p in row.values.keys() - keys
        )


def completions(protocol, b, all_tuples, keyspace, entry, required, views):
    actual_tasks = {frozenset(t.items()) for t in tasks(protocol, views)}
    inferred = {frozenset((k, v) for k, v in c if k in entry) for c in all_tuples if entry <= dict(c).keys()}
    assert actual_tasks == inferred
    complete = {}
    for e in keyspace:
        key_values = dict(e)
        complete[e] = all(
            any(name == p and all(key_values[k] == v for k, v in coord if k in home)
                for name, coord in b.bind)
            for p, home in required.items()
        )
        assert complete[e] == is_complete(protocol, views, dict(e))
    all_done = bool(inferred)
    for task in inferred:
        begun = {c for c in all_tuples if dict(c).keys() & entry and compatible(c, task)}
        whole = {e for e in keyspace if frozenset().union(*(c for c in begun if c <= e)) == e}
        left = {c for c in begun if not any(c <= e for e in whole)}
        assert {frozenset(x.items()) for x in enactments(protocol, views, dict(task))} == whole
        assert {frozenset(x.items()) for x in unextended(protocol, views, dict(task))} == left
        done = bool(whole) and not left and all(complete[e] for e in whole)
        assert done == is_done(protocol, views, dict(task))
        all_done = all_done and done
    assert all_done == is_done(protocol, views)


def walk(source, width):
    protocol, = Charters().compile(source).values()
    assert not KeyIntegrity(protocol).violations
    roles = [r.name for r in protocol.roles]
    keys = {p.name for p in protocol.key_parameters()}
    entry = entry_keys(protocol)
    external = {p.name for p in protocol.parameters if p.external}
    seed = {p: p + '0' for p in external}
    required = {p.name: frozenset(KeyIntegrity(protocol).place(p.name)) for p in protocol.parameters if not (p.key or p.private or p.nilable)}
    schemas = {m.name: m for m in protocol.messages}
    outs = {m.name: {x.name for x in m.parameters if x.adornment == Adornment.OUT} for m in protocol.messages}
    homes = {p.name: frozenset(KeyIntegrity(protocol).place(p.name)) for p in protocol.parameters if not p.key}
    strict = all(homes[x.name] == keys.intersection(y.name for y in m.parameters)
                 for m in protocol.messages for x in m.parameters if x.name not in keys | external)
    assert strict == (protocol.name != 'SeenFirst')
    domains = {p.name: [p.name + str(i) for i in range(width if p.name in keys - entry else 1)]
               for p in protocol.parameters}
    knames = sorted(keys)
    keyspace = [frozenset(zip(knames, vs, strict=True)) for vs in product(*(domains[k] for k in knames))]
    ordinary, probes = [], []
    for m in protocol.messages:
        names = [x.name for x in m.parameters if x.adornment != Adornment.NIL]
        ins = [x.name for x in m.parameters if x.adornment == Adornment.IN and x.name not in keys]
        for vs in product(*(domains[p] for p in names)):
            values = dict(zip(names, vs, strict=True))
            ordinary.append(Instance(m.name, values))
            for wrong in product((False, True), repeat=len(ins)):
                altered = dict(values)
                for p, change in zip(ins, wrong, strict=True):
                    if change:
                        altered[p] = p + '1'
                probes.append(Instance(m.name, altered))
            for p in sorted(outs[m.name] - keys):
                probes.append(Instance(m.name, {**values, p: p + '1'}))
    # Exercise incompatible candidate input keys even though S has one entry binding.
    for t in ordinary:
        for p in sorted(t.values.keys() & external & keys):
            probes.append(Instance(t.message, {**t.values, p: p + '1'}))
    candidates = [(t, schemas[t.message], tuple_of(t.values, keys)) for t in probes]
    identities = {(t.message, tuple(t.values.items())): i for i, t in enumerate(ordinary)}
    initial = Summary()
    initial.observe(seed, roles, keys)
    seen = {0: initial}
    queue = deque([0])
    totals = Counter()
    while queue:
        mask = queue.popleft()
        line = [row for i, row in enumerate(ordinary) if mask >> i & 1]
        b = Summary()
        b.observe(seed, roles, keys)
        for u in line:
            msg = schemas[u.message]
            b.observe(u.values, [msg.sender, msg.receiver], keys)
        occupied = {(u.message, tuple_of(u.values, keys)) for u in line}
        assert b == seen[mask]  # Direct reduction over rows equals the incremental fold.
        reconstructed = Summary()
        reconstructed.observe(seed, roles, keys)
        for name, c in occupied:
            schema = schemas[name]
            values = dict(c)
            for mp in schema.parameters:
                p = mp.name
                if p not in keys and mp.adornment != Adornment.NIL:
                    values[p] = seed[p] if p in seed else b.bind[p, c]
            reconstructed.observe(values, (schema.sender, schema.receiver), keys)
        assert b == reconstructed  # Bind, seed and occupied slots recover the other two tables.
        views = {r: History(tuple(u for u in line if r in (schemas[u.message].sender, schemas[u.message].receiver)), seed)
                 for r in roles}
        all_tuples = set.union(*b.tuples.values())
        completions(protocol, b, all_tuples, keyspace, entry, required, views)
        for t, m, coord in candidates:
            actual_duplicate = t in line
            assert b.matches_slot(t, occupied, keys, seed) == actual_duplicate
            predicted = b.predicts_double(coord, outs[t.message], keys, all_tuples)
            conflict = any(t != u and outs[t.message] & outs[u.message]
                           and compatible(coord, tuple_of(u.values, keys)) for u in line)
            if not actual_duplicate:
                assert predicted or not conflict
                totals['carrier excess'] += predicted and not conflict
            for r in roles:
                with_rows = [x.parameter for x in blockers(protocol, views[r], t)]
                with_b = b.missing(t, m, r, keys, seed)
                if bool(with_rows) != bool(with_b):
                    assert not strict, (protocol.name, mask, r, t, with_rows, with_b)
                    totals['Boolean differences'] += 1
                if with_rows != with_b:
                    totals['list differences'] += 1
                totals['role probes'] += 1
            enabled = is_enabled(protocol, views[m.sender], t)
            totals['enabled carrier excess'] += enabled and not actual_duplicate and predicted and not conflict
            if actual_duplicate or not enabled or conflict:
                continue
            i = identities.get((t.message, tuple(t.values.items())))
            if i is None:
                continue  # alternate-payload and wrong-entry probes never enter the finite palette
            for who in (m.sender, m.receiver):
                insert(protocol, views[who], t)
            extended = b.after(t, m, keys)
            if strict:
                # Storing only fresh outputs as values gives the normalized
                # Bind that reads every external from the seed.
                previous = {a: v for a, v in b.bind.items() if a[0] not in seed}
                previous.update({(p, coord): t.values[p] for p in outs[m.name] - keys})
                assert previous == {a: v for a, v in extended.bind.items() if a[0] not in seed}
            following = mask | 1 << i
            if following not in seen:
                assert len(seen) < CAP, protocol.name
                seen[following] = extended
                queue.append(following)
            else:
                assert seen[following] == extended
    def at(*names):
        mask = 0
        for name in names:
            mask |= 1 << next(i for i, row in enumerate(ordinary) if row.message == name)
        return seen[mask]

    if protocol.name == 'Echo':
        assert at() == at('Echo')
    elif protocol.name == 'EitherOpens':
        assert at('Bid') == at('Ask')
    elif protocol.name == 'ExternalInRound':
        assert ('spec', frozenset({('id', 'id0'), ('r', 'r0')})) in at('Submit').bind
        assert ('spec', frozenset({('id', 'id0'), ('r', 'r0')})) not in at().bind
    elif protocol.name == 'DeepWitness':
        b = at('Open', 'Round', 'Sub')
        assert b.tuples['c'] == {frozenset({('id', 'id0'), ('r', 'r0'), ('s', 's0')})}
        target = next(t for t in ordinary if t.message == 'Note')
        assert not b.missing(target, schemas['Note'], 'c', keys, seed)
    elif protocol.name == 'OtherRound' and width == 2:
        target = Instance('Mint', {'id': 'id0', 'r': 'r1'})
        assert at('Open', 'Round', 'Tell').missing(target, schemas['Mint'], 'c', keys, seed) == ['id']
    elif protocol.name == 'SiblingTeacher':
        b = at('Start', 'Quote')
        assert b.tuples['c'] == {frozenset({('ID', 'ID0'), ('qID', 'qID0')})}
        target = next(t for t in ordinary if t.message == 'Accept')
        assert not b.missing(target, schemas['Accept'], 'c', keys, seed)
    return (len(seen), *(totals[x] for x in ('role probes', 'Boolean differences', 'list differences',
                                            'carrier excess', 'enabled carrier excess')))


def main():
    directed()
    siblings = charter('history.json', 'SiblingKeys')
    other_kind = siblings.replace('SiblingKeys', 'SiblingTeacher').replace('b: Agent;', 'b: Agent; c: Agent;')
    other_kind = other_kind.replace('b -> a.Quote', 'b -> c.Quote').replace('a -> b.Accept', 'c -> a.Accept')
    seen_first = charter('safety.json', 'SeenFirst')
    seen_strict = seen_first.replace('SeenFirst', 'SeenStrict').replace('in g; out r;', 'out r;')
    sources = [KEY_ONLY, DEEP, OTHER, EXTERNAL, SEEDED, siblings, other_kind, CO_OUTPUT,
               charter('rounds.json', 'TwoParents'), seen_first, seen_strict, DUPLICATE, EITHER, THIRD]
    print('protocol inner-width states role-probes bool-diff blocker-list-diff nonrepeat-carrier-excess enabled-excess')
    for source in sources:
        protocol, = Charters().compile(source).values()
        for width in ((1, 2) if len(protocol.key_parameters()) > len(entry_keys(protocol)) else (1,)):
            print(protocol.name, width, *walk(source, width))


def directed():
    source = """protocol NilCheck {
      roles { a: Agent; b: Agent; }
      bindings { id: String @key @external; p: String; v: String; }
      messages { a -> b.Make { in id; out p; out v; } b -> a.Read { in id; in v; nil p; } }
    }"""
    protocol, = Charters().compile(source).values()
    keys, seed = {'id'}, {'id': 'I'}
    make = Instance('Make', {**seed, 'v': 'V', 'p': 'P'})
    read = Instance('Read', {**seed, 'v': 'wrong'})
    before = History(initial=seed)
    assert is_enabled(protocol, before, make)
    stored = insert(protocol, before, make)
    b = Summary()
    b.observe(seed, ('a', 'b'), keys)
    b.observe(make.values, ('a', 'b'), keys)
    assert [x.parameter for x in blockers(protocol, stored, read)] == ['v']
    assert b.missing(read, protocol.messages[1], 'b', keys, seed) == ['v', 'p']

    # Strict even on externals. A carried external's new coordinate is an
    # input-only Bind update if the literal (denormalized) state is stored.
    source = """protocol ExternalAtMint {
      roles { a: Agent; b: Agent; }
      bindings { id: String @key @external; e: String @external; r: String @key; }
      messages { a -> b.M { in id; in e; out r; } }
    }"""
    protocol, = Charters().compile(source).values()
    keys, seed = {'id', 'r'}, {'id': 'I', 'e': 'E'}
    assert frozenset(KeyIntegrity(protocol).place('e')) == keys
    m = Instance('M', {**seed, 'r': 'R'})
    assert is_enabled(protocol, History(initial=seed), m)
    b = Summary()
    b.observe(seed, ('a', 'b'), keys)
    address = ('e', tuple_of(m.values, keys))
    assert address not in b.bind and b.after(m, protocol.messages[0], keys).bind[address] == 'E'


if __name__ == '__main__':
    signal.alarm(45)
    main()
