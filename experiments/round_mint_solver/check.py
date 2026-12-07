"""Run serially with the 7a09aee tree as argv[1] and that tree's src on PYTHONPATH."""
import signal
import sys
from pathlib import Path

from charter.ail import Charters
from charter.engine import Engine
from charter.model.normal_form import normalize_value
from charter.verifier.completion import Cells, NEVER
from charter.verifier.constraints.autonomy import disturbance
from charter.verifier.constraints.machine import indices
from charter.verifier.domain import distinct_values, domain
from charter.verifier.synthetic import synthetic_value

ROOT = Path(sys.argv[1])
HERE = Path(__file__).parent
LIMIT = 20_000
signal.signal(signal.SIGALRM, lambda *_: sys.exit("60 second limit"))
signal.alarm(60)


def one(source):
    [p] = Charters().compile(source).values()
    return p


class Trial(Cells):
    def __init__(self, p, r, width):
        super().__init__(p, r, width)
        self.entry = set(p.entry_keys())
        self.ext = {f.name for f in p.key_parameters() if f.external}
        self.carried = [(s.ins | s.outs) & self.machine.keys for s in self.machine.slots]
        minted = [s.outs & self.entry for s in self.machine.slots]
        self.once = [sum(1 << j for j, other in enumerate(minted) if other & m) for m in minted]

    def steps(self, sent, *, every_round):
        return [i for i in super().steps(sent, every_round=every_round) if not self.once[i] & sent]

    def done(self, sent):
        if not super().done(sent):
            return False
        held = list(indices(sent))
        if not (self.entry <= self.ext or any(self.entry <= self.carried[i] for i in held)):
            return False
        short = self.ext.copy()
        local = {}
        for i in held:
            keys = self.carried[i]
            v = self.machine.slots[i].copy
            if v is None:
                short |= keys
            else:
                union = local.setdefault(v, set())
                if keys & self.entry:
                    union |= keys
        return all(short | keys == self.machine.keys for keys in local.values())


class Walk:
    def __init__(self, p, r, width):
        self.trial = Trial(p, r, width)
        self.engine = Engine(p)
        values = {f.name: normalize_value(synthetic_value(f.type, f.name, 0), f.type) for f in p.parameters}
        names = distinct_values(self.trial.machine.types[r], r, width)
        self.seed = {f.name: values[f.name] for f in p.parameters if f.external}
        self.tx = []
        self.by = {}
        for i, s in enumerate(self.trial.machine.slots):
            here = dict(values)
            if s.copy is not None:
                here[r] = names[s.copy]
            self.by[s.message.name, s.copy] = i
            self.tx.append(dict(protocol=p.content_hash, message=s.message.name,
                                keys={k: here[k] for k in s.ins & self.trial.machine.keys},
                                out={k: here[k] for k in s.outs}))
        rec = self.engine.initial_record(self.seed)
        self.records = {0: rec}
        todo = [0]
        self.after = {}
        self.old_extras = 0
        self.old_done = 0
        while todo:
            mask = todo.pop()
            rec = self.records[mask]
            actual = set()
            for i, tx in enumerate(self.tx):
                outcome = self.engine.decide(rec, tx)
                if outcome["outcome"] != "accepted":
                    continue
                actual.add(i)
                target = mask | 1 << i
                assert target != mask
                if target not in self.records:
                    assert len(self.records) < LIMIT, p.name
                    self.records[target] = self.engine.apply(rec, outcome)
                    todo.append(target)
            expected = set(self.trial.steps(mask, every_round=True))
            assert actual == expected, (p.name, rec, actual, expected)
            assert self.trial.done(mask) == self.engine.done(rec), (p.name, rec)
            old_steps = set(Cells.steps(self.trial, mask, every_round=True))
            self.old_extras += len(old_steps - actual)
            self.old_done += Cells.done(self.trial, mask) != self.engine.done(rec)
            self.after[mask] = tuple(mask | 1 << i for i in actual)
        self.least = self.trial.least(self.after)

    def follow(self, steps):
        rec = self.engine.initial_record(self.seed)
        mask = 0
        for step in steps:
            key = (step, None) if isinstance(step, str) else step
            i = self.by[key]
            out = self.engine.decide(rec, self.tx[i])
            assert out["outcome"] == "accepted", (step, rec, out)
            rec = self.engine.apply(rec, out)
            mask |= 1 << i
        assert self.engine.done(rec) == self.trial.done(mask)
        return mask


