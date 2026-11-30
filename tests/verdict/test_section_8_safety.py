"""The specification's sections 8.3 and 8.4, read literally, on the records that the engine reaches.

Section 8.3 defines "safe" and "completes" with the functions of an engine
(section 9).  Section 8.4 has the property SAF-1: mutual visibility gives
safety.  Each protocol has key integrity, which is the rule MSG-8 of
section 5.5.  ``Reading83`` is the condition of SAF-1 written out
as the text reads, from the body of a protocol document, with nothing of the
reference verifier.  ``Walk`` follows the definition of a reached record
with the four functions of the reference engine, inside bounds.

What this file holds is the basis "run" that section 8.4 gives for SAF-1:
no walked record of a protocol with the condition gets the outcome
``conflict``.  It is no proof.  The proof is the proof reader's, by hand
(``docs/theory/safe_and_completes_proofs.md``).  The walk is bounded: at most ``RECORDS``
records for a protocol, one seed, two values for each key and one value for
each other parameter.

The last part of the file runs three claims of the proof question
``docs/theory/safe-and-completes-proof-question.md`` on the same walks: a
reached record has no second production, the row of a slot does not change,
and each transaction that a sender can send has a message template.  The
answer proves the first two.  The third was false in general when the answer
came: the proof reader's counterexample was a transaction that the engine
accepted and that no template offered.  Since ``OUT-11`` (2026-11-30) the
engine refuses that transaction, and the last part of the file holds that
each accepted transaction has a template.

Two records that have the same slots in another order are walked once.  No
rule that accepts or refuses a message reads the order of the slots
(the note of section 9.1).
"""

from __future__ import annotations

import json
import time
from itertools import combinations, product
from pathlib import Path
from typing import Any

import pytest

from flint.ail import Charters
from flint.document import ProtocolDocument
from flint.engine import Engine
from flint.model.normal_form import normalize_value
from flint.model.protocol import Protocol
from flint.verifier.completion import Shape, shape
from flint.verifier.rounds import Basis, Breach, rounds
from flint.verifier.synthetic import synthetic_value
from flint.verifier.verdict import verdict

ROOT = Path(__file__).parents[2]
SPECIFICATION = ROOT / "docs" / "specification.md"
BUDGET = 3_000
"""The budget of each verdict that this file asks of the reference verifier."""
RECORDS = 400
"""The most records that one walk holds."""
SECONDS = 10.0
"""The time limit of one walk."""


# -- the text, read literally -------------------------------------------------------------------


class Reading83:
    """Key integrity (section 5.5) and the condition of SAF-1 (section 8.4),
    read from the body of a protocol document."""

    body: dict[str, Any]
    keys: set[str]
    external: set[str]

    def __init__(self, body: dict[str, Any]) -> None:
        self.body = body
        self.keys = {p["name"] for p in body["parameters"] if p["key"]}
        self.external = {p["name"] for p in body["parameters"] if p["is"] == "in"}

    def keys_of(self, message: dict[str, Any]) -> set[str]:
        """Section 5.5: the keys among the inputs and the outputs of the message."""
        return {name for name in message["in"] + message["out"] if name in self.keys}

    def has_key_integrity(self) -> bool:
        """Section 5.5: the two conditions, for each non-key that is not external."""
        for parameter in self.body["parameters"]:
            name = parameter["name"]
            if name in self.keys or name in self.external:
                continue
            if not self._has_one_home(name) or not self._each_message_has_the_home(name):
                return False
        return True

    def _homes(self, name: str) -> list[set[str]]:
        return [self.keys_of(m) for m in self.body["messages"] if name in m["out"]]

    def _has_one_home(self, name: str) -> bool:
        """Condition 1: all the messages that have the parameter as an output have the same keys."""
        homes = self._homes(name)
        return all(home == homes[0] for home in homes)

    def _each_message_has_the_home(self, name: str) -> bool:
        """Condition 2: each message that has the parameter in its list has the home among its keys."""
        homes = self._homes(name)
        if not homes:
            return True     # no message has the parameter as an output: it has no home
        mentions = [m for m in self.body["messages"] if name in m["in"] + m["out"] + m["nil"]]
        return all(homes[0] <= self.keys_of(m) for m in mentions)

    @staticmethod
    def mutually_visible(first: dict[str, Any], second: dict[str, Any]) -> bool:
        """Section 8.4: the same sender, or the sender of each is the receiver of the other."""
        if first["sender"] == second["sender"]:
            return True
        return first["sender"] == second["receiver"] and second["sender"] == first["receiver"]

    def each_two_producers_are_mutually_visible(self) -> bool:
        """Section 8.4: for each parameter, each two messages that have it as an output."""
        for parameter in self.body["parameters"]:
            producers = [m for m in self.body["messages"] if parameter["name"] in m["out"]]
            if not all(self.mutually_visible(a, b) for a, b in combinations(producers, 2)):
                return False
        return True

    def saf_1_says_safe(self) -> bool:
        """The condition of SAF-1."""
        return self.each_two_producers_are_mutually_visible()


