"""Safety on one line: the property, and the checks that show it.

**Not used by the verdict since 2026-12-01.**  The verdict is for agents
that each keep a record (:mod:`flint.verifier.verdict`).  This module is for
one record of a whole enactment, with the engine as it was until that day.
It is kept until it is removed, with its tests.

**The property.**  A protocol is *safe on one line* when no run of it on one
line holds a second production: two distinct instances that both produce the
same non-key parameter at the same binding of its home, or that both mint
the same key and agree on every key both carry.  A run on one line appends
an instance when it is enabled in its sender's view of the whole line so
far.  That is the one meaning of "safe" here.

**The checks.**  A check is a proved sufficient condition for the property.
Three are implemented:

* :attr:`Check.TRANSFER`.  The protocol is safe under LoST's role histories
  (the verdict of :func:`flint.verifier.search.verdicts`).  Every run on one line is
  a run under role histories, so safety transfers
  (``docs/theory/forked_line_proofs.md``).
* :attr:`Check.VISIBILITY`.  Every protocol has key integrity (the
  model's rule ``MSG-8``), which this check needs; and every two messages
  that produce the same parameter have the same sender or run in opposite
  directions between the same two roles.  The earlier producer is then in
  the later sender's view and blocks it
  (``docs/theory/one_line_safety_proofs.md``, section 1).

* :attr:`Check.EXPOSED`.  The key shape is one the constraints cover, and
  the verifier's pair solver, asked about the exposed pairs only (the pairs
  of producers that are not mutually visible), finishes every query of its
  series with no support that can be ordered.  A second production on one
  line would give such a support for an exposed pair: a visible earlier
  producer blocks the later one, so the pair of a first second production
  is exposed (``docs/theory/one_line_safety_proofs.md``, section 3, "A
  conservative use of today's support search").  A query that stops at its
  budget, or returns a conflict (which may be a visible pair's, since a
  replay reports the earliest conflict of its run), leaves it undecided.
  On a covered key shape this check shows whatever either of the other two
  shows; it also shows protocols that need mutual visibility for one race
  and LoST's reasoning for one exclusion (``RaceAndChoice`` in the tests).

The proofs are hand proofs by one reader and are not mechanically checked.
They suppose what the engine supplies: concrete instances, one seed known to
every role, one binding of the entry keys on a line, and a repeated
identical instance treated as a stutter.

No check is necessary.  ``MixedPairs`` has no second production on the lines
walked in the tests and is shown by none: its exposed pair's query returns
the conflict of a visible pair.  A protocol that no implemented check shows safe is *not
shown safe*, which is not the same as unsafe.  A stronger check can be added
here without changing the language or what an engine does.

Whichever check shows a protocol safe, a send is made when the line accepts
it.  Under mutual visibility alone that matters: two roles can each see a
message enabled, the line takes the first, and the second is refused as a
second production.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from itertools import combinations

from flint.verifier.constraints.machine import Covered, coverage
from flint.verifier.constraints.safety import Only, safety, series
from flint.model.models import Adornment, MessageDefinition
from flint.model.protocol import Protocol
from flint.verifier.rounds import Basis
from flint.verifier.rounds import rounds as number_of_rounds
from flint.verifier.runs import Conflict
from flint.verifier.search import Safety, Verdict, _rounds_there_are


class Check(StrEnum):
    """A proved sufficient condition for safety on one line."""

    TRANSFER = "transfer"
    """Safe under LoST's role histories."""
    VISIBILITY = "mutual visibility"
    """No exposed pair of producers."""
    EXPOSED = "exposed pairs"
    """A covered key shape, and no exposed pair with a support that can be
    ordered."""


@dataclass(frozen=True)
class Exposed:
    """Two messages that produce *parameter* and are not mutually visible:
    neither the same sender, nor opposite directions between the same two
    roles.  *first* and *second* are in the order of their names."""

    first: str
    second: str
    parameter: str


def _produced(message: MessageDefinition) -> set[str]:
    return {p.name for p in message.parameters if p.adornment is Adornment.OUT}


def _visible(a: MessageDefinition, b: MessageDefinition) -> bool:
    return a.sender == b.sender or (a.sender == b.receiver and b.sender == a.receiver)


def exposed_pairs(protocol: Protocol) -> tuple[Exposed, ...]:
    """Every pair of messages of *protocol* that produce a common parameter,
    key or not, and are not mutually visible, once for each such parameter;
    sorted."""
    found = [
        Exposed(*sorted((a.name, b.name)), parameter)
        for a, b in combinations(protocol.messages, 2)
        if not _visible(a, b)
        for parameter in _produced(a) & _produced(b)
    ]
    return tuple(sorted(found, key=_by_messages_then_parameter))


