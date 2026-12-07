"""A protocol as a document (``charter.document``): a head and a body.

Decided on 2026-11-24 (``docs/founding.md``, "The language"): the protocol
document has a head and a body.  The body is the canonical form the hash is
taken of (``Protocol.to_body``); the head carries what is not
part of the protocol's identity.  These tests hold the reader and the writer
to it:

* every protocol in the charter files under ``tests/`` and ``specs/`` reads
  back from its body to a protocol with the same canonical form and the same
  hash, and from its whole document, as JSON text, with its instructions and
  the bodies of its role types;
* the order of the body's entries does not matter;
* the body's own shape is checked, each refusal naming what is wrong;
* the head: its hash is the hash of the body, what it carries changes no
  hash, and a head that does not fit its body is refused.

That the model refuses a body describing a protocol that breaks a rule is
``test_protocol_rules.py``'s.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from charter.ail import Charters
from charter.document import ProtocolDocument
from charter.ail import Charters
from charter.model.identity import FORM
from charter.model.protocol import Protocol
from charter.model.models import RuleBroken

ROOT = Path(__file__).parents[2]


def _corpus() -> list[tuple[str, Protocol]]:
    found: list[tuple[str, Protocol]] = []
    for path in sorted([*(ROOT / "tests").rglob("*.charter"), *(ROOT / "specs").rglob("*.charter")]):
        for name, protocol in Charters().compile(path.read_text()).items():
            found.append((f"{path.relative_to(ROOT)}:{name}", protocol))
    return found


def _compiled_document(where: str) -> dict[str, Any]:
    """The document that the compiler makes of the corpus entry *where*."""
    path, name = where.rsplit(":", 1)
    return Charters().documents((ROOT / path).read_text())[name]


CORPUS = _corpus()

GOOD = """protocol P {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; e: String @external; v: String; }
  messages {
    a -> b.Open { in id; in e; out v; }
  }
}
"""


def _good() -> dict[str, Any]:
    return Charters().compile(GOOD)["P"].to_body()


def test_the_corpus_is_not_empty() -> None:
    assert len(CORPUS) >= 40


@pytest.mark.parametrize(("where", "protocol"), CORPUS, ids=[w for w, _ in CORPUS])
def test_a_protocol_reads_back_from_its_canonical_form(where: str, protocol: Protocol) -> None:
    document = protocol.to_body()
    read = Protocol.from_body(document)
    assert read.to_body() == document
    assert read.content_hash == protocol.content_hash
    whole = ProtocolDocument(protocol).to_json()
    assert whole["body"] == document
    assert whole["head"]["hash"] == protocol.content_hash
    from_text = ProtocolDocument.from_text(json.dumps(whole)).protocol
    assert from_text.content_hash == protocol.content_hash
    # A protocol is the body and nothing else: what is read from a body is
    # equal to what is read from the document.
    assert from_text == read
    # The document that the compiler makes has the same body, and its head
    # comes back beside the protocol, as it was written.
    compiled = _compiled_document(where)
    assert compiled["body"] == document
    through_json = ProtocolDocument.from_json(json.loads(json.dumps(compiled)))
    assert through_json.protocol == read and through_json.head() == compiled["head"]


# -- one protocol has one body: a body is exactly the canonical form (decided on 2026-11-26) ---------


def _other_bodies() -> list[tuple[str, dict, str]]:
    """Bodies that describe the protocol of ``_good()`` and are not its
    canonical form, each with the rule of section 7 that it breaks and
    words of the refusal: ``DOC-10`` for a list that is not in the order of
    names, ``DOC-11`` for a member that the canonical form leaves out."""
    good = _good()
    v = next(i for i, p in enumerate(good["parameters"]) if p["name"] == "v")
    def with_parameter(**members):
        changed = json.loads(json.dumps(good))
        changed["parameters"][v].update(members)
        return changed
    return [
        ("the roles in another order", {**good, "roles": good["roles"][::-1]}, "DOC-10", "the body, 'roles': the list is not in the order of names"),
        ("the parameters in another order", {**good, "parameters": good["parameters"][::-1]}, "DOC-10",
         "the body, 'parameters': the list is not in the order of names"),
        ("the parameters of a message in another order", {**good, "messages": [{**m, "in": m["in"][::-1]} for m in good["messages"]]},
         "DOC-10", "', 'in': the list is not in the order of names"),
        ("a mark written as false", with_parameter(private=False), "DOC-11",
         f"the body is not the canonical form of protocol 'P': 'parameters[{v}].private' is written, and the canonical form leaves it out"),
        ("another mark written as false", with_parameter(nilable=False), "DOC-11",
         f"the body is not the canonical form of protocol 'P': 'parameters[{v}].nilable' is written, and the canonical form leaves it out"),
        ("no kind, written as an empty list", {**good, "kinds": []}, "DOC-11",
         "the body is not the canonical form of protocol 'P': 'kinds' is written, and the canonical form leaves it out"),
        ("no role type, written as an empty list", {**good, "roleTypes": []}, "DOC-11",
         "the body is not the canonical form of protocol 'P': 'roleTypes' is written, and the canonical form leaves it out"),
    ]


@pytest.mark.parametrize("case", range(7))
def test_a_body_that_is_not_the_canonical_form_is_not_read(case: int) -> None:
    name, body, rule, words = _other_bodies()[case]
    assert body != _good(), name
    with pytest.raises(RuleBroken) as refused:
        Protocol.from_body(body)
    assert refused.value.rules == [rule], name
    assert words in str(refused.value), name
    with pytest.raises(RuleBroken) as refused:
        ProtocolDocument.from_json({"head": {"hash": Protocol.from_body(_good()).content_hash}, "body": body}).protocol
    assert refused.value.rules == [rule], name


def test_a_body_that_breaks_both_rules_names_the_order_of_names() -> None:
    """A list out of order and a mark written as false: the order is
    checked first.  A comparison with the canonical form, member by member,
    would meet the mark first and name the wrong rule for it: the mark is
    on the parameter that the canonical form has at another position."""
    good = _good()
    body = json.loads(json.dumps({**good, "parameters": good["parameters"][::-1]}))
    body["parameters"][0]["private"] = False
    with pytest.raises(RuleBroken) as refused:
        Protocol.from_body(body)
    assert refused.value.rules == ["DOC-10"]


def test_the_fields_of_a_struct_in_another_order_are_refused() -> None:
    document = json.loads(json.dumps(_good()))
    fields = [{"name": "b", "type": {"type": "scalar", "name": "String"}}, {"name": "a", "type": {"type": "scalar", "name": "String"}}]
    document["parameters"][2]["type"] = {"type": "list", "item": {"type": "optional", "inner": {"type": "struct", "fields": fields}}}
    with pytest.raises(RuleBroken, match="the fields of a struct: the list is not in the order of names") as refused:
        Protocol.from_body(document)
    assert refused.value.rules == ["DOC-10"]
    document["parameters"][2]["type"]["item"]["inner"]["fields"] = fields[::-1]
    Protocol.from_body(document)


def test_the_canonical_form_of_a_protocol_is_read_and_is_its_own_canonical_form() -> None:
    protocol = Protocol.from_body(_good())
    assert protocol.to_body() == _good()
    assert ProtocolDocument(protocol).to_json()["body"] == _good()


def test_a_file_is_read_as_a_charter_or_as_a_document(tmp_path: Path) -> None:
    charter = tmp_path / "p.charter"
    charter.write_text(GOOD)
    document = tmp_path / "p.json"
    document.write_text(json.dumps(ProtocolDocument(Charters().compile(GOOD)["P"]).to_json()))
    assert Charters().read_file(charter).content_hash == Charters().read_file(document).content_hash


def test_a_member_written_twice_in_the_text_is_refused() -> None:
    text = json.dumps(ProtocolDocument(Charters().compile(GOOD)["P"]).to_json()).replace('"name": "P"', '"name": "P", "name": "Q"')
    assert text.count('"name": "Q"') == 1
    with pytest.raises(RuleBroken, match="the member 'name' is written twice in one object"):
        ProtocolDocument.from_text(text).protocol


@pytest.mark.parametrize(("change", "sentence"), [
    (lambda d: d.pop("messages"), "the body: the member 'messages' is missing"),
    (lambda d: d.update(note="x"), "the body: the member 'note' is not one a protocol document has"),
    (lambda d: d.update(form="another/1"), f"the body: the form 'another/1' is not '{FORM}', the one this reads"),
    (lambda d: d.update(roles={"a": "agent"}), "roles: a list is expected, not an object"),
    (lambda d: d["roles"][0].pop("type"), "a role: the member 'type' is missing"),
    (lambda d: d["parameters"][0].update(datatype={}), "a parameter: the member 'datatype' is not one a protocol document has"),
    (lambda d: d["parameters"][0].pop("key"), "a parameter: the member 'key' is missing"),
    (lambda d: d["parameters"][0].update(type={"type": "nothing"}), "parameter 'e': a type: the 'type' 'nothing' is not one a type has"),
    (lambda d: d["messages"][0].pop("nil"), "a message: the member 'nil' is missing"),
    (lambda d: d["messages"][0].update(instruction="x"), "a message: the member 'instruction' is not one a protocol document has"),
    (lambda d: d["messages"][0].update(out="v"), "message 'Open', 'out': a list is expected, not a string"),
], ids=[
    "a missing member", "an unknown member", "another form", "roles not a list", "a role without its type",
    "the legacy member of a parameter", "a parameter without its key flag", "an unknown type",
    "a message without nil", "an instruction", "an adornment not a list",
])
def test_the_shape_of_the_document_is_checked(change: Any, sentence: str) -> None:
    document = json.loads(json.dumps(_good()))
    change(document)
    with pytest.raises(RuleBroken) as refused:
        Protocol.from_body(document)
    assert sentence in str(refused.value)


def test_what_is_not_an_object_is_refused() -> None:
    with pytest.raises(RuleBroken, match="the body: an object is expected, not a list"):
        Protocol.from_body([])


def test_a_document_that_names_text_as_a_type_is_refused() -> None:
    """``Text`` is not a type: ``String`` is the one name for a string of any
    length (decided 2026-11-24).  The model refuses it, so the document does."""
    document = _good()
    typed = next(p for p in document["parameters"] if p["name"] == "v")
    assert typed["type"] == {"type": "scalar", "name": "String"}
    typed["type"] = {"type": "scalar", "name": "Text"}
    with pytest.raises(RuleBroken, match="Text"):
        Protocol.from_body(document)



# -- nothing is converted: each member has the JSON type the form gives it -------------------


@pytest.mark.parametrize(("change", "sentence"), [
    (lambda d: d["parameters"][0].update(key=1), "parameter 'e', key: true or false is expected, not a number"),
    (lambda d: d["parameters"][0].update(key="yes"), "parameter 'e', key: true or false is expected, not a string"),
    (lambda d: d["parameters"][0].update(key=None), "parameter 'e', key: true or false is expected, not null"),
    (lambda d: d["parameters"][2].update(private="no"), "parameter 'v', private: true or false is expected, not a string"),
    (lambda d: d["parameters"][2].update(nilable=0), "parameter 'v', nilable: true or false is expected, not a number"),
    (lambda d: d["parameters"][2].update(role=5), "parameter 'v', role: a string is expected, not a number"),
    (lambda d: d["parameters"][2].update(role=None), "parameter 'v', role: a string is expected, not null"),
    (lambda d: d["parameters"][2].update({"is": "maybe"}), "parameter 'v': 'is' is 'maybe', not in, out or nil"),
    (lambda d: d["parameters"][2].update({"is": True}), "parameter 'v', 'is': a string is expected, not a boolean"),
    (lambda d: d["parameters"][2].update(name=7), "a parameter, name: a string is expected, not a number"),
    (lambda d: d.update(name=3), "the body, name: a string is expected, not a number"),
    (lambda d: d["roles"][0].update(name=3), "a role, name: a string is expected, not a number"),
    (lambda d: d["roles"][0].update(type=["Agent"]), "role 'a', type: a string is expected, not a list"),
    (lambda d: d["messages"][0].update(name=7), "a message, name: a string is expected, not a number"),
    (lambda d: d["messages"][0].update(sender=1), "message 'Open', sender: a string is expected, not a number"),
    (lambda d: d["messages"][0].update(out=[1]), "message 'Open', a parameter under 'out': a string is expected, not a number"),
    (lambda d: d.update(kinds=[1]), "a kind: a string is expected, not a number"),
    (lambda d: d.update(kinds="Document"), "kinds: a list is expected, not a string"),
    (lambda d: d["parameters"][2].update(type="String"), "parameter 'v': a type: an object is expected, not a string"),
    (lambda d: d["parameters"][2].update(type={"type": 7}), "parameter 'v': a type, 'type': a string is expected, not a number"),
    # The earlier form of a type, with ``kind``, is refused as any type without ``type`` is.
    (lambda d: d["parameters"][2].update(type={"kind": "scalar", "name": "String"}), "parameter 'v': a type: the member 'type' is missing"),
    (lambda d: d["parameters"][2].update(type={"type": "scalar", "name": 7}), "parameter 'v': a scalar type, name: a string is expected, not a number"),
    (lambda d: d["parameters"][2].update(type={"type": "scalar", "name": "String", "of": "x"}),
     "parameter 'v': a type 'scalar': the member 'of' is not one a protocol document has"),
    (lambda d: d["parameters"][2].update(type={"type": "scalar", "name": "Decimal", "precision": True, "scale": 0}),
     "parameter 'v': Decimal, precision: a whole number is expected, not a boolean"),
    (lambda d: d["parameters"][2].update(type={"type": "enum", "values": ["a", 1]}),
     "parameter 'v': a value of an enumeration: a string is expected, not a number"),
    (lambda d: d["parameters"][2].update(type={"type": "enum", "values": "ab"}),
     "parameter 'v': an enumeration's values: a list is expected, not a string"),
    (lambda d: d["parameters"][2].update(type={"type": "optional"}),
     "parameter 'v': a type 'optional': the member 'inner' is missing"),
    (lambda d: d["parameters"][2].update(type={"type": "struct", "fields": [{"name": "n"}]}),
     "parameter 'v': a field of a struct: the member 'type' is missing"),
    (lambda d: d["parameters"][2].update(type={"type": "ref", "of": 9}),
     "parameter 'v': a reference type, of: a string is expected, not a number"),
], ids=[
    "key 1", "key yes", "key null", "private no", "nilable 0", "role 5", "role null", "is maybe", "is true",
    "a parameter named 7", "a protocol named 3", "a role named 3", "a role's type a list", "a message named 7",
    "a sender 1", "an adorned name 1", "a kind 1", "kinds a string", "a type that is a string", "a type 7",
    "a type with kind and no type", "a scalar named 7", "a member of another type", "a precision true", "an enumeration value 1",
    "enumeration values a string", "an optional with no inner", "a field of a struct with no type", "a reference to 9",
])
def test_a_member_of_another_json_type_is_refused(change: Any, sentence: str) -> None:
    """A reader that converted values would take ``"key": 1`` or
    ``"key": "yes"`` for ``true`` and give the same hash, and two
    implementations could disagree on whether a document is valid.  Nothing
    is converted: each of these is refused by the reader, naming the member
    and, where the kind is wrong, the JSON kind that was found."""
    document = json.loads(json.dumps(_good()))
    change(document)
    with pytest.raises(RuleBroken) as refused:
        Protocol.from_body(document)
    assert sentence in str(refused.value)


def test_true_and_false_are_read_as_written() -> None:
    document = json.loads(json.dumps(_good()))
    assert [p["name"] for p in document["parameters"]] == ["e", "id", "v"]
    document["parameters"][2].update(private=True)
    assert Protocol.from_body(document).parameter("v").private is True
    del document["parameters"][2]["private"]            # false is left out, never written
    document["parameters"][2].update(nilable=True)
    read = Protocol.from_body(document).parameter("v")
    assert (read.private, read.nilable) == (False, True)


# -- the head and the body -----------------------------------------------------------------

CARRIED = """roleType Human {{ interactive: {interactive}; desk: "{desk}"; }}
roleType Senior extends Human
protocol Review {{
  roles {{ author: Agent; reviewer: Senior; }}
  bindings {{ id: String @key; draft: String; verdict: String; }}
  messages {{
    /// {instruction}
    author -> reviewer.Submit {{ out id; out draft; }}
    reviewer -> author.Decide {{ in id; in draft; out verdict; }}
  }}
}}
"""


def _source(interactive: str = "true", desk: str = "north", instruction: str = "Send the draft for review.") -> str:
    return CARRIED.format(interactive=interactive, desk=desk, instruction=instruction)


def _carried(**said: str) -> Protocol:
    """The protocol: the body and nothing else."""
    return Charters().compile(_source(**said))["Review"]


def _compiled(**said: str) -> dict[str, Any]:
    """The document that the compiler makes: the body, and the head."""
    return Charters().documents(_source(**said))["Review"]


def _whole() -> dict[str, Any]:
    return json.loads(json.dumps(_compiled()))


def test_the_document_is_a_head_and_a_body() -> None:
    protocol = _carried()
    document = _compiled()
    assert set(document) == {"head", "body"}
    assert document["body"] == protocol.to_body()
    assert document["head"] == {
        "hash": protocol.content_hash,
        "roleTypes": {"Human": {"interactive": True, "desk": "north"}},
        "instructions": {"Submit": "Send the draft for review."},
    }


def test_the_head_holds_only_what_there_is_to_carry() -> None:
    """A role type with no body and a message with no instruction have no
    entry; a protocol with neither has a head of its hash alone."""
    plain = Charters().compile(GOOD)["P"]
    assert Charters().documents(GOOD)["P"]["head"] == {"hash": plain.content_hash}
    head = _compiled()["head"]
    assert "Senior" not in head["roleTypes"] and "Decide" not in head["instructions"]
    # The writer leaves out what is empty, whoever hands it over.
    written = ProtocolDocument(_carried(), {"roleTypes": {"Senior": {}}, "instructions": {"Decide": ""}, "annotations": {}}).to_json()
    assert written["head"] == {"hash": _carried().content_hash}


def test_the_document_reads_back_as_the_protocol_and_the_head_beside_it() -> None:
    protocol = _carried()
    read = ProtocolDocument.from_json(_whole())
    assert read.protocol.content_hash == protocol.content_hash
    assert read.head() == {
        "hash": protocol.content_hash,
        "roleTypes": {"Human": {"interactive": True, "desk": "north"}},
        "instructions": {"Submit": "Send the draft for review."},
    }
    # Written again from the two, it is the same document.
    content = {name: value for name, value in read.head().items() if name != "hash"}
    assert ProtocolDocument(read.protocol, content).to_json() == _compiled()


def test_a_protocol_is_the_body_and_nothing_else() -> None:
    """The body alone reads to the same protocol as the document does, and
    the protocol holds nothing of the head."""
    from_body = Protocol.from_body(_whole()["body"])
    assert from_body == ProtocolDocument.from_json(_whole()).protocol
    assert from_body.content_hash == _carried().content_hash
    for message in from_body.messages:
        assert not hasattr(message, "instruction")
    for role_type in from_body.role_types:
        assert not hasattr(role_type, "metadata")
    for parameter in from_body.parameters:
        assert not hasattr(parameter, "annotations")
    # Two charters that differ only in what the head carries compile to one protocol.
    assert _carried() == _carried(interactive="false", desk="south", instruction="Hand the draft over.")


@pytest.mark.parametrize("other", [
    {"interactive": "false"}, {"desk": "south"}, {"instruction": "Hand the draft over."},
], ids=["a role type's entry", "another entry", "an instruction"])
def test_what_the_head_carries_changes_no_hash(other: dict[str, str]) -> None:
    one, two = _compiled(), _compiled(**other)
    assert one["head"] != two["head"]
    assert one["body"] == two["body"]
    assert one["head"]["hash"] == two["head"]["hash"]


def test_a_head_changed_by_hand_is_read_and_the_hash_stays() -> None:
    document = _whole()
    document["head"]["roleTypes"]["Senior"] = {"level": 3, "ratio": 0.5}
    document["head"]["instructions"]["Decide"] = "Say yes or no."
    read = ProtocolDocument.from_json(document)
    assert read.protocol.content_hash == document["head"]["hash"]
    assert read.head()["roleTypes"]["Senior"] == {"level": 3, "ratio": 0.5}
    assert read.head()["instructions"]["Decide"] == "Say yes or no."


@pytest.mark.parametrize(("change", "sentence"), [
    (lambda d: d.pop("head"), "the document: the member 'head' is missing"),
    (lambda d: d.pop("body"), "the document: the member 'body' is missing"),
    (lambda d: d.update(verdict={}), "the document: the member 'verdict' is not one a protocol document has"),
    (lambda d: d.update(head=[]), "the head: an object is expected, not a list"),
    (lambda d: d["head"].pop("hash"), "the head: the member 'hash' is missing"),
    (lambda d: d["head"].update(note="x"), "the head: the member 'note' is not one a protocol document has"),
    (lambda d: d["head"].update(hash="sha256:" + "0" * 64), "is not the hash of the body"),
    (lambda d: d["body"].update(name="Audit"), "is not the hash of the body"),
    (lambda d: d["head"].update(roleTypes=[]), "the head, 'roleTypes': an object is expected, not a list"),
    (lambda d: d["head"]["roleTypes"].update(Robot={"fast": True}), "the head: the role type 'Robot' is not one the body declares"),
    (lambda d: d["head"]["roleTypes"].update(Agent={"fast": True}), "the head: the role type 'Agent' is not one the body declares"),
    (lambda d: d["head"]["roleTypes"].update(Human=[1]), "the head, the role type 'Human': an object is expected, not a list"),
    (lambda d: d["head"]["roleTypes"]["Human"].update(desk=None), "desk"),
    (lambda d: d["head"]["roleTypes"]["Human"].update(desk=["north"]), "desk"),
    (lambda d: d["head"]["roleTypes"]["Human"].update({"two words": 1}), "the entry name 'two words' is not a letter, then letters, digits and '_'"),
    (lambda d: d["head"].update(instructions=[]), "the head, 'instructions': an object is expected, not a list"),
    (lambda d: d["head"]["instructions"].update(Reject="No."), "the head: the message 'Reject' is not one the body has"),
    (lambda d: d["head"]["instructions"].update(Submit=7), "the head: the instruction of 'Submit' is not a string"),
], ids=[
    "no head", "no body", "a third member", "a head that is a list", "no hash", "an unknown member of the head",
    "another hash", "a body changed under its hash", "role types not an object", "a role type the body lacks",
    "the built-in type", "a body that is a list", "an entry that is null", "an entry that is a list",
    "an entry name a charter cannot write", "instructions not an object", "a message the body lacks",
    "an instruction that is a number",
])
def test_a_head_that_does_not_fit_is_refused(change: Any, sentence: str) -> None:
    document = _whole()
    change(document)
    with pytest.raises(RuleBroken) as refused:
        ProtocolDocument.from_json(document).protocol
    assert sentence in str(refused.value)


def test_a_body_handed_in_as_a_document_is_refused() -> None:
    with pytest.raises(RuleBroken, match="the document: the member 'body' is missing"):
        ProtocolDocument.from_json(_whole()["body"]).protocol
    with pytest.raises(RuleBroken, match="the body: the member 'form' is missing"):
        Protocol.from_body(_whole())


def test_a_file_that_holds_a_body_alone_is_refused(tmp_path: Path) -> None:
    alone = tmp_path / "p.json"
    alone.write_text(json.dumps(_good()))
    with pytest.raises(RuleBroken, match="the document: the member 'body' is missing"):
        Charters().read_file(alone)


# -- what the review of 2026-11-26 found: a port that follows the reader must refuse the same -----------


@pytest.mark.parametrize("member", ["precision", "scale"])
def test_a_member_written_as_null_is_refused_and_not_read_as_left_out(member: str) -> None:
    """``"precision": null`` used to be read as no precision, so one protocol
    had two bodies and both gave one hash; a reader that tells null from
    absent would have refused it.  A member with no value is left out: the
    member is read as the kind the form gives it, and no kind is null."""
    document = json.loads(json.dumps(_good()))
    document["parameters"][2]["type"] = {"type": "scalar", "name": "Decimal", member: None}
    with pytest.raises(RuleBroken, match=f"Decimal, {member}: a whole number is expected, not null") as refused:
        Protocol.from_body(document)
    assert refused.value.rules == ["DOC-9"]


BODY_MEMBERS_THAT_CAN_BE_LEFT_OUT = [
    ("kinds", lambda d: d.update(kinds=None), "DOC-7"),
    ("roleTypes", lambda d: d.update(roleTypes=None), "DOC-7"),
    ("role", lambda d: d["parameters"][2].update(role=None), "DOC-8"),
    ("private", lambda d: d["parameters"][2].update(private=None), "DOC-8"),
    ("nilable", lambda d: d["parameters"][2].update(nilable=None), "DOC-8"),
    ("personal", lambda d: d["parameters"][2].update(personal=None), "DOC-8"),
    ("precision", lambda d: d["parameters"][2].update(type={"type": "scalar", "name": "Decimal", "precision": None, "scale": 2}), "DOC-9"),
    ("scale", lambda d: d["parameters"][2].update(type={"type": "scalar", "name": "Decimal", "precision": 4, "scale": None}), "DOC-9"),
]


@pytest.mark.parametrize(("member", "change", "rule"), BODY_MEMBERS_THAT_CAN_BE_LEFT_OUT, ids=[m for m, _, _ in BODY_MEMBERS_THAT_CAN_BE_LEFT_OUT])
def test_each_member_that_can_be_left_out_is_refused_when_it_is_null(member: str, change: Any, rule: str) -> None:
    """Every member of a body that the form lets a writer leave out, written
    as ``null``.  None is read as left out."""
    document = json.loads(json.dumps(_good()))
    change(document)
    with pytest.raises(RuleBroken, match="not null") as refused:
        Protocol.from_body(document)
    assert refused.value.rules == [rule]


@pytest.mark.parametrize("member", ["roleTypes", "instructions", "annotations", "verdicts"])
def test_each_member_of_the_head_is_refused_when_it_is_null(member: str) -> None:
    protocol = Protocol.from_body(_good())
    rule = {"roleTypes": "DOC-14", "instructions": "DOC-15", "annotations": "DOC-16", "verdicts": "DOC-17"}[member]
    with pytest.raises(RuleBroken, match="not null") as refused:
        ProtocolDocument.from_json({"head": {"hash": protocol.content_hash, member: None}, "body": _good()})
    assert refused.value.rules == [rule]
    with pytest.raises(RuleBroken, match="not null") as refused:
        ProtocolDocument(protocol, {member: None})    # type: ignore[misc]
    assert refused.value.rules == [rule]


@pytest.mark.parametrize(("where", "sentence"), [
    (("messages", 0), "a message, name: a string is expected, not a list"),
    (("parameters", 2), "a parameter, name: a string is expected, not a list"),
])
def test_a_name_that_is_not_a_string_is_refused_in_words(where: tuple[str, int], sentence: str) -> None:
    """A name that is a list was used to look something up before anything
    had checked it, which raised Python's own ``TypeError``."""
    document = json.loads(json.dumps(_good()))
    document[where[0]][where[1]]["name"] = ["a", "list"]
    with pytest.raises(RuleBroken, match=sentence):
        Protocol.from_body(document)


