"""Static autonomy certification for single-round-key protocols and key chains.

Determines whether nested rounds can alter task-level message enabling (record
0021; ``docs/theory/verifying_by_constraints_proofs.md``: "When universal
liveness reduces to one round", "Implemented autonomy certificate and one-round
verdict grounds", and "What the certificate tests"), and more generally for a
key chain whether proper descendants of a position can alter enabling at that
position (record 0024; ``docs/theory/key_shapes_proofs.md``, part 2, section
2.5, "Autonomy and one child at every level").

Single-round-key check (:func:`disturbance`):
    Run statically on a safe, covered protocol before liveness search. Either
    certifies via sound over-approximation that no round can affect enabling of
    any task-level message (allowing liveness to be decided on a single round
    via :func:`.sets.one_round`), or returns the first ``(message, parameter)``
    disturbance witness where the check cannot rule out interference.

    Evaluated on the one-round machine whose round slots abstract the union of
    all round copies (ignoring intra-round ordering, round ``nil``/``out``
    constraints, and single-start exclusivity). For each non-impossible,
    non-minting task message and each non-``@external`` parameter ``p`` it
    carries that its sender ``X`` can receive as an ``in`` parameter in a round
    message (rounds cannot bind task-level parameters, record 0013), a round
    can alter the message's guard only if ``X`` can receive ``p`` in a round
    before observing ``p`` at the task level. Removing the message's own send
    and receipt, all task-level observations of ``p`` at ``X``, and the
    message's forbidden observations (all observations for ``in`` ``p``, task
    observations for ``out``/``nil`` ``p``), the check computes the positive
    closure (:func:`.safety.closure`). If that closure contains such a receipt
    and a teacher for every input of the message (any teacher for ``in`` ``p``;
    task-level teachers for ``out``/``nil`` ``p``), the check reports a
    :class:`Disturbance`. Messages are inspected in protocol order and
    parameters in message order.

Chain check (:func:`certificate`; issue 114, step 4; section 2.5, "The two
possible changes", "Top-down test and proof", "Mints and values"):
    Generalizes the test top-down on the single-path machine (one child per
    parent at each level). Each *level* ``d`` has a child level below it (the
    task, then every round key except the last); slots at depth ``<= d`` form
    the *path* and slots at depth ``> d`` form folded *descendants*. Because
    higher levels are already certified, any counterexample projects onto the
    path plus the subtree below it, and the distinguishing receipt at the
    sender may occur at any deeper level. Testing stops at the first uncertified
    level. Child-minting messages and outside send values are excluded: fresh
    mints depend only on the ancestor path, and non-keys have unique values at
    their home prior to any conflict. For a single round key, :func:`disturbance`
    is identical to ``certificate(protocol, (inner,)).disturbance``.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from charter.model.protocol import Protocol
from charter.verifier.constraints.machine import Machine
from charter.verifier.constraints.safety import closure


@dataclass(frozen=True)
class Disturbance:
    """Potential descendant-to-parent guard interference witness.

    Attributes:
        message: Parent-level message whose enabling guard might be altered.
        parameter: Parameter the sender might first learn via a descendant receipt.
    """

    message: str
    parameter: str


@dataclass(frozen=True)
class Certificate:
    """Result of top-down autonomy certification along a key chain.

    Attributes:
        levels: Total number of parent levels tested (task plus all chain keys
            except the deepest).
        certified: Number of contiguous levels certified from the top (equals
            ``levels`` iff every level is certified).
        disturbance: First uncertified ``(message, parameter)`` witness, or
            ``None`` if all levels are certified.
    """

    levels: int
    """Total number of parent levels tested."""
    certified: int
    """Count of contiguous certified levels starting from the task."""
    disturbance: Disturbance | None
    """Disturbance at the first uncertified level, or ``None`` if fully certified."""


def disturbance(protocol: Protocol, inner: str) -> Disturbance | None:
    """Return a task-level :class:`Disturbance` if rounds of ``inner`` might alter task enabling, else ``None``."""
    return certificate(protocol, (inner,)).disturbance


def certificate(protocol: Protocol, chain: Sequence[str]) -> Certificate:
    """Run top-down autonomy certification on a protocol's key chain.

    Args:
        protocol: Safe, covered protocol whose round keys form ``chain``.
        chain: Round keys ordered from shallowest (directly under the task) to deepest.

    Returns:
        A :class:`Certificate` giving how many top levels are certified and any
        first blocking :class:`Disturbance`.
    """
    inner, *below = chain
    machine = Machine(protocol, inner, 1, tuple((k, 1) for k in below))
    for depth in range(len(chain)):
        found = _level(machine, depth)
        if found is not None:
            return Certificate(len(chain), depth, found)
    return Certificate(len(chain), len(chain), None)


def _level(machine: Machine, depth: int) -> Disturbance | None:
    """Test whether descendant slots below ``depth`` can alter enabling of any message at ``depth``."""
    path = [len(s.position) <= depth for s in machine.slots]
    every = (1 << (2 * len(machine.slots))) - 1
    of_path = sum(3 << (2 * i) for i, on in enumerate(path) if on)
    seen: dict[tuple[str, str], int] = {}
    """Bitmask of path-level observations per ``(role, parameter)``."""
    received: dict[tuple[str, str], int] = {}
    """Bitmask of descendant-level receipts per ``(role, parameter)``."""
    for j, slot in enumerate(machine.slots):
        m = slot.message
        if path[j]:
            for p in slot.ins | slot.outs:
                seen[(m.sender, p)] = seen.get((m.sender, p), 0) | 1 << (2 * j)
                seen[(m.receiver, p)] = seen.get((m.receiver, p), 0) | 1 << (2 * j + 1)
        else:
            for p in slot.ins:
                received[(m.receiver, p)] = received.get((m.receiver, p), 0) | 1 << (2 * j + 1)
    for i, slot in enumerate(machine.slots):
        if len(slot.position) != depth or slot.outs & machine.keys or machine.impossible >> i & 1:
            continue
        x = slot.message.sender
        for mp in slot.message.parameters:
            p = mp.name
            receipts = received.get((x, p), 0)
            if p in machine.initial or not receipts:
                continue
            teachers = every if p in slot.ins else of_path
            blocked = seen.get((x, p), 0) | machine.forbid[i] & teachers
            reached = closure(machine, every & ~(3 << (2 * i)) & ~blocked)
            if reached & receipts and all(t & reached & teachers for t in machine.need[i]):
                return Disturbance(slot.message.name, p)
    return None
