"""Stateless protocol execution engine (:class:`Engine`).

See :mod:`charter.engine` for data model definitions and specification overview.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from charter.engine.cells import with_slot
from charter.engine.errors import InvalidOutcome, InvalidSeed, InvalidTemplate, InvalidValues, UnknownRole
from charter.engine.reading import Reading, Row, same_at
from charter.engine.rules import MessageRules, Rules, has_all, has_any
from charter.engine.types import (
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
from charter.model.models import Adornment
from charter.model.names import sorted_names
from charter.model.protocol import Protocol
from charter.model.check import problem, type_problem
from charter.model.normal_form import normalize_value
from charter.model.values import among, same_value

TRANSACTION_MEMBERS = frozenset({"protocol", "message", "keys", "out"})
SENT_MEMBERS = frozenset({"protocol", "message", "keys", "in", "out"})
TEMPLATE_MEMBERS = frozenset({"protocol", "message", "keys", "in", "supply"})
ACCEPTED_MEMBERS = frozenset({"outcome", "message", "keys", "in", "out"})
"""Required top-level keys for transactions, sent messages, templates, and accepted outcomes."""


class Engine:
    """Stateless execution engine for a single protocol.

    Precomputes protocol rule tables once at initialization and retains no
    record or per-call state; every method is a pure function of the protocol
    and its arguments.

    :meth:`step` delegates to :meth:`decide` and :meth:`apply`, so subclasses
    overriding either method (for example, to add logging) automatically wrap
    ``step``.

    Attributes:
        protocol: The protocol definition executed by this engine.
        rules: Precomputed rule tables derived from ``protocol``.
    """

    protocol: Protocol
    rules: Rules

    def __init__(self, protocol: Protocol) -> None:
        self.protocol = protocol
        self.rules = Rules(protocol)

    # -- Record initialization ---------------------------------------------------

    def initial_record(self, seed: Mapping[str, Any]) -> Record:
        """Create an empty enactment record initialized with ``seed``.

        Validates that ``seed`` contains a value of the declared type for every
        external parameter and no unexpected keys, then normalizes each value.

        Args:
            seed: Mapping from external parameter name to value.

        Returns:
            A fresh record with normalized seed values and no cells.

        Raises:
            InvalidSeed: If ``seed`` has missing, unexpected, or mistyped values.
        """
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

    # -- Enabled message templates -----------------------------------------------

    def enabled(self, record: object, role: str) -> list[Template]:
        """Return templates for all messages ``role`` may currently send.

        Enumerates every message sent by ``role`` and every combination of
        observed values for its read keys that satisfies the sender's knowledge
        rules. Templates are ordered by message name, then by key combinations
        (last key varying fastest); each template's ``supply`` list is sorted
        by parameter name.

        Args:
            record: Current enactment record.
            role: Declared role name.

        Returns:
            Canonically ordered list of message templates.

        Raises:
            InvalidRecord: If ``record`` fails record validation.
            UnknownRole: If ``role`` is not declared by the protocol (``TPL-1``).
        """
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
        """Return bound values for any entry keys minted by ``message`` (``TPL-3``, clause 4).

        A record holds at most one value per entry key, so any already-bound
        entry key constrains the only acceptable value for that minted key.
        """
        held: Values = {}
        for key in message.minted:
            if key in self.rules.entry:
                looked = reading.held(key)
                if looked.found:
                    held[key] = looked.value
        return held

    def _templates_of(self, reading: Reading, view: list[Row], name: str) -> list[Template]:
        """Return all enabled templates for message ``name`` given the sender's ``view``.

        Messages that read no keys still yield one empty key combination so
        messages that mint all of their keys remain eligible.
        """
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
        """Return deduplicated observed values for each key in ``taken``, in view order."""
        choices: list[list[Any]] = []
        for key in taken:
            values: list[Any] = []
            for carried in view:
                if key in carried and not among(carried[key], values):
                    values.append(carried[key])
            choices.append(values)
        return choices

    # -- Transaction and message evaluation --------------------------------------

    def decide(self, record: object, transaction: object) -> Outcome:
        """Evaluate a sender ``transaction`` against ``record``.

        Checks transaction form and types, enactment key consistency, duplicate
        detection, sender knowledge rules, and value-conflict detection.

        Args:
            record: Current enactment record.
            transaction: Sender-submitted transaction payload.

        Returns:
            An outcome dict (``accepted``, ``duplicate``, ``refused``,
            ``malformed``, or ``conflict``).

        Raises:
            InvalidRecord: If ``record`` fails record validation.
        """
        rules = self.rules
        reading = Reading(rules, record)
        problems = self._problems(transaction)
        if len(problems) > 0:
            return {"outcome": MALFORMED, "problems": problems}

        name = transaction["message"]   # type: ignore[index]  # validated above
        message = rules.messages[name]
        # Re-partition into slot shape: all carried keys (read + minted) and produced non-keys.
        given = {**transaction["keys"], **transaction["out"]}   # type: ignore[index]
        keys = self._in_normal_form(given, message.carried_keys)
        out = self._in_normal_form(given, message.produced)

        reasons = self._of_another_enactment(reading, name, keys)
        if len(reasons) > 0:
            return {"outcome": REFUSED, "reasons": reasons}

        if reading.has_slot(name, keys, out):
            return {"outcome": DUPLICATE}

        # Augment the transaction with sender-observed values for its read non-keys.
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
        """Evaluate an incoming ``sent`` message against a receiver's ``record`` (``RCV-5``).

        Does not evaluate sender-side knowledge rules: receivers may ingest
        messages out of causal order, including before the messages that
        produced their inputs.

        Args:
            record: Receiver's current enactment record.
            sent: Wire-format sent message.

        Returns:
            An outcome dict (``malformed``, ``refused``, ``duplicate``,
            ``conflict``, or ``accepted``).

        Raises:
            InvalidRecord: If ``record`` fails record validation.
        """
        rules = self.rules
        reading = Reading(rules, record)
        problems = self._sent_problems(sent)
        if len(problems) > 0:
            return {"outcome": MALFORMED, "problems": problems}

        name = sent["message"]   # type: ignore[index]  # validated above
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
        """Convert an ``accepted`` outcome into a wire-format :class:`SentMessage`.

        Args:
            outcome: Outcome returned by :meth:`decide`.

        Returns:
            Sent message including the protocol content hash and all values.

        Raises:
            InvalidOutcome: If ``outcome`` is malformed or not ``accepted``.
        """
        _check_outcome(outcome)
        if outcome["outcome"] != ACCEPTED:
            raise InvalidOutcome("a sent message is made from an accepted outcome")
        _check_accepted(outcome)
        return {
            "protocol": self.rules.hash, "message": outcome["message"], "keys": dict(outcome["keys"]),
            "in": dict(outcome["in"]), "out": dict(outcome["out"]),
        }

    def apply(self, record: Record, outcome: Outcome) -> Record:
        """Return the record resulting from applying ``outcome`` to ``record`` (``ENG-2``).

        For an ``accepted`` outcome, returns a new record with the message name
        and its values inserted into their respective cells; for any other
        outcome, returns ``record`` unchanged. Because no decision rules are
        re-evaluated, a log of accepted outcomes can be replayed by folding
        ``apply`` in any order.

        The record's header and the shape of each cell are validated for every
        outcome (``REC-1``–``REC-4``, ``REC-15``, ``REC-16``), so a record of
        another protocol, or of another version of this protocol, is rejected.
        ``REC-17``–``REC-22`` are not re-validated, because :meth:`decide` and
        :meth:`receive` validate them before returning an outcome. Parameter
        value types are not checked. An outcome does not identify its protocol,
        so ``apply`` cannot detect an outcome that another engine returned.

        Args:
            record: Current enactment record.
            outcome: Outcome from :meth:`decide` or :meth:`receive`.

        Returns:
            Updated record if ``outcome`` is ``accepted``, else ``record``.

        Raises:
            InvalidRecord: If ``record`` violates ``REC-1``–``REC-4``,
                ``REC-15``, or ``REC-16``.
            InvalidOutcome: If ``outcome`` is malformed or conflicts with ``record``.
        """
        Reading._check_rec_1(record)
        Reading._check_rec_2(self.rules, record)
        Reading._check_rec_3(self.rules, record["seed"])
        Reading._check_rec_4(record["cells"])
        Reading._check_rec_15(self.rules, record["entry"], record["cells"])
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
        """Verify that an accepted outcome names a valid message and exact parameter sets."""
        name = outcome["message"]
        if not isinstance(name, str) or name not in self.rules.messages:
            raise InvalidOutcome(f"an accepted outcome: {name!r} is not a message of the protocol")
        message = self.rules.messages[name]
        for member, names in (("keys", message.carried_keys), ("in", message.read), ("out", message.produced)):
            if set(outcome[member]) != set(names):
                raise InvalidOutcome(f"an accepted outcome of '{name}': its '{member}' has a value for each of {names} and no other")

    def step(self, record: object, transaction: object) -> Step:
        """Evaluate ``transaction`` via :meth:`decide` and apply the outcome via :meth:`apply`."""
        outcome = self.decide(record, transaction)
        return {"outcome": outcome, "record": self.apply(record, outcome)}  # type: ignore[arg-type]  # validated by decide

    @staticmethod
    def fill(template: Template, values: Mapping[str, Any]) -> Transaction:
        """Build a :class:`Transaction` by filling ``template`` with ``values``.

        Copies ``protocol``, ``message``, and ``keys`` from ``template`` and
        attaches ``values`` as ``out``. Performs no value validation; missing,
        extra, or mistyped outputs are reported by :meth:`decide`.

        Args:
            template: Message template returned by :meth:`enabled`.
            values: Mapping of supplied output parameter values.

        Returns:
            Transaction dict ready to pass to :meth:`decide` or :meth:`step`.

        Raises:
            InvalidTemplate: If ``template`` does not match the template shape.
            InvalidValues: If ``values`` is not a mapping.
        """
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

    # -- Validation and rule-evaluation stages for decide() and receive() --------

    def _problems(self, transaction: object) -> list[Problem]:
        """Collect all structural and type problems in ``transaction`` in canonical order."""
        problems = self._head_problems(transaction, TRANSACTION_MEMBERS)
        if len(problems) > 0:
            return problems
        message = self.rules.messages[transaction["message"]]   # type: ignore[index]
        return self._part_problems(transaction, [("keys", message.taken), ("out", message.supplied)])   # type: ignore[arg-type]

    def _sent_problems(self, sent: object) -> list[Problem]:
        """Collect all structural and type problems in ``sent`` (``RCV-1``–``RCV-4``)."""
        problems = self._head_problems(sent, SENT_MEMBERS)
        if len(problems) > 0:
            return problems
        message = self.rules.messages[sent["message"]]   # type: ignore[index]
        return self._part_problems(sent, [("keys", message.carried_keys), ("in", message.read), ("out", message.produced)])   # type: ignore[arg-type]

    def _head_problems(self, given: object, members: frozenset[str]) -> list[Problem]:
        """Validate envelope keys, protocol hash, and message name, stopping at the first failing stage."""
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
        """Validate parameter names then parameter value types across ``parts`` in canonical order."""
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
        """Normalize values for ``names`` from ``given`` per specification section 6."""
        values: Values = {}
        for name in names:
            values[name] = normalize_value(given[name], self.rules.types[name])
        return values

    def _of_another_enactment(self, reading: Reading, message: str, keys: Values) -> list[Reason]:
        """Return ``another enactment`` reasons for entry keys differing from the record's bound values."""
        reasons: list[Reason] = []
        for key in self.rules.messages[message].carried_keys:
            if key in self.rules.entry:
                held = reading.held(key)
                if held.found and not same_value(held.value, keys[key]):
                    reasons.append({"parameter": key, "reason": ANOTHER_ENACTMENT})
        return reasons

    def _of_another_seed(self, reading: Reading, read: Values) -> list[Reason]:
        """Return ``another seed`` reasons for non-key external parameters differing from the seed (``OUT-12``)."""
        reasons: list[Reason] = []
        for parameter in read:
            if parameter in self.rules.external and not same_value(read[parameter], reading.seed[parameter]):
                reasons.append({"parameter": parameter, "reason": ANOTHER_SEED})
        return reasons

    def _reasons(self, view: list[Row], message: MessageRules, candidate: Row) -> list[Reason]:
        """Return sorted refusal reasons for ``candidate`` under the sender's ``view``."""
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
        """Return whether ``view`` contains a row carrying ``parameter`` that agrees with ``candidate``."""
        for row in view:
            if parameter in row and self._agrees(row, message, candidate):
                return True
        return False

    def _agrees(self, row: Row, message: MessageRules, candidate: Row) -> bool:
        """Return whether ``row`` agrees with ``candidate`` on shared non-``nil``, non-produced-non-key parameters."""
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
        """Return all value collisions between ``values`` and recorded slots in canonical order (``OUT-10``)."""
        collisions: list[Collision] = []
        for slot in reading.slots:
            for parameter in sorted_names(self._collided(Reading.row(slot), values)):
                collisions.append({"parameter": parameter, "message": slot["message"], "keys": dict(slot["keys"])})
        return collisions

    def _collided(self, row: Row, values: Row) -> list[str]:
        """Return non-key, non-external parameters where ``row`` and ``values`` share home keys but differ (``MSG-8``)."""
        collided: list[str] = []
        for parameter in values:
            if parameter in self.rules.keys or parameter in self.rules.external or parameter not in row:
                continue
            if same_at(row, values, self.rules.home[parameter]) and not same_value(row[parameter], values[parameter]):
                collided.append(parameter)
        return collided

    # -- Enactment completion ----------------------------------------------------

    def done(self, record: object) -> bool:
        """Evaluate whether the enactment is complete as of ``record`` (``DON-1``).

        An enactment is complete when the record has a task (a row binding all
        entry keys), at least one full-key binding exists via compatible joins,
        every required parameter (public, non-key, non-nilable) is bound under
        every full-key binding, and every partial binding extends to at least
        one full-key binding. Completion is a level predicate and may become
        ``False`` again after subsequent messages are accepted.

        Args:
            record: Current enactment record.

        Returns:
            ``True`` if ``DON-1`` holds for ``record``, ``False`` otherwise.

        Raises:
            InvalidRecord: If ``record`` fails record validation.
        """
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
        """Return whether any row binds all entry keys."""
        for row in rows:
            if has_all(row, self.rules.entry):
                return True
        return False

    def _bindings(self, rows: list[Row]) -> list[Values]:
        """Return deduplicated key bindings projected from rows carrying at least one entry key."""
        bindings: list[Values] = []
        for row in rows:
            if has_any(row, self.rules.entry):
                binding = {key: row[key] for key in self.rules.keys if key in row}
                if not among(binding, bindings):
                    bindings.append(binding)
        return bindings

    def _bound(self, rows: list[Row], parameter: str, enactment: Values) -> bool:
        """Return whether ``parameter`` is bound under full-key binding ``enactment`` (``DON-1``).

        External parameters are always bound via the seed; non-external
        parameters require a row carrying ``parameter`` that matches
        ``enactment`` on all of ``parameter``'s home keys.
        """
        if parameter in self.rules.external:
            return True
        home = self.rules.home[parameter]
        for row in rows:
            if parameter in row and has_all(row, home) and same_at(row, enactment, home):
                return True
        return False


