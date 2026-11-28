"""Compare carried tuples and minted tuples on concrete single lines."""

import signal
from collections import deque
from itertools import product

from flint.ail import compile_charter
from flint.verifier.history import History, Instance, insert, is_enabled
from flint.model.integrity import check_key_integrity
from flint.model.models import Designation

from line_seed_checks import charter


PROJECT = """protocol Project {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key @external; s: String @key; r: String @key; }
  messages {
    a -> b.Pair  { in id; out s; out r; }
    b -> c.Relay { in id; in r; }
  }
}"""

SAME_BINDINGS = """protocol SameBindings {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key @external; s: String @key; r: String @key; }
  messages {
    a -> b.Pair  { in id; out s; out r; }
    b -> c.Relay { in id; in r; }
    b -> c.Short { in id; out r; }
    b -> a.Join  { in id; in r; out s; }
  }
}"""

CAP = 500


class Check:
    def __init__(self, source):
        self.protocol, = compile_charter(source).values()
        assert not check_key_integrity(self.protocol)
        self.keys = {p.name for p in self.protocol.key_parameters()}
        self.seed = {p.name: p.name for p in self.protocol.parameters if p.is_ == Designation.IN}
        self.messages = {m.name: m for m in self.protocol.messages}
        self.outputs = {m.name: {p.name for p in m.parameters if p.is_ == Designation.OUT}
                        for m in self.protocol.messages}

    def view(self, rows, role):
        return History(tuple(row for row in rows
                             if role in (self.messages[row.message].sender, self.messages[row.message].receiver)),
                       self.seed)

    def flags(self, rows, candidate):
        """All per-key answers, comparing actual producers with the global tuples query."""
        actual = set()
        tuples = set()
        for prior in rows:
            common_keys = self.keys.intersection(prior.values, candidate.values)
            if any(prior.values[k] != candidate.values[k] for k in common_keys):
                continue
            seen = self.outputs[candidate.message] & common_keys
            tuples.update(seen)
            if prior != candidate:
                actual.update(seen & self.outputs[prior.message])
        return actual, tuples

    def send(self, rows, row):
        msg = self.messages[row.message]
        assert is_enabled(self.protocol, self.view(rows, msg.sender), row)
        insert(self.protocol, self.view(rows, msg.sender), row)
        insert(self.protocol, self.view(rows, msg.receiver), row)
        assert len(rows) < 8 and row not in rows
        rows.append(row)

    def key_only_state(self, rows):
        assert all(row.values.keys() <= self.keys for row in rows)
        assert self.seed.keys() <= self.keys
        return {role.name: {tuple(sorted(values.items())) for values in
                            [self.seed, *(r.values for r in self.view(rows, role.name).instances)]}
                for role in self.protocol.roles}


def projection():
    pair = Instance("Pair", {"id": "id", "r": "r0", "s": "s0"})
    relay = Instance("Relay", {"id": "id", "r": "r0"})
    next_pair = Instance("Pair", {"id": "id", "r": "r0", "s": "s1"})
    for source in (PROJECT, SAME_BINDINGS):
        check = Check(source)
        left = []
        for row in (pair, relay):
            assert check.flags(left, row)[0] == set()
            check.send(left, row)
        assert check.flags(left, next_pair) == (set(), {"r"})
        check.send(left.copy(), next_pair)
        if source == SAME_BINDINGS:
            right = []
            for row in (Instance("Short", relay.values), Instance("Join", pair.values)):
                assert check.flags(right, row)[0] == set()
                check.send(right, row)
            assert check.key_only_state(left) == check.key_only_state(right)
            assert check.flags(right, next_pair) == ({"r"}, {"r"})
            check.send(right.copy(), next_pair)
    print("Project: enabled Pair(s1,r0), both inserts accept, carrier hit only")
    print("SameBindings: B equal; enabled Pair(s1,r0), both inserts accept in both; actual r double only on right")


def run_fixture(source, size):
    """All fresh candidate identities, including disabled probes, on double-free prefixes."""
    check = Check(source)
    instances = []
    for msg in check.messages.values():
        cols = [p.name for p in msg.parameters if p.is_ != Designation.NIL]
        choices = [[f"{p}{i}" for i in range(size)] if p in ("r", "s") else [p] for p in cols]
        instances.extend(Instance(msg.name, dict(zip(cols, vals, strict=True))) for vals in product(*choices))
    seen = {0}
    pending = deque([0])
    extra_labels, extra_enabled_labels = set(), set()
    false_alarms = enabled_false_alarms = 0
    while pending:
        state = pending.popleft()
        rows = [row for i, row in enumerate(instances) if state >> i & 1]
        for i, new in enumerate(instances):
            if state >> i & 1:
                continue
            msg = check.messages[new.message]
            enabled = is_enabled(check.protocol, check.view(rows, msg.sender), new)
            actual, tuples = check.flags(rows, new)
            assert actual <= tuples
            extra_labels.update(tuples - actual)
            false_alarms += bool(tuples) and not actual
            if not enabled:
                continue
            extra_enabled_labels.update(tuples - actual)
            enabled_false_alarms += bool(tuples) and not actual
            if actual:
                continue
            # These fixtures have only a single producer schema per non-key;
            # home consistency rules out a non-key double for an enabled send.
            for role in (msg.sender, msg.receiver):
                insert(check.protocol, check.view(rows, role), new)
            after = state | (1 << i)
            if after not in seen:
                assert len(seen) < CAP
                seen.add(after)
                pending.append(after)
    print(check.protocol.name, size, len(seen), "states; additional labels", sorted(extra_labels),
          "enabled", sorted(extra_enabled_labels), "false alarms (all/enabled)", false_alarms, enabled_false_alarms)
    return extra_labels, extra_enabled_labels, false_alarms, enabled_false_alarms


def fixtures():
    parents = charter("rounds.json", "TwoParents")
    original = charter("safety.json", "SeenFirst")
    strict = original.replace("protocol SeenFirst", "protocol SeenStrict").replace("in g; out r", "out r")
    check = Check(strict)
    rows = []
    for row in (Instance("Open", {"t": "t"}), Instance("X", {"t": "t", "r": "r0", "s": "s0", "x": "x"}),
                Instance("Ack", {"t": "t", "s": "s0", "k": "k"})):
        check.send(rows, row)
    probe = Instance("X", {"t": "t", "r": "r1", "s": "s0", "x": "x"})
    assert check.flags(rows, probe) == (set(), {"s"})
    assert not is_enabled(check.protocol, check.view(rows, "a"), probe)
    for size in (1, 2):
        assert run_fixture(parents, size) == (set(), set(), 0, 0)
        extra, enabled, all_false, enabled_false = run_fixture(original, size)
        assert not enabled and not enabled_false
        assert bool(extra) == bool(all_false) == (size == 2)
        extra, _, all_false, enabled_false = run_fixture(strict, size)
        assert not enabled_false and bool(extra) == bool(all_false) == (size == 2)


if __name__ == "__main__":
    signal.alarm(20)
    projection()
    fixtures()