class Walk:
    """The records of one protocol that the engine reaches from one first
    record (section 8.3), inside the bounds of this file."""

    protocol: Protocol
    records: dict[str, dict[str, Any]]
    """Each walked record, under its slots as a set."""
    after: dict[str, list[str]]
    """For each record whose transactions were tried: the records that an accepted one gives."""
    conflicts: list[tuple[dict[str, Any], dict[str, Any]]]
    """Each (record, transaction) whose outcome was ``conflict``."""
    tried: list[tuple[dict[str, Any], dict[str, Any], dict[str, Any]]]
    """Each (record, transaction, outcome) that the walk tried."""
    closed: bool
    """Whether the walk tried the transactions of every record it met, and left none out."""

    def __init__(self, protocol: Protocol) -> None:
        self.protocol = protocol
        self.records = {}
        self.after = {}
        self.conflicts = []
        self.tried = []
        self.closed = True
        self._engine = Engine(protocol)
        self._body = ProtocolDocument(protocol).to_json()["body"]
        self._types = {p.name: p.type for p in protocol.parameters}
        self._keys = {p["name"] for p in self._body["parameters"] if p["key"]}
        self._walk()

    # -- section 8.3: a first record, and the records reached from it ------------
    def _first_record(self) -> dict[str, Any]:
        external = [p["name"] for p in self._body["parameters"] if p["is"] == "in"]
        seed = {name: normalize_value(self._value(name, 0), self._types[name]) for name in external}
        return self._engine.initial_record(seed)

    def _walk(self) -> None:
        first = self._first_record()
        self.records[self._slots_as_a_set(first)] = first
        queue = [first]
        deadline = time.monotonic() + SECONDS
        while queue and time.monotonic() < deadline:
            self._try_each_transaction(queue.pop(0), queue)
        if queue:
            self.closed = False

    def _try_each_transaction(self, record: dict[str, Any], queue: list[dict[str, Any]]) -> None:
        here = self._slots_as_a_set(record)
        self.after[here] = []
        for transaction in self._transactions(record):
            outcome = self._engine.decide(record, transaction)
            self.tried.append((record, transaction, outcome))
            match outcome["outcome"]:
                case "conflict":
                    self.conflicts.append((record, transaction))
                case "accepted":
                    self._add(here, Engine.apply(record, outcome), queue)
                case "duplicate" | "refused":
                    pass
                case other:
                    raise AssertionError(f"the walk made a transaction with the outcome {other!r}: {transaction}")

    def _add(self, here: str, next_record: dict[str, Any], queue: list[dict[str, Any]]) -> None:
        there = self._slots_as_a_set(next_record)
        self.after[here].append(there)
        if there in self.records:
            return
        if len(self.records) >= RECORDS:
            self.closed = False
            return
        self.records[there] = next_record
        queue.append(next_record)

    @staticmethod
    def _slots_as_a_set(record: dict[str, Any]) -> str:
        slots = sorted(json.dumps(slot, sort_keys=True, default=float) for slot in record["slots"])
        return json.dumps([record["seed"], slots], sort_keys=True, default=float)

    # -- the transactions that the walk tries for one record ---------------------
    def _transactions(self, record: dict[str, Any]) -> list[dict[str, Any]]:
        """Each message template of each role, filled in; and each message
        with each choice of the values that the record has for its input
        keys, whether a template offers it or not."""
        found = self._from_templates(record) + self._from_every_message(record)
        once = {json.dumps(transaction, sort_keys=True, default=float): transaction for transaction in found}
        return list(once.values())

    def _from_templates(self, record: dict[str, Any]) -> list[dict[str, Any]]:
        found = []
        for role in self._body["roles"]:
            for template in self._engine.enabled(record, role["name"]):
                found += [Engine.fill(template, values) for values in self._supplied(template["supply"])]
        return found

    def _from_every_message(self, record: dict[str, Any]) -> list[dict[str, Any]]:
        seen = self._values_of_keys(record)
        found = []
        for message in self._body["messages"]:
            reads = [name for name in message["in"] if name in self._keys]
            for chosen in product(*(seen.get(name, []) for name in reads)):
                keys = dict(zip(reads, chosen, strict=True))
                for values in self._supplied(message["out"]):
                    found.append({"protocol": record["protocol"], "message": message["name"], "keys": keys, "out": values})
        return found

    def _values_of_keys(self, record: dict[str, Any]) -> dict[str, list[Any]]:
        seen: dict[str, list[Any]] = {}
        for carried in [record["seed"], *(slot["keys"] for slot in record["slots"])]:
            for name, value in carried.items():
                if name in self._keys and value not in seen.setdefault(name, []):
                    seen[name].append(value)
        return seen

    def _supplied(self, names: list[str]) -> list[dict[str, Any]]:
        """Each choice of a value for each name: two values for a key, one for another parameter."""
        choices = [[self._value(name, n) for n in range(2 if name in self._keys else 1)] for name in names]
        return [dict(zip(names, chosen, strict=True)) for chosen in product(*choices)]

    def _value(self, name: str, n: int) -> Any:
        return synthetic_value(self._types[name], name, n)

    # -- section 8.3: completes ---------------------------------------------------
    def reach_a_done_record(self) -> set[str]:
        """The walked records from which the walk reaches a done record."""
        good = {key for key, record in self.records.items() if self._engine.done(record)}
        grew = True
        while grew:
            more = {key for key, after in self.after.items() if key not in good and good.intersection(after)}
            good |= more
            grew = bool(more)
        return good


