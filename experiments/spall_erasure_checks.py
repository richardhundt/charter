"""Bounded erasure and value-domain checks. Run with Spall's Python at fdc099a."""

import signal
from itertools import combinations
from types import MappingProxyType

from flint.ail import compile_charter
from flint.engine import apply, decide, done, enabled, initial_record
from flint.model.integrity import check_key_integrity
from flint.model.values import same_value


# A Mapping for Spall's equality, with a member name outside the JSON
# grammar. It is neither a dict nor a possible wire value. No engine patch.
SEALED = MappingProxyType({None: None})
MAX_STATES = 100


def charter(source):
    (protocol,) = compile_charter(source).values()
    assert not check_key_integrity(protocol)
    return protocol


def tx(protocol, message, *, keys=None, **out):
    return {"protocol": protocol.content_hash, "message": message, "keys": keys or {}, "out": out}


def accepted(p, state, transaction):
    result = decide(p, state, transaction)
    assert result["outcome"] == "accepted", result
    assert len(state["slots"]) < 5
    return apply(state, result)


def mask(state, addresses, token=SEALED):
    # Slot indices name the stored cells in this fixed finite history.
    seed = {k: token if (-1, k) in addresses else v for k, v in state["seed"].items()}
    slots = [{**s, "out": {p: token if (i, p) in addresses else v for p, v in s["out"].items()}}
             for i, s in enumerate(state["slots"])]
    return {**state, "seed": seed, "slots": slots}


ERASURE = """protocol Erasure {
 roles { a: Agent; b: Agent; c: Agent; }
 bindings { id: String @key @external; session: String @external; r: String @key;
            p: String?; z: String; v: String; }
 messages {
   a -> b.Make { in id; in session; out r; out p; nil z; }
   b -> a.Close { in id; in r; out z; }
   b -> c.Use { in id; in r; in p; in session; out v; }
   b -> c.Blind { in id; in r; nil p; }
   c -> a.Echo { in id; }
 }
}"""


def erasure():
    p = charter(ERASURE)
    start = initial_record(p, {"id": "I", "session": "S"})
    make = tx(p, "Make", keys={"id": "I"}, r="R", p=None)
    changed = tx(p, "Make", keys={"id": "I"}, r="R", p="changed")
    keys = {"id": "I", "r": "R"}
    close = tx(p, "Close", keys=keys, z="Z")
    echo = tx(p, "Echo", keys={"id": "I"})
    state = accepted(p, accepted(p, accepted(p, start, make), close), echo)
    use = tx(p, "Use", keys=keys, v="V")
    blind = tx(p, "Blind", keys=keys)
    wrong_key = tx(p, "Make", keys={"id": "other"}, r="R", p=None)
    malformed = tx(p, "Use", keys=keys, v=123)
    events = (make, changed, close, echo, use, blind, wrong_key, malformed)
    cells = [(-1, "session"), (0, "p"), (1, "z")]
    after = accepted(p, state, use)
    assert not done(p, state) and done(p, after)
    count = 0
    for n in range(len(cells) + 1):
        for cut in combinations(cells, n):
            count += 1
            assert count <= MAX_STATES
            hidden = mask(state, cut)
            assert done(p, state) == done(p, hidden)
            assert done(p, after) == done(p, mask(after, cut))
            for event in events:
                clear = decide(p, state, event)
                observed = decide(p, hidden, event)
                if event is make and (0, "p") in cut:
                    assert clear["outcome"] == "duplicate"
                    assert observed == decide(p, state, changed) == {
                        "outcome": "refused", "reasons": [
                            {"parameter": "p", "reason": "already known"},
                            {"parameter": "r", "reason": "already known"},
                            {"parameter": "z", "reason": "must be unknown"}]}
                elif event is close and (1, "z") in cut:
                    assert clear["outcome"] == "duplicate" and observed == {
                        "outcome": "refused", "reasons": [{"parameter": "z", "reason": "already known"}]}
                elif event is use:
                    assert clear["outcome"] == observed["outcome"] == "accepted"
                    assert observed["message"] == {**clear["message"], "in": {
                        "p": SEALED if (0, "p") in cut else None,
                        "session": SEALED if (-1, "session") in cut else "S"}}
                else:
                    assert observed == clear, (cut, event)
            clear_list, blind_list = enabled(p, state, "b"), enabled(p, hidden, "b")
            assert [t["message"] for t in clear_list] == ["Use"]
            assert blind_list == [{**clear_list[0], "in": decide(p, hidden, use)["message"]["in"]}]
            assert decide(p, hidden, blind)["reasons"] == [{"parameter": "p", "reason": "must be unknown"}]
    print(f"Erasure: {count} masks x {len(events)} transactions, template order, done false and true; "
          "null, erased, missing and nil distinguish presence")


