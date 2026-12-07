"""The verdict, held to the engine, for agents that each keep a record.

The draft of sections 8.3 and 8.4 for peers (``docs/section-8-for-peers.md``)
says what a verdict states: "safe" is "no second production is reached", and
a safe protocol "completes" when, from each state that the agents reach, a
state is reached in which the sent messages make a done record.

``PeerWalk`` follows those definitions with the functions of the reference
engine and nothing of the verifier: each agent has its own record, sends
with ``decide`` and receives with ``receive``, in any order.  The tests
compare what the walk finds with what the reference verifier writes
(``charter.verifier.verdict``), for each charter fixture and for the examples
of this file.

Bounded: one enactment, with one value for each entry key and each non-key
and two values for each other key; at most ``STATES`` states for a
protocol.  A walk that does not close is not compared.  Two values of a key
of a round can give out, and then a state is stuck only because the walk
has no third value: such a protocol is compared for "safe" and for the run
of a ``refuted``, and not for "each state reaches a done state".

It is no proof.  The proofs are the proof reader's, by hand
(``docs/theory/peer_records_proofs.md``, ``enactment_key_proofs.md`` and
``peer_completion_proofs.md``).
"""

from __future__ import annotations

import json
from itertools import product
from pathlib import Path
from typing import Any

import pytest

from charter.ail import Charters
from charter.engine import Engine
from charter.model.normal_form import normalize_value
from charter.model.protocol import Protocol
from charter.verifier.domain import domain
from charter.verifier.synthetic import synthetic_value
from charter.verifier.verdict import FIRST_RECORD, TRANSFER, verdict

ROOT = Path(__file__).parents[2]
BUDGET = 3_000
"""The budget of each verdict."""
STATES = 4_000
"""The peer states that a walk has at most."""


def _one(source: str) -> Protocol:
    (protocol,) = Charters().compile(source).values()
    return protocol


EXAMPLES = {
    # The buyer cancels and the seller ships, each before it has the other's message.
    "Order": """protocol Order {
      roles { buyer: Agent; seller: Agent; }
      bindings { id: String @key; item: String; outcome: String; }
      messages {
        buyer -> seller.Place { out id; out item; }
        buyer -> seller.Cancel { in id; in item; out outcome; }
        seller -> buyer.Ship { in id; in item; out outcome; }
      }
    }""",
    # Each of two roles can take the first step, and each step forbids the other.
    "CrossStuck": """protocol CrossStuck {
      roles { a: Agent; b: Agent; }
      bindings { id: String @key; x: String @nilable; y: String @nilable; g: String; }
      messages {
        a -> b.Open { out id; }
        a -> b.A  { in id; nil y; out x; }
        b -> a.B  { in id; nil x; out y; }
        a -> b.G  { in id; in x; nil y; out g; }
        a -> b.G2 { in id; in y; nil x; out g; }
      }
    }""",
    # The same, with a message for the case that the two steps crossed.
    "CrossMended": """protocol CrossMended {
      roles { a: Agent; b: Agent; }
      bindings { id: String @key; x: String @nilable; y: String @nilable; g: String; }
      messages {
        a -> b.Open { out id; }
        a -> b.A  { in id; nil y; out x; }
        b -> a.B  { in id; nil x; out y; }
        a -> b.G  { in id; in x; nil y; out g; }
        a -> b.G2 { in id; in y; nil x; out g; }
        a -> b.G3 { in id; in x; in y; out g; }
      }
    }""",
    # The last message needs two messages that cross.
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
    # No message can ever be sent: each has a key among its inputs, and no key is external.
    "NoEntryKey": """protocol NoEntryKey {
      roles { a: Agent; b: Agent; }
      bindings { j: String @key; k: String @key; }
      messages {
        a -> b.First { in j; out k; }
        b -> a.Second { in k; out j; }
      }
    }""",
    # Two producers of one parameter for two receivers: no agent ever sees the two.
    "SplitReceivers": """protocol SplitReceivers {
      roles { a: Agent; b: Agent; c: Agent; d: Agent; }
      bindings { id: String @external @key; p: String; }
      messages {
        a -> c.X { in id; out p; }
        b -> d.Y { in id; out p; }
      }
    }""",
}


