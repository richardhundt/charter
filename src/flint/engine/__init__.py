"""The engine: ``decide`` and ``apply`` over one record.

Everything here is a pure function of what it is handed: no I/O, no clock,
nothing kept between calls.

**The record** is ``{"protocol": ..., "seed": {...}, "slots": [...]}``.  It
is the state of one enactment of a protocol.  ``protocol`` is the content
hash of that protocol, so a record says what it
means wherever it is kept or sent.  The seed is one value for each external
parameter, known to every role.  A slot is ``{"message": ..., "keys":
{...}, "out": {...}}``: a message that was accepted, the keys it carries,
and the non-key values it produced, each once.  It holds nothing else: not
the values the message only read, and nothing of who sent it or when.  The
slots are in the order the messages were accepted.  No rule that accepts or
refuses a message reads that order.  Two orders in the answers do follow
it: the order of the key choices that ``enabled`` offers, and the order of
the collisions in a ``conflict``.

**A transaction** is what a sender hands in: ``{"protocol": ..., "message":
..., "keys": {...}, "out": {...}}``.  ``protocol`` is the hash of the
protocol it is written for.  ``keys`` has a value for each key the message
reads, and ``out`` a value for everything the message produces: each key it
mints and each non-key it produces.  It carries no value for a non-key it
only reads.  So a transaction differs from a slot in one place: a key the
message mints is under ``out`` in the transaction, as BSPL has it (a minted
key is an ``out`` parameter), and under ``keys`` in the slot, with the other
keys the message carries.

**Which protocol.**  The engine is handed a protocol and reads its hash,
the member ``content_hash``, which every protocol has from the moment it is
built (:mod:`flint.model.protocol`).  No call of the engine works a hash
out; the engine has no hashing of its own.  A record that names another
protocol is a ``ValueError``, as a record of the wrong form is: the caller
handed in a record that is not this protocol's.  A transaction that names
another protocol is ``malformed``, with that as its one problem: nothing
else in it can be read against this protocol.

**decide(protocol, record, transaction)** gives one outcome:

* ``accepted``: the message may be sent now and produces nothing already
  produced.  The outcome says that it is accepted and carries the completed message:
  ``{"outcome": "accepted", "message": ..., "keys": {...}, "in": {...},
  "out": {...}}``, with the name of the message, every key it carries (read
  or minted), the non-key values it read, filled in from the record, and
  the non-key values it produced.  In every form of the engine, ``message``
  is the name of a message.
* ``duplicate``: exactly this is already in the record.
* ``refused``: the sender may not send it now, with every reason.
* ``malformed``: the transaction's own form is wrong, with every problem.
  A problem is data: ``{"problem": ..., "at": [...]}``: which problem it is, and
  the place in the transaction where it is.  The place is a list of steps from
  the top of the transaction: a string for a member of an object, a whole
  number for a position in a list.  The five problems are ``missing``, ``not
  expected``, ``wrong type``, ``another protocol`` and ``unknown message``.
  A problem holds no text: a sentence for a person is written from it
  outside the engine (``flint.adapters.texts``).
* ``conflict``: the sender may send it, and it would produce something
  already produced.  This cannot arise for a protocol shown safe; it is here
  so that the record is protected whatever protocol the engine is handed.

**The order of a list.**  Every list in an answer has one order, which
follows from names and from the record and never from the order in which the
protocol's parts were written or are held.  "By name" is the one order of
names, the order the canonical form uses
(``flint.model.names.sorted_names``).

* The message templates of ``enabled``: by the name of the message; for one
  message, by the choices of its keys, the keys taken by name and the last
  one varying fastest, the values of a key in the order in which the role
  first saw them.
* ``supply`` in a template: by name.
* The reasons of ``refused``: by the name of the parameter.
* The problems of ``malformed``: what is wrong with the members of the
  transaction, then with the names under ``keys``, then with those under
  ``out`` (in each, what is missing by name, then what is not expected by
  name); then the values of the wrong type, those under ``keys`` first,
  each by name.  Inside a struct, the fields go by name.
* The collisions of ``conflict``: by slot, in the order of the record; for
  one slot, by the name of the parameter.
* The slots of a record: in the order the messages were accepted.

**apply(record, outcome)** gives a record: for ``accepted`` the record with the
slot appended, for any other outcome the record as it is.  **step** is
``apply`` after ``decide``.

**enabled(protocol, record, role)** answers what *role* may send now, as a
list of message templates: ``{"protocol": ..., "message": ..., "keys":
{...}, "in": {...}, "supply": [...]}``.  A template has the protocol's hash,
a message, the keys already fixed, the values the message will read, and
the names the sender must supply (each key the message mints and each
non-key it produces).  Everything but ``supply`` is fixed by the record.  A
message that mints a key is enabled for any new value of it, so the answer
is a shape to fill in, not a list of transactions.

**fill(template, values)** makes the transaction: the template's protocol,
message and keys as they are, and *values* as ``out``.  So the code that
fills a role writes values and no structure: it picks a template, supplies
a value for each name in ``supply``, and hands the result to ``step``.

The engine writes no JSON Schema.  The schema of what a template asks for,
and one schema for several templates together, are functions of the
protocol and of the templates alone, not of the record; they are an
adapter's (``flint.adapters.schemas``), beside the engine and not part of
it.

**done(protocol, record)** answers a level: whether the enactment is done as
of this record.  It is about what is bound, never about what may still be
sent, and it can stop holding when another message is accepted.  The engine
fires no event for it: a consumer outside the engine is told the level when
it attaches and at every change.

The rules are LoST's, evaluated on the record: a role's view is the seed and
the slots of the messages it sent or received, each slot read as the row it
stands for (its keys, what it produced, and what it read, looked up at each
value's home).  That the record is enough for this, under key integrity, is
``docs/theory/slot_rebuild_proofs.md``: a hand proof, not mechanically
checked.  ``tests/engine`` holds this module to the reference rules
(``flint.verifier.history``) on every run of one enactment of every charter fixture.

This module imports the protocol model, the check of a value against its
type, the one equality of values, and the one order of names.  It does not import the reference
rules, the published schemas or any adapter.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from flint.model.names import sorted_names
from flint.model.models import Designation, MessageDefinition, MessageParameter
from flint.model.protocol import Protocol
from flint.model.schema import MISSING, NOT_EXPECTED, WRONG_TYPE, normalize_value, problem, type_problem
from flint.model.values import among, same_value

# The five outcomes.  A closed set: ``OUTCOMES`` lists it.
ACCEPTED = "accepted"
DUPLICATE = "duplicate"
REFUSED = "refused"
MALFORMED = "malformed"
CONFLICT = "conflict"
OUTCOMES = (ACCEPTED, DUPLICATE, REFUSED, MALFORMED, CONFLICT)

# The four reasons a message is refused.  A closed set: ``REASONS`` lists it.
UNKNOWN = "unknown"
"""Why an ``in`` parameter refuses a message: the sender does not know it."""
ALREADY_KNOWN = "already known"
"""Why an ``out`` parameter refuses a message: the sender already knows it."""
MUST_BE_UNKNOWN = "must be unknown"
"""Why a ``nil`` parameter refuses a message: the sender knows it."""
ANOTHER_ENACTMENT = "another enactment"
"""Why an entry key refuses a message: the record holds another value of it."""
REASONS = (UNKNOWN, ALREADY_KNOWN, MUST_BE_UNKNOWN, ANOTHER_ENACTMENT)

# The five problems of a ``malformed`` outcome.  A closed set:
# ``PROBLEMS`` lists it.  The first three are the model's, since the check
# of a value against its type reports them too.
ANOTHER_PROTOCOL = "another protocol"
"""A problem: the transaction names a protocol that is not this one."""
UNKNOWN_MESSAGE = "unknown message"
"""A problem: the transaction names a message the protocol does not have."""
PROBLEMS = (MISSING, NOT_EXPECTED, WRONG_TYPE, ANOTHER_PROTOCOL, UNKNOWN_MESSAGE)

# The members of each form.  Constants: nothing writes to them.
_RECORD = frozenset({"protocol", "seed", "slots"})
_SLOT = frozenset({"message", "keys", "out"})
_TRANSACTION = frozenset({"protocol", "message", "keys", "out"})
_TEMPLATE = frozenset({"protocol", "message", "keys", "in", "supply"})
_ACCEPTED = frozenset({"outcome", "message", "keys", "in", "out"})


class _Rules:
    """What the rules read of a protocol.  It is worked out for each call
    of a public function: nothing is kept from one call to the next."""

    def __init__(self, protocol: Protocol) -> None:
        self.protocol = protocol
        self.hash = protocol.content_hash       # a member of every protocol (the module's doc)
        self.messages: dict[str, MessageDefinition] = {m.name: m for m in protocol.messages}
        # The names of the messages, and for each message its parameters,
        # by name: the order of every list in an answer (the module's doc).
        # The order in which the protocol holds its parts is not read.
        self.message_names: list[str] = sorted_names(self.messages)
        self.parameters: dict[str, list[MessageParameter]] = {}
        for m in protocol.messages:
            by_name = {a.name: a for a in m.parameters}
            self.parameters[m.name] = [by_name[name] for name in sorted_names(by_name)]
        self.types = {p.name: p.datatype for p in protocol.parameters}
        self.keys = {p.name for p in protocol.parameters if p.key}
        self.external = {p.name for p in protocol.parameters if p.is_ is Designation.IN}
        self.carried_keys: dict[str, list[str]] = {}
        self.produced: dict[str, list[str]] = {}
        self.read: dict[str, list[str]] = {}
        self.minted: dict[str, list[str]] = {}
        self.taken: dict[str, list[str]] = {}
        self.supplied: dict[str, list[str]] = {}
        for m in protocol.messages:
            # A key is read or minted, never nil (the model refuses that).
            # Each list is by name.
            adorned = self.parameters[m.name]
            self.taken[m.name] = [a.name for a in adorned if a.is_ is Designation.IN and a.name in self.keys]
            self.supplied[m.name] = [a.name for a in adorned if a.is_ is Designation.OUT]
            self.carried_keys[m.name] = [a.name for a in adorned if a.name in self.keys]
            self.produced[m.name] = [a.name for a in adorned if a.is_ is Designation.OUT and a.name not in self.keys]
            self.read[m.name] = [a.name for a in adorned if a.is_ is Designation.IN and a.name not in self.keys]
            self.minted[m.name] = [a.name for a in adorned if a.is_ is Designation.OUT and a.name in self.keys]
        # The home of a produced non-key: the keys of the messages that
        # produce it.  Key integrity: they all have the same keys, and every
        # message that mentions the parameter carries them.
        self.home: dict[str, list[str]] = {}
        for m in protocol.messages:
            keys = self.carried_keys[m.name]
            for p in self.produced[m.name]:
                if p not in self.home:
                    self.home[p] = keys
                elif set(self.home[p]) != set(keys):
                    raise ValueError(f"protocol '{protocol.name}' breaks key integrity: '{p}' is produced under two sets of keys")
        for m in protocol.messages:
            for a in m.parameters:
                if a.name in self.home and not _has_all(self.carried_keys[m.name], self.home[a.name]):
                    raise ValueError(
                        f"protocol '{protocol.name}' breaks key integrity: '{m.name}' mentions '{a.name}' without its keys"
                    )
        # The place of a non-key: the keys under which ``done`` asks whether
        # it is bound.  For a parameter that a message produces, the place
        # is its home.  An external non-key has no home, since no message
        # produces it; its place is the keys that every message that
        # mentions it carries.  "Place" is this module's word: the
        # specification defines the home only.
        self.place: dict[str, set[str]] = {}
        for p in protocol.parameters:
            if p.name in self.keys:
                continue
            if p.name in self.home:
                self.place[p.name] = set(self.home[p.name])
                continue
            common: set[str] = set()
            mentioned = False
            for m in protocol.messages:
                if not any(a.name == p.name for a in m.parameters):
                    continue
                carried = set(self.carried_keys[m.name])
                common = common & carried if mentioned else carried
                mentioned = True
            self.place[p.name] = common
        self.required = [p.name for p in protocol.parameters if not (p.key or p.private or p.nilable)]
        # The entry keys: the external keys, and the keys minted by a
        # message that takes no key.  A record holds one value of each.
        self.entry = {k for k in self.keys if k in self.external}
        for m in protocol.messages:
            takes_no_key = len(self.taken[m.name]) == 0
            if takes_no_key:
                self.entry |= set(self.minted[m.name])


@dataclass(frozen=True)
class _Looked:
    """The answer of a lookup: whether there is a value, and the value."""

    found: bool
    value: Any


_NOT_FOUND = _Looked(False, None)


def _has_all(given: Iterable[str], names: Iterable[str]) -> bool:
    """Whether every one of *names* is among *given*."""
    for name in names:
        if name not in given:
            return False
    return True


def _same_at(a: Mapping[str, Any], b: Mapping[str, Any], names: Iterable[str]) -> bool:
    """Whether *a* and *b* have the same value under each of *names*.  Both
    have every one of them."""
    for name in names:
        if not same_value(a[name], b[name]):
            return False
    return True


def _seed_and_slots(rules: _Rules, record: Any) -> tuple[Mapping[str, Any], list[Mapping[str, Any]]]:
    """The seed and the slots of *record*, or a ``ValueError`` saying what is
    wrong with its form.  A record is the caller's to hand in whole; what is
    wrong with it is not an outcome of a transaction."""
    if not isinstance(record, Mapping) or set(record) != _RECORD:
        raise ValueError("the record: an object with exactly 'protocol', 'seed' and 'slots' is expected")
    if record["protocol"] != rules.hash:
        raise ValueError(
            f"the record is of protocol {record['protocol']!r}, and this is protocol '{rules.protocol.name}' ({rules.hash})"
        )
    seed, slots = record["seed"], record["slots"]
    if not isinstance(seed, Mapping) or set(seed) != rules.external:
        raise ValueError(f"the record: the seed has a value for each external parameter and no other: {sorted_names(rules.external)}")
    if not isinstance(slots, list):
        raise ValueError("the record: 'slots' is a list")
    for slot in slots:
        if not isinstance(slot, Mapping) or set(slot) != _SLOT:
            raise ValueError("the record: a slot is an object with exactly 'message', 'keys' and 'out'")
        name = slot["message"]
        if not isinstance(name, str) or name not in rules.messages:
            raise ValueError(f"the record: a slot names {name!r}, which is not a message of the protocol")
        keys, out = slot["keys"], slot["out"]
        if not isinstance(keys, Mapping) or set(keys) != set(rules.carried_keys[name]):
            raise ValueError(f"the record: a slot of '{name}' has a value for each key the message carries and no other")
        if not isinstance(out, Mapping) or set(out) != set(rules.produced[name]):
            raise ValueError(f"the record: a slot of '{name}' has a value for each non-key the message produces and no other")
    return seed, slots


class InvalidSeed(ValueError):
    """A seed that ``initial_record`` refuses.  ``problems`` lists everything
    wrong with it, each in the form of a problem of a ``malformed`` outcome,
    with its place counted from the top of the seed.  The message is for a
    person and is not part of any answer that is compared."""

    def __init__(self, problems: list[dict[str, Any]]) -> None:
        said = []
        for found in problems:
            place = ".".join(str(step) for step in found["at"])
            said.append(found["problem"] if place == "" else f"{found['problem']} at {place}")
        super().__init__("the seed: " + "; ".join(said))
        self.problems = problems


def initial_record(protocol: Protocol, seed: Mapping[str, Any]) -> dict[str, Any]:
    """The record of an enactment in which nothing has been accepted: *seed*, a
    value of its declared type for each external parameter of *protocol*
    and for no other name, normalised, and no slot.  A seed that is not
    that is refused with :class:`InvalidSeed`, which lists every problem."""
    rules = _Rules(protocol)
    problems = _member_problems(seed, rules.external, [])
    if len(problems) == 0:
        for name in sorted_names(rules.external):
            found = type_problem(seed[name], rules.types[name], [name])
            if found is not None:
                problems.append(found)
    if len(problems) > 0:
        raise InvalidSeed(problems)
    return {
        "protocol": rules.hash,
        "seed": {name: normalize_value(seed[name], rules.types[name]) for name in seed},
        "slots": [],
    }


def _member_problems(given: Any, expected: Iterable[str], at: list[Any]) -> list[dict[str, Any]]:
    """What is wrong with the members of *given*, the value at the place
    *at*, which is to be an object with a value for each of *expected* and
    no other: each one missing, then each one that is not expected, each
    list in sorted order.  A *given* that is no object is one problem, of
    the wrong type."""
    if not isinstance(given, Mapping):
        return [problem(WRONG_TYPE, at)]
    expected = set(expected)
    missing = [problem(MISSING, [*at, name]) for name in sorted_names(expected - set(given))]
    extra = [problem(NOT_EXPECTED, [*at, name]) for name in sorted_names(str(n) for n in set(given) - expected)]
    return missing + extra


def _problems(rules: _Rules, transaction: Any) -> list[dict[str, Any]]:
    """Everything wrong with the form of *transaction*, each as a problem
    (the module's doc).  The order: the members of the transaction itself;
    then, when those are right, the names under ``keys`` and under ``out``;
    then the types of the values, those of ``keys`` first, each list in the
    order of the message's parameters."""
    problems = _member_problems(transaction, _TRANSACTION, [])
    if len(problems) > 0:
        return problems
    if transaction["protocol"] != rules.hash:
        # Nothing else in it can be read against this protocol.
        return [problem(ANOTHER_PROTOCOL, ["protocol"])]
    name = transaction["message"]
    if not isinstance(name, str) or name not in rules.messages:
        return [problem(UNKNOWN_MESSAGE, ["message"])]
    problems = _member_problems(transaction["keys"], rules.taken[name], ["keys"])
    problems += _member_problems(transaction["out"], rules.supplied[name], ["out"])
    for member, names in (("keys", rules.taken[name]), ("out", rules.supplied[name])):
        given = transaction[member]
        for p in names:
            if isinstance(given, Mapping) and p in given:
                found = type_problem(given[p], rules.types[p], [member, p])
                if found is not None:
                    problems.append(found)
    return problems


def _lookup(rules: _Rules, seed: Mapping[str, Any], slots: list[Mapping[str, Any]], p: str, keys: Mapping[str, Any]) -> _Looked:
    """Whether the non-key *p* has a value for a message at *keys*, and the
    value: the seed's for an external parameter, otherwise the one
    produced at the same values of the keys of its home."""
    if p in rules.external:
        return _Looked(True, seed[p])
    home = rules.home[p]
    if not _has_all(keys, home):
        return _NOT_FOUND       # its home has a key this message has yet to mint
    for slot in slots:
        if p in slot["out"] and _same_at(slot["keys"], keys, home):
            return _Looked(True, slot["out"][p])
    return _NOT_FOUND


def _read_values(rules: _Rules, seed: Mapping[str, Any], slots: list[Mapping[str, Any]], name: str, keys: Mapping[str, Any]) -> dict[str, Any]:
    """The value of each non-key that the message *name* reads at *keys*,
    for those that have a value."""
    read: dict[str, Any] = {}
    for p in rules.read[name]:
        looked = _lookup(rules, seed, slots, p, keys)
        if looked.found:
            read[p] = looked.value
    return read


def _row(rules: _Rules, seed: Mapping[str, Any], slots: list[Mapping[str, Any]], slot: Mapping[str, Any]) -> dict[str, Any]:
    """The row a slot stands for: its keys, what it produced, and what it
    read.  A value it read is looked up.  In a record that the engine made it
    is found, since the message was accepted.  In a record made some other
    way it can be missing, and the row then has null for it."""
    row = {**slot["keys"], **slot["out"]}
    for p in rules.read[slot["message"]]:
        row[p] = _lookup(rules, seed, slots, p, slot["keys"]).value
    return row


def _agrees(rules: _Rules, carried: Mapping[str, Any], m: MessageDefinition, candidate: Mapping[str, Any]) -> bool:
    """Whether a carried row agrees with a candidate of message *m*: they
    have the same value for every parameter both carry, leaving out every
    ``nil`` of *m* and every non-key *m* produces."""
    for a in m.parameters:
        p = a.name
        if p not in carried or a.is_ is Designation.NIL:
            continue
        if a.is_ is Designation.OUT and p not in rules.keys:
            continue
        if p not in candidate or not same_value(carried[p], candidate[p]):
            return False
    return True


def _view(rules: _Rules, seed: Mapping[str, Any], slots: list[Mapping[str, Any]], role: str) -> list[Mapping[str, Any]]:
    """What *role* has seen: the seed, and the rows of the messages it sent
    or received.  With no external parameter the seed is empty and is left
    out."""
    view: list[Mapping[str, Any]] = []
    if len(rules.external) > 0:
        view.append(seed)
    for slot in slots:
        m = rules.messages[slot["message"]]
        if role == m.sender or role == m.receiver:
            view.append(_row(rules, seed, slots, slot))
    return view


def _knows(rules: _Rules, view: list[Mapping[str, Any]], m: MessageDefinition, candidate: Mapping[str, Any], p: str) -> bool:
    """Whether the role whose *view* this is knows the parameter *p* for
    *candidate*: a row it has seen carries *p* and agrees with the
    candidate."""
    for carried in view:
        if p in carried and _agrees(rules, carried, m, candidate):
            return True
    return False


def _reasons(rules: _Rules, view: list[Mapping[str, Any]], m: MessageDefinition, candidate: Mapping[str, Any]) -> list[dict[str, str]]:
    """Every parameter that keeps *candidate* from being sent by the role
    whose *view* this is, by the name of the parameter: an ``in`` it does
    not know, an ``out`` or a ``nil`` it knows."""
    reasons = []
    for a in rules.parameters[m.name]:
        known = _knows(rules, view, m, candidate, a.name)
        if a.is_ is Designation.IN and not known:
            reasons.append({"parameter": a.name, "reason": UNKNOWN})
        elif a.is_ is Designation.OUT and known:
            reasons.append({"parameter": a.name, "reason": ALREADY_KNOWN})
        elif a.is_ is Designation.NIL and known:
            reasons.append({"parameter": a.name, "reason": MUST_BE_UNKNOWN})
    return reasons


def _held(seed: Mapping[str, Any], slots: list[Mapping[str, Any]], key: str) -> _Looked:
    """The value of the entry key *key* that the record holds, if it holds
    one: the seed's, or that of the first slot that carries the key."""
    if key in seed:
        return _Looked(True, seed[key])
    for slot in slots:
        if key in slot["keys"]:
            return _Looked(True, slot["keys"][key])
    return _NOT_FOUND


def _decide(rules: _Rules, record: Any, transaction: Any) -> dict[str, Any]:
    seed, slots = _seed_and_slots(rules, record)
    problems = _problems(rules, transaction)
    if len(problems) > 0:
        return {"outcome": MALFORMED, "problems": problems}

    name = transaction["message"]
    m = rules.messages[name]
    # The message as its slot would hold it: every key it carries, read
    # or minted, together; and the non-keys it produces.
    given = {**transaction["keys"], **transaction["out"]}
    keys = {k: normalize_value(given[k], rules.types[k]) for k in rules.carried_keys[name]}
    out = {p: normalize_value(given[p], rules.types[p]) for p in rules.produced[name]}

    # One enactment in a record: an entry key has one value in it.
    reasons = []
    for k in rules.carried_keys[name]:
        if k in rules.entry:
            held = _held(seed, slots, k)
            if held.found and not same_value(held.value, keys[k]):
                reasons.append({"parameter": k, "reason": ANOTHER_ENACTMENT})
    if len(reasons) > 0:
        return {"outcome": REFUSED, "reasons": reasons}

    for slot in slots:
        if slot["message"] == name and same_value(slot["keys"], keys) and same_value(slot["out"], out):
            return {"outcome": DUPLICATE}

    # The candidate: the transaction with what it reads looked up.
    read = _read_values(rules, seed, slots, name, keys)
    candidate = {**keys, **out, **read}

    reasons = _reasons(rules, _view(rules, seed, slots, m.sender), m, candidate)
    if len(reasons) > 0:
        return {"outcome": REFUSED, "reasons": reasons}

    # A second production: of a non-key at its home, or of a key by a
    # message that mints it and has the same value for every key both carry.
    collisions = []
    for slot in slots:
        other = slot["message"]
        shared = [k for k in rules.carried_keys[other] if k in keys]
        if not _same_at(slot["keys"], keys, shared):
            continue
        collided = [p for p in rules.produced[name] if p in slot["out"]]
        collided += [k for k in rules.minted[name] if k in rules.minted[other]]
        for p in sorted_names(collided):
            collisions.append({"parameter": p, "slot": {"message": other, "keys": dict(slot["keys"])}})
    if len(collisions) > 0:
        return {"outcome": CONFLICT, "collisions": collisions}

    return {"outcome": ACCEPTED, "message": name, "keys": keys, "in": read, "out": out}


def decide(protocol: Protocol, record: Any, transaction: Any) -> dict[str, Any]:
    """The outcome of *transaction* as of *record* (the module's doc).  A record whose form is wrong, or a protocol
    that breaks key integrity, is a ``ValueError``: neither is an outcome of
    a transaction."""
    return _decide(_Rules(protocol), record, transaction)


def apply(record: Mapping[str, Any], outcome: Mapping[str, Any]) -> Mapping[str, Any]:
    """The record after *outcome*: for ``accepted``, *record* with the slot of
    the accepted message appended (its name, its keys and what it produced); for any other outcome, *record* as it is.
    No rule is run and no protocol is needed, so a kept list of accepted
    outcomes is replayed by folding this over it.  A *record* or an *outcome*
    whose form is wrong is a ``ValueError``: the form is checked, member by
    member, and what a member holds is not."""
    if not isinstance(record, Mapping) or set(record) != _RECORD or not isinstance(record["slots"], list):
        raise ValueError("the record: an object with exactly 'protocol', 'seed' and 'slots', the last a list, is expected")
    if not isinstance(outcome, Mapping) or outcome.get("outcome") not in OUTCOMES:
        raise ValueError(f"an outcome: an object whose 'outcome' is one of {', '.join(OUTCOMES)} is expected")
    if outcome["outcome"] != ACCEPTED:
        return record
    if set(outcome) != _ACCEPTED:
        raise ValueError("an accepted outcome: an object with exactly 'outcome', 'message', 'keys', 'in' and 'out' is expected")
    if not isinstance(outcome["keys"], Mapping) or not isinstance(outcome["out"], Mapping):
        raise ValueError("an accepted outcome: its 'keys' and its 'out' are objects")
    slot = {"message": outcome["message"], "keys": dict(outcome["keys"]), "out": dict(outcome["out"])}
    return {"protocol": record["protocol"], "seed": record["seed"], "slots": [*record["slots"], slot]}


def step(protocol: Protocol, record: Any, transaction: Any) -> dict[str, Any]:
    """``apply`` after ``decide``: the outcome, and the record after it."""
    outcome = decide(protocol, record, transaction)
    return {"outcome": outcome, "record": apply(record, outcome)}


def _combinations(choices: list[list[Any]]) -> list[list[Any]]:
    """Every way to pick one value from each list of *choices*, one list
    after the other.  The order: the last list varies fastest.  With no list
    there is exactly one way, the empty one."""
    found: list[list[Any]] = [[]]
    for values in choices:
        longer: list[list[Any]] = []
        for picked in found:
            for value in values:
                longer.append([*picked, value])
        found = longer
    return found


def _enabled(rules: _Rules, record: Any, role: str) -> list[dict[str, Any]]:
    seed, slots = _seed_and_slots(rules, record)
    if role not in {r.name for r in rules.protocol.roles}:
        raise ValueError(f"{role!r} is not a role of protocol '{rules.protocol.name}'")
    view = _view(rules, seed, slots, role)
    keys_on_line = set(seed)
    for slot in slots:
        keys_on_line |= set(slot["keys"])
    found: list[dict[str, Any]] = []
    for name in rules.message_names:
        m = rules.messages[name]
        if m.sender != role:
            continue
        # One enactment in a record: a message that would mint an entry key
        # the record already has is not offered.
        mints_a_held_entry_key = False
        for k in rules.minted[name]:
            if k in rules.entry and k in keys_on_line:
                mints_a_held_entry_key = True
        if mints_a_held_entry_key:
            continue
        # For each key the message takes (by name), the values of it that
        # the role has seen, each once, in the order of the role's view.
        taken = rules.taken[name]
        choices = []
        for k in taken:
            values: list[Any] = []
            for carried in view:
                if k in carried and not among(carried[k], values):
                    values.append(carried[k])
            choices.append(values)
        # One candidate for each choice of the taken keys.  A message that
        # takes no key has the one empty choice, so it is still a candidate:
        # a message that mints all its keys is offered that way.
        for chosen in _combinations(choices):
            keys = {}
            for i in range(len(taken)):
                keys[taken[i]] = chosen[i]
            read = _read_values(rules, seed, slots, name, keys)
            reads_all = _has_all(read, rules.read[name])
            if not reads_all:
                continue
            if len(_reasons(rules, view, m, {**keys, **read})) > 0:
                continue
            found.append({"protocol": rules.hash, "message": name, "keys": keys, "in": read, "supply": list(rules.supplied[name])})
    return found


def enabled(protocol: Protocol, record: Any, role: str) -> list[dict[str, Any]]:
    """What *role* may send now, as of *record* (the module's doc): a
    message template for each message it sends and each choice of the keys
    the message takes, among the values the role has seen, under which the
    message is enabled.  A template has the protocol's hash, the message's
    name, those ``keys``, the values it reads (``in``), and the names the
    sender must ``supply``: the keys it mints and the non-keys it produces,
    which are the members of the transaction's ``out``.  The templates are
    by the name of the message, then by the choices of its keys; ``supply``
    is by name (the module's doc, "The order of a list")."""
    return _enabled(_Rules(protocol), record, role)


def fill(template: Any, values: Any) -> dict[str, Any]:
    """The transaction made of a message *template* by supplying *values*:
    the template's protocol, message and keys as they are, and *values* as
    ``out``.  Nothing is judged here: whether *values* has what the template
    asks for, of the right types, is ``decide``'s to say, with every
    problem.  A *template* that is not one of ``enabled``'s, or *values*
    that is not an object, is a ``ValueError``."""
    if not isinstance(template, Mapping) or set(template) != _TEMPLATE:
        raise ValueError("a message template: an object with exactly 'protocol', 'message', 'keys', 'in' and 'supply' is expected")
    if not isinstance(template["keys"], Mapping):
        raise ValueError("a message template: its 'keys' is an object")
    if not isinstance(values, Mapping):
        raise ValueError(f"the values to supply are an object, not {values!r}")
    return {"protocol": template["protocol"], "message": template["message"], "keys": dict(template["keys"]), "out": dict(values)}


def _joins(begun: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """*begun*, and every union of bindings in it that agree pairwise on the
    keys they share, each once."""
    grown = list(begun)
    i = 0
    while i < len(grown):
        for j in range(i):
            a, b = grown[i], grown[j]
            shared = [k for k in a if k in b]
            if _same_at(a, b, shared):
                joined = {**a, **b}
                if not among(joined, grown):
                    grown.append(joined)
        i += 1
    return grown


def _is_of(rules: _Rules, row: Mapping[str, Any], task: Mapping[str, Any]) -> bool:
    """Whether *row* is of the enactment whose entry keys are *task*: it
    carries an entry key, and for every entry key it carries it has the
    task's value."""
    carries_one = False
    for k in rules.entry:
        if k in row:
            carries_one = True
            if not same_value(row[k], task[k]):
                return False
    return carries_one


def _bound(rules: _Rules, carried: list[Mapping[str, Any]], p: str, enactment: Mapping[str, Any]) -> bool:
    """Whether the parameter *p* has a value under *enactment*, a binding
    of the whole key: some row carries *p*, and for every key of the place
    of *p* that the row carries it has the enactment's value."""
    for row in carried:
        if p not in row:
            continue
        at_place = [k for k in rules.place[p] if k in row]
        if _same_at(row, enactment, at_place):
            return True
    return False


def _carried_through(binding: Mapping[str, Any], whole: list[dict[str, Any]]) -> bool:
    """Whether *binding*, a binding of some keys, is part of one of the
    *whole* bindings: one of them has its value for each of its keys."""
    for enactment in whole:
        if _same_at(enactment, binding, binding.keys()):
            return True
    return False


def _done(rules: _Rules, record: Any) -> bool:
    seed, slots = _seed_and_slots(rules, record)
    # Every row in the record: the seed, when there is an external parameter,
    # and the row of each slot.
    carried: list[Mapping[str, Any]] = []
    if len(rules.external) > 0:
        carried.append(seed)
    for slot in slots:
        carried.append(_row(rules, seed, slots, slot))
    # The tasks: each binding of the entry keys that a row carries whole.
    tasks: list[dict[str, Any]] = []
    for row in carried:
        if _has_all(row, rules.entry):
            task = {k: row[k] for k in rules.entry}
            if not among(task, tasks):
                tasks.append(task)
    if len(tasks) == 0:
        return False
    for task in tasks:
        # The bindings of keys begun under this task, each once.
        begun: list[dict[str, Any]] = []
        for row in carried:
            if _is_of(rules, row, task):
                binding = {k: row[k] for k in rules.keys if k in row}
                if not among(binding, begun):
                    begun.append(binding)
        # The whole bindings: those that have a value for every key.
        whole = [g for g in _joins(begun) if _has_all(g, rules.keys)]
        if len(whole) == 0:
            return False
        for enactment in whole:
            for p in rules.required:
                if not _bound(rules, carried, p, enactment):
                    return False
        for binding in begun:
            if not _carried_through(binding, whole):
                return False
    return True


def done(protocol: Protocol, record: Any) -> bool:
    """Whether the enactment is done as of *record*: there is at least one
    binding of the whole key in the record; under each, every required
    parameter (public, not nilable) has a value; and every binding of keys
    begun in the record is carried through to a whole one.  A level: it can be
    true, then false after another message is accepted, then true again."""
    return _done(_Rules(protocol), record)


__all__ = [
    "ACCEPTED", "ALREADY_KNOWN", "ANOTHER_ENACTMENT", "ANOTHER_PROTOCOL", "CONFLICT", "DUPLICATE", "MALFORMED", "MISSING",
    "MUST_BE_UNKNOWN", "NOT_EXPECTED", "OUTCOMES", "PROBLEMS", "REASONS", "REFUSED", "UNKNOWN", "UNKNOWN_MESSAGE", "WRONG_TYPE",
    "InvalidSeed", "apply", "decide", "done", "enabled", "fill", "initial_record", "step",
]
