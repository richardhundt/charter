"""Role types: ``Agent`` is built in and is the top type; every other is declared.

Decided on 2026-11-24 (``docs/founding.md``, "The language"):

* ``Agent`` is the one built-in role type.  A charter may say ``a: Agent``
  with no declaration.  ``User``, ``Logic`` and ``Service`` are not built in.
* Any other role type is declared with ``roleType``, in the charter or in a
  library.  It extends ``Agent`` or another declared type; ``extends Agent``
  may be left out.
* A type that is neither ``Agent`` nor declared is refused, so a mistyped
  name is noticed.
* A role's declared type is part of the protocol's identity: the canonical
  form carries each role's type by name, and the declared types the roles
  name with the type each extends.  A declaration no role uses is not part
  of it.
* Under composition, two roles that are merged must have equal types or one
  must extend the other, and the merged role takes the more specific.

Nothing in the rules, the verifier or the engine reads a role's type.
"""

from __future__ import annotations

from typing import Any

import pytest

from flint.ail import CannotPrint, CharterError, compile_charter, compile_documents, library_from_sources, to_charter
from flint.document import protocol_document, protocol_from_body
from flint.model.identity import canonical_form, content_hash
from flint.model.models import AGENT, Protocol, RoleTypeDefinition, RuleBroken

BODY = """
  bindings { id: String @key; v: String; }
  messages { a -> b.M { out id; out v; } }
}
"""


def _charter(roles: str, declarations: str = "") -> str:
    return f"{declarations}\nprotocol P {{\n  roles {{ {roles} }}{BODY}"


def _compile(roles: str, declarations: str = "") -> Protocol:
    return compile_charter(_charter(roles, declarations))["P"]


def _types(protocol: Protocol) -> dict[str, str]:
    return {r.name: r.type for r in protocol.roles}


def _entries(roles: str, declarations: str = "") -> dict[str, Any]:
    """The entries of the role types, as the head of the compiled document
    holds them: by the type's name, and no member when there is none."""
    return compile_documents(_charter(roles, declarations))["P"]["head"].get("roleTypes", {})


# -- Agent is built in; nothing else is ---------------------------------------------------


def test_agent_needs_no_declaration() -> None:
    protocol = _compile("a: Agent; b: Agent;")
    assert _types(protocol) == {"a": AGENT, "b": AGENT}
    assert protocol.role_types == []
    assert "roleTypes" not in canonical_form(protocol)


@pytest.mark.parametrize("name", ["User", "Logic", "Service", "Agnet", "agent"])
def test_a_type_neither_agent_nor_declared_is_refused(name: str) -> None:
    with pytest.raises(CharterError, match=f"unknown role type '{name}'") as refused:
        _compile(f"a: {name}; b: Agent;")
    assert refused.value.rules == ["ROL-1"]


def test_agent_cannot_be_declared() -> None:
    with pytest.raises(CharterError, match="roleType 'Agent' is already declared") as refused:
        _compile("a: Agent; b: Agent;", "roleType Agent { }")
    assert refused.value.rules == ["ROL-2"]


# -- a declared type; `extends Agent` may be left out --------------------------------------


@pytest.mark.parametrize("declaration", [
    "roleType Human",
    "roleType Human { }",
    "roleType Human extends Agent",
    "roleType Human extends Agent { }",
    "roleType Human { interactive: true; }",
], ids=["bare", "bare with a body", "extends Agent", "extends Agent with a body", "with metadata"])
def test_every_spelling_of_a_type_under_agent_is_one_protocol(declaration: str) -> None:
    protocol = _compile("a: Human; b: Agent;", declaration)
    assert _types(protocol) == {"a": "Human", "b": AGENT}
    assert canonical_form(protocol)["roleTypes"] == [{"name": "Human", "extends": AGENT}]
    assert content_hash(protocol) == content_hash(_compile("a: Human; b: Agent;", "roleType Human"))


def test_a_declared_type_keeps_its_name_and_its_chain() -> None:
    protocol = _compile("a: Senior; b: Agent;", "roleType Human\nroleType Senior extends Human")
    assert _types(protocol) == {"a": "Senior", "b": AGENT}
    assert canonical_form(protocol)["roleTypes"] == [
        {"name": "Human", "extends": AGENT},
        {"name": "Senior", "extends": "Human"},
    ]
    assert protocol.role_type_chain("Senior") == ["Senior", "Human", AGENT]
    assert protocol.role_type_chain(AGENT) == [AGENT]