# -- the protocols ------------------------------------------------------------------------------


def _one(source: str) -> Protocol:
    [protocol] = Charters().compile(source).values()
    return protocol


EXAMPLES = {
    # Two roles can each open, and each can close: every two producers are mutually visible.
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
    # X and Y produce p, and the sender of Y never sees X.
    "ThirdProducer": """protocol ThirdProducer {
      roles { a: Agent; b: Agent; c: Agent; }
      bindings { id: String @key @external; p: String; }
      messages { a -> b.X { in id; out p; } c -> b.Y { in id; out p; } }
    }""",
    # Two roles that never see each other's message mint the same key.
    "ThirdMinter": """protocol ThirdMinter {
      roles { a: Agent; b: Agent; c: Agent; }
      bindings { id: String @key @external; r: String @key; p: String @nilable; q: String @nilable; }
      messages { a -> b.X { in id; out r; out p; } c -> b.Y { in id; out r; out q; } }
    }""",
    # X and Y are not mutually visible, and the protocol is safe: the token decides.
    "TokenChoice": """protocol TokenChoice {
      roles { a: Agent; b: Agent; c: Agent; }
      bindings { id: String @key; tok: String @nilable; p: String; }
      messages {
        a -> b.Open { out id; }
        a -> c.Give { in id; out tok; nil p; }
        a -> b.X { in id; out p; nil tok; }
        c -> b.Y { in id; in tok; out p; }
      }
    }""",
    # Safe; E and F of one round block each other on one record, so Win is never sent.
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
}

def _protocols() -> list[tuple[str, Protocol]]:
    """Every charter fixture, and the examples of this file."""
    found: list[tuple[str, Protocol]] = []
    for path in sorted([*(ROOT / "tests").rglob("*.charter"), *(ROOT / "specs").rglob("*.charter")]):
        for name, protocol in Charters().compile(path.read_text()).items():
            found.append((f"{path.relative_to(ROOT)}:{name}", protocol))
    found += [(name, _one(source)) for name, source in sorted(EXAMPLES.items())]
    return found


PROTOCOLS = _protocols()
IDS = [where for where, _ in PROTOCOLS]


def _body(protocol: Protocol) -> dict[str, Any]:
    return ProtocolDocument(protocol).to_json()["body"]


# -- the text and the reference say the same of each protocol ------------------------------------


@pytest.mark.parametrize(("where", "protocol"), PROTOCOLS, ids=IDS)
def test_each_protocol_has_key_integrity_as_section_5_5_reads(where: str, protocol: Protocol) -> None:
    """MSG-8: the model makes no protocol without key integrity."""
    assert Reading83(_body(protocol)).has_key_integrity(), where


def test_key_integrity_as_section_5_5_reads_is_what_the_loader_vectors_say() -> None:
    """For each loader vector whose body has the form of one: the body has
    no key integrity, as the text reads, exactly when the vector lists
    ``MSG-8`` among the rules that the document breaks."""
    vectors = json.loads((ROOT / "tests/wire/vectors/refusals.json").read_text(encoding="utf-8"))["vectors"]
    read = 0
    without = []
    for vector in vectors:
        document = vector.get("document")
        if not isinstance(document, dict) or not isinstance(document.get("body"), dict):
            continue
        try:
            holds = Reading83(document["body"]).has_key_integrity()
        except (KeyError, TypeError):
            continue        # a body of a wrong form: section 7 refuses it, and section 5 is not asked
        read += 1
        listed = "MSG-8" in vector.get("breaks", [])
        assert holds is (not listed), vector["name"]
        if not holds:
            without.append(vector["name"])
    assert read >= 55 and len(without) == 4


