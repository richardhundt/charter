"""Directed one-line checks for visibility, grounding, and mixed mint scopes.

Run with _venv/bin/python -B experiments/line_seed_checks.py.
"""

import json
from pathlib import Path
import signal

if __name__ == "__main__":
    signal.alarm(15)

from charter.ail import CharterError, Charters
from charter.verifier.history import Block, History, Instance, Refused, blockers, insert


VECTORS = Path(__file__).resolve().parents[1] / "tests/wire/vectors"
STEP_CAP = 16
SPLIT_SEED = """protocol SplitSeed {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; v: String @external; p: String; }
  messages { a -> b.X { in id; in v; out p; } b -> a.Y { in id; in v; out p; } }
}"""
LOST_HOME = """protocol LostHome {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; r: String @key; q: String; p: String; }
  messages {
    a -> b.Mint { in id; out r; out q; }
    b -> a.Use { in id; in q; out p; }
  }
}"""
CO_OUTPUT = """protocol CoOutput {
  roles { a: Agent; b: Agent; }
  bindings { t: String @key @external; r: String @key; z: String; }
  messages { a -> b.Mint { in t; out r; out z; } b -> a.Use { in t; in r; out z; } }
}"""


def charter(file, name):
    return "\n".join(json.loads((VECTORS / file).read_text())["protocols"][name]["charter"])


class Line:
    def __init__(self, source, seeds=None):
        self.protocol, = Charters().compile(source).values()
        assert not self.protocol.key_integrity().violations
        self.schemas = {m.name: m for m in self.protocol.messages}
        self.seeds = seeds or {}
        self.line = []
        self.probes = 0

    def view(self, role):
        return History(tuple(t for t in self.line
                             if role in (self.schemas[t.message].sender, self.schemas[t.message].receiver)),
                       self.seeds.get(role, {}))

    def probe(self, name, values, blocked=(), refused=(None, None), append=False):
        self.probes += 1
        assert self.probes <= STEP_CAP
        t = Instance(name, values)
        m = self.schemas[name]
        sender_view = self.view(m.sender)
        found = tuple((b.parameter, b.reason) for b in blockers(self.protocol, sender_view, t))
        assert found == tuple((p, Block.UNEXPECTED_OUTPUT) for p in blocked), (name, found)
        reasons = []
        for view in (sender_view, self.view(m.receiver)):
            try:
                insert(self.protocol, view, t)
                reasons.append(None)
            except Refused as err:
                reasons.append((err.code.value, err.detail))
        assert tuple(reasons) == refused, (name, reasons)
        if append:
            assert not blocked and t not in self.line
            self.line.append(t)  # Literal S, even for the refused SplitSeed receipt.


def split_seed():
    seeds = {"a": {"id": "I", "v": "1"}, "b": {"id": "I", "v": "2"}}
    line = Line(SPLIT_SEED, seeds)
    line.probe("X", {"id": "I", "v": "1", "p": "P"},
               refused=(None, ("Inconsistent", "initial knowledge")), append=True)
    line.probe("Y", {"id": "I", "v": "2", "p": "Q"},
               refused=(("Inconsistent", "X"), ("Inconsistent", "initial knowledge")), append=True)
    common = Line(SPLIT_SEED, {role: seeds["a"] for role in seeds})
    common.probe("X", {"id": "I", "v": "1", "p": "P"}, append=True)
    common.probe("Y", {"id": "I", "v": "1", "p": "P"}, blocked=("p",))


def lost_home():
    # Changed in this copy on 2026-11-29: key integrity became a rule of the model (MSG-8),
    # and the compiler refuses LostHome.  As the proof reader wrote it, the check made the
    # protocol and walked four sends: Mint(r0, A), Mint(r1, B), Use(A, P), and then Use(B, Q),
    # which was enabled, doubled p, and was refused by both insertions
    # (docs/theory/one_line_safety_proofs.md, section 1).  That run is why the rule is needed.
    try:
        Charters().compile(LOST_HOME)
    except CharterError as refused:
        assert refused.rules == ["MSG-8"] and "'Use' mentions 'q'" in refused.message
    else:
        raise AssertionError("LostHome compiled")


def two_parents():
    def prefix():
        line = Line(charter("rounds.json", "TwoParents"))
        line.probe("Open", {"id": "I"}, append=True)
        line.probe("Side", {"id": "I", "s": "s0"}, append=True)
        return line

    id_mint = {"id": "I", "r": "r0"}
    side_mint = {**id_mint, "s": "s0"}
    line = prefix()
    line.probe("FromId", id_mint, append=True)
    line.probe("FromS", side_mint, blocked=("r",))
    line.probe("FromS", {**side_mint, "r": "r1"}, append=True)
    line = prefix()
    line.probe("FromS", side_mint, append=True)
    line.probe("FromId", id_mint, blocked=("r",))
    line.probe("FromId", {**id_mint, "r": "r1"}, append=True)


def seen_first():
    source = charter("safety.json", "SeenFirst").replace("c -> b.Y", "c -> a.Y")
    line = Line(source)
    branch = {"t": "T", "s": "s0"}
    line.probe("Open", {"t": "T"}, append=True)
    line.probe("X", {**branch, "r": "r0", "x": "X"}, append=True)
    line.probe("Ack", {**branch, "k": "K"}, append=True)
    line.probe("Go", {**branch, "k": "K", "g": "G"}, append=True)
    line.probe("Y", {**branch, "g": "G", "r": "r0", "y": "Y"}, blocked=("r",))
    line.probe("Y", {**branch, "g": "G", "r": "r1", "y": "Y"}, append=True)
    line.probe("X", {**branch, "r": "r1", "x": "X1"}, blocked=("r", "s"))
    line.probe("X", {"t": "T", "s": "s1", "r": "r0", "x": "X2"}, append=True)


def co_output():
    line = Line(CO_OUTPUT, {role: {"t": "T"} for role in ("a", "b")})
    line.probe("Mint", {"t": "T", "r": "R", "z": "Z"}, append=True)
    line.probe("Use", {"t": "T", "r": "R", "z": "Z"}, blocked=("z",))


if __name__ == "__main__":
    for check in (split_seed, lost_home, two_parents, seen_first, co_output):
        check()
        print(check.__name__, "passed")