SINGLE = """protocol Singleton {
 roles { a: Agent; b: Agent; } bindings { id: String @key @external; p: "only"; }
 messages { a -> b.M { in id; out p; } }
}"""
TOKEN = """protocol JsonToken {
 roles { a: Agent; b: Agent; } bindings { id: String @key @external; p: JSON; }
 messages { a -> b.M { in id; out p; } b -> a.Read { in id; in p; } }
}"""


def representations():
    p = charter(SINGLE)
    start = initial_record(p, {"id": "I"})
    event = tx(p, "M", keys={"id": "I"}, p="only")
    state = accepted(p, start, event)
    assert decide(p, state, event)["outcome"] == "duplicate"
    hidden = mask(state, {(0, "p")})
    assert decide(p, hidden, event) == {"outcome": "refused", "reasons": [
        {"parameter": "p", "reason": "already known"}]}
    assert decide(p, state, tx(p, "M", keys={"id": "I"}, p="different"))["outcome"] == "malformed"
    print("Singleton: refused after erasure, yet every different supplied output is malformed")

    p = charter(TOKEN)
    start = initial_record(p, {"id": "I"})
    make = tx(p, "M", keys={"id": "I"}, p={"clear": 7})
    state = accepted(p, start, make)
    cut = {(0, "p")}
    read = tx(p, "Read", keys={"id": "I"})
    assert same_value(SEALED, SEALED)
    assert not any(same_value(SEALED, v) for v in (True, None, 1, "null", [], {}, {"sealed": 1}))
    assert decide(p, mask(state, cut), read)["message"]["in"]["p"] is SEALED
    assert decide(p, state, tx(p, "M", keys={"id": "I"}, p=SEALED))["outcome"] == "malformed"
    try:
        decide(p, mask(state, cut, object()), read)
    except TypeError as error:
        assert "not both JSON values" in str(error)
    else:
        raise AssertionError("fresh object unexpectedly compared as a JSON value")
    guess = tx(p, "M", keys={"id": "I"}, p={"sealed": 1})
    assert decide(p, state, guess)["outcome"] == "refused"
    assert decide(p, mask(state, cut, {"sealed": 1}), guess)["outcome"] == "duplicate"
    print("JsonToken: real non-JSON reflexive marker works in memory; object() raises; "
          "the corpus's JSON marker lets a guessed output be a false duplicate")


DOUBLE = """protocol DoubleRead {
 roles { a: Agent; b: Agent; c: Agent; d: Agent; }
 bindings { id: String @key @external; p: String; }
 messages { a -> b.X { in id; out p; } c -> d.Y { in id; out p; }
            d -> a.Use { in id; in p; } }
}"""


def integrity_only():
    p = charter(DOUBLE)
    initial = initial_record(p, {"id": "I"})
    x = tx(p, "X", keys={"id": "I"}, p="first")
    y = tx(p, "Y", keys={"id": "I"}, p="second")
    use = tx(p, "Use", keys={"id": "I"})
    first, second = accepted(p, initial, x), accepted(p, initial, y)
    assert decide(p, first, y)["outcome"] == "conflict"
    assert decide(p, mask(first, {(0, "p")}), y) == decide(p, first, y)
    # Deliberately outside the reachable-state premise. The second slot
    # could NOT be appended to the first by decide.
    forged = {**first, "slots": [*first["slots"], *second["slots"]]}
    assert decide(p, forged, use) == {"outcome": "refused", "reasons": [
        {"parameter": "p", "reason": "unknown"}]}
    hidden = mask(forged, {(0, "p"), (1, "p")})
    assert decide(p, hidden, use)["outcome"] == "accepted"
    assert enabled(p, forged, "d") == [] and len(enabled(p, hidden, "d")) == 1
    print("DoubleRead: legal second attempt is conflict on either state; forged double "
          "breaks erasure (refused -> accepted, template added)")


if __name__ == "__main__":
    signal.alarm(10)
    erasure()
    representations()
    integrity_only()
