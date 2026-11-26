"""A run of a verifier, the conflict it ends with, and the state that fails
liveness.

Both methods that decide the verdicts under LoST report in these words: the
search (:mod:`flint.verifier.search`) and the constraints
(:mod:`flint.verifier.constraints`).  They are here so that neither imports the
other.  The Rust plane has the same module (``flint_wire::runs``).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from flint.verifier.history import Instance


class Move(StrEnum):
    """The two kinds of step."""

    SEND = "send"
    RECEIVE = "receive"


@dataclass(frozen=True)
class Step:
    """One step of a run: a send or a receipt, of an instance of *message*
    whose key binding (section 11.4) is *keys*."""

    move: Move
    message: str
    keys: Mapping[str, Any]


@dataclass(frozen=True)
class Conflict:
    """The send of a second value (R-17A-1): *second* binds *parameter* under
    the binding *home* of its home, which *first* already carries.  *run*
    ends with the send of *second*.  *first* is named
    :data:`~flint.verifier.history.INITIAL` when it is the initial knowledge.

    Or two roles that mint one key (R-17A-8, record 0018): *parameter* is
    the key, *home* the binding of the keys the second's message takes,
    *first* the other role's instance, and *second* the candidate of
    *sender* with the first's values of the keys it mints (the doc of
    :mod:`flint.verifier.search`)."""

    parameter: str
    home: Mapping[str, Any]
    first: Instance
    second: Instance
    run: tuple[Step, ...]
    sender: str | None
    """For two roles that mint one key, the role that sends *second*; none
    for the send of a second value of a parameter."""


@dataclass(frozen=True)
class Unbound:
    """An enactment of a witness's state that is not complete, and the
    required parameters not bound in it (R-9.10-1).  For a protocol in which
    no task can exist (record 0022), the empty binding and the entry keys."""

    enactment: Mapping[str, Any]
    parameters: tuple[str, ...]


@dataclass(frozen=True)
class Witness:
    """A state that fails liveness, and the run that reaches it."""

    run: tuple[Step, ...]
    """One real run to the state, each round named as in a conflict's run;
    empty only for a protocol in which no task can exist (record 0022)."""
    stuck: bool
    """The state is stuck (R-9.10-3)."""
    rounds: tuple[int, ...] | None
    """For each round key of the protocol, in its order of keys, the most
    children any parent has of it in the state: the state's rounds, for a
    proved basis or one round key of the constraints; none otherwise."""
    unbound: tuple[Unbound, ...]
    """Each enactment of the state that is not complete."""
    unextended: tuple[Mapping[str, Any], ...]
    """Each key binding begun in the state that no enactment extends."""
