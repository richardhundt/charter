"""A reading of docs/section-9-for-peers.md as it was on 2026-12-01, to run counterexamples against.

Claude's.  draft_checks.py uses it.

Not the engine.  It checks no form (no `malformed`), and it has the rules that
the eleventh answer is about: OUT-7, OUT-5, OUT-8, OUT-10, OUT-12, RCV-5,
ENG-2, TPL-3, and the tests REC-11 and REC-13 of a list of slots.
"""
from __future__ import annotations

from itertools import product
from typing import Any

from charter.engine.rules import Rules
from charter.model.models import Adornment
from charter.model.protocol import Protocol
from charter.model.values import same_value


def same_at(a: dict, b: dict, names) -> bool:
    return all(name in a and name in b and same_value(a[name], b[name]) for name in names)


class Peer:
    def __init__(self, protocol: Protocol) -> None:
        self.r = Rules(protocol)

    # -- records -----------------------------------------------------------
    @staticmethod
    def first(seed: dict) -> dict:
        return {"seed": dict(seed), "slots": []}

    @staticmethod
    def row(slot: dict) -> dict:
        return {**slot["keys"], **slot["in"], **slot["out"]}

    def seen(self, record: dict, role: str) -> list[dict]:
        rows = [dict(record["seed"])] if record["seed"] else []
        for slot in record["slots"]:
            m = self.r.messages[slot["message"]]
            if role in (m.sender, m.receiver):
                rows.append(self.row(slot))
        return rows

    def entry_value(self, record: dict, key: str) -> tuple[bool, Any]:
        """The value that the record has for an entry key (OUT-7): the seed, or else the first slot."""
        if key in record["seed"]:
            return True, record["seed"][key]
        for slot in record["slots"]:
            if key in slot["keys"]:
                return True, slot["keys"][key]
        return False, None

    def seen_value(self, record: dict, role: str, p: str, keys: dict) -> tuple[bool, Any]:
        """The value that a role has seen for a parameter at keys (9.3)."""
        if p in self.r.external:
            return True, record["seed"][p]
        home = self.r.home[p]
        if not all(k in keys for k in home):
            return False, None
        for row in self.seen(record, role):
            if p in row and same_at(row, keys, home):
                return True, row[p]
        return False, None

    # -- what a role knows -------------------------------------------------
    def agrees(self, row: dict, m, candidate: dict) -> bool:
        for carried in m.parameters:
            p = carried.name
            if p not in row or carried.adornment is Adornment.NIL:
                continue
            if carried.adornment is Adornment.OUT and p not in self.r.keys:
                continue
            if p not in candidate or not same_value(row[p], candidate[p]):
                return False
        return True

    def knows(self, view: list[dict], m, candidate: dict, p: str) -> bool:
        return any(p in row and self.agrees(row, m, candidate) for row in view)

    def reasons(self, view: list[dict], m, candidate: dict) -> list[tuple[str, str]]:
        found = []
        for carried in m.parameters:
            known = self.knows(view, m, candidate, carried.name)
            if carried.adornment is Adornment.IN and not known:
                found.append((carried.name, "unknown"))
            elif carried.adornment is Adornment.OUT and known:
                found.append((carried.name, "already known"))
            elif carried.adornment is Adornment.NIL and known:
                found.append((carried.name, "must be unknown"))
        return found

    def collisions(self, record: dict, values: dict) -> list[tuple[str, str, dict]]:
        """OUT-10: a slot collides on a non-key that is not external, at the keys of its home, with another value."""
        found = []
        for slot in record["slots"]:
            row = self.row(slot)
            for p in sorted(values):
                if p in self.r.keys or p in self.r.external or p not in row:
                    continue
                if same_at(row, values, self.r.home[p]) and not same_value(row[p], values[p]):
                    found.append((p, slot["message"], slot["keys"]))
        return found

    def another_enactment(self, record: dict, m, keys: dict) -> list[tuple[str, str]]:
        found = []
        for k in m.carried_keys:
            if k in self.r.entry:
                has, value = self.entry_value(record, k)
                if has and not same_value(value, keys[k]):
                    found.append((k, "another enactment"))
        return found

    # -- the outcome of a transaction (OUT-2) ------------------------------
    def decide(self, record: dict, message: str, keys: dict, out: dict) -> dict:
        m = self.r.messages[message]
        all_keys = {**{k: keys[k] for k in m.taken}, **{k: out[k] for k in m.minted}}
        refused = self.another_enactment(record, m, all_keys)
        if refused:
            return {"outcome": "refused", "reasons": refused}
        produced = {p: out[p] for p in m.produced}
        for slot in record["slots"]:
            if slot["message"] == message and same_value(slot["keys"], all_keys) and same_value(slot["out"], produced):
                return {"outcome": "duplicate"}
        candidate = {**all_keys, **produced}
        for p in m.read:
            has, value = self.seen_value(record, m.sender, p, candidate)
            if has:
                candidate[p] = value
        refused = self.reasons(self.seen(record, m.sender), m, candidate)
        if refused:
            return {"outcome": "refused", "reasons": sorted(refused)}
        collisions = self.collisions(record, candidate)
        if collisions:
            return {"outcome": "conflict", "collisions": collisions}
        return {"outcome": "accepted", "message": message, "keys": all_keys, "in": {p: candidate[p] for p in m.read}, "out": produced}

    # -- the outcome of a sent message (RCV-5) -----------------------------
    def receive(self, record: dict, sent: dict) -> dict:
        m = self.r.messages[sent["message"]]
        refused = self.another_enactment(record, m, sent["keys"])
        for p in sorted(sent["in"]):
            if p in self.r.external and not same_value(sent["in"][p], record["seed"][p]):
                refused.append((p, "another seed"))
        if refused:
            return {"outcome": "refused", "reasons": sorted(refused)}
        for slot in record["slots"]:
            if slot["message"] == sent["message"] and all(same_value(slot[part], sent[part]) for part in ("keys", "in", "out")):
                return {"outcome": "duplicate"}
        collisions = self.collisions(record, {**sent["keys"], **sent["in"], **sent["out"]})
        if collisions:
            return {"outcome": "conflict", "collisions": collisions}
        return {"outcome": "accepted", **{part: sent[part] for part in ("message", "keys", "in", "out")}}

    @staticmethod
    def apply(record: dict, outcome: dict) -> dict:
        if outcome["outcome"] != "accepted":
            return record
        slot = {part: outcome[part] for part in ("message", "keys", "in", "out")}
        return {"seed": record["seed"], "slots": [*record["slots"], slot]}

    # -- the message templates of a role (TPL-3) ---------------------------
    def templates(self, record: dict, role: str) -> list[dict]:
        view = self.seen(record, role)
        found = []
        for name in self.r.message_names:
            m = self.r.messages[name]
            if m.sender != role:
                continue
            choices = []
            for k in m.taken:
                values: list[Any] = []
                for row in view:
                    if k in row and not any(same_value(row[k], v) for v in values):
                        values.append(row[k])
                choices.append(values)
            for chosen in product(*choices):
                keys = dict(zip(m.taken, chosen, strict=True))
                candidate = dict(keys)
                complete = True
                for p in m.read:
                    has, value = self.seen_value(record, role, p, keys)
                    if not has:
                        complete = False
                        break
                    candidate[p] = value
                if not complete:
                    continue
                for k in m.minted:
                    if k in self.r.entry:
                        has, value = self.entry_value(record, k)
                        if has:
                            candidate[k] = value
                if not self.reasons(view, m, candidate):
                    found.append({"message": name, "keys": keys, "in": {p: candidate[p] for p in m.read}, "supply": list(m.supplied)})
        return found

    # -- the rules of a record, for a list of slots ------------------------
    def breaks_rec_11(self, seed: dict, slots: list[dict]) -> list[str]:
        broken = []
        for k in sorted(self.r.entry):
            values: list[Any] = [seed[k]] if k in seed else []
            for slot in slots:
                if k in slot["keys"] and not any(same_value(slot["keys"][k], v) for v in values):
                    values.append(slot["keys"][k])
            if len(values) > 1:
                broken.append(k)
        return broken

    def breaks_rec_13(self, seed: dict, slots: list[dict]) -> list[str]:
        broken = set()
        rows = [self.row(s) for s in slots]
        for i, a in enumerate(rows):
            for p in a:
                if p in self.r.keys:
                    continue
                if p in self.r.external:
                    if not same_value(a[p], seed[p]):
                        broken.add(p)
                    continue
                for b in rows[i + 1:]:
                    if p in b and same_at(a, b, self.r.home[p]) and not same_value(a[p], b[p]):
                        broken.add(p)
        return sorted(broken)

    def second_productions(self, sent: list[dict]) -> list[tuple[str, str, str]]:
        """Two distinct sent messages whose messages both have p as an output: a non-key at equal
        values of its home; a key with equal values of it and of every key that both have."""
        found = []
        for i, a in enumerate(sent):
            ma = self.r.messages[a["message"]]
            for b in sent[i + 1:]:
                mb = self.r.messages[b["message"]]
                for p in set(ma.produced) & set(mb.produced):
                    if same_at(a["keys"], b["keys"], self.r.home[p]):
                        found.append((p, a["message"], b["message"]))
                for k in set(ma.minted) & set(mb.minted):
                    shared = set(a["keys"]) & set(b["keys"])
                    if same_at(a["keys"], b["keys"], shared):
                        found.append((k, a["message"], b["message"]))
        return found
