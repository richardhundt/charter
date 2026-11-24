"""Safety on one line: the property, and the checks that show it.

**The property.**  A protocol is *safe on one line* when no run of it on one
line holds a second production: two distinct instances that both produce the
same non-key parameter at the same binding of its home, or that both mint
the same key and agree on every key both carry.  A run on one line appends
an instance when it is enabled in its sender's view of the whole line so
far.  That is the one meaning of "safe" here.

**The checks.**  A check is a proved sufficient condition for the property.
Two are implemented:

* :attr:`Check.TRANSFER`.  The protocol is safe under LoST's role histories
  (the verdict of :func:`spall.search.verdicts`).  Every run on one line is
  a run under role histories, so safety transfers
  (``docs/theory/forked_line_proofs.md``).
* :attr:`Check.VISIBILITY`.  Key integrity holds, and every two messages
  that produce the same parameter have the same sender or run in opposite
  directions between the same two roles.  The earlier producer is then in
  the later sender's view and blocks it
  (``docs/theory/one_line_safety_proofs.md``, section 1).

Both proofs are hand proofs by one reader and are not mechanically checked.
Both suppose what the engine supplies: concrete instances, one seed known to
every role, and a repeated identical instance treated as a stutter.

Neither check is necessary.  ``TokenChoice`` is safe under LoST and fails
mutual visibility; ``MixedPairs`` has no second production on the lines
walked in the tests and is shown by neither check.  A protocol that no implemented check shows safe is *not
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

from .integrity import check_key_integrity
from .models import Designation, MessageDefinition, Protocol
from .search import Safety, Verdict


class Check(StrEnum):
    """A proved sufficient condition for safety on one line."""

    TRANSFER = "transfer"
    """Safe under LoST's role histories."""
    VISIBILITY = "mutual visibility"
    """Key integrity, and no exposed pair of producers."""


@dataclass(frozen=True)
class Exposed:
    """Two messages that produce *parameter* and are not mutually visible:
    neither the same sender, nor opposite directions between the same two
    roles.  *first* and *second* are in the order of their names."""

    first: str
    second: str
    parameter: str


def _produced(message: MessageDefinition) -> set[str]:
    return {p.name for p in message.parameters if p.is_ is Designation.OUT}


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
    return tuple(sorted(found, key=lambda e: (e.first, e.second, e.parameter)))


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
    key_integrity: bool
    """Whether key integrity holds, which the visibility check needs."""

    @property
    def shown(self) -> bool:
        """Whether some check shows the protocol safe on one line."""
        return bool(self.shown_by)


def line_safety(protocol: Protocol, transfer: Safety) -> LineSafety:
    """Whether *protocol* is shown safe on one line, given its safety verdict
    under LoST, *transfer* (:func:`spall.search.verdicts`).

    A bounded verdict under LoST shows nothing by transfer: it never means
    safe.  Mutual visibility can still show the protocol safe, with no bound.
    """
    exposed = exposed_pairs(protocol)
    key_integrity = not check_key_integrity(protocol)
    shown_by = []
    if transfer.verdict is Verdict.SAFE:
        shown_by.append(Check.TRANSFER)
    if key_integrity and not exposed:
        shown_by.append(Check.VISIBILITY)
    return LineSafety(tuple(shown_by), transfer, exposed, key_integrity)


__all__ = ["Check", "Exposed", "LineSafety", "exposed_pairs", "line_safety"]
