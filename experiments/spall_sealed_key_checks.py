"""Directed key and lookup checks for Spall fdc099a. Run with Spall's Python.

No search: at most six accepted slots per state, with a 12-second alarm.
"""
from copy import deepcopy
import signal

from flint.ail import compile_charter
from flint.engine import Engine
from flint.model.integrity import check_key_integrity


ECHO = """protocol Echo {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; }
  messages { a -> b.Echo { in id; } }
}"""

HOMES = """protocol TwoHomes {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key @external; e: String @external; r: String @key; code: String; }
  messages {
    a -> b.Mint { in id; out r; out code; }
    a -> c.Tell { in id; in r; in code; in e; }
    a -> c.See { in id; in r; }
    c -> b.Use { in code; in id; in r; in e; }
    c -> a.MintPart { in id; out r; in code; in e; }
    c -> b.Rival { in id; out r; out code; }
  }
}"""

TREE = """protocol Tree {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; r: String @key; s: String @key; v: String; }
  messages {
    a -> b.Round { in id; out r; }
    a -> b.Leaf { in id; in r; out s; }
    a -> b.Put { in id; in r; in s; out v; }
  }
}"""

NEVER = """protocol Never {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; p: String; }
  messages {
    a -> b.Use { in id; in p; }
    b -> a.Clear { in id; nil p; }
  }
}"""


def charter(source):
    p, = compile_charter(source).values()
    assert check_key_integrity(p) == []
    return p


def tx(p, name, keys, **out):
    return {"protocol": p.content_hash, "message": name, "keys": keys, "out": out}


def send(p, state, name, keys, **out):
    result = Engine(p).decide(state, tx(p, name, keys, **out))
    assert result["outcome"] == "accepted", result
    assert len(state["slots"]) < 6
    return Engine.apply(state, result)


def minimal_key():
    p = charter(ECHO)
    state = Engine(p).initial_record({"id": "I"})
    candidate = tx(p, "Echo", {"id": "I"})
    assert Engine(p).decide(state, candidate)["outcome"] == "accepted"
    blind = {**state, "seed": {"id": object()}}
    assert Engine(p).decide(blind, candidate) == {
        "outcome": "refused", "reasons": [{"parameter": "id", "reason": "another enactment"}]}
    print("Echo: one seed key, no slots; accepted becomes another enactment.")


def shared_code():
    p = charter(HOMES)
    state = Engine(p).initial_record({"id": "I", "e": "E"})
    root = {"id": "I"}
    first = {"id": "I", "r": "0"}
    second = {"id": "I", "r": "1"}
    state = send(p, state, "Mint", root, r="0", code="same")
    fresh = tx(p, "Mint", root, r="1", code="same")
    assert Engine(p).decide(state, fresh)["outcome"] == "accepted"
    assert Engine(p).decide(state, tx(p, "Mint", root, r="0", code="same"))["outcome"] == "duplicate"
    for r, expected in (("0", "conflict"), ("1", "accepted")):
        answer = Engine(p).decide(state, tx(p, "Rival", root, r=r, code="same"))
        assert answer["outcome"] == expected
        if expected == "conflict":
            assert [collision["parameter"] for collision in answer["collisions"]] == ["code", "r"]
    state = send(p, state, "Mint", root, r="1", code="same")
    state = send(p, state, "Tell", first)
    state = send(p, state, "See", second)
    sealed = deepcopy(state)
    token = object()  # unlike every String value; these calls never compare it with itself
    sealed["slots"][1]["out"]["code"] = token
    for line in (state, sealed):
        assert Engine(p).decide(line, tx(p, "Use", first))["in"] == {"code": "same", "e": "E"}
        assert Engine(p).decide(line, tx(p, "Use", second)) == {
            "outcome": "refused", "reasons": [{"parameter": "code", "reason": "unknown"}]}
        assert Engine(p).decide(line, tx(p, "MintPart", root, r="0"))["reasons"] == [
            {"parameter": "r", "reason": "already known"}]
        assert Engine(p).decide(line, tx(p, "MintPart", root, r="1"))["reasons"] == [
            {"parameter": "code", "reason": "unknown"}, {"parameter": "r", "reason": "already known"}]
        assert Engine(p).decide(line, tx(p, "MintPart", root, r="2"))["reasons"] == [
            {"parameter": "code", "reason": "unknown"}]
        templates = Engine(p).enabled(line, "c")
        assert [t["keys"] for t in templates if t["message"] == "Use"] == [first]
        assert all(t["message"] != "MintPart" for t in templates)
    print("TwoHomes: equal payloads at two homes; duplicate, agreeing row, collision and symbolic mint depend on r.")


def completion():
    p = charter(TREE)
    state = Engine(p).initial_record({"id": "I"})
    root = {"id": "I"}
    for r in ("0", "1"):
        state = send(p, state, "Round", root, r=r)
    for r in ("1", "0"):
        state = send(p, state, "Leaf", {"id": "I", "r": r}, s=r)
        assert not Engine(p).done(state)  # extending a begun binding leaves the required v to supply
        state = send(p, state, "Put", {"id": "I", "r": r, "s": r}, v="same")
        assert Engine(p).done(state) == (r == "0")
    print("Tree: one unextended round, then a full binding with no v, each keeps done false.")


def missing_producer():
    # Changed in this copy, twice.  As the proof reader wrote it, this compiled Never and
    # asserted that decide and enabled raise KeyError('p'), the defect it reports at fdc099a.
    # On 2026-11-25 the engine was fixed and the check asserted a refusal with p unknown.
    # On 2026-11-26 Richard decided that a parameter no message adorns out is refused when
    # the protocol is made (BSPL section 3.3), so Never no longer compiles, and the check
    # asserts that.
    try:
        charter(NEVER)
    except Exception as refusal:
        assert "binding 'p' is not @external and no message binds it out" in str(refusal)
    else:
        raise AssertionError("Never compiled")
    print("Never: a public input that no message produces is refused when the protocol is made.")


if __name__ == "__main__":
    signal.alarm(12)
    minimal_key()
    shared_code()
    completion()
    missing_producer()
