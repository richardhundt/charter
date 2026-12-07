"""Rough census: which charter texts in the repo pass the two text checks of the forked-line note."""
import json, re, signal, subprocess, sys
signal.alarm(40)
sys.path.insert(0, "experiments")
from charter.ail import Charters
from charter.model.models import Adornment as D
from fork_line_certificate import uncertified

def one_line_gap(p):
    """Pairs (m, p, n): sender of m receives n, n carries a parameter m tests nil."""
    found = set()
    for m in p.messages:
        for g in (x.name for x in m.parameters if x.adornment == D.NIL):
            for n in p.messages:
                if n.receiver == m.sender and any(x.name == g and x.adornment != D.NIL for x in n.parameters):
                    found.add((m.name, g, n.name))
    return found

texts = {}
for f in subprocess.run(["git", "ls-files", "*.charter"], capture_output=True, text=True).stdout.split():
    texts[f] = open(f).read()
def strings(o):
    if isinstance(o, dict):
        for v in o.values(): yield from strings(v)
    elif isinstance(o, list):
        for v in o: yield from strings(v)
    elif isinstance(o, str) and re.search(r"protocol \w+\s*\{", o):
        yield o
for f in subprocess.run(["git", "ls-files", "tests/wire/vectors/*.json"], capture_output=True, text=True).stdout.split():
    for i, s in enumerate(strings(json.load(open(f)))):
        texts[f"{f}#{i}"] = s

seen, rows, failed = {}, [], 0
for src, text in texts.items():
    try:
        protos = Charters().compile(text)
    except Exception:
        failed += 1
        continue
    for name, p in protos.items():
        sig = (name, tuple((m.name, tuple((x.name, str(x.adornment)) for x in m.parameters)) for m in p.messages))
        if sig in seen: continue
        seen[sig] = src
        nils = sum(1 for m in p.messages for x in m.parameters if x.adornment == D.NIL)
        try:
            fork = uncertified(p)
        except Exception as e:
            fork = {("error", type(e).__name__, "")}
        rows.append((name, src.split("#")[0].split("/")[-1], len(p.messages), nils, len(fork), len(one_line_gap(p))))

print("texts", len(texts), "did not compile alone", failed, "distinct protocols", len(rows))
no_nil = [r for r in rows if r[3] == 0]
with_nil = [r for r in rows if r[3] > 0]
print("no nil at all:", len(no_nil))
print("with nil:", len(with_nil), "| fork check passes:", sum(1 for r in with_nil if r[4] == 0), "| one-line completion check passes:", sum(1 for r in with_nil if r[5] == 0), "| both:", sum(1 for r in with_nil if r[4] == 0 and r[5] == 0))
print("by source dir, real protocols (not wire vectors):")
for r in sorted(rows):
    if not r[1].endswith(".json"):
        print(f"  {r[0]:28} {r[1]:34} msgs {r[2]:2} nil {r[3]:2} fork-uncertified {r[4]:2} one-line-gaps {r[5]:2}")
