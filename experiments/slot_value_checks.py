"""Directed slot-reconstruction checks for equality, nullable values and representation."""

import signal

from flint.ail import Charters
from flint.verifier.history import History, Instance, blockers, insert, is_enabled, known_for
from flint.model.identity import canonical_json
from flint.model.integrity import KeyIntegrity
from flint.model.check import type_problem
from flint.model.normal_form import normalize_value


def accepts(value, t):
    """Whether *value* is a value of the declared type *t*."""
    return type_problem(value, t, []) is None


EXTERNAL_JSON = """protocol JsonRead {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; p: JSON @external; }
  messages { a -> b.Read { in id; in p; } }
}"""


def round_reader(type_name):
    source = """protocol RoundRead {
      roles { a: Agent; b: Agent; }
      bindings { id: String @key @external; r: String @key; p: TYPE; }
      messages {
        a -> b.Give { in id; out p; }
        b -> a.Take { in id; in p; out r; }
      }
    }""".replace("TYPE", type_name)
    protocol, = Charters().compile(source).values()
    assert not KeyIntegrity(protocol).violations
    assert frozenset(KeyIntegrity(protocol).place("p")) == {"id"}
    return protocol


def received_give(protocol, payload):
    seed = History(initial={"id": "I"})
    give = Instance("Give", {"id": "I", "p": payload})
    assert is_enabled(protocol, seed, give)
    # Both roles start with the same seed and receive exactly this row in S.
    return insert(protocol, seed, give)


def take(payload):
    return Instance("Take", {"id": "I", "r": "R", "p": payload})


def different_strings(type_name, first, second, canonical):
    protocol = round_reader(type_name)
    ptype = protocol.parameter("p").type
    assert accepts(first, ptype) and accepts(second, ptype)
    history = received_give(protocol, first)
    assert not is_enabled(protocol, history, take(second))
    assert is_enabled(protocol, history, take(first))
    assert normalize_value(first, ptype) == normalize_value(second, ptype) == canonical
    history = received_give(protocol, normalize_value(first, ptype))
    candidate = take(normalize_value(second, ptype))
    assert is_enabled(protocol, history, candidate)
    assert insert(protocol, history, candidate).instances[-1].values["p"] == canonical
    print(type_name, "raw unequal strings blocked; typed ingress normalized both to", canonical)


def present_null():
    protocol = round_reader("String?")
    assert accepts(None, protocol.parameter("p").type)
    candidate = take(None)
    assert not is_enabled(protocol, History(initial={"id": "I"}), candidate)
    history = received_give(protocol, None)
    address = "p", ("I",)
    values = {address: history.instances[0].values["p"]}
    assert address in values and values[address] is None
    assert known_for(protocol, history, candidate, "p")
    assert is_enabled(protocol, history, candidate)
    assert not is_enabled(protocol, history, take(""))
    after = insert(protocol, history, candidate)
    assert "p" in after.instances[-1].values and after.instances[-1].values["p"] is None
    print("String?: absent input disables; produced null is present and suffices at the deeper slot")


def equal_in_python():
    # Changed here on 2026-11-25.  On the platform the rules compare with Python's
    # equality: the two candidates below are equal there, both are enabled,
    # and they give one state while differing as canonical JSON.  That is the
    # proof reader's witness, and the original script asserts it.  Here
    # equality of values is defined (flint.model.values): true is not 1, the two
    # are different instances, and the one that does not match the seed is
    # blocked.
    protocol, = Charters().compile(EXTERNAL_JSON).values()
    assert not KeyIntegrity(protocol).violations
    ptype = protocol.parameter("p").type
    for original, copied in ((True, 1), ({"v": [True]}, {"v": [1]})):
        assert accepts(original, ptype) and accepts(copied, ptype)
        seed = {"id": "I", "p": normalize_value(original, ptype)}
        history = History(initial=seed)
        from_seed = Instance("Read", dict(seed))
        from_caller = Instance("Read", {**seed, "p": normalize_value(copied, ptype)})
        assert from_seed != from_caller
        assert canonical_json(from_seed.values) != canonical_json(from_caller.values)
        assert not blockers(protocol, history, from_seed)
        assert "p" in [x.parameter for x in blockers(protocol, history, from_caller)]
        after = insert(protocol, history, from_seed)
        assert after.instances == (from_seed,) and insert(protocol, after, from_seed) is after
        assert is_enabled(protocol, after, from_seed)  # no outputs to block a repeat
        print("JSON input from seed", canonical_json(seed["p"]), "and candidate",
              canonical_json(from_caller.values["p"]), "are two values here: the candidate is blocked on p")


if __name__ == "__main__":
    signal.alarm(15)
    # Five directed cases in total. No trajectory exceeds two inserted rows.
    present_null()
    different_strings("Decimal", "1.0", "1.00", "1")
    different_strings("DateTime", "2026-11-25T10:30:00+01:00", "2026-11-25T09:30:00Z",
                      "2026-11-25T09:30:00.000000Z")
    equal_in_python()
