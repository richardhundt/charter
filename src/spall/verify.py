"""Static verification of BSPL protocol definitions.

Checks safety, liveness, enactability, and completeness properties.
All checks are pure functions over the Protocol model.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

from .analysis import analyze_protocol, role_binding_params
from .history import INITIAL
from .integrity import Severity, Violation, check_key_integrity
from .models import Designation, Protocol
from .rounds import Basis, Broken, round_keys
from .search import (
    Life,
    Liveness,
    LivenessBy,
    Reason,
    Rests,
    Safety,
    SafetyBy,
    Searched,
    Verdict,
    bindings_text,
    run_text,
    verdicts,
)


def verify(protocol: Protocol) -> list[Violation]:
    """Run the structural checks on a protocol.  The verdicts under LoST
    are :func:`report`'s.

    Returns:
        List of violations (empty = protocol is well-formed).
    """
    violations: list[Violation] = []
    violations.extend(check_safety(protocol))
    violations.extend(check_completeness(protocol))
    violations.extend(check_enactability(protocol))
    violations.extend(check_liveness(protocol))
    return violations


# ---------------------------------------------------------------------------
# Safety checks
# ---------------------------------------------------------------------------


def check_safety(protocol: Protocol) -> list[Violation]:
    """Check the structural safety properties of the protocol."""
    violations: list[Violation] = []
    violations.extend(_check_nil_consistency(protocol))
    violations.extend(_check_key_completeness(protocol))
    violations.extend(check_key_integrity(protocol))
    return violations


def _check_nil_consistency(protocol: Protocol) -> list[Violation]:
    """Check nil adornments against role-local knowledge.

    A nil parameter means the sender does not know the value at emission time.
    Knowledge conflicts are role-local: they only apply to roles that send or
    receive the same parameter elsewhere.
    """
    violations: list[Violation] = []
    analysis = analyze_protocol(protocol)
    external = {
        p.name for p in protocol.parameters if p.is_ == Designation.IN
    }

    # Collect role-local known occurrences and nil occurrences per parameter.
    known_scopes: dict[
        tuple[str, str], list[tuple[str, frozenset[str]]]
    ] = defaultdict(list)
    nil_scopes: dict[
        tuple[str, str], list[tuple[str, frozenset[str]]]
    ] = defaultdict(list)

    for facts in analysis.message_facts.values():
        carried = facts.in_params | facts.out_params
        for param_name in carried:
            known_scopes[(facts.sender, param_name)].append(
                (facts.name, facts.key_scope)
            )
            known_scopes[(facts.receiver, param_name)].append(
                (facts.name, facts.key_scope)
            )
        for param_name in facts.nil_params:
            nil_scopes[(facts.sender, param_name)].append(
                (facts.name, facts.key_scope)
            )

    for (role, param_name), nil_entries in nil_scopes.items():
        if param_name in external:
            for nil_msg, nil_scope in nil_entries:
                violations.append(Violation(
                    check="safety:nil_knowledge",
                    severity=Severity.ERROR,
                    message=(
                        f"Message '{nil_msg}': sender '{role}' declares "
                        f"externally seeded parameter '{param_name}' as nil"
                    ),
                    context={
                        "message": nil_msg,
                        "role": role,
                        "parameter": param_name,
                        "key_scope": sorted(nil_scope),
                    },
                ))
        for nil_msg, nil_scope in nil_entries:
            for known_msg, known_scope in known_scopes.get((role, param_name), []):
                if nil_scope != known_scope:
                    violations.append(Violation(
                        check="safety:nil_consistency",
                        severity=Severity.WARNING,
                        message=(
                            f"Parameter '{param_name}' is nil in '{nil_msg}' "
                            f"for role '{role}', but the same role can know it "
                            f"via '{known_msg}' in a different key scope"
                        ),
                        context={
                            "parameter": param_name,
                            "role": role,
                            "nil_message": nil_msg,
                            "nil_scope": sorted(nil_scope),
                            "known_message": known_msg,
                            "known_scope": sorted(known_scope),
                        },
                    ))

    return violations


def _check_key_completeness(protocol: Protocol) -> list[Violation]:
    """Every key parameter must be either externally provided (is: in) or
    produced (out) by at least one message."""
    violations: list[Violation] = []
    # Protocol-level `is: in` keys are externally seeded — they need not appear
    # as `out` in any message.
    external_keys = {p.name for p in protocol.key_params if p.is_ == Designation.IN}
    internal_keys = {p.name for p in protocol.key_params if p.is_ != Designation.IN}

    out_keys: set[str] = set()
    for msg in protocol.messages:
        for mp in msg.parameters:
            if mp.is_ == Designation.OUT and mp.name in internal_keys:
                out_keys.add(mp.name)

    for k in internal_keys - out_keys:
        violations.append(Violation(
            check="safety:key_completeness",
            severity=Severity.ERROR,
            message=f"Key parameter '{k}' is never produced (out) by any message",
            context={"parameter": k},
        ))

    return violations


# ---------------------------------------------------------------------------
# Completeness checks
# ---------------------------------------------------------------------------


def check_completeness(protocol: Protocol) -> list[Violation]:
    """Check completeness properties."""
    violations: list[Violation] = []
    violations.extend(_check_parameter_coverage(protocol))
    violations.extend(_check_private_production(protocol))
    violations.extend(_check_role_participation(protocol))
    return violations


def _check_parameter_coverage(protocol: Protocol) -> list[Violation]:
    """Every protocol-level out parameter appears as out or nil in a message."""
    violations: list[Violation] = []
    covered: set[str] = set()

    for msg in protocol.messages:
        for mp in msg.parameters:
            if mp.is_ in (Designation.OUT, Designation.NIL):
                covered.add(mp.name)

    for p in protocol.parameters:
        if p.is_ == Designation.OUT and p.name not in covered:
            violations.append(Violation(
                check="completeness:parameter_coverage",
                severity=Severity.ERROR,
                message=(
                    f"Parameter '{p.name}' is declared out at protocol level "
                    f"but never appears as out or nil in any message"
                ),
                context={"parameter": p.name},
            ))

    return violations


def _check_private_production(protocol: Protocol) -> list[Violation]:
    """Every private parameter is out in at least one message.

    BSPL's well-formedness rule (Singh, BSPL talk, April 2011, slide 24):
    "A private parameter must be out in at least one reference".  The charter
    compiler refuses such a binding at its declaration; this reports it for a
    protocol document, which reaches the verifier without passing the compiler.
    """
    produced = {mp.name for msg in protocol.messages for mp in msg.parameters if mp.is_ == Designation.OUT}
    return [
        Violation(
            check="completeness:private_production",
            severity=Severity.ERROR,
            message=f"Parameter '{p.name}' is private and no message binds it",
            context={"parameter": p.name},
        )
        for p in protocol.parameters
        if p.private and p.name not in produced
    ]


def _check_role_participation(protocol: Protocol) -> list[Violation]:
    """Every declared role appears as sender or receiver in a message."""
    violations: list[Violation] = []
    participating: set[str] = set()

    for msg in protocol.messages:
        participating.add(msg.sender)
        participating.add(msg.receiver)

    for r in protocol.roles:
        if r.name not in participating:
            violations.append(Violation(
                check="completeness:role_participation",
                severity=Severity.WARNING,
                message=f"Role '{r.name}' is declared but never participates in any message",
                context={"role": r.name},
            ))

    return violations


# ---------------------------------------------------------------------------
# Enactability checks
# ---------------------------------------------------------------------------


def check_enactability(protocol: Protocol) -> list[Violation]:
    """Check that each role can determine when to send its messages."""
    violations: list[Violation] = []
    violations.extend(_check_sender_knowledge(protocol))
    return violations


def _check_sender_knowledge(protocol: Protocol) -> list[Violation]:
    """For each message, every in-param must be causally knowable by sender.

    The check computes a monotonic fixed point over role-local knowledge:
    viable message emissions add the sender's out params and deliver all
    carried in/out params to the receiver.  Nothing another role holds is
    read, as the runtime reads each role's own rows (record 0038).
    """
    violations: list[Violation] = []
    analysis = analyze_protocol(protocol)

    for msg in protocol.messages:
        sender = msg.sender
        facts = analysis.message_facts[msg.name]
        for mp in msg.parameters:
            if (
                mp.is_ == Designation.IN
                and mp.name not in analysis.role_knowledge[sender]
            ):
                violations.append(Violation(
                    check="enactability:sender_knowledge",
                    severity=Severity.ERROR,
                    message=(
                        f"Message '{msg.name}': sender '{sender}' requires "
                        f"in-param '{mp.name}' but never receives or produces it"
                    ),
                    context={
                        "message": msg.name,
                        "sender": sender,
                        "parameter": mp.name,
                    },
                ))
        if sender not in analysis.bound_roles:
            violations.append(Violation(
                check="enactability:sender_role_binding",
                severity=Severity.ERROR,
                message=(
                    f"Message '{msg.name}': sender role '{sender}' is dynamically "
                    "bound but its binding is not causally producible"
                ),
                context={
                    "message": msg.name,
                    "sender": sender,
                },
            ))
        receiver_role_params = role_binding_params(protocol).get(msg.receiver, ())
        if (
            receiver_role_params
            and msg.receiver not in analysis.bound_roles
            and not any(param in facts.out_params for param in receiver_role_params)
        ):
            violations.append(Violation(
                check="enactability:receiver_role_binding",
                severity=Severity.ERROR,
                message=(
                    f"Message '{msg.name}': receiver role '{msg.receiver}' is "
                    "dynamically bound but the message neither has a bound "
                    "receiver nor produces the receiver binding"
                ),
                context={
                    "message": msg.name,
                    "receiver": msg.receiver,
                    "role_parameters": sorted(receiver_role_params),
                },
            ))

    return violations


# ---------------------------------------------------------------------------
# Liveness checks
# ---------------------------------------------------------------------------


def check_liveness(protocol: Protocol) -> list[Violation]:
    """Check the static liveness properties, by monotonic analysis of the
    model."""
    violations: list[Violation] = []
    violations.extend(_check_reachability(protocol))
    violations.extend(_check_guarded_choice_completion(protocol))
    return violations


def _check_reachability(protocol: Protocol) -> list[Violation]:
    """Every message must be reachable by monotonic role-local closure.

    A message is reachable if its sender can causally know all in-params and
    the required dynamic role bindings can be produced by preceding messages
    or by the message itself for a receiver role.
    """
    violations: list[Violation] = []
    analysis = analyze_protocol(protocol)

    for msg in protocol.messages:
        if msg.name not in analysis.reachable_messages:
            facts = analysis.message_facts[msg.name]
            missing = [
                p for p in sorted(facts.in_params)
                if p not in analysis.role_knowledge[msg.sender]
            ]
            missing_roles: list[str] = []
            if msg.sender not in analysis.bound_roles:
                missing_roles.append(msg.sender)
            receiver_role_params = role_binding_params(protocol).get(msg.receiver, ())
            if (
                receiver_role_params
                and msg.receiver not in analysis.bound_roles
                and not any(param in facts.out_params for param in receiver_role_params)
            ):
                missing_roles.append(msg.receiver)
            violations.append(Violation(
                check="liveness:reachability",
                severity=Severity.ERROR,
                message=(
                    f"Message '{msg.name}' is unreachable — "
                    f"missing in-params: {missing}; "
                    f"missing role bindings: {missing_roles}"
                ),
                context={
                    "message": msg.name,
                    "missing_params": missing,
                    "missing_roles": missing_roles,
                },
            ))

    return violations


def _check_guarded_choice_completion(protocol: Protocol) -> list[Violation]:
    """Check that guarded-choice branches do not strand required outputs.

    A same-role occurrence conflict is BSPL guarded choice: after one branch
    binds the shared out parameter, other same-scope branches cannot bind it in
    the same enactment. For each such branch, we compute the public protocol
    outputs still producible with conflicting branches removed; one that is
    not strands completion (a ``nil`` adornment binds nothing, and a private
    or a nilable parameter may stay unbound).
    """
    analysis = analyze_protocol(protocol)
    # Completion waits only for required public parameters, so a branch may
    # leave a private or a nilable one unbound.
    protocol_outputs = {
        param.name for param in protocol.parameters
        if param.is_ == Designation.OUT and not param.private and not param.nilable
    }
    if not protocol_outputs:
        return []

    violations: list[Violation] = []
    conflict_map = _message_conflicts(protocol)

    for msg in protocol.messages:
        choice = conflict_map.get(msg.name)
        if choice is None or msg.name not in analysis.reachable_messages:
            continue
        conflicts = choice.messages

        facts = analysis.message_facts[msg.name]
        available = {
            name for name in analysis.reachable_messages
            if name not in conflicts
        }
        producible, _ = _closure_with_available_messages(
            protocol,
            available_messages=available,
            initial_params=facts.in_params | facts.out_params,
        )
        # A nil adornment binds nothing (BSPL): only a producible output
        # can complete the enactment.
        missing = sorted(protocol_outputs - producible)
        if missing:
            violations.append(Violation(
                check="liveness:guarded_choice_completion",
                severity=Severity.ERROR,
                message=(
                    f"Message '{msg.name}' is a guarded-choice branch on {choice.parameters} "
                    f"that can leave required protocol outputs unavailable: {missing}"
                ),
                context={
                    "message": msg.name,
                    "conflicting_messages": sorted(conflicts),
                    "missing_outputs": missing,
                    "choice_parameters": choice.parameters,
                },
            ))

    return violations


@dataclass(frozen=True)
class _Choice:
    """The branches a message excludes once it occurs, and the parameters
    (sorted) they share with it at one key scope."""

    messages: frozenset[str]
    parameters: list[str]


def _message_conflicts(protocol: Protocol) -> dict[str, _Choice]:
    """Return, per message, the messages excluded after it occurs and the
    parameters they share."""
    analysis = analyze_protocol(protocol)
    by_param_scope: dict[
        tuple[str, frozenset[str]], list[tuple[str, str, bool]]
    ] = defaultdict(list)

    for facts in analysis.message_facts.values():
        for param_name in facts.out_params:
            if protocol.param_defs[param_name].key:
                continue
            by_param_scope[(param_name, facts.key_scope)].append((
                facts.name,
                facts.sender,
                facts.has_fresh_key,
            ))

    conflicts: dict[str, set[str]] = defaultdict(set)
    parameters: dict[str, set[str]] = defaultdict(set)
    for (param_name, _), entries in by_param_scope.items():
        if len(entries) < 2 or all(fresh for _, _, fresh in entries):
            continue
        for name, _, _ in entries:
            conflicts[name].update(
                other for other, _, _ in entries if other != name
            )
            parameters[name].add(param_name)

    return {
        name: _Choice(messages=frozenset(excluded), parameters=sorted(parameters[name]))
        for name, excluded in conflicts.items()
    }


def _closure_with_available_messages(
    protocol: Protocol,
    *,
    available_messages: set[str],
    initial_params: frozenset[str],
) -> tuple[set[str], set[str]]:
    """Compute global producible and nil-covered params for remaining messages."""
    analysis = analyze_protocol(protocol)
    producible = {
        param.name for param in protocol.parameters if param.is_ == Designation.IN
    }
    producible.update(initial_params)
    nil_covered: set[str] = set()

    changed = True
    while changed:
        changed = False
        for name in available_messages:
            facts = analysis.message_facts[name]
            if not facts.in_params.issubset(producible):
                continue

            before = len(producible)
            producible.update(facts.out_params)
            changed = changed or len(producible) != before

            nil_before = len(nil_covered)
            nil_covered.update(facts.nil_params)
            changed = changed or len(nil_covered) != nil_before

    return producible, nil_covered


# ---------------------------------------------------------------------------
# The report: the structural findings, the verdicts under LoST, and what they mean
# at apply (record 0017)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Report:
    """What the verifier says of a protocol, and what apply does with it
    (record 0017).  Rust: ``flint_wire::verify::Report``."""

    findings: list[Violation]
    """The structural findings: :func:`verify`'s list."""
    round_keys: tuple[str, ...]
    """The protocol's round keys (:func:`~spall.rounds.round_keys`):
    each number of rounds of the two verdicts is a count for each, in this
    order."""
    safety: Safety
    """The safety verdict under LoST."""
    liveness: Liveness
    """The liveness verdict under LoST."""
    refusals: tuple[str, ...]
    """What refuses apply: each error finding's message, then the text of an
    unsafe verdict and of a *not live* one, whichever it rests on (records
    0017 and 0019)."""
    warnings: tuple[str, ...]
    """What apply accepts and says: the text of a bounded verdict."""


