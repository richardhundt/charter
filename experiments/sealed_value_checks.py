"""What the engine needs in the clear: the claim behind capsules, run.

Written on 2026-11-25 by Claude, not the proof reader's.  The claim, argued
from reading the engine and not proved (``docs/theory/
sealed-values-proof-question.md``): for a step by one role, the engine reads
the keys across the line, whether a value exists, and the values that role
already knows; it never needs a value the role cannot read.

Each charter fixture with key integrity is walked by the engine alone, up to
a cap on lines.  At every line, and for every role, two copies of the state
are made:

* **sealed for all**: every non-key value in the seed and in every slot is
  replaced by an opaque token;
* **sealed for the role**: only the values the role does not know are
  replaced, a role knowing a value when a message it sent or received
  carries it at the same binding of its home, or when it is in the seed.

Then the engine is asked the same questions of the clear state and of each
copy: what the role may send, whether the line is done, and the outcome of
every transaction made from the role's messages over a small palette.

Expected, and asserted:

* sealed for the role, every answer is identical to the clear one, and no
  token ever appears in a message template or an outcome;
* sealed for all, every answer is the same but for the values a message
  reads (tokens in their place), and but for one thing: an exact repeat of a
  message that produces a non-key is ``refused`` where the clear state says
  ``duplicate``, since the repeat can no longer be compared with what was
  produced.  Neither changes the line.  A repeat of a message that produces
  only keys is still ``duplicate``: keys are in the clear.

The walk is made twice: once with each sealed value its own token, and once
with every sealed value the same token, which would let two different sealed
values pass for equal if any rule compared them.

Bounded: at most ``LINES`` lines for each protocol and ``SECONDS`` seconds
for each pass.  Run from the repository root:

    _venv/bin/python -B experiments/sealed_value_checks.py
"""

from __future__ import annotations

import json
import signal
import sys
import time
from itertools import product
from pathlib import Path
from types import MappingProxyType
from typing import Any

from flint.ail import Charters
from flint.engine import Engine
from flint.model.integrity import KeyIntegrity
from flint.model.models import Adornment
from flint.model.protocol import Protocol
from flint.model.normal_form import normalize_value
from flint.verifier.synthetic import synthetic_value

ROOT = Path(__file__).resolve().parents[1]
LINES = 40
SECONDS = 40.0
"""For each of the two passes."""
signal.alarm(2 * int(SECONDS) + 20)   # a hard stop behind the soft ones


def corpus() -> list[tuple[str, Protocol]]:
    found = []
    for path in sorted([*(ROOT / "tests").rglob("*.charter"), *(ROOT / "specs").rglob("*.charter"), *(ROOT / "examples").rglob("*.charter")]):
        for name, protocol in Charters().compile(path.read_text()).items():
            if not KeyIntegrity(protocol).violations:
                found.append((f"{path.relative_to(ROOT)}:{name}", protocol))
    return found


class Shape:
    """What the copies read of a protocol, from its model alone."""

    def __init__(self, protocol: Protocol) -> None:
        self.protocol = protocol
        self.keys = {p.name for p in protocol.parameters if p.key}
        self.types = {p.name: p.type for p in protocol.parameters}
        self.messages = {m.name: m for m in protocol.messages}
        self.carries = {
            m.name: {a.name for a in m.parameters if a.adornment is not Adornment.NIL} for m in protocol.messages
        }
        # The home of a produced non-key: the keys of a message that produces it.
        self.home: dict[str, set[str]] = {}
        for m in protocol.messages:
            for a in m.parameters:
                if a.adornment is Adornment.OUT and a.name not in self.keys:
                    self.home.setdefault(a.name, {b.name for b in m.parameters if b.name in self.keys})

    def knows(self, state: dict[str, Any], role: str, parameter: str, slot: dict[str, Any]) -> bool:
        """Whether *role* knows the value of *parameter* produced in *slot*:
        a message it sent or received carries the parameter at the same
        binding of its home."""
        for other in state["slots"]:
            m = self.messages[other["message"]]
            if role not in (m.sender, m.receiver) or parameter not in self.carries[m.name]:
                continue
            if all(other["keys"].get(k) == slot["keys"][k] for k in self.home[parameter]):
                return True
        return False

    def sealed(self, state: dict[str, Any], role: str | None, one_token: bool) -> dict[str, Any]:
        """*state* with every non-key value replaced by a token: all of them
        when *role* is ``None``, otherwise those *role* does not know.  The
        seed is known to every role.  The tokens are all one when
        *one_token*, and otherwise each its own."""
        counter = iter(range(1, 1_000_000))
        token = (lambda: ONE) if one_token else (lambda: MappingProxyType({None: next(counter)}))
        seed = dict(state["seed"])
        if role is None:
            seed = {k: (v if k in self.keys else token()) for k, v in seed.items()}
        slots = []
        for slot in state["slots"]:
            out = {
                p: (v if role is not None and self.knows(state, role, p, slot) else token())
                for p, v in slot["out"].items()
            }
            slots.append({"message": slot["message"], "keys": slot["keys"], "out": out})
        return {"protocol": state["protocol"], "seed": seed, "slots": slots}


