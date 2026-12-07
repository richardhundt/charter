"""The specification's section 7, read literally, gives what the reference gives.

``Reading7`` is the text of sections 7.3 to 7.6 of ``docs/specification.md``
written out as it reads: the body of a protocol (DOC-7 to DOC-11), the hash
(DOC-12), and the head (DOC-13 to DOC-17).  It writes a body from the
members of a protocol, and it does not call ``to_body``.  The canonical JSON
is made with the host's JSON writer and not with the reference's
(``charter.model.identity``); the two give the same bytes for a body, which has
no number but the digits of a ``Decimal``.

Compared with the reference: the body and the hash of every protocol of the
charter fixtures and of the hash vectors, and the answer for a document whose
head or body is changed in one way.

``Reading7`` also says which rules of section 7 a body breaks
(``body_rules``, DOC-7 to DOC-11) and which a head breaks (``head_rules``,
DOC-13 to DOC-17).  The reference names one rule for a document that it
refuses.  Where that rule is one of section 7, it is a rule that the text,
read literally, says is broken (CONF-7; Richard, 2026-11-29: "Yes, name DOC
rules").
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any, Callable

import pytest

from charter.ail import Charters
from charter.document import ProtocolDocument
from charter.model.models import (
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
from charter.model.protocol import Protocol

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
            "form": "charter.protocol/1",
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

    def head_rules(self, head: Any, body: dict[str, Any]) -> set[str]:
        """The rules DOC-13 to DOC-17 that *head* breaks.  The form of a
        verdict is section 8.1 and is not read here.  *body* is a body
        that breaks no rule."""
        if not isinstance(head, dict):
            return {"DOC-13"}
        broken: set[str] = set()
        if "hash" not in head or not set(head) <= {"hash", "roleTypes", "instructions", "annotations", "verdicts"}:
            broken.add("DOC-13")
        if "hash" in head and head["hash"] != self.hash_of(body):
            broken.add("DOC-13")
        if "roleTypes" in head and not self._role_types_are_as_doc_14_says(head["roleTypes"], body):
            broken.add("DOC-14")
        if "instructions" in head and not self._instructions_are_as_doc_15_says(head["instructions"], body):
            broken.add("DOC-15")
        if "annotations" in head and not self._annotations_are_as_doc_16_says(head["annotations"], body):
            broken.add("DOC-16")
        if "verdicts" in head and not self._verdicts_are_as_doc_17_says(head["verdicts"], self.hash_of(body)):
            broken.add("DOC-17")
        return broken

    def _role_types_are_as_doc_14_says(self, role_types: Any, body: dict[str, Any]) -> bool:
        if not isinstance(role_types, dict):
            return False
        declared = [t["name"] for t in body.get("roleTypes", [])]
        for name, entries in role_types.items():
            if name not in declared or not isinstance(entries, dict):
                return False
            for entry, value in entries.items():
                if not is_part(entry):
                    return False
                if not (isinstance(value, (bool, str)) or (isinstance(value, (int, float)) and self.is_json(value))):
                    return False
        return True

    @staticmethod
    def _instructions_are_as_doc_15_says(instructions: Any, body: dict[str, Any]) -> bool:
        if not isinstance(instructions, dict):
            return False
        for name, text in instructions.items():
            if name not in [m["name"] for m in body["messages"]] or not isinstance(text, str):
                return False
        return True

    def _annotations_are_as_doc_16_says(self, annotations: Any, body: dict[str, Any]) -> bool:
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
        return True

    @staticmethod
    def _verdicts_are_as_doc_17_says(verdicts: Any, hash_of_the_body: str) -> bool:
        """A list, and each verdict in it is about the body.  An item that
        has not the form of a verdict breaks a rule of section 8.1, which
        ``tests/verdict/test_section_8_reading.py`` reads."""
        if not isinstance(verdicts, list):
            return False
        for verdict in verdicts:
            if isinstance(verdict, dict) and isinstance(verdict.get("protocol"), str) and verdict["protocol"] != hash_of_the_body:
                return False
        return True

    # -- 7.4, read the other way: the rules that a body breaks ------------------
    def body_rules(self, body: Any) -> set[str]:
        """The rules DOC-7 to DOC-11 that the JSON value *body* breaks.  A
        part that cannot be read, because what holds it has a wrong kind,
        is not looked at: the rule about what holds it is broken already."""
        broken: set[str] = set()
        if not isinstance(body, dict):
            return {"DOC-7"}
        required = {"form", "name", "roles", "parameters", "messages"}
        if not required <= set(body) or not set(body) <= required | {"roleTypes", "kinds"}:
            broken.add("DOC-7")
        # The content of each member, as the table of DOC-7 gives it.
        if "form" in body and body["form"] != "charter.protocol/1":
            broken.add("DOC-7")
        if "name" in body and not isinstance(body["name"], str):
            broken.add("DOC-7")
        for member in ("roles", "parameters", "messages", "roleTypes", "kinds"):
            if member in body and not isinstance(body[member], list):
                broken.add("DOC-7")
        kinds = self._list(body, "kinds")
        if not all(isinstance(kind, str) for kind in kinds):
            broken.add("DOC-7")
        self._in_order(kinds, broken)
        # DOC-11: the two lists are not there when they are empty.
        for member in ("roleTypes", "kinds"):
            if member in body and body[member] == []:
                broken.add("DOC-11")
        for member, members_of_a_part in (("roles", ("name", "type")), ("roleTypes", ("name", "extends"))):
            parts = self._list(body, member)
            for part in parts:
                if not isinstance(part, dict) or set(part) != set(members_of_a_part) or not all(isinstance(v, str) for v in part.values()):
                    broken.add("DOC-8")
            self._in_order([self._name(part) for part in parts], broken)
        parameters = self._list(body, "parameters")
        for parameter in parameters:
            self._parameter_rules(parameter, broken)
        self._in_order([self._name(part) for part in parameters], broken)
        messages = self._list(body, "messages")
        for message in messages:
            self._message_rules(message, broken)
        self._in_order([self._name(part) for part in messages], broken)
        if self._has_null(body):
            broken.add("DOC-11")
        return broken

    @staticmethod
    def _list(value: dict[str, Any], member: str) -> list[Any]:
        found = value.get(member, [])
        return found if isinstance(found, list) else []

    @staticmethod
    def _name(part: Any) -> Any:
        return part.get("name") if isinstance(part, dict) else None

    def _in_order(self, names: list[Any], broken: set[str]) -> None:
        """DOC-10, for one list.  A list with a name that is not a string
        has no order; the rule about the kind of the name is broken."""
        if all(isinstance(name, str) for name in names) and names != self.by_name(names):
            broken.add("DOC-10")

    def _has_null(self, value: Any) -> bool:
        if value is None:
            return True
        if isinstance(value, dict):
            return any(self._has_null(member) for member in value.values())
        if isinstance(value, list):
            return any(self._has_null(member) for member in value)
        return False

    def _parameter_rules(self, parameter: Any, broken: set[str]) -> None:
        marks = ("private", "nilable", "personal")
        if not isinstance(parameter, dict):
            broken.add("DOC-8")
            return
        if not {"name", "is", "key", "type"} <= set(parameter) or not set(parameter) <= {"name", "is", "key", "type", "role", *marks}:
            broken.add("DOC-8")
        if "name" in parameter and not isinstance(parameter["name"], str):
            broken.add("DOC-8")
        if "is" in parameter and parameter["is"] not in ("in", "out"):
            broken.add("DOC-8")
        if "key" in parameter and not isinstance(parameter["key"], bool):
            broken.add("DOC-8")
        if "role" in parameter and not isinstance(parameter["role"], str):
            broken.add("DOC-8")
        for mark in marks:
            if mark in parameter and not isinstance(parameter[mark], bool):
                broken.add("DOC-8")
            # "Only for a private parameter": not there in any other case.
            if mark in parameter and parameter[mark] is False:
                broken.add("DOC-11")
        if "type" in parameter:
            self._type_rules(parameter["type"], broken)

    def _message_rules(self, message: Any, broken: set[str]) -> None:
        if not isinstance(message, dict):
            broken.add("DOC-8")
            return
        if set(message) != {"name", "sender", "receiver", "in", "out", "nil"}:
            broken.add("DOC-8")
        for member in ("name", "sender", "receiver"):
            if member in message and not isinstance(message[member], str):
                broken.add("DOC-8")
        for member in ("in", "out", "nil"):
            if member not in message:
                continue
            if not isinstance(message[member], list) or not all(isinstance(name, str) for name in message[member]):
                broken.add("DOC-8")
            else:
                self._in_order(message[member], broken)

    @staticmethod
    def _is_whole(value: Any) -> bool:
        return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value and abs(value) != float("inf") and value == int(value)

    def _type_rules(self, described: Any, broken: set[str]) -> None:
        if not isinstance(described, dict) or not isinstance(described.get("type"), str):
            broken.add("DOC-9")
            return
        others = set(described) - {"type"}
        match described["type"]:
            case "scalar":
                if not {"name"} <= others or not others <= {"name", "precision", "scale"} or not isinstance(described.get("name"), str):
                    broken.add("DOC-9")
                for digits in ("precision", "scale"):
                    if digits in described and not self._is_whole(described[digits]):
                        broken.add("DOC-9")
                    # "Only for a Decimal that declares digits".
                    if digits in described and described.get("name") != "Decimal":
                        broken.add("DOC-11")
            case "optional":
                if others != {"inner"}:
                    broken.add("DOC-9")
                if "inner" in described:
                    self._type_rules(described["inner"], broken)
            case "list":
                if others != {"item"}:
                    broken.add("DOC-9")
                if "item" in described:
                    self._type_rules(described["item"], broken)
            case "struct":
                if others != {"fields"} or not isinstance(described.get("fields"), list):
                    broken.add("DOC-9")
                    return
                for field in described["fields"]:
                    if not isinstance(field, dict) or set(field) != {"name", "type"} or not isinstance(field["name"], str):
                        broken.add("DOC-9")
                    if isinstance(field, dict) and "type" in field:
                        self._type_rules(field["type"], broken)
                self._in_order([self._name(field) for field in described["fields"]], broken)
            case "ref":
                if others != {"of"} or not isinstance(described["of"], str):
                    broken.add("DOC-9")
            case "enum":
                if others != {"values"} or not isinstance(described["values"], list) or not all(isinstance(v, str) for v in described["values"]):
                    broken.add("DOC-9")
            case _:
                broken.add("DOC-9")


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
    assert len(PROTOCOLS) >= 45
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


def _rule_named(read: Callable[[], Any]) -> str | None:
    """The rule that the reference names when *read* refuses; ``None`` when
    it accepts."""
    try:
        read()
    except RuleBroken as refused:
        [rule] = refused.rules
        return rule
    return None


@pytest.mark.parametrize(("what", "change"), HEAD_CHANGES, ids=[what for what, _ in HEAD_CHANGES])
def test_a_head_is_a_head_as_the_text_says(what: str, change: Callable[[dict[str, Any]], None]) -> None:
    """The reference accepts the head when the text says that it breaks no
    rule, and names a rule that the text says is broken when it does."""
    document = copy.deepcopy(_document())
    change(document)
    named = _rule_named(lambda: ProtocolDocument.from_json(document))
    broken = READING.head_rules(document["head"], document["body"])
    if named is None:
        assert broken == set(), what
    else:
        assert named in broken, (what, named, broken)


def test_each_rule_of_the_head_is_named_for_some_change_and_some_change_is_accepted() -> None:
    named = set()
    for _, change in HEAD_CHANGES:
        document = copy.deepcopy(_document())
        change(document)
        named.add(_rule_named(lambda: ProtocolDocument.from_json(document)))
    assert named == {None, "DOC-13", "DOC-14", "DOC-15", "DOC-16", "DOC-17"}


# -- the rules that a body breaks -------------------------------------------------------------------

BODY_CHARTER = """\
kind Zebra;
roleType Worker
roleType Boss extends Worker
protocol Tangle {
  roles { zed: Agent; amy: Boss; bob: Worker; }
  bindings {
    task: String @key @external;
    row: String @key;
    note: String @external;
    box: { w: Ref<Zebra>; d: Decimal(12, 2); }[];
    level: "low" | "high";
    answer: String? @role(amy);
    extra: String @nilable;
    secret: String @private;
    who: String @personal;
  }
  messages {
    zed -> amy.Start { in task; in note; out row; out level; out box; out secret; out who; nil extra; }
    amy -> zed.Answer { out answer; in task; in row; nil extra; in level; }
    amy -> bob.Add { in task; in row; out extra; }
  }
}
"""

BODY = json.loads(json.dumps(Charters().documents(BODY_CHARTER)["Tangle"]["body"]))

OTHER_VALUES: list[Any] = [None, True, False, 1, 2.5, "x", "Decimal", "in", [], ["x"], {}, {"type": "scalar", "name": "String"}]
"""What each member of the body is changed to, one at a time."""


def _places(value: Any, at: tuple = ()) -> list[tuple]:
    """The place of every member of *value*, at every depth, and of *value*."""
    found = [at]
    if isinstance(value, dict):
        for name, member in value.items():
            found.extend(_places(member, at + (name,)))
    elif isinstance(value, list):
        for position, member in enumerate(value):
            found.extend(_places(member, at + (position,)))
    return found


def _at(body: Any, at: tuple) -> Any:
    for step in at:
        body = body[step]
    return body


def _changed_bodies() -> list[tuple[str, Any]]:
    """The body with one change, for every member: another value in its
    place, the member left out, a member more in an object, the false marks
    written, and a list in the reverse order."""
    changed: list[tuple[str, Any]] = [("as it is", copy.deepcopy(BODY))]
    for at in _places(BODY):
        where = ".".join(str(step) for step in at)
        if at != ():
            for other in OTHER_VALUES:
                body = copy.deepcopy(BODY)
                _at(body, at[:-1])[at[-1]] = copy.deepcopy(other)
                changed.append((f"{where} = {json.dumps(other)}", body))
            body = copy.deepcopy(BODY)
            del _at(body, at[:-1])[at[-1]]
            changed.append((f"{where} left out", body))
        here = _at(BODY, at)
        if isinstance(here, dict):
            for more, value in (("more", 1), ("private", False), ("nilable", False), ("personal", False), ("kinds", []), ("roleTypes", []),
                                ("precision", 4), ("scale", 2)):
                if more not in here:
                    body = copy.deepcopy(BODY)
                    _at(body, at)[more] = value
                    changed.append((f"{where} with {more} = {json.dumps(value)}", body))
        if isinstance(here, list) and len(here) > 1:
            body = copy.deepcopy(BODY)
            _at(body, at).reverse()
            changed.append((f"{where} in the reverse order", body))
    return changed


SECTION_7_RULES_OF_A_BODY = {"DOC-7", "DOC-8", "DOC-9", "DOC-10", "DOC-11"}


def test_the_rule_that_the_reference_names_for_a_body_is_one_that_the_text_says_is_broken() -> None:
    """For each changed body: when the text says that no rule of section 7
    is broken, the reference names none of them (it accepts the body, or it
    names a rule of section 5 or 6).  When the text says that one is broken,
    the reference refuses the body, and where it names a rule of section 7,
    that rule is among those the text says are broken."""
    changed = _changed_bodies()
    assert len(changed) >= 2000
    named_rules: dict[str | None, int] = {}
    for what, body in changed:
        named = _rule_named(lambda: Protocol.from_body(body))
        broken = READING.body_rules(body)
        named_rules[named] = named_rules.get(named, 0) + 1
        if broken == set():
            assert named not in SECTION_7_RULES_OF_A_BODY, (what, named)
        else:
            assert named is not None, (what, broken)
            if named in SECTION_7_RULES_OF_A_BODY:
                assert named in broken, (what, named, broken)
    assert named_rules[None] >= 1
    for rule in SECTION_7_RULES_OF_A_BODY:
        assert named_rules.get(rule, 0) >= 5, (rule, named_rules)
    # Rules of sections 5 and 6 are named too: a changed name is a role
    # that no message has, a changed digit is out of range.
    assert len(set(named_rules) - SECTION_7_RULES_OF_A_BODY - {None}) >= 5, named_rules


def test_the_text_says_that_the_body_of_each_fixture_breaks_no_rule() -> None:
    for where, protocol in PROTOCOLS:
        assert READING.body_rules(protocol.to_body()) == set(), where
