"""Check full finite completion graphs, entry priority, and the five actual row bindings.
Run with the engine named on the command line. Time cap 25 seconds, graph cap 2,000.
"""
from collections import deque
from itertools import product
import json
import signal
import sys

from charter.engine import Engine
from charter.engine.engine import _joins
from charter.engine.reading import Reading
# Changed by Claude, 2026-11-30: the two scripts beside this one have these names in this folder.
# The proof reader's lines were "from completion import ..." and "from reverse_completion import ...".
from mint_once_completion import CHOSEN, STAMP, accept, ask, compile_one, transaction
from mint_once_reverse_completion import CHARTER as SAVE

RIVAL = """protocol RivalRoot {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { k: String @key; }
  messages { a -> b.X { out k; } c -> b.Y { out k; } }
}"""

def graph(source, seed, submissions, templates=False, ordered=False):
    engine = Engine(compile_one(source))
    first = engine.initial_record(seed)
    txs = [transaction(first, *item) for item in submissions]
    roles = {engine.rules.messages[x["message"]].sender for x in txs}
    def key(record):
        slots = [json.dumps(s, sort_keys=True) for s in record["slots"]]
        return tuple(slots if ordered else sorted(slots))
    queue = deque([first])
    seen = {key(first)}
    reverse = {}
    good = set()
    while queue:
        record = queue.popleft()
        node = key(record)
        if engine.done(record):
            good.add(node)
        offered = None
        if templates:
            offered = [(t["message"], t["keys"]) for role in roles for t in engine.enabled(record,role)]
        for x in txs:
            if offered is not None and (x["message"],x["keys"]) not in offered:
                continue
            answer = engine.decide(record,x)
            if answer["outcome"] != "accepted":
                continue
            after = engine.apply(record,answer)
            child = key(after)
            reverse.setdefault(child,set()).add(node)
            if child not in seen:
                seen.add(child)
                assert len(seen) <= 2000
                queue.append(after)
    queue = deque(good)
    while queue:
        for parent in reverse.get(queue.popleft(), ()):
            if parent not in good:
                good.add(parent)
                queue.append(parent)
    return seen, good

def finite(old):
    t = {"t":"T"}
    k = {"k":"K"}
    rs = [{"r":s} for s in ("0","1")]
    starts = [("Start",t,r) for r in rs]
    stamps = [("Stamp",t|r,k) for r in rs]
    inputs = [("Seed",{},t),("Both",{},t|k),*starts,*stamps]
    full, good = graph(STAMP,{},inputs,ordered=True)
    offered, offered_good = graph(STAMP,{},inputs,templates=True,ordered=True)
    assert (len(good),len(full)) == ((25,25) if old else (11,19))
    assert (len(offered_good),len(offered)) == (11,19)
    if not old:
        assert full == offered and good == offered_good
    print(f"HeldEntryStamp: {len(good)}/{len(full)} ordered records completable, {len(offered_good)}/{len(offered)} by templates.")
    sides = [(name,t|r,k) for name,r in product(("Left","Right"),rs)]
    fins = [(name,t,{"p":"P"}) for name in ("FinB","FinC")]
    inputs = [("Root",{},k),("Source",t,{"g":"G"}),("Link",t|k,{}),*starts,*sides,*fins]
    full, good = graph(SAVE,t,inputs)
    assert (full == good) == (not old)
    print(f"SaveOneFinisher: {len(good)}/{len(full)} distinct slot sets can reach done.")

def chosen_rows():
    e = Engine(compile_one(CHOSEN))
    s = e.initial_record({})
    i = {"id":"I"}
    p = {"pick":"P"}
    r1, r2 = {"r":"1"}, {"r":"2"}
    for name, keys, out in [("Open",{},i),("Round",i,r1),("Round",i,r2)]:
        s = accept(e,s,name,keys,out)
    assert all(ask(e,s,"Pick",i|r,p)["outcome"] == "accepted" for r in (r1,r2))
    s = accept(e,s,"Pick",i|r2,p)
    unopened = ask(e,s,"Pick",i|{"r":"3"},p)
    assert unopened == {"outcome":"refused","reasons":[{"parameter":"r","reason":"unknown"}]}
    s = accept(e,s,"Close",i|p,{"result":"R"})
    rows = Reading(e.rules,s).rows()
    # Changed on 30 November 2026: a record has one value for each entry
    # key (REC-11), DON-1 is written for one task, and the engine no longer
    # has `_tasks` and `_is_of`.  Before, the three lines were:
    #   tasks = e._tasks(rows)
    #   assert tasks == [i|p]
    #   begun = [{key:row[key] for key in e.rules.keys if key in row} for row in rows if e._is_of(row,tasks[0])]
    assert e._has_task(rows)
    assert [{key:row[key] for key in e.rules.entry} for row in rows if all(key in row for key in e.rules.entry)][0] == i|p
    begun = e._bindings(rows)
    assert begun == [i,i|r1,i|r2,i|r2|p,i|p]
    whole = [b for b in _joins(begun) if set(b) == set(e.rules.keys)]
    assert len(whole) == 2 and i|r1|p in whole and i|r2|p in whole
    assert all(e._bound(rows,"result",b) for b in whole) and e.done(s)
    print("ChosenRound: 5 begun bindings, 2 whole bindings, result bound in both.")

def other():
    e = Engine(compile_one(RIVAL))
    s = accept(e,e.initial_record({}),"X",{},{"k":"K"})
    assert not e.enabled(s,"c")
    assert ask(e,s,"X",{},{"k":"K"})["outcome"] == "duplicate"
    assert ask(e,s,"Y",{},{"k":"K"})["outcome"] == "conflict"
    assert ask(e,s,"Y",{},{"k":"J"})["reasons"] == [{"parameter":"k","reason":"another enactment"}]
    print("RivalRoot: same k conflicts despite no template, different k refused at OUT-7.")

if __name__ == "__main__":
    signal.alarm(25)
    # Added by Claude, 2026-11-30, and nothing else in this function: with no argument the engine on the
    # import path is taken to be E' (the engine with OUT-11), which is what this repository has.  The
    # proof reader ran the script once with E, from the source at edcc0f3, and once with Eprime.
    if len(sys.argv) == 1:
        sys.argv.append("Eprime")
    assert len(sys.argv) == 2 and sys.argv[1] in {"E","Eprime"}
    finite(sys.argv[1] == "E")
    chosen_rows()
    other()
