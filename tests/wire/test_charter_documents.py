"""What a compiler makes of a charter: the protocol documents of section 15
of the specification, held by vectors (``CONF-5``, ``CMP-1`` to ``CMP-8``).

Each vector is one charter that a compiler accepts, with the protocol
document of each protocol that the charter declares, under ``documents``.
A compiler passes when it makes those documents and no other.

The documents are made by the reference compiler and written to the file.
So that the file is not only the compiler's own word, each case also says
by hand what its documents show (``SHOWS``), and a test holds the documents
to that.

``vectors/charter_documents.json`` holds the vectors for an implementation
in another language.  Write it with
``python tests/wire/test_charter_documents.py --write``.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import pytest

from charter.ail import Charters
from charter.protocol import ProtocolDocument

ROOT = Path(__file__).parents[2]
VECTORS_PATH = Path(__file__).parent / "vectors" / "charter_documents.json"
SPECIFICATION = ROOT / "docs" / "specification.md"

TWO = """\
protocol Ask {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; q: String; }
  messages { a -> b.Put { out id; out q; } }
}

protocol Tell {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; t: String; }
  messages { b -> a.Say { out id; out t; } }
}
"""

ROLE_TYPES = """\
roleType Human
roleType Senior extends Human
roleType Robot
roleType Spare

protocol Desk {
  roles { clerk: Senior; machine: Robot; visitor: Agent; }
  bindings { id: String @key; note: String; }
  messages {
    visitor -> clerk.Ask { out id; }
    clerk -> machine.File { in id; out note; }
  }
}
"""

MARKS = """\
protocol Marks {
  roles { a: Agent; b: Agent; }
  bindings {
    id: String @key @external;
    given: String @external;
    hidden: String @private;
    maybe: String @nilable;
    mail: String @personal;
    who: String @role(b);
    plain: String;
  }
  messages {
    a -> b.Open { in id; in given; out hidden; out mail; out who; out plain; }
    b -> a.More { in id; out maybe; }
  }
}
"""

TYPES = """\
kind Draft;
type Money = Decimal(012, 02);
type Line = { price: Money; item: Ref<Draft>; note: String?; };

protocol Types {
  roles { a: Agent; b: Agent; }
  bindings {
    id: UUID @key;
    amount: Money;
    free: Decimal;
    lines: Line[];
    level: "low" | "high";
    tags: String[]?;
  }
  messages { a -> b.Open { out id; out amount; out free; out lines; out level; out tags; } }
}
"""

KINDS = """\
kind Draft;
kind Spare;

protocol Kinds {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; draft: Ref<Draft>?; }
  messages { a -> b.Open { out id; out draft; } }
}
"""

MESSAGES = """\
protocol Messages {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; x: String; y: String; z: String @nilable; }
  messages {
    a -> b.First { out id; out x; }
    b -> a.Second { in id; in x; out y; nil z; }
    a -> b.Third { in id; out z; }
  }
}
"""

COMPOSITE = """\
roleType Human
roleType Senior extends Human
annotation tag;
annotation seen;

protocol Left {
  roles { a: Senior; b: Agent; }
  bindings {
    id: String @key;
    v: String @private;
    who: String @role(b);
  }
  messages { a -> b.M { out id; out v; out who; } }
}

protocol Right {
  roles { c: Human; d: Agent; }
  bindings {
    id: String @key @external;
    w: String? @private @personal @tag(1) @seen;
  }
  messages { c -> d.N { in id; out w; } }
}

protocol Both {
  include Left as l;
  include Right as r;
  roles { extra: Agent; }
  bindings { done: String; }
  aliases {
    id: l.id | r.id;
    first: l.a | r.c;
    value: l.v | r.w;
  }
  messages { first -> extra.Close { in id; out done; } }
}
"""

HEAD = """\
roleType Human { interactive: true; level: 2; mode: fast; label: "x y"; }
roleType Robot
annotation retention;
annotation reviewed;