@pytest.mark.parametrize(("where", "protocol"), PROTOCOLS, ids=IDS)
def test_the_condition_of_saf_1_as_it_reads_is_the_check_that_the_reference_verifier_names(where: str, protocol: Protocol) -> None:
    """The reference verifier writes ``mutual visibility`` in ``by`` exactly
    for the protocols that have the condition of SAF-1."""
    safe = verdict(protocol, max_states=BUDGET)["safe"]
    named = safe["shown"] and "mutual visibility" in safe["by"]
    assert Reading83(_body(protocol)).saf_1_says_safe() is named, where


# -- SAF-1, run ---------------------------------------------------------------------------------


def _walks_of(protocols: list[tuple[str, Protocol]]) -> list[tuple[str, Walk]]:
    return [(where, Walk(protocol)) for where, protocol in protocols]


def test_no_walked_record_of_a_protocol_with_the_condition_of_saf_1_gets_a_conflict() -> None:
    """The basis "run" of SAF-1, with its figures.  Section 8.4 quotes them."""
    with_the_condition = [(where, p) for where, p in PROTOCOLS if Reading83(_body(p)).saf_1_says_safe()]
    walks = _walks_of(with_the_condition)
    for where, walk in walks:
        assert not walk.conflicts, (where, walk.conflicts[0])
    records = sum(len(walk.records) for _, walk in walks)
    not_closed = [where for where, walk in walks if not walk.closed]
    figures = f"{len(walks)} protocols, {records:,} records"
    assert figures in SPECIFICATION.read_text(encoding="utf-8"), (figures, not_closed)


def test_no_walked_record_of_a_protocol_that_the_reference_verifier_shows_safe_gets_a_conflict() -> None:
    """What ``"shown": true`` says (section 8.3), for the three checks of the
    reference verifier, on the walked records."""
    shown = [(where, p) for where, p in PROTOCOLS if verdict(p, max_states=BUDGET)["safe"]["shown"]]
    assert len(shown) > 40
    for where, walk in _walks_of(shown):
        assert not walk.conflicts, (where, walk.conflicts[0])


@pytest.mark.parametrize("name", ["ThirdProducer", "ThirdMinter"])
def test_the_walk_finds_the_conflict_of_a_protocol_that_is_not_safe(name: str) -> None:
    protocol = _one(EXAMPLES[name])
    assert not Reading83(_body(protocol)).saf_1_says_safe()
    assert verdict(protocol, max_states=BUDGET)["safe"]["shown"] is False
    walk = Walk(protocol)
    assert walk.closed and walk.conflicts
    record, transaction = walk.conflicts[0]
    assert len(record["slots"]) == 1 and record["slots"][0]["message"] != transaction["message"]


def test_the_condition_of_saf_1_is_not_necessary() -> None:
    """``TokenChoice``: X and Y produce ``p`` and are not mutually visible.
    No walked record gets a conflict, and the reference verifier shows the
    protocol safe by another check."""
    protocol = _one(EXAMPLES["TokenChoice"])
    assert not Reading83(_body(protocol)).saf_1_says_safe()
    safe = verdict(protocol, max_states=BUDGET)["safe"]
    assert safe["shown"] is True and "mutual visibility" not in safe["by"]
    walk = Walk(protocol)
    assert walk.closed and not walk.conflicts


# -- completes ----------------------------------------------------------------------------------


def test_a_protocol_whose_completion_the_reference_verifier_proved_reaches_a_done_record_from_each_walked_record() -> None:
    """What ``"verdict": "proved"`` says (section 8.3), on the walks that are
    closed.  A walk that is not closed is not judged: a done record can be
    outside it."""
    proved = [(where, p) for where, p in PROTOCOLS if verdict(p, max_states=BUDGET)["completes"]["verdict"] == "proved"]
    judged = 0
    for where, walk in _walks_of(proved):
        if not walk.closed:
            continue
        judged += 1
        assert walk.reach_a_done_record() == set(walk.records), where
    assert judged > 20