def report(protocol: Protocol, *, max_states: int) -> Report:
    """The report of *protocol*, each search under LoST holding at most
    *max_states* (:data:`~spall.search.MAX_STATES` in a deployment).
    Raises :class:`~spall.search.NoVerdict` when either search meets
    a refusal: no verdict was reached.  Rust: ``flint_wire::verify::report``."""
    findings = verify(protocol)
    safety, liveness = verdicts(protocol, max_states=max_states)
    keys = round_keys(protocol)
    refusals = [v.message for v in findings if v.severity is Severity.ERROR]
    warnings: list[str] = []
    text = safety_text(safety, keys, max_states=max_states)
    if text is not None:
        (refusals if safety.verdict is Verdict.UNSAFE else warnings).append(text)
    text = liveness_text(liveness, keys, max_states=max_states)
    if text is not None:
        (refusals if liveness.verdict is Life.NOT_LIVE else warnings).append(text)
    return Report(findings, keys, safety, liveness, tuple(refusals), tuple(warnings))


def rounds_text(counts: Sequence[int], keys: Sequence[str]) -> str:
    """A count for each round key in words, the same on both planes, in the
    CLI and in the Studio: none, "the one enactment"; one, "1 round" or "2
    rounds"; more, each count with its key in order, "2 of r and 3 of q
    under each parent".  Rust: ``flint_wire::verify::rounds_text``."""
    if len(counts) != len(keys):
        raise ValueError(f"{len(counts)} counts for the {len(keys)} round keys {', '.join(keys)}")
    if not counts:
        return "the one enactment"
    if len(counts) == 1:
        return f"{counts[0]} round{'' if counts[0] == 1 else 's'}"
    each = [f"{n} of {k}" for n, k in zip(counts, keys, strict=True)]
    return f"{', '.join(each[:-1])} and {each[-1]} under each parent"