def _has_each_entry_key_in_each_message(protocol: Protocol) -> bool:
    """``MSG-9`` of the draft of section 9: the definitions of the draft of
    section 8 are for a protocol that has it."""
    entry = set(protocol.entry_keys())
    return not any(entry - {carried.name for carried in message.parameters} for message in protocol.messages)


def _protocols() -> list[tuple[str, Protocol]]:
    """Every charter fixture that has each entry key in each message, and
    the examples of this file."""
    found: list[tuple[str, Protocol]] = []
    for path in sorted([*(ROOT / "tests").rglob("*.charter"), *(ROOT / "specs").rglob("*.charter")]):
        for name, protocol in Charters().compile(path.read_text()).items():
            if _has_each_entry_key_in_each_message(protocol):
                found.append((f"{path.relative_to(ROOT)}:{name}", protocol))
    found += [(name, _one(source)) for name, source in sorted(EXAMPLES.items())]
    return found


PROTOCOLS = _protocols()
IDS = [where for where, _ in PROTOCOLS]


class PeerWalk:
    """The peer states of one enactment of a protocol, as the draft of
    section 8.3 defines them, made with the reference engine.

    A state is the record of each agent and the sent messages.  A record is
    kept as the set of its slots: no rule that accepts or refuses a message
    reads their order (``UNI-1``)."""

    protocol: Protocol
    engine: Engine
    closed: bool
    """Whether the walk has every state that is reached."""
    values_can_give_out: bool
    """Whether a key that is not an entry key has more values than the two
    that the walk tries."""
    states: list[tuple[tuple[frozenset[str], ...], frozenset[str]]]
    after: list[list[int]]
    """For each state, the states that one send or one delivery gives."""
    refused_deliveries: list[str]
    """The outcome of each delivery that was not accepted."""
    without_one_template: list[dict[str, Any]]
    """Each accepted transaction for which the sender is not offered exactly
    one message template with its message, its keys and the values that it
    read."""

    def __init__(self, protocol: Protocol) -> None:
        self.protocol = protocol
        self.engine = Engine(protocol)
        self.roles = [role.name for role in protocol.roles]
        entry = self.engine.rules.entry
        self.values: dict[str, list[Any]] = {}
        self.values_can_give_out = False
        for parameter in protocol.parameters:
            two = parameter.key and not parameter.external and parameter.name not in entry
            there_are = domain(parameter.type, 3).values
            count = 2 if two and (there_are is None or len(there_are) > 1) else 1
            if two and (there_are is None or len(there_are) > 2):
                self.values_can_give_out = True
            self.values[parameter.name] = [
                normalize_value(synthetic_value(parameter.type, parameter.name, n), parameter.type) for n in range(count)
            ]
        self.seed = {p.name: self.values[p.name][0] for p in protocol.parameters if p.external}
        self.first = self.engine.initial_record(self.seed)
        self.sent_messages: dict[str, dict[str, Any]] = {}
        self._records: dict[frozenset[str], dict[str, Any]] = {}
        self.refused_deliveries = []
        self.without_one_template = []
        self._transactions = self._every_transaction()
        self._walk()

    def _every_transaction(self) -> list[tuple[int, dict[str, Any]]]:
        """Each transaction over the values of the walk, with the place of its sender among the roles."""
        found = []
        for message in self.engine.rules.messages.values():
            names = [*message.taken, *message.supplied]
            for chosen in product(*(self.values[name] for name in names)):
                given = dict(zip(names, chosen, strict=True))
                found.append((self.roles.index(message.sender), {
                    "protocol": self.protocol.content_hash, "message": message.name,
                    "keys": {key: given[key] for key in message.taken}, "out": {name: given[name] for name in message.supplied},
                }))
        return found

    def record(self, slots: frozenset[str]) -> dict[str, Any]:
        """The record that has these slots: the next record of each, from
        the first record.  A record is made once for a set of slots."""
        if slots not in self._records:
            record = self.first
            for key in sorted(slots):
                record = self.engine.apply(record, {"outcome": "accepted", **self._slot(key)})
            self._records[slots] = record
        return self._records[slots]

    def _slot(self, key: str) -> dict[str, Any]:
        sent = self.sent_messages[key]
        return {"message": sent["message"], "keys": sent["keys"], "in": sent["in"], "out": sent["out"]}

    def _walk(self) -> None:
        start = (tuple(frozenset[str]() for _ in self.roles), frozenset[str]())
        index = {start: 0}
        self.states, self.after, self.closed = [start], [[]], True
        todo = 0
        while todo < len(self.states):
            here = todo
            records, sent = self.states[here]
            todo += 1
            for target in [*self._sends(records, sent), *self._deliveries(records, sent)]:
                if target not in index:
                    if len(self.states) >= STATES:
                        self.closed = False
                        continue
                    index[target] = len(self.states)
                    self.states.append(target)
                    self.after.append([])
                self.after[here].append(index[target])

    def _sends(self, records: tuple[frozenset[str], ...], sent: frozenset[str]) -> list[Any]:
        """The states that one accepted send gives."""
        found = []
        for at, transaction in self._transactions:
            mine = self.record(records[at])
            outcome = self.engine.decide(mine, transaction)
            if outcome["outcome"] != "accepted":
                continue
            offered = [
                template for template in self.engine.enabled(mine, self.roles[at])
                if template["message"] == transaction["message"] and template["keys"] == transaction["keys"]
            ]
            if len(offered) != 1 or offered[0]["in"] != outcome["in"]:
                self.without_one_template.append(transaction)
            message = self.engine.sent_message(outcome)
            key = json.dumps(message, sort_keys=True)
            self.sent_messages[key] = message
            grown = list(records)
            grown[at] = records[at] | {key}
            found.append((tuple(grown), sent | {key}))
        return found

    def _deliveries(self, records: tuple[frozenset[str], ...], sent: frozenset[str]) -> list[Any]:
        """The states that one accepted delivery gives.  A delivery that is
        not accepted is noted in ``refused_deliveries``."""
        found = []
        for key in sorted(sent):
            message = self.sent_messages[key]
            to = self.roles.index(self.engine.rules.messages[message["message"]].receiver)
            if key in records[to]:
                continue
            outcome = self.engine.receive(self.record(records[to]), message)
            if outcome["outcome"] != "accepted":
                self.refused_deliveries.append(outcome["outcome"])
                continue
            grown = list(records)
            grown[to] = records[to] | {key}
            found.append((tuple(grown), sent))
        return found

    def has_a_second_production(self) -> bool:
        """Whether a state has two sent messages that are a second
        production (the draft of section 8.3)."""
        rules = self.engine.rules
        every = sorted({key for _, sent in self.states for key in sent})
        for i, first in enumerate(every):
            a = self.sent_messages[first]
            for second in every[i + 1:]:
                b = self.sent_messages[second]
                together = any(first in sent and second in sent for _, sent in self.states)
                if together and self._doubles(rules.messages[a["message"]], a, rules.messages[b["message"]], b):
                    return True
        return False

    def _doubles(self, ma: Any, a: dict[str, Any], mb: Any, b: dict[str, Any]) -> bool:
        rules = self.engine.rules
        for parameter in set(ma.produced) & set(mb.produced):
            if all(a["keys"][key] == b["keys"][key] for key in rules.home[parameter]):
                return True
        for key in set(ma.minted) & set(mb.minted):
            shared = set(a["keys"]) & set(b["keys"])
            if all(a["keys"][k] == b["keys"][k] for k in shared):
                return True
        return False

    def done(self, state: int) -> bool:
        """Whether the sent messages of the state make a done record."""
        return self.engine.done(self.record(self.states[state][1]))

    def reach_a_done_state(self) -> set[int]:
        """The states from which a done state is reached."""
        before: list[list[int]] = [[] for _ in self.states]
        for a, targets in enumerate(self.after):
            for b in targets:
                before[b].append(a)
        good = {n for n in range(len(self.states)) if self.done(n)}
        todo = list(good)
        while todo:
            b = todo.pop()
            for a in before[b]:
                if a not in good:
                    good.add(a)
                    todo.append(a)
        return good


