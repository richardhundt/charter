"""Way 1 (Richard, 2026-12-01): each message has each entry key, and a caller gives a message
to the record that has the message's values for the entry keys.

For each protocol of the given charter files that has the rule, walk every state of agents
that each keep one record for each enactment, with two values of each parameter that is not
external, any order of deliveries.  At each step:

  1. the record of the enactment never answers `another enactment`;
  2. no accepted message has a key among its inputs and mints an entry key;
  3. the outcome on the record of the enactment is the outcome on everything the agent has
     of the protocol, with the rule OUT-7 taken out (way 2);
  4. the record of each agent for each enactment keeps REC-11 and REC-13;
  5. for each enactment with no second production among its sent messages, the list of the
     slots of all the agents keeps REC-11 and REC-13.

Bounded: an alarm of 240 seconds, and for each walk at most CAP states and at most TRIED transactions tried.
Run from the repository root:
    PYTHONPATH=src:experiments/peer_records _venv/bin/python -B experiments/peer_records/way1_checks.py \
        experiments/peer_records/cases.charter experiments/peer_records/way1_candidates.charter tests/wire/protocols/*.charter

Claude's, 2026-12-01.  It uses draft_rules.py, a reading of the draft, not the engine.
way1_checks.txt is what it printed.
"""
from __future__ import annotations

import json
import signal
import sys
import time
from itertools import product
from pathlib import Path

signal.signal(signal.SIGALRM, lambda *_: sys.exit("240-second limit"))
signal.alarm(240)

from charter.ail import Charters
from charter.verifier.synthetic import domain_size, synthetic_value

from draft_rules import Peer

CAP = 3_000
TRIED = 150_000


class NoEnactment(Peer):
    """Way 2: the rules with OUT-7 taken out."""

    def another_enactment(self, record, m, keys):
        return []


def load(paths: list[str]) -> tuple[dict, list[str]]:
    found, failed = {}, []
    for path in paths:
        try:
            compiled = Charters().compile(Path(path).read_text())
        except Exception as error:  # a fixture that is refused on purpose
            failed.append(f"{path}: {type(error).__name__}")
            continue
        for name, protocol in compiled.items():
            found.setdefault(protocol.content_hash, (name, protocol))
    return dict(sorted(found.values())), failed


def lacking(protocol) -> list[str]:
    entry = set(protocol.entry_keys())
    return [m.name for m in protocol.messages if entry - {c.name for c in m.parameters}]


def domain(p) -> list:
    size = domain_size(p.type)
    return [synthetic_value(p.type, p.name, n) for n in range(1 if p.external else min(size or 2, 2))]


def ident(slot: dict) -> str:
    return json.dumps(slot, sort_keys=True)


