"""A run of a verifier, and the conflict it ends with.

Both methods that decide the safety verdict under LoST report in these
words: the search (:mod:`flint.verifier.search`) and the constraints
(:mod:`flint.verifier.constraints`).  They are here so that neither imports the
other.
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