def test_a_safe_protocol_that_does_not_complete_is_refuted() -> None:
    """``RetryCross`` is safe by SAF-1.  No walked record reaches a done
    record, and the walk is closed for the values that it tries.  The
    reference verifier says ``refuted`` (until 2026-11-30 it said ``not
    established``)."""
    protocol = _one(EXAMPLES["RetryCross"])
    assert Reading83(_body(protocol)).saf_1_says_safe()
    walk = Walk(protocol)
    assert walk.closed and not walk.conflicts
    assert walk.reach_a_done_record() == set()
    assert verdict(protocol, max_states=BUDGET)["completes"]["verdict"] == "refuted"


# -- three claims of the proof question, run ------------------------------------------------------


class Rows:
    """Section 9.3, read literally, for one record: the home of a parameter
    (section 5.5), the value of a parameter at keys, and the inputs of the
    row of a slot."""

    reading: Reading83
    record: dict[str, Any]

    def __init__(self, reading: Reading83, record: dict[str, Any]) -> None:
        self.reading = reading
        self.record = record

    def home(self, name: str) -> set[str]:
        [first, *_] = [m for m in self.reading.body["messages"] if name in m["out"]]
        return self.reading.keys_of(first)

    def values_at(self, name: str, keys: dict[str, Any]) -> list[Any]:
        """Each value that the text can mean with "the value of a parameter at keys"."""
        if name in self.reading.external:
            return [self.record["seed"][name]]
        home = self.home(name)
        if not home <= set(keys):
            return []
        slots = [s for s in self.record["slots"] if name in s["out"] and all(s["keys"][k] == keys[k] for k in home)]
        return [s["out"][name] for s in slots]

    def inputs_of(self, slot: dict[str, Any]) -> dict[str, list[Any]]:
        [message] = [m for m in self.reading.body["messages"] if m["name"] == slot["message"]]
        return {name: self.values_at(name, slot["keys"]) for name in message["in"] if name not in self.reading.keys}

    def has_a_second_production(self) -> bool:
        """Two slots that produce one non-key under the same keys of its home,
        or that mint one key and are equal on each key that both have."""
        for first, second in combinations(self.record["slots"], 2):
            shared = set(first["keys"]) & set(second["keys"])
            if any(first["keys"][k] != second["keys"][k] for k in shared):
                continue
            if set(first["out"]) & set(second["out"]) or self._minted(first) & self._minted(second):
                return True
        return False

    def _minted(self, slot: dict[str, Any]) -> set[str]:
        [message] = [m for m in self.reading.body["messages"] if m["name"] == slot["message"]]
        return {name for name in message["out"] if name in self.reading.keys}


WITH_KEY_INTEGRITY = PROTOCOLS
"""Each protocol has key integrity (MSG-8).  Until 2026-11-29 four charter
fixtures had none, and the three claims were run on the other 50."""


def test_the_three_claims_are_run_on_fifty_protocols() -> None:
    assert len(PROTOCOLS) == 50


@pytest.mark.parametrize(("where", "protocol"), WITH_KEY_INTEGRITY, ids=[where for where, _ in WITH_KEY_INTEGRITY])
def test_a_walked_record_has_no_second_production_and_one_value_for_each_input(where: str, protocol: Protocol) -> None:
    """Claims 1 and 2: on a reached record no two slots are a second
    production, so "the value of a parameter at keys" is one value; and the
    inputs of a slot, read from a later record, are the ``in`` of the outcome
    that made the slot."""
    reading = Reading83(_body(protocol))
    walk = Walk(protocol)
    for record in walk.records.values():
        rows = Rows(reading, record)
        assert not rows.has_a_second_production(), (where, record["slots"])
        for slot in record["slots"]:
            assert all(len(values) == 1 for values in rows.inputs_of(slot).values()), (where, slot)
    for record, _, outcome in walk.tried:
        if outcome["outcome"] != "accepted":
            continue
        before, after = Rows(reading, record), Rows(reading, Engine.apply(record, outcome))
        *earlier, new = after.record["slots"]
        assert {name: values[0] for name, values in after.inputs_of(new).items()} == outcome["in"], (where, new)
        assert [after.inputs_of(slot) for slot in earlier] == [before.inputs_of(slot) for slot in record["slots"]], where