def walk(name: str, p) -> dict:
    e, loose = Peer(p), NoEnactment(p)
    entry = sorted(e.r.entry)
    roles = [r.name for r in p.roles]
    values = {q.name: domain(q) for q in p.parameters}
    seed = {q.name: values[q.name][0] for q in p.parameters if q.external}
    slots: dict[str, dict] = {}
    start = (tuple(() for _ in roles), frozenset())
    seen = {start}
    todo = [start]
    tally = {"states": 1, "enactments": 0, "accepted sends": 0, "delivery conflicts": 0, "states with a second production": 0, "closed": True}
    tried = 0
    accepted: set[str] = set()
    enactments: set[str] = set()

    def of(slot_keys: dict) -> str:
        return json.dumps({k: slot_keys[k] for k in entry}, sort_keys=True)

    def record(ids, enactment: str | None) -> dict:
        return {"seed": seed, "slots": [slots[i] for i in ids if enactment is None or of(slots[i]["keys"]) == enactment]}

    def push(state) -> None:
        key = (tuple(tuple(sorted(r)) for r in state[0]), state[1])
        if key in seen:
            return
        if len(seen) >= CAP:
            tally["closed"] = False
            return
        seen.add(key)
        todo.append(state)
        tally["states"] += 1
        double = False
        for enactment in {of(slots[i]["keys"]) for i in state[1]}:
            for ids in state[0]:
                mine = record(ids, enactment)["slots"]
                assert not e.breaks_rec_11(seed, mine) and not e.breaks_rec_13(seed, mine), (name, "check 4")
            everything = record(sorted({i for ids in state[0] for i in ids}), enactment)["slots"]
            assert not e.breaks_rec_11(seed, everything), (name, "check 5, REC-11")
            if e.second_productions(record(sorted(state[1]), enactment)["slots"]):
                double = True
            else:
                assert not e.breaks_rec_13(seed, everything), (name, "check 5, REC-13")
        if double:
            tally["states with a second production"] += 1

    def same(a: dict, b: dict) -> bool:
        return a["outcome"] == b["outcome"] and a.get("reasons") == b.get("reasons") and a.get("collisions") == b.get("collisions")

    while todo:
        if tried >= TRIED:
            tally["closed"] = False
            break
        records, sent = todo.pop()
        for at, role in enumerate(roles):
            for m in e.r.messages.values():
                if m.sender != role:
                    continue
                for chosen in product(*[values[k] for k in m.taken], *[values[k] for k in m.supplied]):
                    keys = dict(zip(m.taken, chosen[:len(m.taken)], strict=True))
                    out = dict(zip(m.supplied, chosen[len(m.taken):], strict=True))
                    tried += 1
                    enactment = of({**keys, **out})
                    outcome = e.decide(record(records[at], enactment), m.name, keys, out)
                    assert not any(why == "another enactment" for _, why in outcome.get("reasons", [])), (name, "check 1")
                    assert same(outcome, loose.decide(record(records[at], None), m.name, keys, out)), (name, "check 3, send", m.name, keys, out)
                    if outcome["outcome"] != "accepted":
                        continue
                    assert not (m.taken and set(m.minted) & set(entry)), (name, "check 2", m.name)
                    tally["accepted sends"] += 1
                    accepted.add(m.name)
                    enactments.add(enactment)
                    slot = {part: outcome[part] for part in ("message", "keys", "in", "out")}
                    slots[ident(slot)] = slot
                    grown = list(records)
                    grown[at] = (*records[at], ident(slot))
                    push((tuple(grown), sent | {ident(slot)}))
        for i in sent:
            at = roles.index(e.r.messages[slots[i]["message"]].receiver)
            enactment = of(slots[i]["keys"])
            outcome = e.receive(record(records[at], enactment), slots[i])
            assert outcome["outcome"] != "refused", (name, "check 1, delivery")
            assert same(outcome, loose.receive(record(records[at], None), slots[i])), (name, "check 3, delivery")
            if outcome["outcome"] == "conflict":
                tally["delivery conflicts"] += 1
            if outcome["outcome"] == "accepted":
                grown = list(records)
                grown[at] = (*records[at], i)
                push((tuple(grown), sent))
    tally["enactments"] = len(enactments)
    tally["never accepted"] = sorted(set(e.r.messages) - accepted)
    return tally


protocols, failed = load(sys.argv[1:])
print(f"{len(sys.argv) - 1} files, {len(protocols)} distinct protocols, {len(failed)} files that do not compile")
refused = {name: lacking(p) for name, p in protocols.items() if lacking(p)}
print(f"without the rule (a message lacks an entry key): {len(refused)}")
for name, messages in refused.items():
    print(f"    {name}: {', '.join(messages)}")
print(f"== bounded walks of the {len(protocols) - len(refused)} with the rule: two values of each parameter that is not external, at most {CAP} states and {TRIED} transactions tried each")
started = time.monotonic()
closed = 0
for name, p in protocols.items():
    if name in refused:
        continue
    t = walk(name, p)
    closed += t["closed"]
    print(f"{name:28} states {t['states']:5}{'' if t['closed'] else ' (not closed)':13} enactments {t['enactments']:2}  accepted sends {t['accepted sends']:6}"
          f"  delivery conflicts {t['delivery conflicts']:5}  states with a second production {t['states with a second production']:5}"
          f"{'  never accepted: ' + ', '.join(t['never accepted']) if t['never accepted'] else ''}")
print(f"walks: {time.monotonic() - started:.0f} s; {closed} closed; all assertions passed")