protocol Signup {
  roles { visitor: Human; site: Robot; }
  bindings {
    id: String @key;
    email: String @personal @retention({"days": 30}) @reviewed;
    note: String;
  }
  messages {
    /// Ask for an account.
    ///   The site answers later.
    ///
    visitor -> site.Ask { out id; out email; }
    site -> visitor.Answer { in id; out note; }
  }
}
"""

# Each case: the rule that it is for, what it is, and the charter.
CASES: list[tuple[str, str, str]] = [
    ("CMP-1", "one document for each protocol of the charter, and no verdict", TWO),
    ("CMP-2", "the roles, and the role types that the roles have with those that they extend", ROLE_TYPES),
    ("CMP-3", "a parameter with each mark", MARKS),
    ("CMP-4", "each form of a type, a declared type, and digits written with a zero in front", TYPES),
    ("CMP-5", "the kind that a parameter refers to, and no other", KINDS),
    ("CMP-6", "the messages, with what each adorns", MESSAGES),
    ("CMP-7", "a composite: the names of its members, and the members that are one", COMPOSITE),
    ("CMP-8", "the head: entries of role types, instructions and declared annotations", HEAD),
]


def build_vectors() -> dict[str, Any]:
    vectors: list[dict[str, Any]] = []
    for rule, what, charter in CASES:
        vectors.append({"name": f"{rule}: {what}", "charter": charter, "answer": "accepted", "documents": Charters().documents(charter)})
    return {
        "description": (
            "Charters that a compiler accepts, and the protocol documents that it makes of each (sections 15 and 10.3 of "
            "the specification; CONF-5). 'documents' has, under the name of each protocol that the charter declares, the "
            "protocol document. A compiler passes a vector when it makes one document for each of those names and for no "
            "other name, and each is equal to the one here as a JSON value. The name of a vector begins with the rule "
            "that it is for. The documents were made by the reference compiler."
        ),
        "vectors": vectors,
    }


VECTORS = build_vectors()["vectors"]
BY_RULE = {vector["name"].split(":")[0]: vector["documents"] for vector in VECTORS}


def test_the_vectors_file_is_what_the_cases_build() -> None:
    assert json.loads(VECTORS_PATH.read_text(encoding="utf-8")) == build_vectors()


def test_every_rule_of_section_15_has_a_vector() -> None:
    written = re.findall(r"^\*\*(CMP-[0-9]+)\.\*\*", SPECIFICATION.read_text(encoding="utf-8"), flags=re.MULTILINE)
    assert written == [f"CMP-{n}" for n in range(1, 9)]
    assert sorted(BY_RULE) == sorted(written)


@pytest.mark.parametrize("vector", VECTORS, ids=[v["name"].split(":")[0] for v in VECTORS])
def test_each_document_is_a_protocol_document_that_the_parts_of_section_7_accept(vector: dict[str, Any]) -> None:
    """Each document has the form of section 7: a reader of documents makes
    the same document of it.  (A loader also asks for a verdict, CONF-4,
    and a compiler makes none.)"""
    assert Charters().check(vector["charter"]) == {"charter": "accepted"}
    for document in vector["documents"].values():
        assert ProtocolDocument.from_json(json.loads(json.dumps(document))).to_json() == document
        assert "verdicts" not in document["head"]


def _parameter(document: dict[str, Any], name: str) -> dict[str, Any]:
    [found] = [p for p in document["body"]["parameters"] if p["name"] == name]
    return found


def _names(document: dict[str, Any], member: str) -> list[str]:
    return [part["name"] for part in document["body"][member]]


def test_cmp_1_shows_one_document_for_each_protocol() -> None:
    documents = BY_RULE["CMP-1"]
    assert sorted(documents) == ["Ask", "Tell"]
    assert [d["body"]["name"] for d in documents.values()] == ["Ask", "Tell"]
    assert all(sorted(d["head"]) == ["hash"] for d in documents.values())


def test_cmp_2_shows_the_role_types_of_the_roles_and_those_that_they_extend() -> None:
    body = BY_RULE["CMP-2"]["Desk"]["body"]
    assert body["roles"] == [
        {"name": "clerk", "type": "Senior"}, {"name": "machine", "type": "Robot"}, {"name": "visitor", "type": "Agent"},
    ]
    # Human is there because Senior extends it; Spare, which no role has, is not; Agent is never declared.
    assert body["roleTypes"] == [
        {"name": "Human", "extends": "Agent"}, {"name": "Robot", "extends": "Agent"}, {"name": "Senior", "extends": "Human"},
    ]


def test_cmp_3_shows_each_mark() -> None:
    document = BY_RULE["CMP-3"]["Marks"]
    string = {"type": "scalar", "name": "String"}
    assert document["body"]["parameters"] == [
        {"name": "given", "is": "in", "key": False, "type": string},
        {"name": "hidden", "is": "out", "key": False, "type": string, "private": True},
        {"name": "id", "is": "in", "key": True, "type": string},
        {"name": "mail", "is": "out", "key": False, "type": string, "personal": True},
        {"name": "maybe", "is": "out", "key": False, "type": string, "nilable": True},
        {"name": "plain", "is": "out", "key": False, "type": string},
        {"name": "who", "is": "out", "key": False, "type": string, "role": "b"},
    ]


def test_cmp_4_shows_each_type() -> None:
    document = BY_RULE["CMP-4"]["Types"]
    money = {"type": "scalar", "name": "Decimal", "precision": 12, "scale": 2}
    assert _parameter(document, "amount")["type"] == money                      # the declared type, as its definition
    assert _parameter(document, "free")["type"] == {"type": "scalar", "name": "Decimal"}
    assert _parameter(document, "id")["type"] == {"type": "scalar", "name": "UUID"}
    assert _parameter(document, "level")["type"] == {"type": "enum", "values": ["low", "high"]}     # as written, not in the order of names
    assert _parameter(document, "tags")["type"] == {"type": "optional", "inner": {"type": "list", "item": {"type": "scalar", "name": "String"}}}
    assert _parameter(document, "lines")["type"] == {"type": "list", "item": {"type": "struct", "fields": [
        {"name": "item", "type": {"type": "ref", "of": "Draft"}},
        {"name": "note", "type": {"type": "optional", "inner": {"type": "scalar", "name": "String"}}},
        {"name": "price", "type": money},
    ]}}
    assert "Money" not in json.dumps(document) and "Line" not in json.dumps(document)


def test_cmp_5_shows_the_kind_that_is_referred_to() -> None:
    assert BY_RULE["CMP-5"]["Kinds"]["body"]["kinds"] == ["Draft"]
    assert "kinds" not in BY_RULE["CMP-6"]["Messages"]["body"]


def test_cmp_6_shows_the_messages() -> None:
    assert BY_RULE["CMP-6"]["Messages"]["body"]["messages"] == [
        {"name": "First", "sender": "a", "receiver": "b", "in": [], "out": ["id", "x"], "nil": []},
        {"name": "Second", "sender": "b", "receiver": "a", "in": ["id", "x"], "out": ["y"], "nil": ["z"]},
        {"name": "Third", "sender": "a", "receiver": "b", "in": ["id"], "out": ["z"], "nil": []},
    ]


def test_cmp_7_shows_a_composite() -> None:
    document = BY_RULE["CMP-7"]["Both"]
    assert sorted(BY_RULE["CMP-7"]) == ["Both", "Left", "Right"]
    # the members that are one have the names of their entries; each other member has its alias
    assert _names(document, "roles") == ["extra", "first", "l.b", "r.d"]
    assert _names(document, "parameters") == ["done", "id", "l.who", "value"]
    assert _names(document, "messages") == ["Close", "l.M", "r.N"]
    # Senior and Human: the one role has the role type that extends the other
    assert document["body"]["roles"][1] == {"name": "first", "type": "Senior"}
    # a message of an included protocol, with the names of the composite
    assert document["body"]["messages"][1] == {"name": "l.M", "sender": "first", "receiver": "l.b", "in": [], "out": ["id", "l.who", "value"], "nil": []}
    # the mark role, with the role's name in the composite
    assert _parameter(document, "l.who")["role"] == "l.b"
    # external only if each is: Left makes id, so the one key is not external
    assert _parameter(document, "id") == {"name": "id", "is": "out", "key": True, "type": {"type": "scalar", "name": "String"}}
    # String and String?: the optional type.  Private in both.  Personal in one.
    assert _parameter(document, "value") == {
        "name": "value", "is": "out", "key": False, "private": True, "personal": True,
        "type": {"type": "optional", "inner": {"type": "scalar", "name": "String"}},
    }
    # the declared annotations of each
    assert document["head"]["annotations"] == {"value": {"seen": None, "tag": 1}}


def test_cmp_8_shows_the_head() -> None:
    head = BY_RULE["CMP-8"]["Signup"]["head"]
    assert sorted(head) == ["annotations", "hash", "instructions", "roleTypes"]
    # Robot has no entry, so it is not under roleTypes; a word that is not true or false is a string
    assert head["roleTypes"] == {"Human": {"interactive": True, "level": 2, "mode": "fast", "label": "x y"}}
    # each line without its slashes and the white space at its ends; the empty last line is removed; Answer has no doc comment
    assert head["instructions"] == {"Ask": "Ask for an account.\nThe site answers later."}
    # an annotation with no argument has the value null; note has no declared annotation
    assert head["annotations"] == {"email": {"retention": {"days": 30}, "reviewed": None}}
    assert sorted(BY_RULE["CMP-6"]["Messages"]["head"]) == ["hash"]


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        sys.exit("usage: python tests/wire/test_charter_documents.py --write")
    VECTORS_PATH.write_text(json.dumps(build_vectors(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {VECTORS_PATH}")
