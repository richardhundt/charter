"""Human-readable formatting for LoST safety verdicts.

When a protocol is not proved safe, the reference verifier verdict records a
single-sentence diagnostic under ``safe.under_lost``
(:mod:`charter.verifier.verdict`). :func:`safety_text` formats that diagnostic
and :func:`rounds_text` formats per-key round counts.

Note:
    Prior to 2026-11-30 these helpers resided in ``charter.verifier.verify``,
    which also produced a structural-findings report (unreachable messages,
    unused roles, potentially known ``nil`` parameters, choices leaving outputs
    unbound) alongside ``charter.verifier.analysis``. Because Charter verdicts did
    not consume that report, both modules were removed; commit ``62e4247`` is
    the last revision containing them.
"""

from __future__ import annotations

from collections.abc import Sequence

from charter.verifier.history import INITIAL
from charter.verifier.rounds import Broken
from charter.verifier.search import Reason, Safety, SafetyBy, Searched, Verdict, bindings_text, run_text


def rounds_text(counts: Sequence[int], keys: Sequence[str]) -> str:
    """Format per-round-key counts as a short English phrase.

    Formats zero keys as ``"the one enactment"``, one key as ``"1 round"`` or
    ``"2 rounds"``, and multiple keys as ``"2 of r and 3 of q under each parent"``.

    Args:
        counts: Round count for each round key.
        keys: Round key names aligned with ``counts``.

    Returns:
        Formatted round-count description.

    Raises:
        ValueError: If ``len(counts) != len(keys)``.
    """
    if len(counts) != len(keys):
        raise ValueError(f"{len(counts)} counts for the {len(keys)} round keys {', '.join(keys)}")
    if not counts:
        return "the one enactment"
    if len(counts) == 1:
        return f"{counts[0]} round{'' if counts[0] == 1 else 's'}"
    each = [f"{n} of {k}" for n, k in zip(counts, keys, strict=True)]
    return f"{', '.join(each[:-1])} and {each[-1]} under each parent"


def _breaches_text(breaches: tuple[Broken, ...]) -> str:
    return ", ".join(f"{b.breach} ({b.subject})" for b in breaches)


def _bounded_text(
    reason: Reason,
    searches: tuple[Searched, ...],
    searched: tuple[int, ...],
    keys: tuple[str, ...],
    max_states: int,
    by: SafetyBy,
) -> str:
    """Format the explanation for a bounded safety verdict other than ``NO_NUMBER``.

    ``NO_NUMBER`` is formatted directly by :func:`safety_text`. For single-level
    protocols, completed-search progress is omitted because the verdict reason
    already conveys it.
    """
    if reason is Reason.BUDGET:
        return _budget_text(searches, searched, keys, max_states, by)
    if reason is Reason.ARGUED_NUMBER:
        return f"nothing found in {rounds_text(searched, keys)}, a number the study argues and does not prove"
    raise AssertionError('the verdict words "no number" itself')


def _budget_text(
    searches: tuple[Searched, ...],
    searched: tuple[int, ...],
    keys: tuple[str, ...],
    max_states: int,
    by: SafetyBy,
) -> str:
    """Format the explanation for a budget-exhausted safety verdict."""
    last = rounds_text(searches[-1].rounds if searches else tuple(0 for _ in keys), keys)
    if by is SafetyBy.CONSTRAINTS:
        return (
            f"the constraints of {last} stopped at their budget of {max_states} candidate "
            f"supports{_to_the_end('decided', searched, keys)}"
        )
    return f"the search of {last} stopped at its budget of {max_states} states{_to_the_end('searched', searched, keys)}"


def _to_the_end(done: str, searched: tuple[int, ...], keys: tuple[str, ...]) -> str:
    """Format completed-search progress before budget exhaustion, or empty for one key level."""
    return f", with {rounds_text(searched, keys)} {done} to the end" if keys else ""


def safety_text(safety: Safety, keys: tuple[str, ...], *, max_states: int) -> str | None:
    """Format a LoST safety verdict as a single diagnostic sentence.

    Args:
        safety: Safety verdict produced by :func:`charter.verifier.search.verdicts`.
        keys: Protocol round keys (:func:`~charter.verifier.rounds.round_keys`).
        max_states: State or candidate-support budget used during verification.

    Returns:
        Diagnostic sentence for ``UNSAFE`` or ``BOUNDED`` verdicts, or ``None``
        if ``safety.verdict`` is ``Verdict.SAFE``.
    """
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