@pytest.mark.parametrize(("where", "protocol"), WITH_KEY_INTEGRITY, ids=[where for where, _ in WITH_KEY_INTEGRITY])
def test_a_transaction_that_its_sender_can_send_has_a_message_template(where: str, protocol: Protocol) -> None:
    """Claim 8, on the protocols of this file: when the outcome is
    ``accepted`` or ``conflict``, the list of message templates of the
    sender has one with the message and the keys of the transaction, and
    with the ``in`` of an accepted outcome.  For ``conflict`` the claim is
    false in general (the proof reader's ``RivalRoot``); none of these
    protocols mints an entry key that the record already has."""
    senders = {m["name"]: m["sender"] for m in _body(protocol)["messages"]}
    engine = Engine(protocol)
    met = 0
    for record, transaction, outcome in Walk(protocol).tried:
        if outcome["outcome"] not in ("accepted", "conflict"):
            continue
        met += 1
        templates = engine.enabled(record, senders[transaction["message"]])
        same = [t for t in templates if t["message"] == transaction["message"] and t["keys"] == transaction["keys"]]
        assert len(same) == 1, (where, transaction)
        if outcome["outcome"] == "accepted":
            assert same[0]["in"] == outcome["in"], (where, transaction)
    assert met, where


HELD_ENTRY_STAMP = """protocol HeldEntryStamp {
  roles { a: Agent; b: Agent; }
  bindings { t: "T" @key; k: "K" @key; r: "0" | "1" @key; }
  messages {
    a -> b.Seed  { out t; }
    a -> b.Both  { out t; out k; }
    a -> b.Start { in t; out r; }
    a -> b.Stamp { in t; in r; out k; }
  }
}"""
"""The proof reader's (``docs/theory/safe_and_completes_proofs.md``, section
8).  ``Both`` has no key among its inputs, so ``k`` is an entry key, also on
a record on which ``Both`` was never sent."""


CHOSEN_ROUND = """protocol ChosenRound {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; r: String @key; pick: String @key; result: String; }
  messages {
    a -> b.Open  { out id; }
    a -> b.Whole { out id; out pick; }
    a -> b.Round { in id; out r; }
    b -> a.Pick  { in id; in r; out pick; }
    a -> b.Close { in id; in pick; out result; }
  }
}"""
"""A message of a round mints the entry key ``pick``: one round gives the
enactment its value, and ``Close`` follows once.  ``Whole`` has no key among
its inputs, which makes ``pick`` an entry key.  (``OneRoundWins`` of the
engine's vectors is this protocol with a third role that sends ``Whole``, so
that a vector has a conflict; that one is not safe.)"""

LATER_MINT = """protocol LaterMint {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { u: String @key @external; r: String @key; t: String @key; p: String; z: String @nilable; }
  messages {
    a -> b.Round { in u; out r; }
    a -> b.Make  { in u; in r; out t; out p; }
    a -> b.Root  { out t; in z; }
    b -> c.Z     { in t; out z; }
  }
}"""
"""The proof reader's second example (the same section 8)."""

QUOTES = """protocol Quotes {
  roles { buyer: Agent; seller: Agent; }
  bindings { rfq: String @key; quote: String @key; order: String @key;
             item: String; price: String; paid: String; shipped: String; }
  messages {
    buyer  -> seller.Ask      { out rfq; }
    buyer  -> seller.Direct   { out rfq; out order; }
    buyer  -> seller.Describe { in rfq; out item; }
    seller -> buyer.Quote     { in rfq; in item; out quote; out price; }
    buyer  -> seller.Accept   { in rfq; in quote; in price; out order; }
    buyer  -> seller.Pay      { in rfq; in order; out paid; }
    seller -> buyer.Ship      { in rfq; in order; in paid; out shipped; }
  }
}"""
"""One quote of many is accepted.  ``Accept`` is a message of a quote and
mints the entry key ``order``.  ``Direct`` has no key among its inputs,
which makes ``order`` an entry key, and it is a second way to open: a buyer
can send it first.  ``Describe`` can follow each of the two openings."""

QUOTES_ITEM_AT_OPENING = QUOTES.replace("protocol Quotes", "protocol QuotesItemAtOpening").replace(
    "Ask      { out rfq; }", "Ask      { out rfq; out item; }"
).replace("    buyer  -> seller.Describe { in rfq; out item; }\n", "")
"""The same with the item in the opening message ``Ask``, and no
``Describe``.  After ``Direct`` no engine accepts ``Ask``, and no other
message produces the required ``item``."""

MINTS_AN_ENTRY_KEY_IN_A_ROUND = {"ChosenRound": CHOSEN_ROUND, "HeldEntryStamp": HELD_ENTRY_STAMP, "LaterMint": LATER_MINT}
"""Each has a message that mints an entry key and that has a key that is not
an entry key.  No charter fixture has such a message that can be sent."""


