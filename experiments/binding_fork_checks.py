"""Strict key scopes and immediate replay of rooted fork lines.

Run with _venv/bin/python -B experiments/binding_fork_checks.py.
"""

import signal

if __name__ == "__main__":
    signal.alarm(25)

from flint.ail import Charters
from flint.model.integrity import KeyIntegrity
from flint.verifier.history import Block, Blocker, Instance, blockers, is_enabled
from flint.model.models import Adornment
from flint.model.protocol import Protocol
from flint.verifier.search import verdicts

from fork_line_certificate import CAP, uncertified, walk
from fork_order_checks import ACK, CYCLE, LEARNED, SIBLING, STOP, fork_prefix, view
from fork_union_witness import CONFLICT, union


KEY_RELAY = """protocol KeyRelay {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; r: String @key; }
  messages {
    a -> b.Open  { out id; }
    a -> b.Round { in id; out r; }
    a -> c.Tell  { in id; in r; }
    c -> a.Use   { in id; }
  }
}"""

LOCAL_NIL = """protocol LocalNil {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; r: String @key; lock: String @nilable; }
  messages {
    a -> b.Open { out id; }
    a -> b.Round { in id; out r; nil lock; }
    a -> b.Set { in id; in r; out lock; }
    b -> a.Try { in id; in r; nil lock; }
  }
}"""


def violations(protocol: Protocol) -> set[tuple[str, str]]:
    """All SK-ext failures for protocols that already satisfy key integrity."""
    keys = {p.name for p in protocol.key_parameters()}
    external = {p.name for p in protocol.parameters if p.external}
    bad = set()
    for m in protocol.messages:
        names = {mp.name for mp in m.parameters}
        for p in names - keys - external:
            if names & keys != frozenset(KeyIntegrity(protocol).place(p)):
                bad.add((m.name, p))
    return bad


def main():
    for source, breach in ((STOP, ("Counter", "stop")), (LEARNED, ("Tell", "p")),
                           (ACK, ("Ack", "p")), (CYCLE, ("X", "g")),
                           (SIBLING, ("Guess", "p")), (CONFLICT, ("B", "p"))):
        protocol, = Charters().compile(source).values()
        bad = violations(protocol)
        assert breach in bad
        assert uncertified(protocol)
        print(protocol.name, sorted(bad))

    for source in (KEY_RELAY, LOCAL_NIL):
        protocol, = Charters().compile(source).values()
        assert not violations(protocol) and not uncertified(protocol)
        safe, _ = verdicts(protocol, max_states=CAP)
        assert safe.verdict == "safe"
        for palette in (1, 2):
            states, finished, diverged = walk(protocol, palette)
            assert not diverged and finished
            print(protocol.name, palette, states, "fork states; every send replayed, every union succeeded")

    protocol, = Charters().compile(KEY_RELAY).values()
    root = (("id", "I"),)
    child = (*root, ("r", "R"))
    open_id, minted, tell = [Instance(name, dict(ks))
                             for name, ks in (("Open", root), ("Round", child), ("Tell", child))]
    lines = fork_prefix(protocol, (open_id, minted, tell))
    use = Instance("Use", dict(root))
    assert blockers(protocol, view(protocol, lines[root], "c"), use) == [Blocker("id", Block.UNSATISFIED_INPUT)]
    assert is_enabled(protocol, view(protocol, lines[child], "c"), use)
    joined = union(protocol, lines[root], lines[child])
    assert is_enabled(protocol, view(protocol, joined, "c"), use)
    print("KeyRelay: c learns id on the child. Use is disabled on the root until Join.")


if __name__ == "__main__":
    main()