def test_a_type_declared_in_a_library_is_known() -> None:
    library = library_from_sources("roleType Human\nroleType API")
    protocol = compile_charter(_charter("a: Human; b: API;"), library)["P"]
    assert _types(protocol) == {"a": "Human", "b": "API"}
    with pytest.raises(CharterError, match="unknown role type 'Robot'"):
        compile_charter(_charter("a: Robot; b: API;"), library)


def test_a_type_that_extends_an_unknown_type_or_itself_is_refused() -> None:
    with pytest.raises(CharterError, match="unknown role type 'Person'"):
        _compile("a: Human; b: Agent;", "roleType Human extends Person")
    with pytest.raises(CharterError, match="extends itself"):
        _compile("a: Human; b: Agent;", "roleType Human extends Other\nroleType Other extends Human")


# -- a role's type is part of the protocol's identity ---------------------------------------


def test_a_narrower_type_is_another_protocol() -> None:
    general = _compile("a: Agent; b: Agent;", "roleType Human")
    narrowed = _compile("a: Human; b: Agent;", "roleType Human")
    assert content_hash(general) != content_hash(narrowed)


def test_a_declaration_no_role_uses_is_not_part_of_the_protocol() -> None:
    assert content_hash(_compile("a: Agent; b: Agent;", "roleType Human")) == content_hash(_compile("a: Agent; b: Agent;"))
    used = _compile("a: Human; b: Agent;", "roleType Human\nroleType Robot")
    assert canonical_form(used)["roleTypes"] == [{"name": "Human", "extends": AGENT}]


def test_the_printer_and_the_document_keep_the_types() -> None:
    protocol = _compile("a: Senior; b: Agent;", "roleType Human\nroleType Senior extends Human")
    printed = to_charter(protocol)
    assert printed.splitlines()[:2] == ["roleType Human { }", "roleType Senior extends Human { }"]
    assert compile_charter(printed)["P"] == protocol
    assert content_hash(protocol_from_body(canonical_form(protocol))) == content_hash(protocol)


# -- a role type's body travels with the protocol, outside its identity ---------------------


def test_the_body_of_a_declaration_is_kept_and_changes_no_hash() -> None:
    """Decided on 2026-11-24: "Carry it, outside the hash."  A caller can read
    the body to route by type; changing it does not change the protocol."""
    roles = "a: Human; b: Agent;"
    first = 'roleType Human { interactive: true; desk: "north"; level: 3; ratio: 0.5; }'
    second = "roleType Human { interactive: false; }"
    plain, one, two = _compile(roles, "roleType Human"), _compile(roles, first), _compile(roles, second)
    assert _entries(roles, first) == {"Human": {"interactive": True, "desk": "north", "level": 3, "ratio": 0.5}}
    assert _entries(roles, second) == {"Human": {"interactive": False}}
    assert _entries(roles, "roleType Human") == {}
    assert content_hash(one) == content_hash(two) == content_hash(plain)
    assert canonical_form(one) == canonical_form(plain)
    # The entries are in the head and not on the model: the three are one protocol.
    assert one == two == plain


def test_the_body_of_a_type_in_a_library_is_kept() -> None:
    library = library_from_sources("roleType Human { interactive: true; }\nroleType Senior extends Human { level: 2; }")
    document = compile_documents(_charter("a: Senior; b: Agent;"), library)["P"]
    assert document["head"]["roleTypes"] == {"Human": {"interactive": True}, "Senior": {"level": 2}}


def test_the_printer_writes_the_body_and_it_compiles_back() -> None:
    roles, declared = "a: Human; b: Agent;", 'roleType Human { ratio: 0.5; interactive: true; label: "a \\"b\\" c"; level: -3; }'
    protocol = _compile(roles, declared)
    document = compile_documents(_charter(roles, declared))["P"]
    printed = to_charter(protocol, document["head"])
    assert printed.splitlines()[0] == 'roleType Human { interactive: true; label: "a \\"b\\" c"; level: -3; ratio: 0.5; }'
    assert compile_documents(printed)["P"] == document
    # Without the head the printer writes the type with no entry.
    assert to_charter(protocol).splitlines()[0] == "roleType Human { }"


def test_an_entry_written_twice_in_a_body_is_refused() -> None:
    with pytest.raises(CharterError, match="roleType 'Human' gives the entry 'level' twice") as refused:
        _compile("a: Human; b: Agent;", "roleType Human { level: 1; level: 2; }")
    assert refused.value.rules == ["CONF-8"]