def _member_problems(given: object, expected: Iterable[str], at: list[Any]) -> list[Problem]:
    """Check that ``given`` is a mapping with exact keys ``expected`` at path ``at``.

    Returns ``WRONG_TYPE`` if ``given`` is not a mapping; otherwise returns
    sorted ``MISSING`` problems followed by sorted ``NOT_EXPECTED`` problems.
    """
    if not isinstance(given, Mapping):
        return [problem(WRONG_TYPE, at)]
    expected = set(expected)
    missing = [problem(MISSING, [*at, name]) for name in sorted_names(expected - set(given))]
    extra = [problem(NOT_EXPECTED, [*at, name]) for name in sorted_names(str(n) for n in set(given) - expected)]
    return missing + extra


def _check_outcome(outcome: object) -> None:
    """Verify that ``outcome`` is a mapping whose ``outcome`` field is in ``OUTCOMES``."""
    if not isinstance(outcome, Mapping) or outcome.get("outcome") not in OUTCOMES:
        raise InvalidOutcome(f"an outcome: an object whose 'outcome' is one of {', '.join(OUTCOMES)} is expected")


def _check_accepted(outcome: Mapping[str, Any]) -> None:
    """Verify that an accepted outcome has its five required keys and mapping ``keys``/``in``/``out``."""
    if set(outcome) != ACCEPTED_MEMBERS:
        raise InvalidOutcome("an accepted outcome: an object with exactly 'outcome', 'message', 'keys', 'in' and 'out' is expected")
    for member in ("keys", "in", "out"):
        if not isinstance(outcome[member], Mapping):
            raise InvalidOutcome("an accepted outcome: its 'keys', its 'in' and its 'out' are objects")


def _by_parameter(reasons: list[Reason]) -> list[Reason]:
    """Return ``reasons`` sorted by parameter name (``ORD-1``)."""
    by_name = {reason["parameter"]: reason for reason in reasons}
    return [by_name[name] for name in sorted_names(by_name)]


def _combinations(choices: list[list[Any]]) -> list[list[Any]]:
    """Return the Cartesian product of ``choices`` (last list varying fastest; ``[[]]`` if empty)."""
    found: list[list[Any]] = [[]]
    for values in choices:
        longer: list[list[Any]] = []
        for picked in found:
            for value in values:
                longer.append([*picked, value])
        found = longer
    return found


def _joins(begun: list[Values]) -> list[Values]:
    """Return the closure of ``begun`` under compatible pairwise unions, deduplicated."""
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
    """Return whether partial ``binding`` is a sub-binding of at least one binding in ``whole``."""
    for enactment in whole:
        if same_at(enactment, binding, binding.keys()):
            return True
    return False


__all__ = ["Engine"]