def inner(p):
    lower = {f.name for f in p.key_parameters()} - set(p.entry_keys())
    return next(iter(lower)) if len(lower) == 1 else None


def load():
    found = {}
    fixtures = []
    for path in sorted([*(ROOT / 'tests').rglob('*.charter'), *(ROOT / 'specs').rglob('*.charter')]):
        for name, p in Charters().compile(path.read_text()).items():
            if inner(p):
                fixtures.append((str(path.relative_to(ROOT)) + ':' + name, p))
    for path in sorted(HERE.glob('*.charter')):
        p = one(path.read_text())
        found[p.name] = p
    return fixtures, found


def selection_check(p):
    """Return whether every one-round done endpoint also completes a bare opener."""
    r = inner(p)
    trial = Trial(p, r, 1)
    long = [s for s in trial.machine.slots if s.copy is not None]
    openers = [s for s in long if r in s.outs]
    if len(openers) != 1 or openers[0].outs & trial.entry:
        return None
    opener = openers[0]
    picks = [s for s in long if s is not opener]
    if not picks or any(not (a.outs & b.outs & trial.entry) for a in picks for b in picks):
        return None
    checked = 0
    double = Trial(p, r, 2)
    copy = next(i for i, s in enumerate(double.machine.slots) if s.copy == 1 and s.message.name == opener.message.name)
    # The pinned layout has identical task slots and round 0 at either width.
    for mask in trial.walk(LIMIT):
        if trial.done(mask):
            checked += 1
            if not double.done(mask | 1 << copy):
                return False, checked
    return True, checked


def check_selection_edges(p, certificate):
    """Compare the one-round projection with every engine edge at two labels."""
    r = inner(p)
    one_round = Walk(p, r, 1)
    two = Walk(p, r, 2)
    machine = two.trial.machine
    def project(mask):
        union = machine.profile(mask, 0) | machine.profile(mask, 1)
        return (mask & machine.task) | (union << machine.offset(0))
    for mask, targets in two.after.items():
        here = project(mask)
        image = {project(target) for target in targets} - {here}
        assert image == set(one_round.after[here]), (p.name, mask, here, image)
        if certificate:
            assert two.trial.done(mask) == one_round.trial.done(here)


def marked_bound(t, mask):
    p = t.machine.protocol
    r = t.inner
    # One representative per declaration.
    short = [s for s in t.machine.slots if s.copy is None]
    long = [s for s in t.machine.slots if s.copy == 0]
    picking = [s for s in long if s.outs & t.entry]
    m = min(len(picking), len(set().union(*(s.outs & t.entry for s in picking))))
    external = {f.name for f in p.parameters if f.external}
    pairs = {(p, target.message.sender) for target in short for source in long
             if not source.outs & t.entry and source.message.receiver == target.message.sender
             for p in (target.ins | target.nils | (target.outs - t.entry)) & source.ins - external}
    marked = m + len(pairs)
    inherited = (t.entry <= t.ext
                 or all(t.entry <= s.ins | s.outs for s in long if r in s.outs)
                 or all(s.outs & t.entry for s in long if t.entry <= s.ins | s.outs))
    c = t.width(mask)
    return 1 + marked, max(1, c + marked) if inherited else c + marked + 1