def test_a_number_the_charter_cannot_write_is_refused_by_the_printer() -> None:
    protocol = _compile("a: Human; b: Agent;", "roleType Human")
    # A head can hold a number that a charter has no way to write.
    document = protocol_document(protocol, {"roleTypes": {"Human": {"tiny": 1e-9}}})
    assert document["head"]["hash"] == content_hash(protocol)
    with pytest.raises(CannotPrint, match="charter has no way to write the number 1e-09"):
        to_charter(protocol, document["head"])


@pytest.mark.parametrize(("metadata", "sentence"), [
    ({"two words": 1}, "the entry name 'two words' is not a letter, then letters, digits and '_'"),
    ({"level": float("inf")}, "the entry 'level' is not a finite number"),
    ({"level": None}, "level"),
    ({"level": [1]}, "level"),
], ids=["a name with a space", "an infinite number", "null", "a list"])
def test_the_document_refuses_entries_a_charter_cannot_write(metadata: dict[str, Any], sentence: str) -> None:
    """The entries of a role type are in the head, so the document part
    checks them, when it writes a document and when it reads one."""
    protocol = _compile("a: Human; b: Agent;", "roleType Human")
    with pytest.raises(RuleBroken, match=sentence) as refused:
        protocol_document(protocol, {"roleTypes": {"Human": metadata}})
    assert refused.value.rules == ["CONF-1"]


# -- the model refuses a document that breaks the rules ------------------------------------


def _document(**changes: Any) -> dict[str, Any]:
    return {**canonical_form(_compile("a: Human; b: Agent;", "roleType Human")), **changes}


@pytest.mark.parametrize(("changes", "sentence"), [
    ({"roleTypes": []}, "Role 'a': the role type 'Human' is neither 'Agent' nor declared"),
    ({"roleTypes": [{"name": "Human", "extends": "Agent"}] * 2}, "Role type 'Human' is declared twice"),
    ({"roleTypes": [{"name": "Human", "extends": "Agent"}, {"name": "Agent", "extends": "Agent"}]},
     "Role type 'Agent' is built in and cannot be declared"),
    ({"roleTypes": [{"name": "Human", "extends": "Person"}]},
     "Role type 'Human' extends 'Person', which is neither 'Agent' nor declared"),
    ({"roleTypes": [{"name": "Human", "extends": "Other"}, {"name": "Other", "extends": "Human"}]},
     "Role type 'Human' extends itself"),
], ids=["a role of an undeclared type", "a type declared twice", "Agent declared", "an unknown parent", "a cycle"])
def test_the_model_refuses_role_types_that_do_not_line_up(changes: dict[str, Any], sentence: str) -> None:
    with pytest.raises(ValueError, match=sentence):
        protocol_from_body(_document(**changes))


def test_a_role_type_entry_has_exactly_its_two_members() -> None:
    with pytest.raises(ValueError, match="a role type: the member 'extends' is missing"):
        protocol_from_body(_document(roleTypes=[{"name": "Human"}]))
    with pytest.raises(ValueError, match="a role type: the member 'meta' is not one a protocol document has"):
        protocol_from_body(_document(roleTypes=[{"name": "Human", "extends": "Agent", "meta": {}}]))


# -- composition: merged roles take the more specific type ---------------------------------

PARTS = """
roleType Human
roleType Robot

protocol Left {{
  roles {{ a: {left}; b: Agent; }}
  bindings {{ id: String @key; v: String; }}
  messages {{ a -> b.M {{ out id; out v; }} }}
}}

protocol Right {{
  roles {{ c: {right}; d: Agent; }}
  bindings {{ id: String @key @external; w: String; }}
  messages {{ c -> d.N {{ in id; out w; }} }}
}}
"""

BOTH = """
protocol Both {
  include Left as l;
  include Right as r;
  aliases {
    first: l.a | r.c;
    id: l.id | r.id;
  }
}
"""


@pytest.mark.parametrize(("left", "right", "merged"), [
    ("Agent", "Agent", "Agent"),
    ("Agent", "Human", "Human"),
    ("Human", "Agent", "Human"),
    ("Human", "Human", "Human"),
])
def test_merged_roles_take_the_more_specific_type(left: str, right: str, merged: str) -> None:
    both = compile_charter(BOTH, library_from_sources(PARTS.format(left=left, right=right)))["Both"]
    assert _types(both)["first"] == merged


def test_merged_roles_of_unrelated_types_are_refused() -> None:
    with pytest.raises(CharterError, match="role 'first' aliases incompatible role types 'Human' and 'Robot'") as refused:
        compile_charter(BOTH, library_from_sources(PARTS.format(left="Human", right="Robot")))
    assert refused.value.rules == ["CONF-8"]