def _by_messages_then_parameter(exposed: Exposed) -> tuple[str, str, str]:
    return (exposed.first, exposed.second, exposed.parameter)


@dataclass(frozen=True)
class ExposedSearch:
    """What the pair solver said when asked about the exposed pairs only."""

    covered: bool
    """Whether the constraints cover the protocol's key shape; when not, no
    query was made."""
    finished: bool
    """Every query was decided; false when the budget stopped one, or no
    query was made."""
    conflict: Conflict | None
    """The conflict of the first support that could be ordered, replayed: of
    an exposed pair, or of a visible pair the run meets first.  None when no
    support could be ordered."""
    tried: int
    """The candidate supports tried, over the series."""

    @property
    def safe(self) -> bool:
        """Covered, every query finished, and no support could be ordered."""
        return self.covered and self.finished and self.conflict is None


def _by_constraints(protocol: Protocol, only: Only, *, max_states: int) -> ExposedSearch:
    """The safety series of the constraints for *protocol*, asking about the
    pairs *only* accepts.  The limits are those of
    :func:`flint.verifier.search.verdicts` for a covered protocol: the series of a
    chain or of two kinds, or rounds 1 up to the number for one round key."""
    covered = coverage(protocol)
    if not isinstance(covered, Covered):
        return ExposedSearch(False, False, None, 0)
    number = number_of_rounds(protocol)
    if number.kinds or len(number.chain) > 1:
        shown = series(protocol, max_states=max_states, only=only)
        return ExposedSearch(True, shown.finished, shown.conflict, sum(x.tried for x in shown.limits))
    inner = covered.round_keys[0] if covered.round_keys else None
    if number.basis is Basis.NOT_NEEDED:
        top = 1
    elif number.basis is Basis.NONE:
        top = 2
    else:
        top = max(_rounds_there_are(protocol, c) for c in number.keys)
    tried = 0
    for n in range(1, top + 1):
        found = safety(protocol, inner, rounds=n, max_states=max_states, only=only)
        tried += found.tried
        if found.conflict is not None or not found.finished:
            return ExposedSearch(True, found.finished, found.conflict, tried)
    return ExposedSearch(True, True, None, tried)


def exposed_search(protocol: Protocol, *, max_states: int) -> ExposedSearch:
    """Ask the pair solver about the exposed pairs of *protocol* only, each
    query trying at most *max_states* candidate supports."""
    pairs = {frozenset((e.first, e.second)) for e in exposed_pairs(protocol)}
    return _by_constraints(protocol, _OneOf(pairs), max_states=max_states)


class _OneOf:
    """The question that the pair solver asks about two messages: whether
    they are one of the pairs given."""

    pairs: set[frozenset[str]]

    def __init__(self, pairs: set[frozenset[str]]) -> None:
        self.pairs = pairs

    def __call__(self, first: str, second: str) -> bool:
        return frozenset((first, second)) in self.pairs


@dataclass(frozen=True)
class LineSafety:
    """Whether a protocol is shown safe on one line, and by what."""

    shown_by: tuple[Check, ...]
    """Each implemented check that shows the protocol safe, in the order of
    :class:`Check`.  Empty: not shown safe."""
    transfer: Safety
    """The verdict under LoST's role histories, which the transfer check
    reads."""
    exposed: tuple[Exposed, ...]
    """The pairs of producers that are not mutually visible."""
    exposed_search: ExposedSearch
    """What the pair solver said of the exposed pairs alone."""

    @property
    def shown(self) -> bool:
        """Whether some check shows the protocol safe on one line."""
        return bool(self.shown_by)


def line_safety(protocol: Protocol, transfer: Safety, *, max_states: int) -> LineSafety:
    """Whether *protocol* is shown safe on one line, given its safety verdict
    under LoST, *transfer* (:func:`flint.verifier.search.verdicts`), each query about
    the exposed pairs trying at most *max_states* candidate supports.

    A bounded verdict under LoST shows nothing by transfer: it never means
    safe.  Mutual visibility can still show the protocol safe, with no bound.
    """
    exposed = exposed_pairs(protocol)
    searched = exposed_search(protocol, max_states=max_states)
    shown_by = []
    if transfer.verdict is Verdict.SAFE:
        shown_by.append(Check.TRANSFER)
    if not exposed:
        shown_by.append(Check.VISIBILITY)
    if searched.safe:
        shown_by.append(Check.EXPOSED)
    return LineSafety(tuple(shown_by), transfer, exposed, searched)


__all__ = ["Check", "Exposed", "ExposedSearch", "LineSafety", "exposed_pairs", "exposed_search", "line_safety"]