def test_a_record_mints_an_entry_key_once() -> None:
    """``OUT-11`` (Richard, 2026-11-30: "Yes, build it").  After ``Stamp``
    of round 0 the record has a value for the entry key ``k``.  TPL-3,
    statement 2, then leaves out ``Stamp``, which mints ``k``, and OUT-11
    refuses ``Stamp`` of round 1 with the same value.  Until that day the
    engine accepted it: the proof reader's counterexample to claim 8.  The
    protocol is safe and it does not complete: round 1 stays half made."""
    protocol = _one(HELD_ENTRY_STAMP)
    assert Reading83(_body(protocol)).saf_1_says_safe()
    engine = Engine(protocol)
    record = engine.initial_record({})
    steps = [
        ("Seed", {}, {"t": "T"}),
        ("Start", {"t": "T"}, {"r": "0"}),
        ("Start", {"t": "T"}, {"r": "1"}),
        ("Stamp", {"t": "T", "r": "0"}, {"k": "K"}),
    ]
    for message, keys, out in steps:
        offered = [(t["message"], t["keys"]) for t in engine.enabled(record, "a")]
        assert (message, keys) in offered
        outcome = engine.decide(record, {"protocol": record["protocol"], "message": message, "keys": keys, "out": out})
        assert outcome["outcome"] == "accepted"
        record = Engine.apply(record, outcome)
    assert not engine.done(record)
    assert all(template["message"] != "Stamp" for template in engine.enabled(record, "a"))
    assert engine.enabled(record, "b") == []
    last = {"protocol": record["protocol"], "message": "Stamp", "keys": {"t": "T", "r": "1"}, "out": {"k": "K"}}
    assert engine.decide(record, last) == {"outcome": "refused", "reasons": [{"parameter": "k", "reason": "already minted"}]}
    walk = Walk(protocol)
    assert walk.closed and not walk.conflicts
    here = Walk._slots_as_a_set(record)
    assert here in walk.records and here not in walk.reach_a_done_record()


@pytest.mark.parametrize("name", sorted(MINTS_AN_ENTRY_KEY_IN_A_ROUND))
def test_each_accepted_transaction_has_a_message_template(name: str) -> None:
    """The note of OUT-11, on three protocols in which a message of a round
    mints an entry key: the walk meets the reason ``already minted``, and
    each transaction with the outcome ``accepted`` is made from a message
    template of its sender.  Each is safe by SAF-1, and no walked record
    gets a conflict."""
    protocol = _one(MINTS_AN_ENTRY_KEY_IN_A_ROUND[name])
    assert Reading83(_body(protocol)).saf_1_says_safe()
    senders = {m["name"]: m["sender"] for m in _body(protocol)["messages"]}
    engine = Engine(protocol)
    walk = Walk(protocol)
    assert walk.closed and not walk.conflicts
    accepted, minted_again = 0, 0
    for record, transaction, outcome in walk.tried:
        minted_again += any(reason["reason"] == "already minted" for reason in outcome.get("reasons", []))
        if outcome["outcome"] != "accepted":
            continue
        accepted += 1
        templates = engine.enabled(record, senders[transaction["message"]])
        same = [t for t in templates if t["message"] == transaction["message"] and t["keys"] == transaction["keys"]]
        assert len(same) == 1 and same[0]["in"] == outcome["in"], (name, transaction)
    assert accepted > 0 and minted_again > 0, name


def test_one_round_of_many_is_chosen_and_the_protocol_completes_on_the_walk() -> None:
    """What OUT-11 lets a protocol say (its note): the first ``Pick`` gives
    the enactment its ``pick``, no record has a second one, and each walked
    record reaches a done record."""
    walk = Walk(_one(CHOSEN_ROUND))
    assert walk.closed and not walk.conflicts
    assert walk.reach_a_done_record() == set(walk.records)
    picks = [sum(slot["message"] == "Pick" for slot in record["slots"]) for record in walk.records.values()]
    assert max(picks) == 1


