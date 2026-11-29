"""The specification's section 7, read literally, gives what the reference gives.

``Reading7`` is the text of sections 7.3 to 7.6 of ``docs/specification.md``
written out as it reads: the body of a protocol (DOC-7 to DOC-11), the hash
(DOC-12), and the head (DOC-13 to DOC-17).  It writes a body from the
members of a protocol, and it does not call ``to_body``.  The canonical JSON
is made with the host's JSON writer and not with the reference's
(``flint.model.identity``); the two give the same bytes for a body, which has
no number but the digits of a ``Decimal``.

Compared with the reference: the body and the hash of every protocol of the
charter fixtures and of the hash vectors, and the answer for a document whose
head or body is changed in one way.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any, Callable

import pytest

from flint.ail import Charters
from flint.document import ProtocolDocument
from flint.model.models import (
    Adornment,
    EnumType,
    ListType,
    OptionalType,
    ParamType,
    RefType,
    RuleBroken,
    ScalarType,
    StructType,
    is_part,
)
from flint.model.protocol import Protocol

ROOT = Path(__file__).parents[2]
BUILT_IN_MARKS = ("key", "external", "role", "private", "nilable", "personal")


class Reading7:
    """Section 7, read literally."""

    # -- 7.3 ------------------------------------------------------------------
    @staticmethod
    def by_name(names: list[str]) -> list[str]:
        """The order of names: by UTF-16 code units, each compared as a number."""
        def units(name: str) -> list[int]:
            encoded = name.encode("utf-16-be", "surrogatepass")
            return [int.from_bytes(encoded[i:i + 2], "big") for i in range(0, len(encoded), 2)]
        return sorted(names, key=units)

    # -- 7.4 ------------------------------------------------------------------
    def type_body(self, t: ParamType) -> dict[str, Any]:
        match t:
            case ScalarType(name=name, precision=None):
                return {"type": "scalar", "name": name.value}
            case ScalarType(name=name, precision=precision, scale=scale):
                return {"type": "scalar", "name": name.value, "precision": precision, "scale": scale}
            case OptionalType(inner=inner):
                return {"type": "optional", "inner": self.type_body(inner)}
            case ListType(item=item):
                return {"type": "list", "item": self.type_body(item)}
            case StructType(fields=fields):
                types = {f.name: f.type for f in fields}
                return {"type": "struct", "fields": [{"name": name, "type": self.type_body(types[name])} for name in self.by_name(list(types))]}
            case RefType(of=of):
                return {"type": "ref", "of": of}
            case EnumType(values=values):
                return {"type": "enum", "values": list(values)}
        raise AssertionError(t)

    def body(self, protocol: Protocol) -> dict[str, Any]:
        roles = {r.name: r for r in protocol.roles}
        parameters = {p.name: p for p in protocol.parameters}
        messages = {m.name: m for m in protocol.messages}
        role_types = {t.name: t for t in protocol.role_types}
        body: dict[str, Any] = {
            "form": "flint.protocol/1",
            "name": protocol.name,
            "roles": [{"name": name, "type": roles[name].type} for name in self.by_name(list(roles))],
            "parameters": [],
            "messages": [],
        }
        for name in self.by_name(list(parameters)):
            p = parameters[name]
            part: dict[str, Any] = {"name": name, "is": "in" if p.external else "out", "key": p.key, "type": self.type_body(p.type)}
            if p.role is not None:
                part["role"] = p.role
            for mark in ("private", "nilable", "personal"):
                if getattr(p, mark):
                    part[mark] = True
            body["parameters"].append(part)
        for name in self.by_name(list(messages)):
            m = messages[name]
            adorned = {a: self.by_name([mp.name for mp in m.parameters if mp.adornment is a]) for a in Adornment}
            body["messages"].append({
                "name": name, "sender": m.sender, "receiver": m.receiver,
                "in": adorned[Adornment.IN], "out": adorned[Adornment.OUT], "nil": adorned[Adornment.NIL],
            })
        if len(role_types) > 0:
            body["roleTypes"] = [{"name": name, "extends": role_types[name].extends} for name in self.by_name(list(role_types))]
        if len(protocol.kinds) > 0:
            body["kinds"] = self.by_name(list(protocol.kinds))
        return body

    # -- 7.5 ------------------------------------------------------------------
    @staticmethod
    def hash_of(body: dict[str, Any]) -> str:
        """``sha256:`` and the SHA-256 of the canonical JSON of the body.
        For a body, the host's writer with sorted members, no white space
        and characters written as they are gives the text of RFC 8785."""
        text = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()

    # -- 7.6 ------------------------------------------------------------------
    @staticmethod
    def is_json(value: Any) -> bool:
        if value is None or isinstance(value, (bool, str)):
            return True
        if isinstance(value, (int, float)):
            return value == value and value not in (float("inf"), float("-inf"))
        if isinstance(value, list):
            return all(Reading7.is_json(item) for item in value)
        if isinstance(value, dict):
            return all(isinstance(name, str) and Reading7.is_json(member) for name, member in value.items())
        return False

    def head_is_a_head(self, head: Any, body: dict[str, Any]) -> bool:
        """DOC-13 to DOC-17, but for the form of a verdict (section 8)."""
        if not isinstance(head, dict) or "hash" not in head:
            return False
        if not set(head) <= {"hash", "roleTypes", "instructions", "annotations", "verdicts"}:
            return False
        if head["hash"] != self.hash_of(body):
            return False
        declared = [t["name"] for t in body.get("roleTypes", [])]
        role_types = head.get("roleTypes", {})
        if not isinstance(role_types, dict):
            return False
        for name, entries in role_types.items():
            if name not in declared or not isinstance(entries, dict):
                return False
            for entry, value in entries.items():
                if not is_part(entry):
                    return False
                if not (isinstance(value, (bool, str)) or (isinstance(value, (int, float)) and self.is_json(value))):
                    return False
        instructions = head.get("instructions", {})
        if not isinstance(instructions, dict):
            return False
        for name, text in instructions.items():
            if name not in [m["name"] for m in body["messages"]] or not isinstance(text, str):
                return False
        annotations = head.get("annotations", {})
        if not isinstance(annotations, dict):
            return False
        for name, carried in annotations.items():
            if name not in [p["name"] for p in body["parameters"]] or not isinstance(carried, dict) or len(carried) == 0:
                return False
            for annotation, value in carried.items():
                if not is_part(annotation) or annotation in BUILT_IN_MARKS:
                    return False
                if value is not None and not self.is_json(value):
                    return False
        verdicts = head.get("verdicts", [])
        if not isinstance(verdicts, list):
            return False
        for verdict in verdicts:
            if not isinstance(verdict, dict) or verdict.get("protocol") != head["hash"]:
                return False
        return True


READING = Reading7()


def _protocols() -> list[tuple[str, Protocol]]:
    found = []
    for folder in ("tests", "examples", "specs"):
        for path in sorted((ROOT / folder).rglob("*.charter")):
            try:
                documents = Charters().documents(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            for name, document in documents.items():
                found.append((f"{path.relative_to(ROOT)}:{name}", ProtocolDocument.from_json(document).protocol))
    return found


PROTOCOLS = _protocols()


def test_the_body_and_the_hash_of_each_protocol_are_as_the_text_says() -> None:
    assert len(PROTOCOLS) >= 50
    for where, protocol in PROTOCOLS:
        body = READING.body(protocol)
        assert body == protocol.to_body(), where
        assert READING.hash_of(body) == protocol.content_hash, where
        assert Protocol.from_body(body).content_hash == protocol.content_hash, where


def test_the_hash_vectors_are_as_the_text_says() -> None:
    held = json.loads((ROOT / "tests" / "bspl" / "vectors" / "content_hash.json").read_text(encoding="utf-8"))
    assert len(held["vectors"]) >= 10
    for vector in held["vectors"]:
        body = json.loads(vector["canonical"])
        assert READING.hash_of(body) == vector["hash"], vector["id"]
        text = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        assert text == vector["canonical"], vector["id"]


def test_the_order_of_names_is_by_utf_16_code_units() -> None:
    assert READING.by_name(["b", "a", "B", "a1", "a_", "aa", "a.b", "A"]) == ["A", "B", "a", "a.b", "a1", "a_", "aa", "b"]
    # A character above U+FFFF is two units, the first from U+D800: it comes before U+E000.
    assert READING.by_name(["", "\U00010000", "z"]) == ["z", "\U00010000", ""]


def _document() -> dict[str, Any]:
    """A document with each member of the head: a role type with an entry,
    an instruction, an annotation, and no verdict."""
    text = """roleType Human { interactive: true; }
