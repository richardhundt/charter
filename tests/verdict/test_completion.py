"""The decision of completion on one record, held to the engine.

:mod:`flint.verifier.completion` decides whether a protocol completes (the
specification's section 8.3) on sets of cells, without the engine.  This
file compares it with the engine:

* at each set that the engine reaches, a step of the module is a
  transaction that the engine accepts and no other, and the module's "done"
  is the engine's (``EngineSets``); on every charter fixture and every
  example of this file that has one of the two shapes;
* a ``proved`` by one level, by one round or by every value says that each
  set that the engine reaches leads to a done one, in the same machine;
* a ``refuted`` has a run that the engine accepts step by step, to a record
  that is not done.

What this file cannot hold is the numbers of rounds behind ``rounds``, and
that one round decides when the check certifies.  Those are the proof
reader's, by hand (``docs/theory/one_record_solver_proofs.md``, 2026-11-30;
``docs/theory/one_line_walk_proofs.md``).  No machine checked them.

The examples that have a name are the proof reader's
(``experiments/one_record_solver/``, ``experiments/one_line_walk/``) and the
eighth and ninth question's.  The bounds: ``SETS`` sets for one protocol.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from flint.ail import Charters
from flint.document.verdict import check_verdict
from flint.engine import Engine
from flint.model.normal_form import normalize_value
from flint.model.protocol import Protocol
from flint.verifier.completion import By, Cells, Completion, ROUNDS_WALKED_IN_FULL, Shape, completion, pairs, shape
from flint.verifier.domain import distinct_values, domain
from flint.verifier.synthetic import synthetic_value
from flint.verifier.verdict import verdict

ROOT = Path(__file__).parents[2]
BUDGET = 50_000
"""The budget of each decision that this file asks for."""
SETS = 3_000
"""The most sets of one protocol that the comparison with the engine holds."""


def _one(source: str) -> Protocol:
    [protocol] = Charters().compile(source).values()
    return protocol


LESSONS = """protocol {name} {{
  roles {{ a: Agent; b: Agent; c: Agent; d: Agent; }}
  bindings {{ id: String @key @external; r: {round} @key; p1: String; p2: String;
             t1: String @nilable; t2: String @nilable; q: String; }}
  messages {{
    a -> b.P1    {{ in id; out p1; }}
    a -> b.P2    {{ in id; out p2; }}
    a -> b.Round {{ in id; out r; }}
    a -> c.Tell1 {{ in id; in r; in p1; nil t2; out t1; }}
    a -> c.Tell2 {{ in id; in r; in p2; nil t1; out t2; }}
    {last}
  }}
}}"""
"""One round teaches the role ``c`` one of two lessons: ``Tell1`` and
``Tell2`` each forbid the mark of the other."""

TWO_LESSONS = "c -> d.T { in id; in p1; in p2; out q; }"
"""``c`` needs the two lessons, so a done record needs two rounds."""
TWO_TEACHERS = "c -> d.T1 { in id; nil p1; out q; }  c -> d.T2 { in id; nil p2; out q; }"
"""``c`` can produce ``q`` while it lacks one of the two, so two rounds can block it."""

NAMED = {
    "NothingToSend": """protocol NothingToSend {
      roles { a: Agent; b: Agent; }
      bindings { id: String @key @external; x: String; y: String; }
      messages { a -> b.A { in id; in x; out y; }  b -> a.B { in id; in y; out x; } }
    }""",
    "SeenTrap": """protocol SeenTrap {
      roles { a: Agent; b: Agent; }
      bindings { t: "T" @key @external; p: "P" @nilable; z: "Z" @nilable; g: "G"; }
      messages {
        a -> b.A  { in t; nil p; out z; }
        a -> b.B  { in t; out p; }
        a -> b.R1 { in t; nil p; out g; }
        a -> b.R2 { in t; nil z; out g; }
      }
    }""",
    "DelayedWitness": """protocol DelayedWitness {
      roles { a: Agent; b: Agent; }
      bindings { t: "T" @key @external; p: "P" @nilable; q: "Q"; }
      messages { a -> b.A { in t; out p; }  b -> a.B { in t; nil p; out q; } }
    }""",
    "EitherOpens": """protocol EitherOpens {
      roles { buyer: Agent; seller: Agent; }
      bindings { id: String @key; price: String; deal: String; }
      messages {
        buyer  -> seller.Bid  { out id; out price; }
        seller -> buyer.Ask   { out id; out price; }
        buyer  -> seller.Take { in id; in price; out deal; }
        seller -> buyer.Sell  { in id; in price; out deal; }
      }
    }""",
    "BothNeeded": """protocol BothNeeded {
      roles { a: Agent; b: Agent; c: Agent; }
      bindings { id: String @key @external; p: String; u: String; v: String; }
      messages { a -> b.X { in id; out p; out u; }  c -> b.Y { in id; out p; out v; } }
    }""",
    "MoreWork": """protocol MoreWork {
      roles { a: Agent; b: Agent; }
      bindings { t: String @key @external; r: String @key; q: String; stop: String @nilable; }
      messages {
        a -> b.Start  { in t; out r; }
        a -> b.Finish { in t; in r; nil stop; out q; }
        a -> b.Stop   { in t; out stop; }
      }
    }""",
    "PingPong": """protocol PingPong {
      roles { pinger: Agent; ponger: Agent; }
      bindings { session: String @key; n: String @key; reply: String; }
      messages {
        pinger -> ponger.Start { out session; }
        pinger -> ponger.Ping  { in session; out n; }
        ponger -> pinger.Pong  { in session; in n; out reply; }
      }
    }""",
    "MixedEntry": """protocol MixedEntry {
      roles { a: Agent; b: Agent; }
      bindings { i: "I" @key; j: "J" @key; r: "R" @key; }
      messages { a -> b.Open { out i; out j; }  a -> b.Mixed { in i; out j; }  a -> b.Start { in i; in j; out r; } }
    }""",
    "RetryCross": """protocol RetryCross {
      roles { a: Agent; b: Agent; c: Agent; }
      bindings { t: String @key; r: String @key; p: String @nilable; q: String @nilable; g: String; }
      messages {
        a -> b.Open   { out t; }
        a -> b.Start  { in t; out r; }
        a -> b.E      { in t; in r; out p; nil q; }
        b -> a.F      { in t; in r; out q; nil p; }
        a -> c.Win    { in t; in r; in p; in q; }
        c -> a.Finish { in t; out g; }
      }
    }""",
    "TwoLessons": LESSONS.format(name="TwoLessons", round="String", last=TWO_LESSONS),
    "TwoTeachers": LESSONS.format(name="TwoTeachers", round="String", last=TWO_TEACHERS),
    "FiniteLessons": LESSONS.format(name="FiniteLessons", round='"0" | "1" | "2" | "3" | "4"', last=TWO_LESSONS),
    "DecimalLessons": LESSONS.format(name="DecimalLessons", round="Decimal(1, 0)", last=TWO_LESSONS),
    "IntegerLessons": LESSONS.format(name="IntegerLessons", round="Integer", last=TWO_LESSONS),
    "ChosenRound": """protocol ChosenRound {
      roles { a: Agent; b: Agent; }
      bindings { id: String @key; r: String @key; pick: String @key; result: String; }
      messages {
        a -> b.Open  { out id; }
        a -> b.Whole { out id; out pick; }
        a -> b.Round { in id; out r; }
        b -> a.Pick  { in id; in r; out pick; }
        a -> b.Close { in id; in pick; out result; }
      }
    }""",
    "SealTask": """protocol SealTask {
      roles { a: Agent; b: Agent; c: Agent; x: Agent; }
      bindings { t: String @external @key; u: String @key; r: String @key; mark: String @nilable; }
      messages {
        a -> c.Open       { out u; }
        b -> a.TeachRound { in t; out r; out mark; }
        b -> c.Dead       { in t; out r; out mark; }
        b -> c.Blank      { in t; out r; }
        a -> x.Tell       { in u; in r; }
        x -> b.Relay      { in u; }
        b -> x.Seal       { in t; in u; in r; nil mark; }
      }
    }""",
}


def _protocols() -> list[tuple[str, Protocol]]:
    """Every charter fixture, and the examples of this file."""
    found: list[tuple[str, Protocol]] = []
    for path in sorted([*(ROOT / "tests").rglob("*.charter"), *(ROOT / "specs").rglob("*.charter")]):
        for name, protocol in Charters().compile(path.read_text()).items():
            found.append((f"{path.relative_to(ROOT)}:{name}", protocol))
    found += [(name, _one(source)) for name, source in sorted(NAMED.items())]
    return found


PROTOCOLS = _protocols()
SHAPED = [(where, protocol) for where, protocol in PROTOCOLS if shape(protocol) is not None]
"""The protocols that have one of the two shapes."""


# -- the engine, set by set ---------------------------------------------------------------------


class EngineSets:
    """The sets of cells that the engine reaches for one protocol, with the
    record of each: every cell is tried as a transaction at every set.  The
    rounds keep their names, so two sets that differ by the names of the
    rounds are two sets here.  At each set the steps and the "done" of
    :class:`~flint.verifier.completion.Cells` are compared with the engine."""

    cells: Cells
    records: dict[int, dict[str, Any]]
    """The record of each set that the engine reaches."""
    after: dict[int, list[int]]
    """For each such set, the sets that one accepted transaction gives."""

    def __init__(self, protocol: Protocol, cells: Cells) -> None:
        self.cells = cells
        self.records = {}
        self.after = {}
        self._engine = Engine(protocol)
        self._values = {p.name: normalize_value(synthetic_value(p.type, p.name, 0), p.type) for p in protocol.parameters}
        self._seed = {p.name: self._values[p.name] for p in protocol.parameters if p.external}
        self._transactions = self._one_for_each_cell(protocol)
        self._walk(protocol)

    @staticmethod
    def of(protocol: Protocol, rounds: int) -> EngineSets:
        """For *protocol* at *rounds* rounds, or at as many as its round
        key has values when that is fewer."""
        found = shape(protocol)
        assert found is not None
        _, inner = found
        if inner is None:
            return EngineSets(protocol, Cells(protocol, None, 0))
        [parameter] = [p for p in protocol.parameters if p.name == inner]
        values = domain(parameter.type, rounds).values
        return EngineSets(protocol, Cells(protocol, inner, rounds if values is None else len(values)))

    def _one_for_each_cell(self, protocol: Protocol) -> list[dict[str, Any]]:
        """The transaction of each cell: one value for each entry key and
        each non-key, and a value of its own for each round."""
        cells, machine = self.cells, self.cells.machine
        names = [] if cells.inner is None else distinct_values(machine.types[cells.inner], cells.inner, cells.rounds)
        found = []
        for slot in machine.slots:
            here = dict(self._values)
            if slot.copy is not None and cells.inner is not None:
                here[cells.inner] = names[slot.copy]
            found.append({
                "protocol": protocol.content_hash, "message": slot.message.name,
                "keys": {name: here[name] for name in slot.ins & machine.keys},
                "out": {name: here[name] for name in slot.outs},
            })
        return found

    def _walk(self, protocol: Protocol) -> None:
        self.records[0] = self._engine.initial_record(self._seed)
        todo = [0]
        while todo:
            sent = todo.pop()
            record = self.records[sent]
            accepted = self._accepted(sent, record)
            assert set(self.cells.steps(sent, every_round=True)) == set(accepted), (protocol.name, hex(sent))
            assert self.cells.done(sent) == self._engine.done(record), (protocol.name, hex(sent))
            self.after[sent] = [sent | 1 << i for i in accepted]
            for i, outcome in accepted.items():
                target = sent | 1 << i
                if target not in self.records:
                    assert len(self.records) < SETS, protocol.name
                    self.records[target] = Engine.apply(record, outcome)
                    todo.append(target)

    def _accepted(self, sent: int, record: dict[str, Any]) -> dict[int, dict[str, Any]]:
        """Each cell that is not in *sent* whose transaction the engine accepts, with the outcome."""
        found = {}
        for i, transaction in enumerate(self._transactions):
            if sent >> i & 1:
                continue
            outcome = self._engine.decide(record, transaction)
            if outcome["outcome"] == "accepted":
                found[i] = outcome
        return found

    def lead_to_a_done_set(self) -> set[int]:
        """The sets from which accepted transactions lead to a done set."""
        good = {sent for sent, record in self.records.items() if self._engine.done(record)}
        grew = True
        while grew:
            more = {sent for sent, after in self.after.items() if sent not in good and good.intersection(after)}
            good |= more
            grew = bool(more)
        return good


@pytest.mark.parametrize(("where", "protocol"), SHAPED, ids=[where for where, _ in SHAPED])
def test_a_step_is_a_transaction_that_the_engine_accepts_and_done_is_don_1(where: str, protocol: Protocol) -> None:
    """The ninth answer's claim 1, run: at each set that the engine reaches
    with two rounds (the comparison is inside ``EngineSets``)."""
    sets = EngineSets.of(protocol, 2)
    assert 0 in sets.records


def test_the_comparison_with_the_engine_is_made_on_these_many_sets() -> None:
    """So that a change that empties the comparison is seen."""
    assert len(SHAPED) >= 55
    total = sum(len(EngineSets.of(protocol, 2).records) for _, protocol in SHAPED)
    assert total >= 900


# -- the shapes and the count ----------------------------------------------------------------


def test_the_two_shapes() -> None:
    def of(name: str) -> tuple[Shape, str | None] | None:
        return shape(_one(NAMED[name]))

    assert of("EitherOpens") == (Shape.ONE_LEVEL, None)
    assert of("NothingToSend") == (Shape.ONE_LEVEL, None)
    assert of("RetryCross") == (Shape.ROUNDS, "r")
    assert of("MixedEntry") == (Shape.ROUNDS, "r")    # a message of the task takes one entry key and mints another
    assert of("ChosenRound") is None                   # a message of a round mints an entry key
    assert of("SealTask") is None                      # a message has one entry key and not the other


def test_what_the_fixtures_are() -> None:
    """Of the charter fixtures, 32 have one level and 11 have a task and
    its rounds; two have a message of a round that mints an entry key."""
    found = [shape(protocol) for where, protocol in PROTOCOLS if ".charter:" in where]
    kinds = [None if s is None else s[0] for s in found]
    assert (kinds.count(Shape.ONE_LEVEL), kinds.count(Shape.ROUNDS), kinds.count(None)) == (32, 11, 2)


def test_the_count_of_pairs() -> None:
    """``D`` of the eighth question: ``Ping`` teaches the session to the
    ponger and ``Pong`` to the pinger; ``Tell1`` and ``Tell2`` teach ``c``."""
    assert pairs(_one(NAMED["PingPong"]), "n") == 2
    assert pairs(_one(NAMED["TwoTeachers"]), "r") == 2
    assert pairs(_one(NAMED["RetryCross"]), "r") == 3
    assert pairs(_one(NAMED["MoreWork"]), "r") == 0


# -- the decision ---------------------------------------------------------------------------------


def _messages(found: Completion) -> list[str] | None:
    return None if found.run is None else [sent.message for sent in found.run.sent]


CASES: list[tuple[str, str, By | None, list[str] | None]] = [
    # one level
    ("EitherOpens", "proved", By.ONE_LEVEL, None),
    ("NothingToSend", "refuted", By.ONE_LEVEL, []),            # the first record: nothing can be sent and it is not done
    ("SeenTrap", "refuted", By.ONE_LEVEL, ["A", "B"]),         # the one failing set, met first by a step that is refused
    ("DelayedWitness", "refuted", By.ONE_LEVEL, ["A"]),        # after A, B is refused and q is never produced
    ("BothNeeded", "refuted", By.ONE_LEVEL, []),               # X and Y each produce p: the engine accepts one
    # rounds
    ("PingPong", "proved", By.ONE_ROUND, None),
    ("MixedEntry", "proved", By.ONE_ROUND, None),
    ("MoreWork", "refuted", By.ONE_ROUND, ["Stop"]),           # done can become false again; after Stop no round finishes
    ("TwoLessons", "proved", By.ROUNDS, None),
    ("TwoTeachers", "refuted", By.ROUNDS, ["P1", "P2", "Round", "Tell2", "Round", "Tell1"]),
    ("RetryCross", "refuted", By.ROUNDS, []),
    ("FiniteLessons", "refuted", By.EVERY_VALUE, ["P1", *["Round", "Tell1"] * 5]),
    ("DecimalLessons", "refuted", By.EVERY_VALUE, ["P1", *["Round", "Tell1"] * 19]),
    # no answer
    ("IntegerLessons", "not established", None, None),
    ("ChosenRound", "not established", None, None),
    ("SealTask", "not established", None, None),
]


@pytest.mark.parametrize(("name", "word", "by", "run"), CASES, ids=[case[0] for case in CASES])
def test_the_decision_of_a_named_protocol(name: str, word: str, by: By | None, run: list[str] | None) -> None:
    found = completion(_one(NAMED[name]), max_states=BUDGET)
    assert (found.verdict, found.by, _messages(found)) == (word, by, run)


def test_why_there_is_no_answer() -> None:
    def why(name: str, budget: int = BUDGET) -> str | None:
        return completion(_one(NAMED[name]), max_states=budget).why

    assert why("ChosenRound") == "the keys have a shape that is not decided"
    assert why("IntegerLessons") == (
        f"the key 'r' has finitely many values, more than {ROUNDS_WALKED_IN_FULL}, and one round does not decide"
    )
    assert why("DecimalLessons", 3_000) == "more than the budget of 3000 sets, with 19 rounds"
    assert why("TwoLessons") is None


def test_a_round_key_of_finite_type_is_walked_with_each_of_its_values() -> None:
    """``TwoLessons`` completes with a round key of infinitely many values.
    With five values the record that used all five for the first lesson is
    stuck (the eighth answer, section 8); with the 19 of ``Decimal(1, 0)``
    likewise (the ninth, section 4).  Until 2026-11-30 the reference
    verifier wrote ``proved`` for the last."""
    assert completion(_one(NAMED["TwoLessons"]), max_states=BUDGET).verdict == "proved"
    for name, rounds in (("FiniteLessons", 5), ("DecimalLessons", 19)):
        found = completion(_one(NAMED[name]), max_states=BUDGET)
        assert found.run is not None
        used = {sent.keys["r"] for sent in found.run.sent if "r" in sent.keys}
        assert (found.verdict, len(used)) == ("refuted", rounds), name


def _replays(protocol: Protocol, found: Completion) -> bool:
    """Whether the engine accepts each message of the run of *found* and
    the last record is not done.  Made here with the engine alone."""
    assert found.run is not None
    engine = Engine(protocol)
    record = engine.initial_record(found.run.seed)
    for sent in found.run.sent:
        outcome = engine.decide(record, {"protocol": record["protocol"], "message": sent.message, "keys": sent.keys, "out": sent.out})
        if outcome["outcome"] != "accepted":
            return False
        record = Engine.apply(record, outcome)
    return not engine.done(record)


@pytest.mark.parametrize(("where", "protocol"), PROTOCOLS, ids=[where for where, _ in PROTOCOLS])
def test_the_decision_agrees_with_the_engine(where: str, protocol: Protocol) -> None:
    """For each fixture and each example.  No answer: exactly when the
    protocol has neither shape, or its round key has too many values, or
    the budget ends.  ``refuted``: the run replays with the engine.  By one
    level or one round, the machine of the decision is small enough to
    hold to the engine whole: ``proved`` exactly when each set that the
    engine reaches leads to a done one."""
    found = completion(protocol, max_states=BUDGET)
    match found.verdict, found.by:
        case "not established", None:
            assert found.why is not None and found.run is None
            assert shape(protocol) is None or "finitely many values" in found.why
        case "refuted", By():
            assert _replays(protocol, found)
        case "proved", By():
            assert found.run is None and found.why is None
        case other:
            raise AssertionError(f"{where}: {other!r} is not a decision")
    if found.by not in (By.ONE_LEVEL, By.ONE_ROUND):
        return
    sets = EngineSets.of(protocol, 1)
    whole = sets.lead_to_a_done_set() == set(sets.records)
    assert whole == (found.verdict == "proved"), where


def test_what_the_decision_says_of_the_protocols_of_this_file() -> None:
    """So that a change of an answer is seen."""
    words = [completion(protocol, max_states=BUDGET).verdict for _, protocol in PROTOCOLS]
    assert (words.count("proved"), words.count("refuted"), words.count("not established")) == (42, 14, 5)


# -- the member of the verdict --------------------------------------------------------------------


def test_the_member_completes_of_a_verdict() -> None:
    """The three forms that the reference verifier writes, each a form that
    VER-5 permits (``check_verdict``).  A loader reads none of ``seed``,
    ``run`` and ``why``."""
    proved = verdict(_one(NAMED["PingPong"]), max_states=BUDGET)
    refuted = verdict(_one(NAMED["MoreWork"]), max_states=BUDGET)
    none = verdict(_one(NAMED["ChosenRound"]), max_states=BUDGET)
    for record in (proved, refuted, none):
        check_verdict(record)
    assert proved["completes"] == {"verdict": "proved", "by": ["one round"]}
    assert refuted["completes"] == {
        "verdict": "refuted", "by": ["one round"], "seed": {"t": "t_0"},
        "run": [{"message": "Stop", "keys": {"t": "t_0"}, "out": {"stop": "stop_0"}}],
    }
    assert none["completes"] == {"verdict": "not established", "why": "the keys have a shape that is not decided"}