def run():
    fixtures, named = load()
    totals = [0] * 5
    for label, p in [*fixtures, *named.items()]:
        r = inner(p)
        w = Walk(p, r, 2)
        n = len(w.records)
        fields = [n, n * len(w.tx), sum(map(len, w.after.values())), w.old_extras, w.old_done]
        totals = [a + b for a, b in zip(totals, fields)]
        print('compare', label, *fields)
    print('total', len(fixtures), len(named), totals)
    for name in ('ChosenRound', 'Quotes', 'QuotesItemAtOpening', 'GuardedBridge', 'HeldEntryStamp', 'LaterMint'):
        result = selection_check(named[name])
        check_selection_edges(named[name], result[0])
        print('selection certificate and projected edges', name, result)
    for name in ('ChosenRound', 'Quotes', 'QuotesItemAtOpening', 'HeldEntryStamp', 'GuardedBridge', 'LaterMint',
                 'SealTask', 'ThreePicks', 'RoundOnly', 'JoinElsewhere', 'SeveralMints', 'JointStart', 'SharpTwo', 'ChargedStarts'):
        p = named[name]
        r = inner(p)
        count = sum(any(f.name == r for f in m.parameters) for m in p.messages)
        typ = next(f.type for f in p.parameters if f.name == r)
        finite = domain(typ, 32).values
        if finite is None and not domain(typ, 32).infinite:
            raise ValueError('example finite domain too large')
        # Construct the original graph and use it to test both report/repair pairs.
        width = 1 + 2 * count if finite is None else len(finite)
        t = Trial(p, r, width)
        graph = t.walk(LIMIT)
        least = t.least(graph)
        if finite is None:
            bad = [m for m in graph if t.width(m) <= 1 + count and least[m] > t.width(m) + count]
            sharp = []
            for m in graph:
                u = 0
                for profile in t.profiles(m):
                    u |= profile
                if t.width(m) <= count and least[m] > t.width(m) + count - u.bit_count():
                    sharp.append(m)
            assert bool(bad) == bool(sharp)
            assert all(least[m] == NEVER for m in sharp), (name, sharp)
            special = []
            for m in graph:
                report, repair = marked_bound(t, m)
                if t.width(m) <= min(count, report) and least[m] > repair:
                    special.append(m)
            assert bool(bad) == bool(special)
            assert all(least[m] == NEVER for m in special), name
            print('marked', name, 'report / repair from zero', marked_bound(t, 0))
        else:
            bad = [m for m in graph if least[m] == NEVER]
        print('decision', name, count, len(graph), 'fails' if bad else 'completes',
              'min failing width', min((t.width(m) for m in bad), default=None))
    for name, path in [('GuardedBridge',[('Start',0),('Stamp',0),('Start',1)]),
                       ('JoinElsewhere',['Open',('Bad',0)]),
                       ('SharpTwo',['Lock',('M1',0),('M2',1),'Stop']),
                       ('ChargedStarts',['Open',('Pad',0),('Pad',1)]),
                       ('JointStart',[('Run',0)])]:
        p, r = named[name], inner(named[name])
        for width in ((2, 3, 4) if name == 'ChargedStarts' else (1, 2)):
            w = Walk(p,r,width)
            if any(isinstance(x,tuple) and x[1] >= width for x in path):
                print('point',name,width,'all good',all(x != NEVER for x in w.least.values()))
                continue
            mask = w.follow(path)
            least_at_base = w.least[mask]
            old_check = disturbance(p, r)
            print('point', name, width, 'old check', old_check or 'certifies',
                  'base least', least_at_base if least_at_base != NEVER else 'unreachable in palette',
                  'all good',all(x != NEVER for x in w.least.values()))
    w = Walk(named['GuardedBridge'],'r',3)
    for path in [[('Start',0),('Start',1),('Stamp',1),('Start',2)],
                 [('Start',2),('Start',1),('Stamp',1)]]:
        assert w.least[w.follow(path)] == NEVER
    w = Walk(named['SeveralMints'],'r',2)
    mask = w.follow(['K', ('Start',0)])
    for key in [('Take',0), ('Both',None), ('Next',None)]:
        print('multiple', key, w.engine.decide(w.records[mask],w.tx[w.by[key]])['outcome'])
    w = Walk(named['RoundOnly'],'r',1)
    i = w.by['Start',0]
    tx = dict(w.tx[i], keys={'id':'foreign'})
    print('seed mismatch', w.engine.decide(w.records[0],tx))
    w = Walk(named['SharpTwo'],'r',2)
    assert w.least[w.follow(['Lock'])] == 2
    assert all(w.least[m] != NEVER for m in w.after if w.trial.width(m) < 2)
    w = Walk(named['ThreePicks'],'r',3)
    path = ['Open', ('Round',0),('P1',0),('Round',1),('P2',1),('Round',2),('P3',2)]
    assert w.least[w.follow(path)] == NEVER
    print('ThreePicks split selection replayed')
    w = Walk(named['ChosenRound'],'r',2)
    m = w.follow(['Open',('Round',0),('Round',1),('Pick',1)])
    assert not w.trial.done(m)
    for k in [('Pick',0), ('Pick',1), ('Whole',None)]:
        print('chosen', k, w.engine.decide(w.records[m],w.tx[w.by[k]]))
    assert w.trial.done(w.follow(['Open',('Round',0),('Round',1),('Pick',1),'Close']))
    print('all checks passed')


if __name__ == '__main__':
    run()

