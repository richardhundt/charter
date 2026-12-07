"""Finite peer/L differential check of the peer completion proof.

Run with the research checkout's src and experiments/peer_records on PYTHONPATH.
The draft evaluator is Claude's draft_rules.Peer. L uses native is_enabled,
insert and is_done. No safety-search alarm truncates the concrete graphs.
"""
from collections import defaultdict, deque
from functools import lru_cache
from itertools import product
from pathlib import Path
import signal
import sys

from draft_rules import Peer
from charter.ail import Charters
from charter.verifier.history import History, Instance, Refused, insert, is_done, is_enabled
from charter.verifier.search import safety_under_lost
from charter.verifier.synthetic import domain_size, synthetic_value


def expired(*_):
    raise SystemExit("55-second wall-clock limit")


signal.signal(signal.SIGALRM, expired)
signal.alarm(55)
CAP = 3000
protocols = Charters().compile(Path(__file__).with_name("cases.charter").read_text())


def don(protocol, seed, slots):
    """DON-1 from emitted slots. Enumerate whole tuples independently of L's joins."""
    entry = set(protocol.entry_keys())
    keys = [x.name for x in protocol.parameters if x.key]
    required = [x for x in protocol.parameters if not (x.key or x.private or x.nilable)]
    rows = ([seed] if seed else []) + [{**s["keys"], **s["in"], **s["out"]} for s in slots]
    task = any(entry <= row.keys() for row in rows)
    begun = [{k: row[k] for k in keys if k in row} for row in rows if entry & row.keys()]
    values = [set(b[k] for b in begun if k in b) for k in keys]
    whole = []
    for assignment in product(*values):
        v = dict(zip(keys, assignment))
        matching = [b for b in begun if all(v[k] == w for k, w in b.items())]
        if matching and set().union(*(b.keys() for b in matching)) == set(keys):
            whole.append(v)
    integrity = protocol.key_integrity()
    unbound = [(v, p.name) for v in whole for p in required if not p.external
               and not any(p.name in row and all(k in row and row[k] == v[k]
                           for k in integrity.places[p.name]) for row in rows)]
    unextended = [b for b in begun if not any(all(v[k] == w for k, w in b.items()) for v in whole)]
    return task and bool(whole) and not unbound and not unextended, whole, unbound, unextended


def reachable(initial, edges):
    seen = set(initial)
    todo = list(seen)
    while todo:
        for j in edges[todo.pop()]:
            if j not in seen:
                seen.add(j)
                todo.append(j)
    return seen


def reverse(edges, count):
    before = [[] for _ in range(count)]
    for i, destinations in enumerate(edges):
        for j in destinations:
            before[j].append(i)
    return before


