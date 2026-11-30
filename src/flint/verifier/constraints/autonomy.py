"""Whether the rounds of a protocol can change what its task may send
(record 0021; the proofs' "When universal liveness reduces to one round" and
"Implemented autonomy certificate and one-round verdict grounds", "What the
certificate tests"), and, for a chain of keys, whether the proper descendants
of a position can change what may be sent at it (record 0024; part 2,
section 2.5 of ``docs/theory/key_shapes_proofs.md``, "Autonomy and one child
at every level").

Section names are those of ``docs/theory/verifying_by_constraints_proofs.md``
("the proofs").  The Rust plane has the same module
(``flint_wire::constraints::autonomy``).

The check is read from a covered protocol with a round key, before anything
is searched, and certifies, by an overestimate, that no round can change
whether a message of the task (one that does not carry the round key) is
enabled; or it names a message and a parameter for which it cannot tell.
Where it certifies, completion on one record is decided from one round
(:mod:`flint.verifier.completion`, the way ``one round``).

**What it tests**, on the machine of one round, whose round slots stand for
the same slots of every round (the union of all copies; the order within a
round, its ``nil`` and ``out`` tests and its one start are not kept).  For
each message of the task that mints no key and is not impossible (only the
entry mints the task key, and a second task is another task), and each
parameter ``p`` it carries that the initial knowledge does not, of which its
sender ``X`` can receive a value in a round message (as an ``in``: a round
cannot bind a value of the task, record 0013): a round can change its guard
only if a receipt of ``p`` at ``X`` in a round can come before any
observation of ``p`` at ``X`` in the task.  So, with the message's own send
and receipt left out, and left out too every observation of ``p`` at ``X`` in
the task, and the message's forbidden observations (any for an ``in``
``p``: the round enables it; those of the task for an ``out`` or ``nil``
``p``: the round disables it), the positive closure
(:func:`.safety.closure`) is taken.  When it holds such a receipt and a
teacher for every input of the message (any for an ``in`` ``p``, of the task
for an ``out`` or ``nil`` one), the check cannot tell, and names the message
and ``p``.  Messages in the protocol's order, parameters in the message's.

**A chain** (:func:`certificate`; issue 114, step 4; section 2.5, "Autonomy
and one child at every level": "The two possible changes", "Top-down test and
proof", "Mints and values").  The same test, read at positions and made
top-down, on the machine of one child of each parent (one *path*).  A *level* is a depth that has a level below it: the task, then each
round key but the last.  At level ``d`` the *path* is every slot at depth
``d`` or above and the *descendants* every slot below: a message at depth
``d`` takes the task's part above, the slots below it the rounds'.  The
slots below stand for every copy below the position, folded for the
positive closure; the message's own send and receipt are left out first, and
there is no other copy at its level to fold, since a counterexample projects
onto the path to its position with the whole tree below kept, every level
above being certified.  The distinguishing observation is a receipt at the
sender, however many levels down.  A level is tested only when every level
above it is certified: the certificate is the number of levels certified
from the top and, at the first that is not, the message and parameter named.
With one round key there is one level, the task, and the test is the one
above, message for message and parameter for parameter
(:func:`disturbance`).  Messages that mint a child are not tested, nor the
values of outside sends: a fresh mint sees only the path through its parent,
and a non-key has one value at its home before a conflict.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from flint.model.protocol import Protocol
from flint.verifier.constraints.machine import Machine
from flint.verifier.constraints.safety import closure


@dataclass(frozen=True)
class Disturbance:
    """A message of the task whose guard a round might change: its sender
    might first learn *parameter* from a round message."""

    message: str
    parameter: str


@dataclass(frozen=True)
class Certificate:
    """How many levels of a chain the test certifies from the top, and where
    it stops (the module's doc)."""

    levels: int
    """The levels tested: the task and each round key but the last."""
    certified: int
    """The levels certified from the top: :attr:`levels` when every one is."""
    disturbance: Disturbance | None
    """The message at the first level not certified and the parameter its
    sender might first learn from below, none when every level is."""


def disturbance(protocol: Protocol, inner: str) -> Disturbance | None:
    """Where a round of *inner* might change what the task of *protocol* may
    send, or none when the check certifies that no round can (the module's
    doc): the :func:`certificate` of the chain of one round key."""
    return certificate(protocol, (inner,)).disturbance


def certificate(protocol: Protocol, chain: Sequence[str]) -> Certificate:
    """The certificate of *protocol* whose round keys are *chain*, the first
    under the task, each under the one before (the module's doc)."""
    inner, *below = chain
    machine = Machine(protocol, inner, 1, tuple((k, 1) for k in below))
    for depth in range(len(chain)):
        found = _level(machine, depth)
        if found is not None:
            return Certificate(len(chain), depth, found)
    return Certificate(len(chain), len(chain), None)


def _level(machine: Machine, depth: int) -> Disturbance | None:
    """Where the slots below *depth* might change what a message at *depth*
    may send, or none (the module's doc)."""
    path = [len(s.position) <= depth for s in machine.slots]
    every = (1 << (2 * len(machine.slots))) - 1
    of_path = sum(3 << (2 * i) for i, on in enumerate(path) if on)
    seen: dict[tuple[str, str], int] = {}
    """The observations of a value by a role on the path."""
    received: dict[tuple[str, str], int] = {}
    """The receipts of a value by a role in a message below."""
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
