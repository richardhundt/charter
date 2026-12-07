"""Check the nil-locality certificate and walk all eager-replayable fork prefixes at small palettes."""

import json
import signal
from collections import deque
from collections.abc import Sequence
from functools import cache
from itertools import product
from pathlib import Path

if __name__ == "__main__":
    signal.alarm(50)

from charter.ail import Charters
from charter.verifier.history import Block, History, Instance, blockers, insert
from charter.model.models import Adornment as D, MessageDefinition
from charter.model.protocol import Protocol
from charter.verifier.rounds import rounds
from charter.verifier.search import verdicts
from charter.verifier.synthetic import domain_size, synthetic_value
from fork_order_checks import CYCLE, LEARNED, SIBLING, STOP

ROOT = Path(__file__).resolve().parents[1]
CAP = 1_000


def keys_of(m: MessageDefinition, keys: set[str], mode: D) -> frozenset[str]:
    return frozenset(p.name for p in m.parameters if p.name in keys and p.adornment == mode)


def uncertified(p: Protocol) -> set[tuple[str, str, str]]:
    """An uncovered triple is a possible observation, not a reachability finding."""
    keys = {x.name for x in p.key_parameters()}
    found = set()
    for m in p.messages:
        read = keys_of(m, keys, D.IN)
        if not read:  # Guarded initial Open on the only root.
            continue
        minted = keys_of(m, keys, D.OUT)
        for guard in (x.name for x in m.parameters if x.adornment == D.NIL):
            for n in p.messages:
                if m.sender not in (n.sender, n.receiver):
                    continue
                if not any(x.name == guard and x.adornment != D.NIL for x in n.parameters):
                    continue
                taken, new = keys_of(n, keys, D.IN), keys_of(n, keys, D.OUT)
                whole = taken | new
                writes = {whole}
                if new and taken:
                    writes.add(taken)
                # Every carrier of m's fresh key in this strict tree carries its parent.
                if read not in writes and not minted & whole:
                    found.add((m.name, guard, n.name))
    return found


type Node = tuple[tuple[str, object], ...]