def _count_text(counts: Sequence[int], keys: Sequence[str]) -> str:
    """The count ``D`` of each round key in words, the same on both planes:
    one, "the count is 4"; more, each count with its key in order, "the
    count is 1 for r and 2 for q".  Rust: ``flint_wire::verify::count_text``."""
    if len(counts) != len(keys) or not counts:
        raise ValueError(f"{len(counts)} counts for the {len(keys)} round keys {', '.join(keys)}")
    if len(counts) == 1:
        return f"the count is {counts[0]}"
    each = [f"{n} for {k}" for n, k in zip(counts, keys, strict=True)]
    return f"the count is {', '.join(each[:-1])} and {each[-1]}"


_CHAIN = (LivenessBy.ONE_PATH, LivenessBy.ONE_CHILD_OF_THE_TASK, LivenessBy.SERIES)
"""The ways that decide the liveness of a chain (record 0024)."""


def _breaches_text(breaches: tuple[Broken, ...]) -> str:
    return ", ".join(f"{b.breach} ({b.subject})" if b.subject else str(b.breach) for b in breaches)


def _bounded_text(
    reason: Reason,
    searches: tuple[Searched, ...],
    searched: tuple[int, ...],
    keys: tuple[str, ...],
    max_states: int,
    by: SafetyBy | LivenessBy,
) -> str:
    """Why a verdict is bounded, in words, for every reason but "no number",
    which each verdict words itself, in the words of the way that decided it
    (*by*).  For one key level, what was decided to the end is said by the
    verdict and its reason, so the texts do not say it."""
    if reason is Reason.KEY_INTEGRITY:
        return "record 0013 is broken, so there is no number of rounds and nothing was searched"
    if reason is Reason.BUDGET:
        last = rounds_text(searches[-1].rounds if searches else tuple(0 for _ in keys), keys)

        def to_the_end(done: str) -> str:
            return f", with {rounds_text(searched, keys)} {done} to the end" if keys else ""

        if by is SafetyBy.CONSTRAINTS:
            return (
                f"the constraints of {last} stopped at their budget of {max_states} candidate "
                f"supports{to_the_end('decided')}"
            )
        if isinstance(by, LivenessBy) and by is not LivenessBy.SEARCH and not searches:
            return "safety stopped at its budget, so liveness was not asked"
        if by is LivenessBy.ONE_ENACTMENT or by is LivenessBy.ONE_ROUND:
            return f"the sets of {by} stopped at their budget of {max_states} sets"
        if by in _CHAIN:
            return f"the sets of {last} stopped at their budget of {max_states} sets{to_the_end('walked')}"
        if by is LivenessBy.HISTORIES:
            return (
                f"the walk over send and receive histories of {last} stopped at its budget of "
                f"{max_states} histories and sets{to_the_end('walked')}"
            )
        return f"the search of {last} stopped at its budget of {max_states} states{to_the_end('searched')}"
    if reason is Reason.ARGUED_NUMBER:
        return f"nothing found in {rounds_text(searched, keys)}, a number the study argues and does not prove"
    if reason is Reason.NOT_SAFE and isinstance(by, LivenessBy) and by is not LivenessBy.SEARCH:
        return "safety found a conflict, so liveness was not asked"
    if reason is Reason.NOT_SAFE:
        return "a search met a conflict, past which it does not explore, so nothing was judged"
    raise AssertionError('each verdict words "no number" itself')