ONE = MappingProxyType({None: None})
"""The one token.  A token is a mapping with a member name that is not a
string, so it is no JSON value: no transaction can supply it, the engine's
equality finds it equal to itself and to nothing else, and two tokens with
different contents are unequal.  This is the proof reader's, taken on
2026-11-25 in place of a ``{"sealed": n}`` object, which is a legal ``JSON``
value: a transaction supplying it could have been taken for an exact repeat."""


def has_token(value: Any) -> bool:
    if isinstance(value, MappingProxyType):
        return True
    if isinstance(value, dict):
        return any(has_token(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return any(has_token(v) for v in value)
    return False


def without_reads(template_or_message: dict[str, Any]) -> dict[str, Any]:
    """*template_or_message* with the values it reads replaced by their names."""
    return {**template_or_message, "in": sorted(template_or_message["in"])}


def check(where: str, shape: Shape, counts: dict[str, int], deadline: float, one_token: bool) -> None:
    protocol = shape.protocol
    external = [p.name for p in protocol.parameters if p.external]
    seed = {n: normalize_value(synthetic_value(shape.types[n], n, 0), shape.types[n]) for n in external}
    start = Engine(protocol).initial_record(seed)
    seen = {json.dumps(start, sort_keys=True, default=float)}
    queue = [start]
    while queue and time.monotonic() < deadline:
        state = queue.pop()
        counts["lines"] += 1
        for_all = shape.sealed(state, None, one_token)
        assert Engine(protocol).done(for_all) is Engine(protocol).done(state), (where, "done, sealed for all")
        # the values of each key seen on the line, for transactions that are not offered
        seen_keys: dict[str, list[Any]] = {}
        for carried in [state["seed"], *(s["keys"] for s in state["slots"])]:
            for k, v in carried.items():
                if k in shape.keys and v not in seen_keys.setdefault(k, []):
                    seen_keys[k].append(v)
        for role in protocol.roles:
            for_role = shape.sealed(state, role.name, one_token)
            assert Engine(protocol).done(for_role) is Engine(protocol).done(state), (where, role.name, "done, sealed for the role")
            clear = Engine(protocol).enabled(state, role.name)
            # sealed for the role: identical, and nothing sealed is shown
            assert Engine(protocol).enabled(for_role, role.name) == clear, (where, role.name, "templates, sealed for the role")
            assert not has_token(Engine(protocol).enabled(for_role, role.name)), (where, role.name, "a token in a template")
            # sealed for all: the same but for the values read
            blind = Engine(protocol).enabled(for_all, role.name)
            assert [without_reads(t) for t in blind] == [without_reads(t) for t in clear], (where, role.name, "templates, sealed for all")
            counts["templates"] += len(clear)

            transactions = []
            for template in clear:
                choices = [[synthetic_value(shape.types[n], n, i) for i in range(2 if n in shape.keys else 1)] for n in template["supply"]]
                transactions += [Engine.fill(template, dict(zip(template["supply"], chosen, strict=True))) for chosen in product(*choices)]
            # every message of the role at every binding of keys seen, offered or not: refusals and repeats
            for m in protocol.messages:
                if m.sender != role.name:
                    continue
                reads = [a.name for a in m.parameters if a.adornment is Adornment.IN and a.name in shape.keys]
                supply = [a.name for a in m.parameters if a.adornment is Adornment.OUT]
                for chosen in product(*(seen_keys.get(k, [])[:2] for k in reads)):
                    out = {n: synthetic_value(shape.types[n], n, 0) for n in supply}
                    transactions.append({"protocol": state["protocol"], "message": m.name, "keys": dict(zip(reads, chosen, strict=True)), "out": out})

            for transaction in transactions:
                outcome = Engine(protocol).decide(state, transaction)
                kind = outcome["outcome"]
                counts[kind] += 1
                # sealed for the role: the same outcome, to the letter
                assert Engine(protocol).decide(for_role, transaction) == outcome, (where, role.name, transaction, "outcome, sealed for the role")
                assert not has_token(outcome), (where, transaction)
                # sealed for all
                blind_outcome = Engine(protocol).decide(for_all, transaction)
                if kind == "duplicate":
                    # An exact repeat of a message that produces a non-key cannot be told from a
                    # second production; one that produces only keys is compared by its keys alone.
                    produces = [a.name for a in shape.messages[transaction["message"]].parameters
                                if a.adornment is Adornment.OUT and a.name not in shape.keys]
                    assert blind_outcome["outcome"] == ("refused" if produces else "duplicate"), (where, transaction, blind_outcome)
                    if produces:
                        # refused exactly as the same message with another produced value is refused in the clear
                        other = synthetic_value(shape.types[produces[0]], produces[0], 1)
                        if other != transaction["out"][produces[0]]:
                            changed = {**transaction, "out": {**transaction["out"], produces[0]: other}}
                            assert blind_outcome == Engine(protocol).decide(state, changed), (where, transaction, blind_outcome)
                            counts["repeat refused as a changed one is"] += 1
                    counts["duplicate seen as refused" if produces else "duplicate told by keys alone"] += 1
                elif kind == "accepted":
                    assert blind_outcome["outcome"] == "accepted", (where, transaction, blind_outcome)
                    assert without_reads(blind_outcome) == without_reads(outcome), (where, transaction)
                else:
                    assert blind_outcome == outcome, (where, transaction, outcome, blind_outcome)
                if kind == "accepted":
                    after = {"protocol": state["protocol"], "seed": state["seed"], "slots": [*state["slots"], {
                        "message": outcome["message"], "keys": outcome["keys"], "out": outcome["out"],
                    }]}
                    key = json.dumps(after, sort_keys=True, default=float)
                    if key not in seen and len(seen) < LINES:
                        seen.add(key)
                        queue.append(after)


def main() -> int:
    protocols = corpus()
    for one_token in (False, True):
        deadline = time.monotonic() + SECONDS
        counts = dict.fromkeys(
            ("protocols", "lines", "templates", "accepted", "duplicate", "refused", "malformed", "conflict",
             "duplicate seen as refused", "duplicate told by keys alone", "repeat refused as a changed one is"), 0,
        )
        unfinished = []
        for where, protocol in protocols:
            if time.monotonic() >= deadline:
                unfinished.append(where)
                continue
            check(where, Shape(protocol), counts, deadline, one_token)
            counts["protocols"] += 1
        print("every sealed value the one token:" if one_token else "each sealed value its own token:")
        for name, n in counts.items():
            print(f"  {name}: {n}")
        if unfinished:
            print(f"  not reached within {SECONDS:.0f} seconds: {len(unfinished)} protocols: {', '.join(unfinished)}")
    print("sealed for the role: every answer identical to the clear one, no token shown")
    print("sealed for all: every answer the same but for the values read, and a repeat refused where the clear state says duplicate")
    return 0


if __name__ == "__main__":
    sys.exit(main())