def test_the_opening_message_that_makes_the_key_an_entry_key_is_a_path_of_its_own() -> None:
    """The second note of OUT-11.  The message with no key among its inputs
    that mints the key (``Direct``) can be the first message of an
    enactment.  In ``QuotesItemAtOpening`` the other opening message
    produces the required ``item``: each walked record that reaches no done
    record has ``Direct`` and not ``Ask``, and each other record reaches
    one.  In ``Quotes`` a message of the task produces ``item``, and each
    walked record reaches a done record.  The reference verifier tells the
    two apart since stage B of 2026-11-30: ``proved`` for ``Quotes``, and
    ``refuted`` for the other, with the run ``Direct``.  (Before that it
    said ``not established`` of the two.)  The walk here is a run inside the
    bounds of this file, with two values for each key."""
    whole = Walk(_one(QUOTES))
    assert whole.closed and not whole.conflicts
    assert whole.reach_a_done_record() == set(whole.records)
    stuck = Walk(_one(QUOTES_ITEM_AT_OPENING))
    assert stuck.closed and not stuck.conflicts
    good = stuck.reach_a_done_record()
    opened_with = {key: {slot["message"] for slot in record["slots"]} & {"Ask", "Direct"} for key, record in stuck.records.items()}
    assert {key for key, opening in opened_with.items() if opening == {"Direct"}} == set(stuck.records) - good
    assert len(good) > 0 and len(good) < len(stuck.records)
    assert verdict(_one(QUOTES), max_states=BUDGET)["completes"] == {"verdict": "proved", "by": ["chosen round"]}
    refuted = verdict(_one(QUOTES_ITEM_AT_OPENING), max_states=BUDGET)["completes"]
    assert (refuted["verdict"], refuted["by"], [sent["message"] for sent in refuted["run"]]) == ("refuted", ["chosen round"], ["Direct"])


def test_after_that_opening_message_no_engine_accepts_the_other_one() -> None:
    """Why ``QuotesItemAtOpening`` sticks after ``Direct``: ``Ask`` mints
    ``rfq``, which the record has.  With the value of the record the buyer
    knows it already (OUT-8); with another value the transaction is of
    another enactment (OUT-7).  The engine offers the buyer ``Pay`` and
    nothing that produces ``item``."""
    engine = Engine(_one(QUOTES_ITEM_AT_OPENING))
    record = engine.initial_record({})
    direct = {"protocol": record["protocol"], "message": "Direct", "keys": {}, "out": {"rfq": "R-1", "order": "O-1"}}
    record = Engine.apply(record, engine.decide(record, direct))
    reasons = {}
    for rfq in ("R-1", "R-2"):
        ask = {"protocol": record["protocol"], "message": "Ask", "keys": {}, "out": {"rfq": rfq, "item": "a chair"}}
        reasons[rfq] = engine.decide(record, ask)
    assert reasons == {
        "R-1": {"outcome": "refused", "reasons": [{"parameter": "rfq", "reason": "already known"}]},
        "R-2": {"outcome": "refused", "reasons": [{"parameter": "rfq", "reason": "another enactment"}]},
    }
    assert [template["message"] for template in engine.enabled(record, "buyer")] == ["Pay"]
    assert engine.enabled(record, "seller") == []
    assert not engine.done(record)


def test_the_reference_verifier_decides_a_protocol_in_which_a_round_mints_an_entry_key() -> None:
    """Section 8.4 has a note: such a protocol has the third shape that the
    reference verifier decides (stage B, 2026-11-30; before that, ``not
    established`` for each).  ``ChosenRound`` completes; ``HeldEntryStamp``
    and ``LaterMint`` do not; the two charter fixtures that have such a
    message (which can never be sent) complete, one of them with a round
    key of type ``UUID``, which has too many values to walk and is decided
    from one round.  (The count of rounds of the searches under LoST has no
    basis for such a protocol: the key is minted under two sets of keys.)"""
    chains = (ROOT / "tests" / "wire" / "protocols" / "ping-pong-chain.charter").read_text(encoding="utf-8")
    protocols = [_one(source) for source in MINTS_AN_ENTRY_KEY_IN_A_ROUND.values()] + list(Charters().compile(chains).values())
    assert len(protocols) == 5
    for protocol in protocols:
        entry = set(protocol.entry_keys())
        keys = {p["name"] for p in _body(protocol)["parameters"] if p["key"]}
        such = [m["name"] for m in _body(protocol)["messages"]
                if entry.intersection(m["out"]) and not keys.intersection([*m["in"], *m["out"]]) <= entry]
        assert such, protocol.name
        counted = rounds(protocol)
        assert counted.basis is Basis.NONE and [broken.breach for broken in counted.breaches] == [Breach.TWO_PARENTS], protocol.name
        found = shape(protocol)
        assert found is not None and found[0] is Shape.ROUND_KEY, protocol.name
    words = {protocol.name: verdict(protocol, max_states=BUDGET)["completes"]["verdict"] for protocol in protocols}
    assert words == {
        "ChosenRound": "proved", "HeldEntryStamp": "refuted", "LaterMint": "refuted",
        "PingPongChain": "proved", "PingPongPayloadChain": "proved",
    }
    chain = next(protocol for protocol in protocols if protocol.name == "PingPongChain")
    assert verdict(chain, max_states=BUDGET)["completes"] == {"verdict": "proved", "by": ["chosen round"]}