def safety_text(safety: Safety, keys: tuple[str, ...], *, max_states: int) -> str | None:
    """The text of a safety verdict, the same on both planes: none for
    *safe*.  *keys* are the protocol's round keys
    (:func:`~spall.rounds.round_keys`).  Rust:
    ``flint_wire::verify::safety_text``."""
    if safety.verdict is Verdict.SAFE:
        return None
    if safety.verdict is Verdict.UNSAFE:
        c = safety.conflict
        assert c is not None, "an unsafe verdict has its conflict"
        if c.sender is not None:
            return (
                f"Safety: unsafe: {c.second.message} mints '{c.parameter}' under ({bindings_text(c.home)}), "
                f"where {c.first.message} of another role has minted it and {c.sender} has not seen that value, "
                f"so both may pick the same; the run: {run_text(c.run)}"
            )
        first = "the initial knowledge" if c.first.message == INITIAL else c.first.message
        return (
            f"Safety: unsafe: {c.second.message} sends a second value of '{c.parameter}' under "
            f"({bindings_text(c.home)}), where {first} carries the first; the run: {run_text(c.run)}"
        )
    reason = safety.reason
    assert reason is not None, "a bounded verdict has its reason"
    if reason is Reason.NO_NUMBER:
        why = (
            f"the study gives no number of rounds for these keys: {_breaches_text(safety.breaches)}; "
            f"nothing found in {rounds_text(safety.searched, keys)}"
        )
    else:
        why = _bounded_text(reason, safety.searches, safety.searched, keys, max_states, safety.by)
    return f"Safety: bounded ({reason}): {why}"