def walk(p: Protocol, palette: int) -> tuple[int, bool, set[str]]:
    keys = {x.name for x in p.key_parameters()}
    assert all(not x.external for x in p.key_parameters()), "this control walks minted roots only"
    events = []
    reads: list[Node] = []
    writes: list[Node] = []
    nodes: set[Node] = {()}
    parents: dict[Node, Node] = {}
    incident = {r.name: 0 for r in p.roles}
    schemas = {m.name: m for m in p.messages}
    datatypes = {x.name: x.type for x in p.parameters}
    root = rounds(p).entry  # the key of the task: one value; every other key takes the palette
    for m in p.messages:
        ins = keys_of(m, keys, D.IN)
        outs = keys_of(m, keys, D.OUT)
        assert len(outs) <= 1
        names = [x.name for x in m.parameters if x.adornment != D.NIL]
        choices = []
        for name in names:
            n = palette if name in keys and name not in root else 1
            size = domain_size(datatypes[name])
            if size is not None:
                n = min(n, size)
            choices.append([synthetic_value(datatypes[name], name, i) for i in range(n)])
        for vals in product(*choices):
            vs = dict(zip(names, vals, strict=True))
            event = Instance(m.name, vs)
            read = tuple(sorted((k, vs[k]) for k in ins))
            whole = tuple(sorted((k, vs[k]) for k in ins | outs))
            bit = 1 << len(events)
            for role in (m.sender, m.receiver):
                incident[role] |= bit
            events.append(event)
            reads.append(read)
            writes.append(whole)
            nodes.update((read, whole))
            if outs:
                assert whole not in parents or parents[whole] == read
                parents[whole] = read
    positions = {n: i for i, n in enumerate(sorted(nodes))}
    addresses = sorted(nodes)
    edges = [(positions[a], positions[b]) for a, b in parents.items() if b]

    @cache
    def compatible_schemas(mask: int, pos: int) -> frozenset[str]:
        return frozenset(e.message for i, e in enumerate(events) if mask & (1 << i)
                         and all(k not in e.values or e.values[k] == v for k, v in addresses[pos]))

    def crossing_down(seen_at_parent: frozenset[str], parent: int, child: int) -> set[str]:
        (extra,) = dict(addresses[child]).keys() - dict(addresses[parent]).keys()
        return {name for name in seen_at_parent if all(x.name != extra for x in schemas[name].parameters)}

    def local(mask: int, role: str) -> History:
        both = mask & incident[role]
        return History(tuple(e for i, e in enumerate(events) if both & (1 << i)))

    start = [-1] * len(nodes)
    start[positions[()]] = 0
    pending = deque([tuple(start)])
    seen = set(pending)
    bad = set()
    while pending:
        state = pending.popleft()
        all_rows = 0
        for bits in state:
            if bits >= 0:
                all_rows |= bits
        successors = []
        for i, e in enumerate(events):
            a, b = positions[reads[i]], positions[writes[i]]
            bit = 1 << i
            if state[a] < 0 or all_rows & bit or (a != b and state[b] >= 0):
                continue
            m = schemas[e.message]
            if blockers(p, local(state[a], m.sender), e):
                continue
            more = blockers(p, local(all_rows, m.sender), e)
            if more:
                assert any(x.reason == Block.UNEXPECTED_NIL for x in more), (p.name, e, more)
                bad.add(e.message)
                continue
            for role in (m.sender, m.receiver):
                insert(p, local(all_rows, role), e)
            changed = list(state)
            if reads[i]:  # Open writes only the root.
                changed[a] |= bit
            changed[b] = (state[a] | bit) if a != b else changed[a]
            before = compatible_schemas(state[a], a)
            expected = before if a == b else crossing_down(before, a, b)
            assert compatible_schemas(changed[b], b) == expected | {e.message}
            successors.append(tuple(changed))
        for child, parent in edges:
            if state[child] < 0:
                continue
            for src, dst in ((parent, child), (child, parent)):
                merged = state[src] | state[dst]
                if merged == state[dst]:
                    continue
                transfer = compatible_schemas(state[src], src)
                if src == parent:
                    transfer = crossing_down(transfer, parent, child)
                assert compatible_schemas(merged, dst) == compatible_schemas(state[dst], dst) | transfer
                # Every row on this prefix belongs to the same coherent eager replay.
                for role in incident:
                    h = local(state[dst], role)
                    for e in local(merged ^ state[dst], role).instances:
                        h = insert(p, h, e)
                changed = list(state)
                changed[dst] = merged
                successors.append(tuple(changed))
        for target in successors:
            if target not in seen:
                if len(seen) == CAP:
                    return len(seen), False, bad
                seen.add(target)
                pending.append(target)
    return len(seen), True, bad


def main() -> None:
    fixtures = json.loads((ROOT / "tests/wire/vectors/history.json").read_text())["protocols"]
    names: Sequence[str] = ("SiblingKeys", "SiblingEnable", "PingPongRounds", "NilShared", "InFlightNil", "DoneStuck")
    sources = ["\n".join(fixtures[name]["charter"]) for name in names] + [STOP, LEARNED, CYCLE, SIBLING]
    for source in sources:
        (p,) = Charters().compile(source).values()
        safety, _ = verdicts(p, max_states=CAP)
        if safety.verdict != "safe":
            print(p.name, "outside safety hypothesis:", safety.verdict)
            continue
        missed = uncertified(p)
        for limit in (1, 2):
            count, finished, bad = walk(p, limit)
            assert bad <= {t[0] for t in missed}
            print(p.name, limit, count, "finished" if finished else "capped",
                  "uncertified:", sorted(missed), "first eager failures:", sorted(bad), flush=True)


if __name__ == "__main__":
    main()
