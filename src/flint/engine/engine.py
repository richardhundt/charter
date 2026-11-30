"""The engine of one protocol: :class:`Engine`.

The package's text (:mod:`flint.engine`) says what each form means and what
each method answers.  This module is the methods.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from flint.engine.errors import InvalidOutcome, InvalidSeed, InvalidTemplate, InvalidValues, UnknownRole
from flint.engine.reading import Reading, Row, same_at
from flint.engine.rules import MessageRules, Rules, has_all
from flint.engine.types import (
    ACCEPTED,
    ALREADY_KNOWN,
    ALREADY_MINTED,
    ANOTHER_ENACTMENT,
    ANOTHER_PROTOCOL,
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
TEMPLATE_MEMBERS = frozenset({"protocol", "message", "keys", "in", "supply"})
ACCEPTED_MEMBERS = frozenset({"outcome", "message", "keys", "in", "out"})
"""The members of a transaction, of a message template and of an accepted
outcome: exactly these."""


class Engine:
    """The engine of one protocol.

    It is made from a protocol and holds the protocol and its rules, which
    it works out once.  It holds nothing of a record or of an earlier call:
    every method is a pure function of the protocol and of what the method
    is handed.

    ``step`` calls ``decide`` and ``apply`` as methods, so a subclass that
    wraps one of them, to write a log for one, wraps every step.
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
        the protocol and for no other name, normalised, and no slot.  A seed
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
            "slots": [],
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
        keys_held = reading.keys_held()
        templates: list[Template] = []
        for name in self.rules.message_names:
            if self.rules.messages[name].sender != role:
                continue
            if len(self._entry_keys_minted_again(name, keys_held)) > 0:
                continue
            templates.extend(self._templates_of(reading, view, name))
        return templates

    def _entry_keys_minted_again(self, message: str, keys_held: set[str]) -> list[str]:
        """A record mints an entry key once: the entry keys that *message*
        mints and that the record has a value for already, by name.  Such a
        message is not offered (``TPL-3``) and not accepted (``OUT-11``)."""
        again: list[str] = []
        for key in self.rules.messages[message].minted:
            if key in self.rules.entry and key in keys_held:
                again.append(key)
        return again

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
            read = reading.read_values(name, keys)
            reads_all = has_all(read, message.read)
            if not reads_all:
                continue
            if len(self._reasons(view, message, {**keys, **read})) > 0:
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
        keys = {key: normalize_value(given[key], rules.types[key]) for key in message.carried_keys}
        out = {produced: normalize_value(given[produced], rules.types[produced]) for produced in message.produced}

        reasons = self._of_another_enactment(reading, name, keys)
        if len(reasons) > 0:
            return {"outcome": REFUSED, "reasons": reasons}

        if reading.has_slot(name, keys, out):
            return {"outcome": DUPLICATE}

        # The candidate: the transaction with what it reads looked up.
        read = reading.read_values(name, keys)
        candidate = {**keys, **out, **read}
        reasons = self._reasons(reading.view(message.sender), message, candidate)
        if len(reasons) > 0:
            return {"outcome": REFUSED, "reasons": reasons}

        collisions = self._collisions(reading, name, keys)
        if len(collisions) > 0:
            return {"outcome": CONFLICT, "collisions": collisions}

        reasons = self._of_a_second_mint(reading, name)
        if len(reasons) > 0:
            return {"outcome": REFUSED, "reasons": reasons}

        return {"outcome": ACCEPTED, "message": name, "keys": keys, "in": read, "out": out}

    @staticmethod
    def apply(record: Record, outcome: Outcome) -> Record:
        """The record after *outcome*: for ``accepted``, *record* with the
        slot of the accepted message appended (its name, its keys and what
        it produced); for any other outcome, *record* as it is.  No rule is
        run and no protocol is read, so a kept list of accepted outcomes is
        replayed by folding this over it.  A *record* or an *outcome* whose
        form is wrong is an error: the form is checked, member by member,
        and what a member holds is not."""
        Reading._check_rec_1(record)
        Reading._check_rec_4(record["slots"])
        if not isinstance(outcome, Mapping) or outcome.get("outcome") not in OUTCOMES:
            raise InvalidOutcome(f"an outcome: an object whose 'outcome' is one of {', '.join(OUTCOMES)} is expected")
        if outcome["outcome"] != ACCEPTED:
            return record
        if set(outcome) != ACCEPTED_MEMBERS:
            raise InvalidOutcome(
                "an accepted outcome: an object with exactly 'outcome', 'message', 'keys', 'in' and 'out' is expected"
            )
        if not isinstance(outcome["keys"], Mapping) or not isinstance(outcome["out"], Mapping):
            raise InvalidOutcome("an accepted outcome: its 'keys' and its 'out' are objects")
        slot = {"message": outcome["message"], "keys": dict(outcome["keys"]), "out": dict(outcome["out"])}
        return {"protocol": record["protocol"], "seed": record["seed"], "slots": [*record["slots"], slot]}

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

    # -- the stages of decide ----------------------------------------------------------

    def _problems(self, transaction: object) -> list[Problem]:
        """Everything wrong with the form of *transaction*, each as a
        problem.  The order: the members of the transaction itself; then,
        when those are right, the names under ``keys`` and under ``out``;
        then the types of the values, those of ``keys`` first, each list in
        the order of the message's parameters."""
        rules = self.rules
        problems = _member_problems(transaction, TRANSACTION_MEMBERS, [])
        if len(problems) > 0:
            return problems
        if transaction["protocol"] != rules.hash:   # type: ignore[index]
            # Nothing else in it can be read against this protocol.
            return [problem(ANOTHER_PROTOCOL, ["protocol"])]
        name = transaction["message"]   # type: ignore[index]
        if not isinstance(name, str) or name not in rules.messages:
            return [problem(UNKNOWN_MESSAGE, ["message"])]
        message = rules.messages[name]
        problems = _member_problems(transaction["keys"], message.taken, ["keys"])     # type: ignore[index]
        problems += _member_problems(transaction["out"], message.supplied, ["out"])   # type: ignore[index]
        for member, names in (("keys", message.taken), ("out", message.supplied)):
            given = transaction[member]     # type: ignore[index]
            for parameter in names:
                if isinstance(given, Mapping) and parameter in given:
                    found = type_problem(given[parameter], rules.types[parameter], [member, parameter])
                    if found is not None:
                        problems.append(found)
        return problems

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

    def _of_a_second_mint(self, reading: Reading, message: str) -> list[Reason]:
        """A record mints an entry key once (``OUT-11``): a reason for each
        entry key that *message* mints and that the record has a value for.
        It is asked after every other rule, so a transaction that is a
        duplicate, that its sender may not send, or that collides keeps
        that outcome."""
        reasons: list[Reason] = []
        for key in self._entry_keys_minted_again(message, reading.keys_held()):
            reasons.append({"parameter": key, "reason": ALREADY_MINTED})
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

    def _collisions(self, reading: Reading, name: str, keys: Values) -> list[Collision]:
        """A second production by the message *name*: of a non-key at its
        home, or of a key by a message that mints it and has the same value
        for every key both carry.  By slot, in the order of the record; for
        one slot, by the name of the parameter."""
        message = self.rules.messages[name]
        collisions: list[Collision] = []
        for slot in reading.slots:
            other = self.rules.messages[slot["message"]]
            shared = [key for key in other.carried_keys if key in keys]
            if not same_at(slot["keys"], keys, shared):
                continue
            collided = [produced for produced in message.produced if produced in slot["out"]]
            collided += [key for key in message.minted if key in other.minted]
            for parameter in sorted_names(collided):
                collisions.append({"parameter": parameter, "message": other.name, "keys": dict(slot["keys"])})
        return collisions

    # -- whether an enactment is done ---------------------------------------------------

    def done(self, record: object) -> bool:
        """Whether the enactment is done as of *record*: there is at least
        one binding of the whole key in the record; under each, every
        required parameter (public, not nilable) has a value; and every
        binding of keys begun in the record is carried through to a whole
        one.  A level: it can be true, then false after another message is
        accepted, then true again."""
        rows = Reading(self.rules, record).rows()
        tasks = self._tasks(rows)
        if len(tasks) == 0:
            return False
        for task in tasks:
            if not self._task_is_done(rows, task):
                return False
        return True

    def _tasks(self, rows: list[Row]) -> list[Values]:
        """The tasks: each binding of the entry keys that a row carries
        whole, each once."""
        tasks: list[Values] = []
        for row in rows:
            if has_all(row, self.rules.entry):
                task = {key: row[key] for key in self.rules.entry}
                if not among(task, tasks):
                    tasks.append(task)
        return tasks

    def _task_is_done(self, rows: list[Row], task: Values) -> bool:
        rules = self.rules
        # The bindings of keys begun under this task, each once.
        begun: list[Values] = []
        for row in rows:
            if self._is_of(row, task):
                binding = {key: row[key] for key in rules.keys if key in row}
                if not among(binding, begun):
                    begun.append(binding)
        # The whole bindings: those that have a value for every key.
        whole = [binding for binding in _joins(begun) if has_all(binding, rules.keys)]
        if len(whole) == 0:
            return False
        for enactment in whole:
            for parameter in rules.required:
                if not self._bound(rows, parameter, enactment):
                    return False
        for binding in begun:
            if not _carried_through(binding, whole):
                return False
        return True

    def _is_of(self, row: Row, task: Values) -> bool:
        """Whether *row* is of the enactment whose entry keys are *task*: it
        carries an entry key, and for every entry key it carries it has the
        task's value."""
        carries_one = False
        for key in self.rules.entry:
            if key in row:
                carries_one = True
                if not same_value(row[key], task[key]):
                    return False
        return carries_one

    def _bound(self, rows: list[Row], parameter: str, enactment: Values) -> bool:
        """Whether *parameter* has a value under *enactment*, a binding of
        the whole key (``DON-1``).  An external parameter has: the seed has
        its value, and the record has one value for each entry key
        (``REC-11``), so every slot is of the seed's enactment.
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