def liveness_text(liveness: Liveness, keys: tuple[str, ...], *, max_states: int) -> str | None:
    """The text of a liveness verdict, the same on both planes: none for
    *live*.  *keys* are the protocol's round keys
    (:func:`~spall.rounds.round_keys`).  Rust:
    ``flint_wire::verify::liveness_text``."""
    if liveness.verdict is Life.LIVE:
        return None
    if liveness.verdict is Life.NOT_LIVE:
        w = liveness.witness
        assert w is not None, "a not-live verdict has its witness"
        if not w.run:
            [entry] = w.unbound
            return (
                f"Liveness: not live, exact: no message carries the entry keys {', '.join(entry.parameters)} together, "
                "so no task can ever begin (record 0022)"
            )
        lacking = " and ".join(f"({bindings_text(u.enactment)}) lacks {', '.join(u.parameters)}" for u in w.unbound)
        lacking = f": {lacking}" if lacking else ""
        if liveness.rests is Rests.EXACT:
            return (
                f"Liveness: not live, exact: after the run {run_text(w.run)} nothing more can happen "
                f"and it is not done{lacking}"
            )
        assert liveness.rests is Rests.BY_THE_BOUND and w.rounds is not None and liveness.count is not None
        if liveness.by is LivenessBy.ONE_ROUND:
            return (
                f"Liveness: not live, by the bound: the run {run_text(w.run)} reaches a state with "
                f"{rounds_text(w.rounds, keys)} from which no done state can be reached with one round, and no round can "
                f"change what the task may send, so none can with any number{lacking}"
            )
        if liveness.by is LivenessBy.ONE_PATH:
            return (
                f"Liveness: not live, by the bound: the run {run_text(w.run)} reaches a state with "
                f"{rounds_text(w.rounds, keys)} from which no done state can be reached with one child of each parent, "
                f"and no child can change what its parent may send, so none can with any number{lacking}"
            )
        return (
            f"Liveness: not live, by the bound: the run {run_text(w.run)} reaches a state with "
            f"{rounds_text(w.rounds, keys)} from which no done state can be reached within "
            f"{rounds_text(liveness.searched, keys)}, and by the bound on rounds ({_count_text(liveness.count, keys)}) "
            f"none can with any number{lacking}"
        )
    reason = liveness.reason
    assert reason is not None, "a bounded verdict has its reason"
    if reason is Reason.NO_NUMBER and liveness.basis is Basis.NONE:
        why = "the study gives no number of rounds for these keys, so nothing was searched"
    elif reason is Reason.NO_NUMBER:
        why = "nothing failed in one enactment, and a send the round limit kept back leaves the rest unexplored"
    else:
        why = _bounded_text(reason, liveness.searches, liveness.searched, keys, max_states, liveness.by)
    return f"Liveness: bounded ({reason}): {why}"
