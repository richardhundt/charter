"""Shared run, safety-conflict, and liveness-witness data structures.

Both LoST verification backends—state-space search (:mod:`charter.verifier.search`)
and constraint solving (:mod:`charter.verifier.constraints`)—report counterexamples
using these types, avoiding any circular dependency between them.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from charter.verifier.history import Instance


class Move(StrEnum):
    """Direction of an execution step in a verifier run."""

    SEND = "send"
    RECEIVE = "receive"


@dataclass(frozen=True)
class Step:
    """Single send or receive step in a verifier run.

    Attributes:
        move: Whether the message instance was sent or received.
        message: Protocol message name.
        keys: Key binding carried by the message instance (Specification section 11.4).
    """

    move: Move
    message: str
    keys: Mapping[str, Any]


@dataclass(frozen=True)
class Conflict:
    """Safety violation witness: duplicate parameter production or concurrent key minting.

    For a duplicate non-key production (R-17A-1), ``second`` binds ``parameter``
    under the ``home`` key binding already carried by ``first`` (named
    :data:`~charter.verifier.history.INITIAL` if from initial knowledge), and
    ``run`` terminates with the send of ``second``.

    For two roles minting the same key (R-17A-8, record 0018), ``parameter`` is
    the contested key, ``home`` is the parent key binding taken by ``second``,
    ``first`` is the other role's minting instance, and ``second`` is the
    coinciding candidate of ``sender`` carrying ``first``'s minted key values
    (see :mod:`charter.verifier.search`).

    Attributes:
        parameter: Conflicting non-key parameter or contested minted key.
        home: Key binding defining the parameter's home or parent scope.
        first: Earlier instance (or initial knowledge) holding the binding.
        second: Conflicting send instance or coinciding mint candidate.
        run: Trace of steps ending with the conflicting send.
        sender: Sender of ``second`` for a two-role key-minting conflict;
            ``None`` for a duplicate non-key production.
    """

    parameter: str
    home: Mapping[str, Any]
    first: Instance
    second: Instance
    run: tuple[Step, ...]
    sender: str | None
    """Sender of ``second`` for a dual-minting conflict; ``None`` for duplicate parameter production."""


@dataclass(frozen=True)
class Unbound:
    """Incomplete enactment in a liveness witness (R-9.10-1).

    For a protocol in which no task can ever exist (record 0022), ``enactment``
    is empty and ``parameters`` lists the entry keys.

    Attributes:
        enactment: Key binding of the incomplete enactment.
        parameters: Required parameters missing from ``enactment``.
    """

    enactment: Mapping[str, Any]
    parameters: tuple[str, ...]


@dataclass(frozen=True)
class Witness:
    """Counterexample trace to a state that violates liveness.

    Attributes:
        run: Replayable execution trace reaching the failing state, with
            consistent round names; empty only if no task can exist (record 0022).
        stuck: Whether the target state is stuck (R-9.10-3).
        rounds: Maximum children per parent for each round key in protocol key
            order, present for a proved basis or single-round-key constraint
            verdict; otherwise ``None``.
        unbound: Incomplete enactments present in the failing state.
        unextended: Begun key bindings not extended by any enactment in the state.
    """

    run: tuple[Step, ...]
    """Replayable trace to the failing state; empty only if no task can exist (record 0022)."""
    stuck: bool
    """Whether the failing state is stuck (R-9.10-3)."""
    rounds: tuple[int, ...] | None
    """Per-round-key maximum children under any parent in the failing state, or ``None``."""
    unbound: tuple[Unbound, ...]
    """Incomplete enactments in the failing state."""
    unextended: tuple[Mapping[str, Any], ...]
    """Begun key bindings not extended by any enactment in the failing state."""
