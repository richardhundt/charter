"""The engine of one protocol: :class:`Engine`.

The package's text (:mod:`flint.engine`) says what each form means and what
each method answers.  This module is the methods.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from flint.engine.cells import with_slot
from flint.engine.errors import InvalidOutcome, InvalidSeed, InvalidTemplate, InvalidValues, UnknownRole
from flint.engine.reading import Reading, Row, same_at
from flint.engine.rules import MessageRules, Rules, has_all, has_any
from flint.engine.types import (
    ACCEPTED,
    ALREADY_KNOWN,
    ANOTHER_ENACTMENT,
    ANOTHER_PROTOCOL,
    ANOTHER_SEED,
    CONFLICT,
    DUPLICATE,
    MALFORMED,
    MISSING,
    MUST_BE_UNKNOWN,
    NOT_EXPECTED,
    OUTCOMES,
    REFUSED,
    UNKNOWN,
    UNKNOWN_MESSAGE,
    WRONG_TYPE,
    Collision,
    Outcome,
    Problem,
    Reason,
    Record,
    SentMessage,
    Slot,
    Step,
    Template,
    Transaction,
    Values,
)
from flint.model.models import Adornment
from flint.model.names import sorted_names
from flint.model.protocol import Protocol
from flint.model.check import problem, type_problem
from flint.model.normal_form import normalize_value
from flint.model.values import among, same_value

TRANSACTION_MEMBERS = frozenset({"protocol", "message", "keys", "out"})
SENT_MEMBERS = frozenset({"protocol", "message", "keys", "in", "out"})
TEMPLATE_MEMBERS = frozenset({"protocol", "message", "keys", "in", "supply"})
ACCEPTED_MEMBERS = frozenset({"outcome", "message", "keys", "in", "out"})
"""The members of a transaction, of a sent message, of a message template
and of an accepted outcome: exactly these."""


class Engine:
    """The engine of one protocol.

    It is made from a protocol and holds the protocol and its rules, which
    it works out once.  It holds nothing of a record or of an earlier call:
    every method is a pure function of the protocol and of what the method
    is handed.

    ``step`` calls ``decide`` and ``apply`` as methods, so a subclass that
    wraps one of them, to write a log for one, wraps every step.

    A record is what one caller has of one enactment.  It can have the
    messages of one agent, or of several.  An agent sends a message with
    ``decide``, and receives one with ``receive``.
    """

    protocol: Protocol
    rules: Rules

    def __init__(self, protocol: Protocol) -> None:
        self.protocol = protocol
        self.rules = Rules(protocol)

    # -- the record of a new enactment -------------------------------------------

    def initial_record(self, seed: Mapping[str, Any]) -> Record:
        """The record of an enactment in which nothing has been accepted:
        *seed*, a value of its declared type for each external parameter of
        the protocol and for no other name, normalised, and no cell.  A seed
        that is not that is refused with
        :class:`~flint.engine.errors.InvalidSeed`, which lists every
        problem."""
        rules = self.rules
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
            "entry": {},
            "cells": [],
        }

    # -- what a role may send ------------------------------------------------------

    def enabled(self, record: object, role: str) -> list[Template]:
        """What *role* may send now, as of *record*: a message template for
        each message it sends and each choice of the keys the message
        takes, among the values the role has seen, under which the message
        is enabled.  A template has the protocol's hash, the message's name,
        those ``keys``, the values it reads (``in``), and the names the
        sender must ``supply``: the keys it mints and the non-keys it
        produces, which are the members of the transaction's ``out``.  The
        templates are by the name of the message, then by the choices of its
        keys; ``supply`` is by name (the package's text, "The order of a
        list")."""
        reading = Reading(self.rules, record)
        if role not in {declared.name for declared in self.protocol.roles}:
            raise UnknownRole(f"{role!r} is not a role of protocol '{self.protocol.name}'")
        view = reading.view(role)
        templates: list[Template] = []
        for name in self.rules.message_names:
            if self.rules.messages[name].sender != role:
                continue
            templates.extend(self._templates_of(reading, view, name))
        return templates

    def _held_entry_keys(self, reading: Reading, message: MessageRules) -> Values:
        """The value that the record has for each entry key that *message*
        mints, for those that the record has a value for.  A record has one
        value for each entry key, so this is the one value of the key that
        the engine can accept (``TPL-3``, statement 4)."""
        held: Values = {}
        for key in message.minted:
            if key in self.rules.entry:
                looked = reading.held(key)
                if looked.found:
                    held[key] = looked.value
        return held

    def _templates_of(self, reading: Reading, view: list[Row], name: str) -> list[Template]:
        """The templates of the message *name* for the role whose *view*
        this is: one for each choice of the keys it takes under which it is
        enabled.  A message that takes no key has the one empty choice, so
        it is still a candidate: a message that mints all its keys is
        offered that way."""
        rules = self.rules
        message = rules.messages[name]
        taken = message.taken
        templates: list[Template] = []
        for chosen in _combinations(self._choices(view, taken)):
            keys: Values = {}
            for i in range(len(taken)):
                keys[taken[i]] = chosen[i]
            read = reading.read_values(view, name, keys)
            reads_all = has_all(read, message.read)
            if not reads_all:
                continue
            candidate = {**keys, **read, **self._held_entry_keys(reading, message)}
            if len(self._reasons(view, message, candidate)) > 0:
                continue
            templates.append({
                "protocol": rules.hash, "message": name, "keys": keys, "in": read, "supply": list(message.supplied),
            })
        return templates

    @staticmethod
    def _choices(view: list[Row], taken: list[str]) -> list[list[Any]]:
        """For each key of *taken*, the values of it that the role has seen,
        each once, in the order of the role's view."""
        choices: list[list[Any]] = []
        for key in taken:
            values: list[Any] = []
            for carried in view:
                if key in carried and not among(carried[key], values):
                    values.append(carried[key])
            choices.append(values)
        return choices

    # -- one transaction -------------------------------------------------------------

    def decide(self, record: object, transaction: object) -> Outcome:
        """The outcome of *transaction* as of *record* (the package's text).
        A record whose form is wrong is an error and not an outcome
        (:class:`~flint.engine.errors.InvalidRecord`)."""
        rules = self.rules
        reading = Reading(rules, record)
        problems = self._problems(transaction)
        if len(problems) > 0:
            return {"outcome": MALFORMED, "problems": problems}

        name = transaction["message"]   # type: ignore[index]  # its form has no problem
        message = rules.messages[name]
        # The message as its slot would hold it: every key it carries, read
        # or minted, together; and the non-keys it produces.
        given = {**transaction["keys"], **transaction["out"]}   # type: ignore[index]
        keys = self._in_normal_form(given, message.carried_keys)
        out = self._in_normal_form(given, message.produced)

        reasons = self._of_another_enactment(reading, name, keys)
        if len(reasons) > 0:
            return {"outcome": REFUSED, "reasons": reasons}

        if reading.has_slot(name, keys, out):
            return {"outcome": DUPLICATE}

        # The candidate: the transaction with the values that its sender has
        # seen for what it reads.
        view = reading.view(message.sender)
        read = reading.read_values(view, name, keys)
        candidate = {**keys, **out, **read}
        reasons = self._reasons(view, message, candidate)
        if len(reasons) > 0:
            return {"outcome": REFUSED, "reasons": reasons}

        collisions = self._collisions(reading, candidate)
        if len(collisions) > 0:
            return {"outcome": CONFLICT, "collisions": collisions}

        return {"outcome": ACCEPTED, "message": name, "keys": keys, "in": read, "out": out}

    def receive(self, record: object, sent: object) -> Outcome:
        """The outcome of the sent message *sent* as of *record*, the record
        of an agent that receives it (``RCV-5``).  No rule here reads what a
        role knows: an agent can receive a message at any time, also before
        the message that produced one of its inputs.  A record whose form is
        wrong is an error and not an outcome."""
        rules = self.rules
        reading = Reading(rules, record)
        problems = self._sent_problems(sent)
        if len(problems) > 0:
            return {"outcome": MALFORMED, "problems": problems}

        name = sent["message"]   # type: ignore[index]  # its form has no problem
        message = rules.messages[name]
        slot: Slot = {
            "message": name,
            "keys": self._in_normal_form(sent["keys"], message.carried_keys),   # type: ignore[index]
            "in": self._in_normal_form(sent["in"], message.read),   # type: ignore[index]
            "out": self._in_normal_form(sent["out"], message.produced),   # type: ignore[index]
        }

        reasons = self._of_another_enactment(reading, name, slot["keys"]) + self._of_another_seed(reading, slot["in"])
        if len(reasons) > 0:
            return {"outcome": REFUSED, "reasons": _by_parameter(reasons)}

        if reading.has_equal_slot(slot):
            return {"outcome": DUPLICATE}

        collisions = self._collisions(reading, Reading.row(slot))
        if len(collisions) > 0:
            return {"outcome": CONFLICT, "collisions": collisions}

        return {"outcome": ACCEPTED, "message": name, "keys": slot["keys"], "in": slot["in"], "out": slot["out"]}

    def sent_message(self, outcome: Outcome) -> SentMessage:
        """What a sender passes on after *outcome*, an ``accepted`` outcome
        of ``decide``: the message with each of its values, and the hash of
        the protocol.  An *outcome* that is not ``accepted`` is an error."""
        _check_outcome(outcome)
        if outcome["outcome"] != ACCEPTED:
            raise InvalidOutcome("a sent message is made from an accepted outcome")
        _check_accepted(outcome)
        return {
            "protocol": self.rules.hash, "message": outcome["message"], "keys": dict(outcome["keys"]),
            "in": dict(outcome["in"]), "out": dict(outcome["out"]),
        }

    def apply(self, record: Record, outcome: Outcome) -> Record:
        """The record after *outcome*, an outcome of ``decide`` or of
        ``receive`` for *record*: for ``accepted``, the record that has the
        messages of *record* and the accepted message (``ENG-2``): its name
        in the cell of its keys, and each of its values in its cell; for any
        other outcome, *record* as it is.  No rule that accepts or refuses
        a message is run, so a kept list of accepted outcomes is replayed by
        folding this over it, in any order.  A *record* or an *outcome*
        whose form is wrong is an error: the form is checked, member by
        member, and what a member holds is not."""
        Reading._check_rec_1(record)
        Reading._check_rec_4(record["cells"])
        for cell in record["cells"]:
            Reading._check_rec_16(cell)
        _check_outcome(outcome)
        if outcome["outcome"] != ACCEPTED:
            return record
        _check_accepted(outcome)
        self._check_accepted_names(outcome)
        slot: Slot = {
            "message": outcome["message"], "keys": dict(outcome["keys"]), "in": dict(outcome["in"]), "out": dict(outcome["out"]),
        }
        return with_slot(self.rules, record, slot)

    def _check_accepted_names(self, outcome: Mapping[str, Any]) -> None:
        """An accepted outcome names a message of the protocol, and has a
        value for each key of the message, for each non-key that it reads
        and for each non-key that it produces, and for no other name."""
        name = outcome["message"]
        if not isinstance(name, str) or name not in self.rules.messages:
            raise InvalidOutcome(f"an accepted outcome: {name!r} is not a message of the protocol")
        message = self.rules.messages[name]
        for member, names in (("keys", message.carried_keys), ("in", message.read), ("out", message.produced)):
            if set(outcome[member]) != set(names):
                raise InvalidOutcome(f"an accepted outcome of '{name}': its '{member}' has a value for each of {names} and no other")

    def step(self, record: object, transaction: object) -> Step:
        """``apply`` after ``decide``: the outcome, and the record after it."""
        outcome = self.decide(record, transaction)
        return {"outcome": outcome, "record": self.apply(record, outcome)}  # type: ignore[arg-type]  # decide checked the record

    @staticmethod
    def fill(template: Template, values: Mapping[str, Any]) -> Transaction:
        """The transaction made of a message *template* by supplying
        *values*: the template's protocol, message and keys as they are, and
        *values* as ``out``.  Nothing is judged here: whether *values* has
        what the template asks for, of the right types, is ``decide``'s to
        say, with every problem.  A *template* that is not one of
        ``enabled``'s, or *values* that is not an object, is an error."""
        if not isinstance(template, Mapping) or set(template) != TEMPLATE_MEMBERS:
            raise InvalidTemplate(
                "a message template: an object with exactly 'protocol', 'message', 'keys', 'in' and 'supply' is expected"
            )
        if not isinstance(template["keys"], Mapping):
            raise InvalidTemplate("a message template: its 'keys' is an object")
        if not isinstance(values, Mapping):
            raise InvalidValues(f"the values to supply are an object, not {values!r}")
        return {
            "protocol": template["protocol"], "message": template["message"], "keys": dict(template["keys"]), "out": dict(values),
        }

    # -- the stages of decide and of receive --------------------------------------------

    def _problems(self, transaction: object) -> list[Problem]:
        """Everything wrong with the form of *transaction*, each as a
        problem.  The order: the members of the transaction itself; then,
        when those are right, the names under ``keys`` and under ``out``;
        then the types of the values, those of ``keys`` first, each list by
        name."""
        problems = self._head_problems(transaction, TRANSACTION_MEMBERS)
        if len(problems) > 0:
            return problems
        message = self.rules.messages[transaction["message"]]   # type: ignore[index]
        return self._part_problems(transaction, [("keys", message.taken), ("out", message.supplied)])   # type: ignore[arg-type]

    def _sent_problems(self, sent: object) -> list[Problem]:
        """Everything wrong with the form of the sent message *sent*
        (``RCV-1`` to ``RCV-4``), in the order of a transaction's problems,
        with ``keys``, then ``in``, then ``out``."""
        problems = self._head_problems(sent, SENT_MEMBERS)
        if len(problems) > 0:
            return problems
        message = self.rules.messages[sent["message"]]   # type: ignore[index]
        return self._part_problems(sent, [("keys", message.carried_keys), ("in", message.read), ("out", message.produced)])   # type: ignore[arg-type]

    def _head_problems(self, given: object, members: frozenset[str]) -> list[Problem]:
        """What is wrong with *given* before its message is known: its
        members, which are to be exactly *members*; then the protocol that
        it names; then the message that it names.  The first of the three
        that has a problem is the answer: nothing after it can be read."""
        problems = _member_problems(given, members, [])
        if len(problems) > 0:
            return problems
        if given["protocol"] != self.rules.hash:   # type: ignore[index]
            return [problem(ANOTHER_PROTOCOL, ["protocol"])]
        name = given["message"]   # type: ignore[index]
        if not isinstance(name, str) or name not in self.rules.messages:
            return [problem(UNKNOWN_MESSAGE, ["message"])]
        return []

    def _part_problems(self, given: Mapping[str, Any], parts: list[tuple[str, list[str]]]) -> list[Problem]:
        """What is wrong with the *parts* of *given*, each a member and the
        names that belong under it: first the names under each member, then
        the types of the values under each member, each list by name."""
        problems: list[Problem] = []
        for member, names in parts:
            problems += _member_problems(given[member], names, [member])
        for member, names in parts:
            values = given[member]
            for parameter in names:
                if isinstance(values, Mapping) and parameter in values:
                    found = type_problem(values[parameter], self.rules.types[parameter], [member, parameter])
                    if found is not None:
                        problems.append(found)
        return problems

    def _in_normal_form(self, given: Mapping[str, Any], names: list[str]) -> Values:
        """The value that *given* has under each of *names*, in its normal
        form (section 6 of the specification)."""
        values: Values = {}
        for name in names:
            values[name] = normalize_value(given[name], self.rules.types[name])
        return values

    def _of_another_enactment(self, reading: Reading, message: str, keys: Values) -> list[Reason]:
        """One enactment in a record: an entry key has one value in it.  A
        reason for each entry key of *message* that the record holds with
        another value."""
        reasons: list[Reason] = []
        for key in self.rules.messages[message].carried_keys:
            if key in self.rules.entry:
                held = reading.held(key)
                if held.found and not same_value(held.value, keys[key]):
                    reasons.append({"parameter": key, "reason": ANOTHER_ENACTMENT})
        return reasons

    def _of_another_seed(self, reading: Reading, read: Values) -> list[Reason]:
        """A sent message is of a record with the same seed (``OUT-12``): a
        reason for each external parameter, not a key, that the message
        read with another value than the seed has."""
        reasons: list[Reason] = []
        for parameter in read:
            if parameter in self.rules.external and not same_value(read[parameter], reading.seed[parameter]):
                reasons.append({"parameter": parameter, "reason": ANOTHER_SEED})
        return reasons

    def _reasons(self, view: list[Row], message: MessageRules, candidate: Row) -> list[Reason]:
        """Every parameter that keeps *candidate* from being sent by the
        role whose *view* this is, by the name of the parameter: an ``in``
        it does not know, an ``out`` or a ``nil`` it knows."""
        reasons: list[Reason] = []
        for carried in message.parameters:
            known = self._knows(view, message, candidate, carried.name)
            if carried.adornment is Adornment.IN and not known:
                reasons.append({"parameter": carried.name, "reason": UNKNOWN})
            elif carried.adornment is Adornment.OUT and known:
                reasons.append({"parameter": carried.name, "reason": ALREADY_KNOWN})
            elif carried.adornment is Adornment.NIL and known:
                reasons.append({"parameter": carried.name, "reason": MUST_BE_UNKNOWN})
        return reasons

    def _knows(self, view: list[Row], message: MessageRules, candidate: Row, parameter: str) -> bool:
        """Whether the role whose *view* this is knows *parameter* for
        *candidate*: a row it has seen carries the parameter and agrees with
        the candidate."""
        for row in view:
            if parameter in row and self._agrees(row, message, candidate):
                return True
        return False

    def _agrees(self, row: Row, message: MessageRules, candidate: Row) -> bool:
        """Whether *row* agrees with a candidate of *message*: they have the
        same value for every parameter both carry, leaving out every ``nil``
        of the message and every non-key that it produces."""
        for carried in message.parameters:
            name = carried.name
            if name not in row or carried.adornment is Adornment.NIL:
                continue
            if carried.adornment is Adornment.OUT and name not in self.rules.keys:
                continue
            if name not in candidate or not same_value(row[name], candidate[name]):
                return False
        return True

    def _collisions(self, reading: Reading, values: Row) -> list[Collision]:
        """Each slot of the record that has another value than the message
        with these *values* for a parameter, under the keys of the home of
        the parameter (``OUT-10``).  By slot, in the order of the cells of
        the record and, in a cell, of its names; for one slot, by the name
        of the parameter."""
        collisions: list[Collision] = []
        for slot in reading.slots:
            for parameter in sorted_names(self._collided(Reading.row(slot), values)):
                collisions.append({"parameter": parameter, "message": slot["message"], "keys": dict(slot["keys"])})
        return collisions

    def _collided(self, row: Row, values: Row) -> list[str]:
        """The parameters on which *row*, the row of a slot, collides with
        a message that has these *values*: a non-key that is not external,
        that both have a value for, with equal values for each key of its
        home and with two values that are not equal.  A message that has a
        parameter has each key of its home (``MSG-8``)."""
        collided: list[str] = []
        for parameter in values:
            if parameter in self.rules.keys or parameter in self.rules.external or parameter not in row:
                continue
            if same_at(row, values, self.rules.home[parameter]) and not same_value(row[parameter], values[parameter]):
                collided.append(parameter)
        return collided

    # -- whether an enactment is done ---------------------------------------------------

    def done(self, record: object) -> bool:
        """Whether the enactment is done as of *record* (``DON-1``): the
        record has a task; it has one or more whole binding; in each whole
        binding, every required parameter (public, not nilable) is bound;
        and each binding is part of a whole one.  A level: it can be true,
        then false after another message is accepted, then true again."""
        rows = Reading(self.rules, record).rows()
        if not self._has_task(rows):
            return False
        bindings = self._bindings(rows)
        whole = [binding for binding in _joins(bindings) if has_all(binding, self.rules.keys)]
        if len(whole) == 0:
            return False
        for enactment in whole:
            for parameter in self.rules.required:
                if not self._bound(rows, parameter, enactment):
                    return False
        for binding in bindings:
            if not _carried_through(binding, whole):
                return False
        return True

    def _has_task(self, rows: list[Row]) -> bool:
        """Whether the record has a task: one row has a value for each entry
        key.  A record has one value for each entry key (in the seed or
        under ``entry``), so it is about one task."""
        for row in rows:
            if has_all(row, self.rules.entry):
                return True
        return False

    def _bindings(self, rows: list[Row]) -> list[Values]:
        """The bindings of the record, each once: the values that a row has
        for the keys, for each row that has a value for one or more entry
        key."""
        bindings: list[Values] = []
        for row in rows:
            if has_any(row, self.rules.entry):
                binding = {key: row[key] for key in self.rules.keys if key in row}
                if not among(binding, bindings):
                    bindings.append(binding)
        return bindings

    def _bound(self, rows: list[Row], parameter: str, enactment: Values) -> bool:
        """Whether *parameter* has a value under *enactment*, a binding of
        the whole key (``DON-1``).  An external parameter has: the seed has
        its value, and the record has one value for each entry key, so
        every slot is of the seed's enactment.
        Any other has when some row carries the parameter and has the
        enactment's value for each key of the parameter's home."""
        if parameter in self.rules.external:
            return True
        home = self.rules.home[parameter]
        for row in rows:
            if parameter in row and has_all(row, home) and same_at(row, enactment, home):
                return True
        return False


def _member_problems(given: object, expected: Iterable[str], at: list[Any]) -> list[Problem]:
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


def _check_outcome(outcome: object) -> None:
    """An outcome is an object whose ``outcome`` is one of the five words."""
    if not isinstance(outcome, Mapping) or outcome.get("outcome") not in OUTCOMES:
        raise InvalidOutcome(f"an outcome: an object whose 'outcome' is one of {', '.join(OUTCOMES)} is expected")


def _check_accepted(outcome: Mapping[str, Any]) -> None:
    """An accepted outcome has exactly its five members, and its ``keys``,
    its ``in`` and its ``out`` are objects."""
    if set(outcome) != ACCEPTED_MEMBERS:
        raise InvalidOutcome("an accepted outcome: an object with exactly 'outcome', 'message', 'keys', 'in' and 'out' is expected")
    for member in ("keys", "in", "out"):
        if not isinstance(outcome[member], Mapping):
            raise InvalidOutcome("an accepted outcome: its 'keys', its 'in' and its 'out' are objects")


def _by_parameter(reasons: list[Reason]) -> list[Reason]:
    """*reasons* in the order of the names of their parameters (``ORD-1``)."""
    by_name = {reason["parameter"]: reason for reason in reasons}
    return [by_name[name] for name in sorted_names(by_name)]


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


def _joins(begun: list[Values]) -> list[Values]:
    """*begun*, and every union of bindings in it that agree pairwise on the
    keys they share, each once."""
    grown = list(begun)
    i = 0
    while i < len(grown):
        for j in range(i):
            a, b = grown[i], grown[j]
            shared = [key for key in a if key in b]
            if same_at(a, b, shared):
                joined = {**a, **b}
                if not among(joined, grown):
                    grown.append(joined)
        i += 1
    return grown


def _carried_through(binding: Values, whole: list[Values]) -> bool:
    """Whether *binding*, a binding of some keys, is part of one of the
    *whole* bindings: one of them has its value for each of its keys."""
    for enactment in whole:
        if same_at(enactment, binding, binding.keys()):
            return True
    return False


__all__ = ["Engine"]