WALKS: dict[str, PeerWalk] = {}


def _walk_of(where: str, protocol: Protocol) -> PeerWalk:
    if where not in WALKS:
        WALKS[where] = PeerWalk(protocol)
    return WALKS[where]


VERDICTS = {where: verdict(protocol, max_states=BUDGET) for where, protocol in PROTOCOLS}


def test_the_comparison_is_made_on_these_many_protocols() -> None:
    """So that a change that empties the comparison is seen."""
    assert len(PROTOCOLS) >= 50
    words = [VERDICTS[where]["completes"]["verdict"] for where in IDS]
    assert words.count("proved") >= 25 and words.count("refuted") >= 5
    assert sum(VERDICTS[where]["safe"]["shown"] for where in IDS) >= 35


@pytest.mark.parametrize(("where", "protocol"), PROTOCOLS, ids=IDS)
def test_a_protocol_that_is_shown_safe_reaches_no_second_production(where: str, protocol: Protocol) -> None:
    """``safe``: the one check is ``transfer``, and in the walk no state has
    a second production and no delivery is refused or a conflict (``UNI-2``)."""
    safe = VERDICTS[where]["safe"]
    if not safe["shown"]:
        assert set(safe) == {"shown", "under_lost"} and isinstance(safe["under_lost"], str)
        return
    assert safe == {"shown": True, "by": [TRANSFER]}
    walk = _walk_of(where, protocol)
    assert not walk.has_a_second_production(), where
    assert walk.refused_deliveries == [], where


