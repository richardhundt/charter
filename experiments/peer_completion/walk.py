"""Completion for peers, by a bounded walk, beside completion on one record.

Claude's, 2026-12-01, for the draft of sections 8.3 and 8.4 for the peer model
(docs/section-8-for-peers.md) and the thirteenth proof question.

For each protocol of the given charter files that has each entry key in each message:
one enactment (one value of each entry key and of each external parameter), two values of
each other key, one value of each non-key.  Each agent keeps its own record.  The walk
has every peer state: every accepted send, and every delivery in any order.

  safe, in the walk        no state has a second production
  done                     LoST's `is_done` for the histories of the agents (the eleventh answer,
                           section 6 (c): the answer of DON-1 for the list of the sent messages)
  completes, in the walk   from each state, a done state is reached
  settled state            each sent message is in the record of its receiver
  one record               the settled states that are reached when each message is delivered
                           at the moment it is sent; "completes on one record, in the walk" is:
                           from each of them, a done state is reached in that way

It prints also the verdict of the reference verifier: safety under LoST, completion on one record, and
the checks that show the protocol safe (`transfer` is safety under LoST; the other two are for one record).
"not safe (n)" is: n states of the walk have a second production.
The last column is the check on the declarations of the thirteenth answer, section 4 (`no_late_blocker`).
Where it holds, for a walk that closed with no second production, the script asserts that the answer
for peers and the answer with each message delivered at once are equal.

Two values of a key of a round can give out: a state can be stuck in the walk because no third
value exists.  The column "values left" says whether that can be the reason.

Bounded: an alarm of 240 seconds, and for each walk at most CAP states.
Run from the repository root:
    PYTHONPATH=src:experiments/peer_records _venv/bin/python -B experiments/peer_completion/walk.py <charter files>
The command that was run is at the head of walk.txt, which is what it printed.
It uses draft_rules.py, a reading of the draft of section 9, not the engine.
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
from charter.verifier.history import History, Instance, is_done
from charter.verifier.search import safety_under_lost
from charter.verifier.synthetic import domain_size, synthetic_value
from charter.verifier.verdict import verdict

from draft_rules import Peer

CAP = 12_000


def load(paths: list[str]) -> dict:
    found = {}
    for path in paths:
        try:
            compiled = Charters().compile(Path(path).read_text())
        except Exception as error:
            print(f"does not compile: {path}: {type(error).__name__}")
            continue
        for name, protocol in compiled.items():
            found.setdefault(protocol.content_hash, (name, protocol))
    named: dict = {}
    for digest, (name, protocol) in sorted(found.items(), key=lambda item: (item[1][0], item[0])):
        named[name if name not in named else f"{name}/{digest[7:11]}"] = protocol  # two protocols with one name
    return named


def lacking(protocol) -> bool:
    entry = set(protocol.entry_keys())
    return any(entry - {c.name for c in m.parameters} for m in protocol.messages)


def ident(value) -> str:
    return json.dumps(value, sort_keys=True)


def no_late_blocker(protocol) -> bool:
    """The check on the declarations of the thirteenth answer, section 4: for each message m and each
    message n that the sender of m receives, n has no parameter (as an input or as an output) that m
    adorns `out` or `nil`.  For a safe protocol it is sufficient for "completes" for peers and
    "completes" with each message delivered at once to agree."""
    from charter.model.models import Adornment
    for m in protocol.messages:
        forbidden = {c.name for c in m.parameters if c.adornment in (Adornment.OUT, Adornment.NIL)}
        for n in protocol.messages:
            if n.receiver == m.sender and forbidden & {c.name for c in n.parameters if c.adornment is not Adornment.NIL}:
                return False
    return True


def walk(p) -> dict:
    e = Peer(p)
    entry = set(e.r.entry)
    roles = [r.name for r in p.roles]
    values = {}
    for q in p.parameters:
        size = domain_size(q.type)
        count = min(size or 2, 2) if q.key and not q.external and q.name not in entry else 1
        values[q.name] = [synthetic_value(q.type, q.name, n) for n in range(count)]
    seed = {q.name: values[q.name][0] for q in p.parameters if q.external}
    slots: dict[str, dict] = {}
    start = (tuple(frozenset() for _ in roles), frozenset())
    index = {start: 0}
    states = [start]
    after: list[list[int]] = [[]]      # every send and every delivery
    at_once: list[list[int]] = [[]]    # a send and its delivery in one step, from a settled state
    closed = True

    def number(state) -> int | None:
        nonlocal closed
        if state in index:
            return index[state]
        if len(states) >= CAP:
            closed = False
            return None
        index[state] = len(states)
        states.append(state)
        after.append([])
        at_once.append([])
        return index[state]

    def record(ids) -> dict:
        return {"seed": seed, "slots": [slots[i] for i in sorted(ids)]}

    def receiver(i: str) -> int:
        return roles.index(e.r.messages[slots[i]["message"]].receiver)

    def settled(state) -> bool:
        return all(i in state[0][receiver(i)] for i in state[1])

    todo = 0
    while todo < len(states):
        here = todo
        records, sent = states[here]
        todo += 1
        for at, role in enumerate(roles):
            mine = record(records[at])
            for m in e.r.messages.values():
                if m.sender != role:
                    continue
                for chosen in product(*[values[k] for k in m.taken], *[values[k] for k in m.supplied]):
                    keys = dict(zip(m.taken, chosen[:len(m.taken)], strict=True))
                    out = dict(zip(m.supplied, chosen[len(m.taken):], strict=True))
                    outcome = e.decide(mine, m.name, keys, out)
                    if outcome["outcome"] != "accepted":
                        continue
                    slot = {part: outcome[part] for part in ("message", "keys", "in", "out")}
                    i = ident(slot)
                    slots[i] = slot
                    grown = list(records)
                    grown[at] = records[at] | {i}
                    sent_state = (tuple(grown), sent | {i})
                    n = number(sent_state)
                    if n is not None:
                        after[here].append(n)
                    if settled(states[here]):
                        to = receiver(i)
                        if e.receive(record(grown[to]), slot)["outcome"] == "accepted":
                            grown[to] = grown[to] | {i}
                            n = number((tuple(grown), sent | {i}))
                            if n is not None:
                                at_once[here].append(n)
        for i in sent:
            to = receiver(i)
            if i in records[to]:
                continue
            if e.receive(record(records[to]), slots[i])["outcome"] == "accepted":
                grown = list(records)
                grown[to] = records[to] | {i}
                n = number((tuple(grown), sent))
                if n is not None:
                    after[here].append(n)

    def done(state) -> bool:
        histories = {}
        for at, role in enumerate(roles):
            histories[role] = History(tuple(Instance(slots[i]["message"], e.row(slots[i])) for i in sorted(state[0][at])), seed)
        return is_done(p, histories)

    def good(edges: list[list[int]], goal: list[bool]) -> list[bool]:
        before: list[list[int]] = [[] for _ in states]
        for a, targets in enumerate(edges):
            for b in targets:
                before[b].append(a)
        found = list(goal)
        todo = [n for n, yes in enumerate(found) if yes]
        while todo:
            b = todo.pop()
            for a in before[b]:
                if not found[a]:
                    found[a] = True
                    todo.append(a)
        return found

    double = [bool(e.second_productions([slots[i] for i in sorted(s[1])])) for s in states]
    is_settled = [settled(s) for s in states]
    goal = [done(s) for s in states]
    can = good(after, goal)
    can_at_once = good(at_once, goal)
    one_record = [False] * len(states)
    one_record[0] = True
    todo_list = [0]
    while todo_list:
        a = todo_list.pop()
        for b in at_once[a]:
            if not one_record[b]:
                one_record[b] = True
                todo_list.append(b)
    used_up = {k for k in values if len(values[k]) == 2 and (domain_size(next(q for q in p.parameters if q.name == k).type) or 3) > 2}
    stuck = [n for n in range(len(states)) if not can[n]]
    return {
        "states": len(states), "closed": closed, "doubles": sum(double), "done": sum(goal),
        "stuck": len(stuck),
        "stuck sent": min((len(states[n][1]) for n in stuck), default=None),
        "one record": sum(one_record), "one record stuck": sum(1 for n in range(len(states)) if one_record[n] and not can_at_once[n]),
        "late only": sum(1 for n in range(len(states)) if is_settled[n] and can[n] and not can_at_once[n]),
        "values left": "no" if used_up else "yes",
        "example": [f"{slots[i]['message']}({', '.join(str(v) for v in slots[i]['keys'].values())})" for i in sorted(states[min(stuck, key=lambda n: len(states[n][1]))][1])] if stuck else None,
    }


print("command:", " ".join(sys.argv[1:]))
protocols = load(sys.argv[1:])
walked = {name: p for name, p in protocols.items() if not lacking(p)}
print(f"{len(protocols)} distinct protocols, {len(walked)} with each entry key in each message; at most {CAP} states each")
started = time.monotonic()
rows = []
for name, p in walked.items():
    t = walk(p)
    lost = safety_under_lost(p, max_states=3000)
    whole = verdict(p, max_states=3000)
    record_verdict = whole["completes"]["verdict"]
    record_safe = ", ".join(whole["safe"]["by"]) if whole["safe"]["shown"] else "not shown"
    if t["doubles"]:
        peers = f"not safe ({t['doubles']})"
    elif not t["closed"]:
        peers = "walk not closed"
    else:
        peers = "completes" if not t["stuck"] else f"stuck in {t['stuck']}"
    one = "-" if t["doubles"] or not t["closed"] else ("completes" if not t["one record stuck"] else f"stuck in {t['one record stuck']}")
    check = no_late_blocker(p)
    if check and not t["doubles"] and t["closed"]:
        assert (not t["stuck"]) == (not t["one record stuck"]), (name, "the check on the declarations holds, and the two answers differ")
    rows.append((name, t, lost.verdict.value, record_verdict, peers, one))
    print(f"{name:22} states {t['states']:6}  under LoST: {lost.verdict.value:8} peers, in the walk: {peers:16} one record, in the walk: {one:13} verifier, one record: {record_verdict:16} safe by: {record_safe:42}"
          f" settled states that need a late delivery {t['late only']:4}  values left: {t['values left']:3}  check on the declarations: {'holds' if check else 'fails'}")
    if t["stuck"] and not t["doubles"] and t["closed"]:
        print(f"{'':22} a stuck state with the fewest sent messages: {', '.join(t['example'])}")
print(f"walks: {time.monotonic() - started:.0f} s")
