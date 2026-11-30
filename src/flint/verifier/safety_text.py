"""The words of a safety verdict under LoST.

The verdict record of the reference verifier says, for a protocol that no
check shows safe, what the search under LoST found, as one sentence
(``safe.under_lost``; :mod:`flint.verifier.verdict`).  :func:`safety_text`
makes that sentence, and :func:`rounds_text` the words for a count of rounds.

Until 2026-11-30 these functions were part of ``flint.verifier.verify``, the
report borrowed from the platform: a list of structural findings (a message
that can never be sent, a role in no message, a ``nil`` that may be known
elsewhere, a choice that can leave an output unbound) with the safety text,
and what apply does with them.  No verdict of Flint read the report, and it
went, with ``flint.verifier.analysis``.  Commit ``62e4247`` is the last that
has it.
"""

from __future__ import annotations

from collections.abc import Sequence

from flint.verifier.history import INITIAL
from flint.verifier.rounds import Broken
from flint.verifier.search import Reason, Safety, SafetyBy, Searched, Verdict, bindings_text, run_text


def rounds_text(counts: Sequence[int], keys: Sequence[str]) -> str:
    """A count for each round key in words: none, "the one enactment"; one,
    "1 round" or "2 rounds"; more, each count with its key in order, "2 of r
    and 3 of q under each parent"."""
    if len(counts) != len(keys):
        raise ValueError(f"{len(counts)} counts for the {len(keys)} round keys {', '.join(keys)}")
    if not counts:
        return "the one enactment"
    if len(counts) == 1:
        return f"{counts[0]} round{'' if counts[0] == 1 else 's'}"
    each = [f"{n} of {k}" for n, k in zip(counts, keys, strict=True)]
    return f"{', '.join(each[:-1])} and {each[-1]} under each parent"


def _breaches_text(breaches: tuple[Broken, ...]) -> str:
    return ", ".join(f"{b.breach} ({b.subject})" if b.subject else str(b.breach) for b in breaches)


def _bounded_text(
    reason: Reason,
    searches: tuple[Searched, ...],
    searched: tuple[int, ...],
    keys: tuple[str, ...],
    max_states: int,
    by: SafetyBy,
) -> str:
    """Why the verdict is bounded, in words, for every reason but "no
    number", which the verdict words itself, in the words of the way that
    decided it (*by*).  For one key level, what was decided to the end is
    said by the verdict and its reason, so the texts do not say it."""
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
    """Why the verdict is bounded by the budget, in the words of the way that
    decided it."""
    last = rounds_text(searches[-1].rounds if searches else tuple(0 for _ in keys), keys)
    if by is SafetyBy.CONSTRAINTS:
        return (
            f"the constraints of {last} stopped at their budget of {max_states} candidate "
            f"supports{_to_the_end('decided', searched, keys)}"
        )
    return f"the search of {last} stopped at its budget of {max_states} states{_to_the_end('searched', searched, keys)}"


def _to_the_end(done: str, searched: tuple[int, ...], keys: tuple[str, ...]) -> str:
    """How far the work got before the budget, for a protocol with round
    keys; nothing for one key level."""
    return f", with {rounds_text(searched, keys)} {done} to the end" if keys else ""


def safety_text(safety: Safety, keys: tuple[str, ...], *, max_states: int) -> str | None:
    """The text of a safety verdict: none for *safe*.  *keys* are the
    protocol's round keys (:func:`~flint.verifier.rounds.round_keys`)."""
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