@pytest.mark.parametrize(("where", "protocol"), PROTOCOLS, ids=IDS)
def test_what_the_verdict_says_of_completion_is_what_the_walk_finds(where: str, protocol: Protocol) -> None:
    """``proved``: each state of the walk reaches a done state.  ``refuted``:
    some state reaches none.  Compared when the walk closed and no key ran
    out of values in it."""
    completes = VERDICTS[where]["completes"]
    walk = _walk_of(where, protocol)
    if completes["verdict"] == "not established":
        assert isinstance(completes["why"], str) and "by" not in completes
        return
    assert VERDICTS[where]["safe"]["shown"]
    if not walk.closed or walk.values_can_give_out:
        return
    whole = walk.reach_a_done_state() == set(range(len(walk.states)))
    assert whole == (completes["verdict"] == "proved"), where


@pytest.mark.parametrize(("where", "protocol"), PROTOCOLS, ids=IDS)
def test_each_send_that_an_engine_accepts_for_an_agent_has_exactly_one_message_template(where: str, protocol: Protocol) -> None:
    """The note of ``TPL-3`` (section 9.6), for the record of one agent, at
    each state of the walk: the template has the message and the input keys
    of the transaction, and its ``in`` is the ``in`` of the outcome."""
    assert _walk_of(where, protocol).without_one_template == [], where


def test_the_walk_decides_for_these_many_protocols() -> None:
    """How many of the comparisons above are made in full."""
    full = [where for where, protocol in PROTOCOLS
            if VERDICTS[where]["completes"]["verdict"] != "not established"
            and _walk_of(where, protocol).closed and not _walk_of(where, protocol).values_can_give_out]
    assert len(full) >= 20, len(full)