def walk(p):
    peer = Peer(p)
    rules = peer.r
    entries = set(p.entry_keys())
    roles = [role.name for role in p.roles]
    palette = {}
    for q in p.parameters:
        number = min(2, domain_size(q.type) or 2) if q.key and q.name not in entries else 1
        palette[q.name] = [synthetic_value(q.type, q.name, i) for i in range(number)]
    seed = {q.name: palette[q.name][0] for q in p.parameters if q.external}
    proposals = []
    for m in rules.messages.values():
        fields = [*m.taken, *m.read, *m.supplied]
        for choice in product(*(palette[k] for k in fields)):
            row = dict(zip(fields, choice))
            slot = {"message": m.name, "keys": {k: row[k] for k in m.carried_keys},
                    "in": {k: row[k] for k in m.read}, "out": {k: row[k] for k in m.produced}}
            proposals.append((m, slot, Instance(m.name, row)))

    sender = [roles.index(m.sender) for m,s,t in proposals]
    receiver = [roles.index(m.receiver) for m,s,t in proposals]
    slots = [s for m,s,t in proposals]
    instances = [t for m,s,t in proposals]

    @lru_cache(None)
    def record(mask):
        return {"seed": seed, "slots": [s for i,s in enumerate(slots) if mask & (1 << i)]}

    @lru_cache(None)
    def hist(mask):
        return History(tuple(t for i,t in enumerate(instances) if mask & (1 << i)), seed)

    @lru_cache(None)
    def send_test(mask, i):
        m, s, t = proposals[i]
        h = hist(mask)
        outcome = peer.decide(record(mask),m.name,{k:t.values[k] for k in m.taken},
                              {k:t.values[k] for k in m.supplied})
        changed = outcome["outcome"] == "accepted" and all(outcome[k] == v for k,v in s.items())
        enabled = False
        if t not in h.instances and is_enabled(p,h,t):
            try:
                enabled = insert(p,h,t).instances == (*h.instances,t)
            except Refused:
                pass
        assert enabled == changed, (p.name,"send",m.name,h,outcome,t,enabled)
        return enabled

    @lru_cache(None)
    def receipt_test(mask, i):
        s,t = slots[i], instances[i]
        h = hist(mask)
        outcome = peer.receive(record(mask),s)["outcome"]
        try:
            new = insert(p,h,t)
            l_word = "duplicate" if new == h else "accepted"
        except Refused:
            l_word = "refused"
        assert outcome == l_word, (p.name,"receive",s,h,outcome,l_word)
        return outcome

    start = tuple(0 for role in roles)
    index, states = {start: 0}, [start]
    async_edges, imm_edges = [], []
    goals, settled, st_of, increases, drops = set(), set(), {}, [], []
    tests = dict(send=0, delivery=0, held_retry=0)
    async_moves = []
    def put(s):
        if s not in index:
            assert len(states) < CAP,(p.name,"state cap")
            index[s] = len(states)
            states.append(s)
        return index[s]
    for here,S in enumerate(states):
        sent = 0
        for mask in S:
            sent |= mask
        ss = [j for j in range(len(proposals)) if sent & (1<<j)]
        records = {r:hist(mask) for r,mask in zip(roles,S)}
        present = [slots[j] for j in ss]
        assert all(S[sender[j]] & (1<<j) for j in ss)
        assert not peer.breaks_rec_11(seed,present) and not peer.breaks_rec_13(seed,present)
        assert not peer.second_productions(present),(p.name,here)
        yes = don(p,seed,present)[0]
        assert is_done(p,records) == yes,(p.name,"don",S)
        if yes:
            goals.add(here)
        normal = list(S)
        pending = []
        ae,ie,events = [],[],[]
        for j in ss:
            to = receiver[j]
            word = receipt_test(S[to],j)
            if S[to] & (1<<j):
                assert word == "duplicate"
                tests["held_retry"] += 1
            else:
                assert word == "accepted"
                tests["delivery"] += 1
                pending.append(j)
                nxt=list(S)
                nxt[to] |= 1<<j
                ae.append(put(tuple(nxt)))
                events.append(("receive",j))
                normal[to] |= 1<<j
        if not pending:
            settled.add(here)
        # Given successful individual edges at EVERY reached subset, every ordering
        # of its remaining deliveries is tested inductively without factorial replay.
        st_of[here] = tuple(normal)
        for j,(m,s,t) in enumerate(proposals):
            tests["send"] += 1
            fr = sender[j]
            if not send_test(S[fr],j):
                continue
            after = list(S)
            after[fr] |= 1<<j
            ae.append(put(tuple(after)))
            events.append(("send",j))
            if not pending:
                to = receiver[j]
                assert receipt_test(after[to],j) == "accepted"
                after[to] |= 1<<j
                ie.append(put(tuple(after)))
        async_edges.append(ae); imm_edges.append(ie); async_moves.append(events)
    assert all(value in index and index[value] in settled for value in st_of.values())
    for i,paths in enumerate(async_edges):
        for j,(action,slot) in zip(paths,async_moves[i]):
            if action == "receive":
                assert (i in goals) == (j in goals)
            elif (i in goals) != (j in goals):
                (increases if j in goals else drops).append((i,j,slot))
    all_good = reachable(goals,reverse(async_edges,len(states)))
    imm_good = reachable(goals,reverse(imm_edges,len(states)))
    one_record = reachable([0],imm_edges)
    assert (len(all_good)==len(states)) == all(index[x] in all_good for x in st_of.values())
    retry_only = (settled & all_good)-imm_good
    if p.name == "RetryCross":
        assert 0 in retry_only
    if p.name == "UnseenRound":
        assert drops
        i,j,which = drops[0]
        rows = [s for n,s in enumerate(slots) if any(mask & 1<<n for mask in states[j])]
        yes, whole, unbound, unextended = don(p,seed,rows)
        assert not yes and unbound and not unextended
        print("UnseenRound after loss:",slots[which]["message"],"whole",whole,"unbound",unbound,"unextended",unextended)
    print(p.name,"states",len(states),"done",len(goals),"peer-bad",len(states)-len(all_good),
          "settled",len(settled),"immediate",len(one_record),"immediate-bad",len(one_record-imm_good),
          "late-only",len(retry_only),"gains/losses",len(increases),len(drops),tests)
    return len(states),tests

totals=defaultdict(int)
states_total=0
for name,p in protocols.items():
    n,c = walk(p)
    states_total += n
    for k,v in c.items():
        totals[k]+=v
print("TOTAL",len(protocols),states_total,dict(totals))

# Unconstrained seed/entry quantification. Equalities are on values of the same key.
p=protocols["SeedMismatch"]
peer=Peer(p)
s={"t":"T"}; start=peer.first(s); h=History((),s)
assert peer.decide(start,"Finish",{"t":"J"},{"g":"G"})["outcome"] == "refused"
assert not don(p,s,[])[0] and not is_done(p,{"a":h,"b":h})
right=Instance("Finish",{"t":"T","g":"G"})
assert is_enabled(p,h,right) and is_done(p,{"a":insert(p,h,right),"b":h})
print("SeedMismatch: wrong E=J blocked and empty state undone; matching E=T can finish.")

# Native slot lists retain append order even when the sets and observations coincide.
p=protocols["ReceiveOrder"]; peer=Peer(p)
a=peer.first({"t":"T"}); bs=a
def transmit(r,name,field):
    result=peer.decide(r,name,{"t":"T"},{field:field.upper()})
    assert result["outcome"]=="accepted"
    return peer.apply(r,result),{k:result[k] for k in ["message","keys","in","out"]}
a,x=transmit(a,"X","x"); a,y=transmit(a,"Y","y")
def ordered(ds):
    b=bs
    for d in ds:
        o=peer.receive(b,d); assert o["outcome"]=="accepted"; b=peer.apply(b,o)
    return [s["message"] for s in b["slots"]]
assert ordered([x,y])==["X","Y"] and ordered([y,x])==["Y","X"]
print("ReceiveOrder: sender [X,Y], receiver [X,Y] or [Y,X], same sent set.")

for name in ["CrossStuck","CrossMended","CrossStuckFinite","RetryCross","PartialPickW","SeedMismatch","ReceiveOrder","UnseenRound"]:
    v=safety_under_lost(protocols[name],max_states=3000)
    print("actual L safety report",name,v.verdict.value,v.by.value)
print("All assertions passed.")