def test_the_loader_from_text_refuses_what_a_loader_must() -> None:
    """``CONF-4`` of the specification, from the text of a document: no safe
    verdict, a member written twice, and a word that is not JSON are each
    refused by the one function."""
    from charter.document import load_text
    from charter.verifier.verdict import verdict

    protocol = Charters().compile(GOOD)["P"]
    with pytest.raises(RuleBroken, match="is not shown safe: its document holds no verdict"):
        load_text(json.dumps(ProtocolDocument(protocol).to_json()))
    safe = json.dumps(ProtocolDocument(protocol, {"verdicts": [verdict(protocol, max_states=3_000)]}).to_json())
    assert load_text(safe).content_hash == protocol.content_hash
    with pytest.raises(RuleBroken, match="the member 'head' is written twice in one object"):
        load_text(safe.replace('{"head":', '{"head": 1, "head":', 1))
    for word in ("NaN", "Infinity", "-Infinity"):
        with pytest.raises(RuleBroken, match=f"{word} is not a JSON value"):
            ProtocolDocument.from_text(f'{{"head": {word}}}').protocol


# -- what the document reader and the loader are built on ------------------------------------


def test_the_document_reader_imports_the_model_and_nothing_of_the_verifier_or_the_language() -> None:
    """The loader is a conformance class and the verifier is not.  So the
    document reader, with the form of a verdict (``charter.document.verdict``),
    reads the model and nothing else of the project: a loader can be read,
    and ported, without the verifier and without the language."""
    import ast

    folder = ROOT / "src" / "charter" / "document"
    files = sorted(folder.glob("*.py"))
    assert [f.name for f in files] == ["__init__.py", "document.py", "loader.py", "types.py", "verdict.py"]
    packages: set[str] = set()
    for file in files:
        tree = ast.parse(file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                assert not node.level, "the document reader names what it imports in full"
                if node.module.startswith("charter"):
                    packages.add(".".join(node.module.split(".")[:2]))
            elif isinstance(node, ast.Import):
                assert not [a.name for a in node.names if a.name.startswith("charter")]
    assert packages == {"charter.model", "charter.document"}


def test_loading_the_document_reader_loads_no_module_of_the_verifier() -> None:
    """Asked of a new interpreter, so that what other tests loaded does not
    count."""
    import subprocess
    import sys

    script = (
        "import sys; import charter.document; "
        "print(sorted(m for m in sys.modules if m.startswith(('charter.verifier', 'charter.ail', 'charter.engine', 'charter.adapters'))))"
    )
    done = subprocess.run(
        [sys.executable, "-B", "-c", script], capture_output=True, text=True, timeout=60,
        env={"PYTHONPATH": str(ROOT / "src")},
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "[]"