@pytest.mark.parametrize(("where", "protocol"), PROTOCOLS, ids=IDS)
def test_the_run_of_a_refuted_is_a_run_of_agents_with_a_record_each(where: str, protocol: Protocol) -> None:
    """Made here with the engine alone, from the verdict as it is written:
    each send is accepted for the record of its sender, each receipt for the
    record of its receiver, and at the end the sent messages are not done."""
    completes = VERDICTS[where]["completes"]
    if completes["verdict"] != "refuted":
        return
    engine = Engine(protocol)
    first = engine.initial_record(completes["seed"])
    records = {role.name: first for role in protocol.roles}
    sent: list[dict[str, Any]] = []
    for step in completes["run"]:
        message = engine.rules.messages[step["message"]]
        if step["move"] == "send":
            assert set(step) == {"move", "message", "keys", "out"}
            transaction = {"protocol": protocol.content_hash, "message": step["message"], "keys": step["keys"], "out": step["out"]}
            outcome = engine.decide(records[message.sender], transaction)
            assert outcome["outcome"] == "accepted", (where, step, outcome)
            records[message.sender] = engine.apply(records[message.sender], outcome)
            sent.append(engine.sent_message(outcome))
        else:
            assert set(step) == {"move", "message", "keys"} and step["move"] == "receive"
            [arrived] = [m for m in sent if m["message"] == step["message"] and m["keys"] == step["keys"]]
            outcome = engine.receive(records[message.receiver], arrived)
            assert outcome["outcome"] == "accepted", (where, step, outcome)
            records[message.receiver] = engine.apply(records[message.receiver], outcome)
    whole = first
    for m in sent:
        whole = engine.apply(whole, {"outcome": "accepted", **{part: m[part] for part in ("message", "keys", "in", "out")}})
    assert not engine.done(whole), where
    if completes["by"] == [FIRST_RECORD]:
        assert completes["run"] == [] and all(engine.enabled(first, role.name) == [] for role in protocol.roles)


# -- the examples, one by one ---------------------------------------------------------------------


def test_two_messages_that_cross_make_order_not_safe() -> None:
    """Section 8.4 of the draft: mutual visibility does not show safety when
    a message can arrive late.  The walk reaches a second production, and a
    delivery has the outcome ``conflict``."""
    assert VERDICTS["Order"]["safe"]["shown"] is False
    assert VERDICTS["Order"]["completes"]["verdict"] == "not established"
    walk = _walk_of("Order", _one(EXAMPLES["Order"]))
    assert walk.closed and walk.has_a_second_production()


def test_no_agent_sees_every_second_production() -> None:
    """Section 8.3 of the draft: "safe" is more than "no outcome is
    conflict".  In ``SplitReceivers`` two roles produce one parameter for
    two receivers; the walk has one value for it, and no delivery is
    refused."""
    assert VERDICTS["SplitReceivers"]["safe"]["shown"] is False
    walk = _walk_of("SplitReceivers", _one(EXAMPLES["SplitReceivers"]))
    assert walk.closed and walk.has_a_second_production() and walk.refused_deliveries == []


def test_a_protocol_can_be_stuck_only_when_two_messages_cross() -> None:
    """``CrossStuck`` (the thirteenth answer, section 4): safe, and it does
    not complete.  The run of the verdict has ``A`` and ``B`` sent before
    either is received.  ``CrossMended`` completes."""
    stuck = VERDICTS["CrossStuck"]
    assert stuck["safe"] == {"shown": True, "by": [TRANSFER]}
    assert stuck["completes"]["verdict"] == "refuted"
    moves = [(step["move"], step["message"]) for step in stuck["completes"]["run"]]
    assert ("send", "A") in moves and ("send", "B") in moves
    received = [message for move, message in moves if move == "receive"]
    first_receipt_of_either = min(moves.index(("receive", m)) for m in ("A", "B") if m in received)
    assert moves.index(("send", "A")) < first_receipt_of_either and moves.index(("send", "B")) < first_receipt_of_either
    assert VERDICTS["CrossMended"]["completes"]["verdict"] == "proved"


def test_a_protocol_that_needs_two_messages_that_cross_completes() -> None:
    """``RetryCross`` (the thirteenth answer, section 3): it completes for
    agents with a record each, and never with each message received at
    once."""
    assert VERDICTS["RetryCross"]["safe"]["shown"] is True
    assert VERDICTS["RetryCross"]["completes"] == {"verdict": "proved", "by": ["histories"]}


def test_a_protocol_in_which_nothing_can_be_sent_does_not_complete() -> None:
    """The first record is judged: it is not done, and no role can send."""
    assert VERDICTS["NoEntryKey"]["completes"] == {"verdict": "refuted", "by": [FIRST_RECORD], "seed": {}, "run": []}
