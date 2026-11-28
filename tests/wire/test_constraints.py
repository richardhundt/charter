"""The constraints of record 0021, steps 1 to 3: which protocols they cover,
the filter by possible predecessors, the replay of a run, whether a round can
change what the task may send, what a round can still teach the task, and
which receipts the walk over histories takes at once.

The verdicts themselves are pinned in ``vectors/safety.json`` and
``vectors/liveness.json`` and compared with the search in ``test_safety.py``
and ``test_liveness.py``.  The Rust plane has the same tests
(``crates/flint-wire/tests/constraints.rs``).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from flint.ail import Charters
from flint.verifier.constraints.answers import Answers
from flint.verifier.constraints.autonomy import Disturbance, disturbance
from flint.verifier.constraints.histories import Walk
from flint.verifier.constraints.machine import Covered, Machine, ReplayError, Uncovered, coverage
from flint.verifier.constraints.safety import safety
from flint.verifier.constraints.sets import Budget, Sets
from flint.model.models import Adornment
from flint.model.protocol import Protocol

ROOT = Path(__file__).parents[2]
HERE = Path(__file__).parent / "vectors"


def _protocol(vector: str, name: str) -> Protocol:
    spec = json.loads((HERE / vector).read_text())["protocols"][name]
    if "vector" in spec:
        return _protocol(spec["vector"], name)
    if "fixture" in spec:
        return Charters().compile((ROOT / spec["fixture"]).read_text())[spec["name"]]
    return Charters().compile("\n".join(spec["charter"]) + "\n")[name]


@pytest.mark.parametrize(
    ("vector", "name", "why"),
    [
        ("safety.json", "ReaderWithoutHome", Uncovered.KEY_INTEGRITY),
        ("rounds.json", "EntryGrid", Uncovered.KEY_SHAPE),
        ("rounds.json", "TwoEntries", Uncovered.KEY_SHAPE),
        ("rounds.json", "PairPartial", Uncovered.KEY_SHAPE),
        ("safety.json", "PingPongChain", Uncovered.KEY_SHAPE),
        ("rounds.json", "MintedAbove", Uncovered.KEY_SHAPE),
    ],
)
def test_not_covered(vector: str, name: str, why: Uncovered) -> None:
    assert coverage(_protocol(vector, name)) == why


@pytest.mark.parametrize(
    ("vector", "name", "round_keys"),
    [
        ("safety.json", "Purchase", ()),
        ("safety.json", "TwoStarts", ()),
        ("rounds.json", "Development", ("round",)),
        ("search.json", "Outside", ("lineId",)),
        ("rounds.json", "OutsideGate", ("r",)),
        ("rounds.json", "OutsideSplitFinite", ("r",)),
        ("rounds.json", "SharedAbove", ("r",)),
        ("rounds.json", "ThreeLevels", ("r", "q")),
        ("chain_safety.json", "OutOfOrder", ("r", "q")),
        *(("chain_safety.json", n, ("aID", "qID")) for n in ("SiblingKeys", "Listing14")),
        *(
            ("chain_safety.json", n, ("r", "s"))
            for n in ("TwoKinds", "SiblingGate", "RelayRows", "RelayStop", "AliasTeacher", "AliasBlocker")
        ),
        ("chain_liveness.json", "RowBlocks", ("r", "s")),
    ],
)
def test_covered(vector: str, name: str, round_keys: tuple[str, ...]) -> None:
    """Covered, with its round keys in the chain's order (in ``OutOfOrder``
    and ``ThreeLevels`` the chain is ``r`` then ``q``, against the order of
    names); two kinds of round (record 0025), with the two in the protocol's
    order of keys, which is the order of names."""
    assert coverage(_protocol(vector, name)) == Covered(round_keys)


def _rivals(p: Protocol) -> bool:
    senders: dict[str, set[str]] = {}
    for m in p.messages:
        for mp in m.parameters:
            if mp.adornment is Adornment.OUT:
                senders.setdefault(mp.name, set()).add(m.sender)
    return any(len(s) > 1 for s in senders.values())


@pytest.mark.parametrize("name", ["SlowA", "SlowB", "SlowC", "SlowD", "NeverSecond"])
def test_the_filter_dismisses_every_pair(name: str) -> None:
    """Each has two senders of one parameter, and no support is tried at
    one round: the filter dismissed every pair."""
    p = _protocol("safety.json", name)
    covered = coverage(p)
    assert isinstance(covered, Covered) and _rivals(p)
    found = safety(p, covered.round_keys[0] if covered.round_keys else None, rounds=1, max_states=1)
    assert (found.conflict, found.tried, found.finished) == (None, 0, True)


def test_the_filter_keeps_a_pair_in_flight() -> None:
    p = _protocol("safety.json", "KeptInFlight")
    found = safety(p, None, rounds=1, max_states=10)
    assert found.conflict is not None and found.tried > 0


def test_a_run_that_does_not_replay_raises() -> None:
    p = _protocol("safety.json", "KeptInFlight")
    machine = Machine(p, None, 1)
    with pytest.raises(ReplayError, match="protocol 'KeptInFlight' does not replay: at step 1, the receipt of Open"):
        machine.replay([1])
    with pytest.raises(ReplayError, match="at step 2, the run ends with no conflict"):
        machine.replay([0, 1])


def test_the_limit_is_within_the_key_values() -> None:
    with pytest.raises(ValueError, match="fewer than 5 rounds"):
        Machine(_protocol("rounds.json", "Finite"), "r", 5)


def test_a_liveness_run_that_does_not_replay_raises() -> None:
    """A run to a state that fails liveness must replay, meet no conflict and
    leave nothing in flight (record 0021, step 2)."""
    machine = Machine(_protocol("safety.json", "KeptInFlight"), None, 1)
    with pytest.raises(ReplayError, match="'KeptInFlight' does not replay: at step 1, a message is still in flight"):
        machine.run([0])
    with pytest.raises(ReplayError, match="'KeptInFlight' does not replay: at step 1, the receipt of Open"):
        machine.run([1])


# -- whether a round can change what the task may send ------------------------------


def _charter(text: str) -> Protocol:
    [p] = Charters().compile(text).values()
    return p


@pytest.mark.parametrize(
    ("charter", "found"),
    [
        (
            # c learns t and v only from Relay, a round message: Use's in may be supplied by a round.
            "protocol SuppliesIn { roles { a: Agent; b: Agent; c: Agent; }\n"
            "  bindings { t: String @key; r: String @key; v: String; w: String; }\n"
            "  messages { a -> b.Open { out t; out v; } a -> b.Start { in t; out r; }\n"
            "    b -> c.Relay { in t; in r; in v; } c -> a.Use { in t; in v; out w; } } }\n",
            Disturbance("Use", "t"),
        ),
        (
            # c may receive v from Relay before anything of the task tells it: Skip's nil v may be decided by a round.
            "protocol SatisfiesNil { roles { a: Agent; b: Agent; c: Agent; }\n"
            "  bindings { t: String @key @external; r: String @key; v: String; done: String; }\n"
            "  messages { a -> b.Set { in t; out v; } a -> b.Start { in t; out r; }\n"
            "    b -> c.Relay { in t; in r; in v; } c -> a.Skip { in t; nil v; out done; } } }\n",
            Disturbance("Skip", "v"),
        ),
        (
            # b relays only what c told it in the task: c knows t and v before any Relay can reach it.
            "protocol RedundantRelay { roles { a: Agent; b: Agent; c: Agent; }\n"
            "  bindings { t: String @key; r: String @key; v: String; w: String; }\n"
            "  messages { a -> c.Open { out t; out v; } c -> b.Forward { in t; in v; } a -> b.Start { in t; out r; }\n"
            "    b -> c.Relay { in t; in r; in v; } c -> a.Use { in t; in v; out w; } } }\n",
            None,
        ),
    ],
    ids=["a round supplies an in", "a round decides a nil", "a relay after the task's own"],
)
def test_whether_a_round_can_change_what_the_task_may_send(charter: str, found: Disturbance | None) -> None:
    p = _charter(charter)
    assert coverage(p) == Covered(("r",))
    assert disturbance(p, "r") == found


def test_a_round_can_change_what_the_task_may_send_through_its_close() -> None:
    """``Development``'s task has the entry and ``Close``; the Reviewer sends
    ``Close`` and learns ``taskId`` only through a round, so a round can
    change what the task may send (records 0014 and 0016)."""
    p = _protocol("rounds.json", "Development")
    assert [m.name for m in p.messages if all(mp.name != "round" for mp in m.parameters)] == ["Close", "DescribeNeed"]
    assert disturbance(p, "round") == Disturbance("Close", "taskId")


# -- what a round can still teach, and a receipt taken at once (step 3) ----------------


def _slots(machine: Machine, *named: tuple[str, int | None]) -> int:
    """The mask of the slots named by message and round."""
    where = {(s.message.name, s.copy): i for i, s in enumerate(machine.slots)}
    return sum(1 << where[n] for n in named)


def _received(sent: int) -> int:
    return sum(3 << (2 * i) for i in range(sent.bit_length()) if sent >> i & 1)


def test_a_finished_round_that_can_still_teach_is_not_set_aside() -> None:
    """The proofs' "Completion alone fails": round 0 is complete, and its
    Relay is the only way c can learn t for the Permit round 1 needs."""
    machine = Machine(_protocol("liveness.json", "CompletionAlone"), "r", 2)
    answers = Answers(machine, Sets(machine, cut=False, budget=Budget(1)))
    sent = _slots(machine, ("Open", None), ("Good", 0), ("Ready", 0), ("Need", 1))
    _, missing = answers.facts(sent, _received(sent))
    assert answers.complete(sent, 0) and not answers.complete(sent, 1)
    assert answers.teaches(sent, _received(sent), 0, missing)
    assert not answers.retirable(sent, _received(sent), 0, missing)


def test_a_finished_round_that_can_teach_nothing_is_set_aside() -> None:
    """The same base after Spend: a, which sent spent, can no longer send
    Relay, so round 0 can teach c nothing."""
    machine = Machine(_protocol("liveness.json", "CompletionAlone"), "r", 2)
    answers = Answers(machine, Sets(machine, cut=False, budget=Budget(1)))
    sent = _slots(machine, ("Open", None), ("Good", 0), ("Ready", 0), ("Spend", 0), ("Need", 1))
    _, missing = answers.facts(sent, _received(sent))
    assert answers.retirable(sent, _received(sent), 0, missing)


def test_a_receipt_that_cannot_disable_a_send_is_taken_at_once() -> None:
    """StopOther: b's receipt of Start disables nothing b could send."""
    machine = Machine(_protocol("rounds.json", "StopOther"), "r", 2)
    walk = Walk(machine, 4, False, Budget(1))
    sent = _slots(machine, ("Open", None), ("Start", 0))
    [start] = [i for i, s in enumerate(machine.slots) if (s.message.name, s.copy) == ("Start", 0)]
    assert walk.receivable(start, sent, _received(sent) & ~(1 << (2 * start + 1)))


def test_a_receipt_of_the_task_that_could_disable_a_round_waits() -> None:
    """StopOther: a's receipt of Close teaches it closed, which Finish, in
    every round, must not know: the receipt waits."""
    machine = Machine(_protocol("rounds.json", "StopOther"), "r", 2)
    walk = Walk(machine, 4, False, Budget(1))
    sent = _slots(machine, ("Open", None), ("Start", 0), ("Close", None))
    [close] = [i for i, s in enumerate(machine.slots) if (s.message.name, s.copy) == ("Close", None)]
    assert not walk.receivable(close, sent, _received(sent) & ~(1 << (2 * close + 1)))