annotation note;
protocol Desk {
  roles { a: Human; b: Agent; }
  bindings { id: String @key; p: String @note("x"); }
  messages {
    /// Open the desk.
    a -> b.Open { out id; out p; }
  }
}"""
    [document] = Charters().documents(text).values()
    return json.loads(json.dumps(document))


def _set(path: list[str], value: Any) -> Callable[[dict[str, Any]], None]:
    def change(document: dict[str, Any]) -> None:
        at = document
        for step in path[:-1]:
            at = at[step]
        at[path[-1]] = value
    return change


HEAD_CHANGES: list[tuple[str, Callable[[dict[str, Any]], None]]] = [
    ("as it is", lambda d: None),
    ("no hash", lambda d: d["head"].pop("hash")),
    ("another hash", _set(["head", "hash"], "sha256:" + "0" * 64)),
    ("a member more", _set(["head", "more"], 1)),
    ("no other member", lambda d: [d["head"].pop(k) for k in ("roleTypes", "instructions", "annotations")]),
    ("roleTypes is a list", _set(["head", "roleTypes"], [])),
    ("a role type that the body does not declare", _set(["head", "roleTypes", "Ghost"], {"x": 1})),
    ("an entry whose name has two parts", _set(["head", "roleTypes", "Human", "a.b"], True)),
    ("an entry that is a number", _set(["head", "roleTypes", "Human", "limit"], 3.5)),
    ("an entry that is a string", _set(["head", "roleTypes", "Human", "label"], "desk")),
    ("an entry that is null", _set(["head", "roleTypes", "Human", "desk"], None)),
    ("an entry that is a list", _set(["head", "roleTypes", "Human", "desk"], ["north"])),
    ("a role type with no entry", _set(["head", "roleTypes", "Human"], {})),
    ("an instruction of a message that the body has not", _set(["head", "instructions", "Close"], "x")),
    ("an instruction that is a number", _set(["head", "instructions", "Open"], 7)),
    ("an instruction that is the empty string", _set(["head", "instructions", "Open"], "")),
    ("annotations of a parameter that the body has not", _set(["head", "annotations", "q"], {"note": 1})),
    ("a parameter with no annotation", _set(["head", "annotations", "p"], {})),
    ("an annotation named as a built-in mark", _set(["head", "annotations", "p", "private"], True)),
    ("an annotation whose name has two parts", _set(["head", "annotations", "p", "ui.widget"], True)),
    ("an annotation without an argument", _set(["head", "annotations", "p", "note"], None)),
    ("an annotation whose argument is an object with a null", _set(["head", "annotations", "p", "note"], {"a": None, "b": [1, "x"]})),
    ("a second annotation", _set(["head", "annotations", "p", "ui"], {"widget": "text"})),
    ("verdicts is an object", _set(["head", "verdicts"], {})),
    ("an empty list of verdicts", _set(["head", "verdicts"], [])),
]


@pytest.mark.parametrize(("what", "change"), HEAD_CHANGES, ids=[what for what, _ in HEAD_CHANGES])
def test_a_head_is_a_head_as_the_text_says(what: str, change: Callable[[dict[str, Any]], None]) -> None:
    document = copy.deepcopy(_document())
    change(document)
    try:
        ProtocolDocument.from_json(document)
        accepted = True
    except RuleBroken:
        accepted = False
    assert READING.head_is_a_head(document["head"], document["body"]) == accepted, what


def test_both_answers_are_met_by_the_changes_of_the_head() -> None:
    answers = set()
    for _, change in HEAD_CHANGES:
        document = copy.deepcopy(_document())
        change(document)
        answers.add(READING.head_is_a_head(document["head"], document["body"]))
    assert answers == {True, False}
