"""Claude's own run for the twelfth answer (docs/theory/enactment_key_proofs.md), 2026-12-01.

Agents that each keep one record for each enactment, on each protocol of the given charter
files that has each entry key in each message.  Two values of each parameter that is not
external, any order of deliveries.  At each state, for each role and each of its records,
and for the record with no slot:

  A. each accepted transaction has exactly one message template with its message and keys,
     by TPL-3 as the draft has it, and by TPL-3 with nothing about a minted entry key
     ("the short form"; section 6 (a) of the answer);
  B. each template of the draft's form is a template of the short form, and each template
     that only the short form has is of a message that mints an entry key, for a record
     that has a slot;
  C. for a record that has a slot: no template that only the short form has gets an accepted
     transaction; and a count of the templates for which no transaction that was tried is
     accepted, in the two forms.

And it counts the states with a second production (section 5 (b): `PartialPickW` has none).

Bounded: an alarm of 240 seconds, and for each walk at most CAP states and TRIED transactions.
Run from the repository root:
    PYTHONPATH=src _venv/bin/python -B experiments/enactment_key/own_checks.py \
        experiments/enactment_key/new_cases.charter experiments/enactment_key/cases.charter \
        experiments/enactment_key/way1_candidates.charter tests/wire/protocols/*.charter

It uses draft_rules.py of this folder (the copy that came back with the answer, equal to
experiments/peer_records/draft_rules.py), a reading of the draft and not the engine.
own_checks.txt is what it printed.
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

CAP = 1_500
TRIED = 100_000


class Short(Peer):
    """TPL-3 with statement 4 reading "the candidate that has K and the values of (3)"."""

    def entry_value(self, record, key):
        return False, None


def load(paths: list[str]) -> dict:
    found = {}
    for path in paths:
        for name, protocol in Charters().compile(Path(path).read_text()).items():
            found.setdefault(protocol.content_hash, (name, protocol))
    return dict(sorted(found.values()))


def lacking(protocol) -> bool:
    entry = set(protocol.entry_keys())
    return any(entry - {c.name for c in m.parameters} for m in protocol.messages)


def domain(p) -> list:
    size = domain_size(p.type)
    return [synthetic_value(p.type, p.name, n) for n in range(1 if p.external else min(size or 2, 2))]


def ident(value) -> str:
    return json.dumps(value, sort_keys=True)


def walk(name: str, p) -> dict:
    e, short = Peer(p), Short(p)
    entry = sorted(e.r.entry)
    roles = [r.name for r in p.roles]
    values = {q.name: domain(q) for q in p.parameters}
    seed = {q.name: values[q.name][0] for q in p.parameters if q.external}
    slots: dict[str, dict] = {}
    start = (tuple(() for _ in roles), frozenset())
    seen = {start}
    todo = [start]
    tally = {"states": 1, "accepted": 0, "doubles": 0, "templates": 0, "short only": 0, "dead": 0, "dead short": 0, "closed": True}
    tried = 0

    def of(keys: dict) -> str:
        return ident({k: keys[k] for k in entry})

    def record(ids, enactment: str) -> dict:
        return {"seed": seed, "slots": [slots[i] for i in ids if of(slots[i]["keys"]) == enactment]}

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
        if e.second_productions([slots[i] for i in sorted(state[1])]):
            tally["doubles"] += 1

    while todo:
        if tried >= TRIED:
            tally["closed"] = False
            break
        records, sent = todo.pop()
        for at, role in enumerate(roles):
            mine = sorted({of(slots[i]["keys"]) for i in records[at]})
            menus = {}
            for enactment in [None, *mine]:
                r = Peer.first(seed) if enactment is None else record(records[at], enactment)
                full = {ident(t) for t in e.templates(r, role)}
                brief = {ident(t) for t in short.templates(r, role)}
                assert full <= brief, (name, "check B, a template only in the draft's form")
                for t in brief - full:
                    m = e.r.messages[json.loads(t)["message"]]
                    assert set(m.minted) & set(entry) and r["slots"], (name, "check B", t)
                menus[enactment] = (r, full, brief, set(), set())
                if enactment is not None:
                    tally["templates"] += len(full)
                    tally["short only"] += len(brief - full)
            for m in e.r.messages.values():
                if m.sender != role:
                    continue
                for chosen in product(*[values[k] for k in m.taken], *[values[k] for k in m.supplied]):
                    tried += 1
                    keys = dict(zip(m.taken, chosen[:len(m.taken)], strict=True))
                    out = dict(zip(m.supplied, chosen[len(m.taken):], strict=True))
                    enactment = of({**keys, **out})
                    r, full, brief, used, used_short = menus[enactment if enactment in mine else None]
                    outcome = e.decide(r, m.name, keys, out)
                    if outcome["outcome"] != "accepted":
                        continue
                    template = ident({"message": m.name, "keys": keys, "in": outcome["in"], "supply": list(m.supplied)})
                    for menu, mark in ((full, used), (brief, used_short)):
                        matching = [t for t in menu if json.loads(t)["message"] == m.name and json.loads(t)["keys"] == keys]
                        assert matching == [template], (name, "check A", m.name, keys, matching)
                        mark.add(template)
                    tally["accepted"] += 1
                    slot = {part: outcome[part] for part in ("message", "keys", "in", "out")}
                    slots[ident(slot)] = slot
                    grown = list(records)
                    grown[at] = (*records[at], ident(slot))
                    push((tuple(grown), sent | {ident(slot)}))
            for enactment, (r, full, brief, used, used_short) in menus.items():
                if enactment is None:
                    continue  # the record with no slot: a value that no record has fills its templates
                assert not (brief - full) & used_short, (name, "check C, a template only of the short form has an accepted transaction")
                tally["dead"] += len(full - used)
                tally["dead short"] += len(brief - used_short)
        for i in sent:
            at = roles.index(e.r.messages[slots[i]["message"]].receiver)
            outcome = e.receive(record(records[at], of(slots[i]["keys"])), slots[i])
            if outcome["outcome"] == "accepted":
                grown = list(records)
                grown[at] = (*records[at], i)
                push((tuple(grown), sent))
    return tally


protocols = load(sys.argv[1:])
walked = {name: p for name, p in protocols.items() if not lacking(p)}
print(f"{len(protocols)} distinct protocols, {len(walked)} with each entry key in each message")
print(f"== at most {CAP} states and {TRIED} transactions tried each; the counts of templates are for the records that have a slot; 'dead' is a template for which no transaction that was tried is accepted")
started = time.monotonic()
closed = 0
for name, p in walked.items():
    t = walk(name, p)
    closed += t["closed"]
    print(f"{name:22} states {t['states']:5}{'' if t['closed'] else ' (not closed)':13} accepted sends {t['accepted']:6}  states with a second production {t['doubles']:5}"
          f"  templates {t['templates']:6}, dead {t['dead']:5}  only in the short form {t['short only']:5}, dead in the short form {t['dead short']:5}")
print(f"walks: {time.monotonic() - started:.0f} s; {closed} closed; all assertions passed")
