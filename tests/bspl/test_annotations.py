"""Annotations: named, passed through as data, and ``@personal``.

Decided on 2026-11-25 (``docs/founding.md``, "The language").  A charter may
declare annotations of its own, ``annotation retention;``, and a binding then
carries one as ``@retention`` or ``@retention(<JSON>)``.  The compiler passes
it through and reads nothing into it: it is not on the model, it travels in
the head of the protocol's document, and it is no part of the protocol's hash.
``@personal`` is built in: a personal parameter is never a key, and the mark
is part of the hash.  Nothing registers with the compiler: whoever checks a
protocol by its annotations runs a function of their own over it.
"""

from __future__ import annotations

from typing import Any

import pytest

from flint.ail import CharterError, Charters, Printer
from flint.document import load, ProtocolDocument
from flint.engine import Engine
from flint.model.protocol import Protocol
from flint.model.models import BUILTIN_ANNOTATIONS, Adornment, ParameterDefinition
from flint.verifier.verdict import verdict

CHARTER = """annotation retention;
annotation purpose;
annotation reviewed;

protocol Signup {
  roles { visitor: Agent; desk: Agent; }
  bindings {
    id: String @key;
    email: String @personal @retention({"days": 30, "basis": "contract"}) @purpose("support");
    note: String @purpose @reviewed(true);
    welcome: String;
  }
  messages {
    visitor -> desk.Ask { out id; out email; out note; }
    desk -> visitor.Welcome { in id; in email; out welcome; }
  }
}
"""


def _signup(source: str = CHARTER) -> Protocol:
    return Charters().compile(source)["Signup"]


def _refused(source: str) -> str:
    with pytest.raises(CharterError) as raised:
        Charters().compile(source)
    return f"{raised.value.rules[0]}: {raised.value.message}"


def _parameter(protocol: Protocol, name: str) -> ParameterDefinition:
    return next(p for p in protocol.parameters if p.name == name)


def _document(source: str = CHARTER, name: str = "Signup") -> dict[str, Any]:
    """The protocol document that the compiler makes of *source*."""
    return Charters().documents(source)[name]


def _annotations(source: str = CHARTER, name: str = "Signup") -> dict[str, Any]:
    """The annotations in the head of that document, by parameter."""
    return _document(source, name)["head"].get("annotations", {})


def _printed(source: str = CHARTER) -> str:
    """The charter printed back from the protocol and the head of its document."""
    return Printer(_signup(source), _document(source)["head"]).text()


# -- an annotation the charter declares is passed through ---------------------------------------------


def test_a_declared_annotation_is_on_the_parameter_with_its_json_argument() -> None:
    carried = _annotations()
    assert sorted(carried) == ["email", "note"]                 # 'id' and 'welcome' carry none and are not listed
    assert carried["email"] == {"retention": {"days": 30, "basis": "contract"}, "purpose": "support"}
    assert carried["note"] == {"purpose": None, "reviewed": True}      # none, and true: two things
    # They are in the head and not on the model.
    assert not hasattr(_parameter(_signup(), "email"), "annotations")


@pytest.mark.parametrize(("written", "argument"), [
    ('@purpose("support")', "support"),
    ("@purpose(30)", 30),
    ("@purpose(-1.5)", -1.5),
    ("@purpose(false)", False),
    ('@purpose(["a", 1, null])', ["a", 1, None]),
    ('@purpose({"a": {"b": [1, 2]}, "c": null})', {"a": {"b": [1, 2]}, "c": None}),
    ('@purpose("a (b) \\"c\\" \\\\ é \\u00e9 )")', 'a (b) "c" \\ é é )'),
    ('@purpose({"paren": ")", "brace": "}"})', {"paren": ")", "brace": "}"}),
    ("@purpose", None),
], ids=["a string", "a whole number", "a fraction", "false", "a list", "an object", "quotes and parens in a string",
        "a closing paren in a string", "no argument"])
def test_an_argument_is_one_json_value_and_prints_back_as_it_was(written: str, argument: Any) -> None:
    source = CHARTER.replace("note: String @purpose @reviewed(true);", f"note: String {written};")
    assert _annotations(source)["note"] == {"purpose": argument}
    assert Charters().documents(_printed(source))["Signup"] == _document(source)


def test_what_is_not_a_declared_annotation_is_refused() -> None:
    assert _refused(CHARTER.replace("welcome: String;", "welcome: String @ui;")) == (
        "CONF-8: binding 'welcome': unknown annotation '@ui'; "
        "one that is not built in is declared first, as in 'annotation ui;'"
    )
    # a misspelt built-in is an error, not a silent tag
    assert _refused(CHARTER.replace("welcome: String;", "welcome: String @privat;")).startswith(
        "CONF-8: binding 'welcome': unknown annotation '@privat'"
    )
    assert _refused(CHARTER.replace("@purpose @reviewed(true)", "@purpose @purpose")) == (
        "CONF-8: binding 'note': '@purpose' is written twice"
    )
    assert _refused(CHARTER.replace('@purpose("support")', "@purpose(support)")) == (
        "CONF-8: binding 'email': the argument of '@purpose' is one JSON value, not 'support'"
    )
    assert _refused(CHARTER.replace('@purpose("support")', '@purpose("a", "b")')) == (
        "CONF-8: binding 'email': the argument of '@purpose' is one JSON value, not '\"a\", \"b\"'"
    )
    assert _refused(CHARTER.replace("@reviewed(true)", "@reviewed(null)")) == (
        "CONF-8: binding 'note': '@reviewed(null)' has no argument; write '@reviewed'"
    )
    assert _refused(CHARTER.replace("annotation purpose;", "annotation purpose;\nannotation purpose;")) == (
        "CONF-8: annotation 'purpose' is already declared"
    )


@pytest.mark.parametrize("name", sorted(BUILTIN_ANNOTATIONS))
def test_a_built_in_annotation_is_not_one_to_declare(name: str) -> None:
    assert _refused(f"annotation {name};\n" + CHARTER) == f"CONF-8: annotation '{name}' is a built-in annotation"


def test_an_annotation_declared_in_a_library_is_one_annotation() -> None:
    library = Charters("annotation retention;\nannotation purpose;\nannotation reviewed;\n")
    body = CHARTER.split("\n\n", 1)[1]                      # the protocol, without its own declarations
    assert "annotation" not in body
    assert _refused(body).startswith("CONF-8")
    assert library.compile(body)["Signup"] == _signup()
    # declared here and in the library: nominal, without a body, so one annotation
    assert library.compile(CHARTER)["Signup"] == _signup()


# -- what travels where ------------------------------------------------------------------------------


def test_a_passed_through_annotation_is_no_part_of_the_hash_and_travels_in_the_head() -> None:
    signup = _signup()
    without = (
        CHARTER.replace(' @retention({"days": 30, "basis": "contract"}) @purpose("support")', "")
        .replace(" @purpose @reviewed(true)", "")
    )
    bare = _signup(without)
    assert _annotations(without) == {} and _parameter(bare, "email").personal
    assert signup.content_hash == bare.content_hash
    assert signup.to_body() == bare.to_body()
    # A protocol is the body and nothing else: the two are one protocol.
    assert signup == bare
    document = _document()
    assert document["head"] == {
        "hash": signup.content_hash,
        "annotations": {
            "email": {"retention": {"days": 30, "basis": "contract"}, "purpose": "support"},
            "note": {"purpose": None, "reviewed": True},
        },
    }
    assert "annotations" not in _document(without)["head"]
    assert "annotations" not in ProtocolDocument(signup).to_json()["head"]      # the writer is handed no head content here
    whole = ProtocolDocument.from_json(document)
    read = whole.protocol
    assert whole.head() == document["head"] and "verdicts" not in whole.head()
    assert ProtocolDocument(read, {"annotations": whole.head()["annotations"]}).to_json() == document
    # the body alone reads to the same protocol
    assert Protocol.from_body(document["body"]) == read


@pytest.mark.parametrize(("annotations", "sentence"), [
    ([], "the head, 'annotations'"),
    ({"email": []}, "the head, the annotations of 'email'"),
    ({"phone": {"purpose": "x"}}, "the head: the parameter 'phone' is not one the body has"),
    ({"email": {}}, "the head: 'email' is listed under 'annotations' and carries none"),
    ({"email": {"private": None}}, "parameter 'email': '@private' is a built-in annotation, not one to pass through"),
    ({"email": {"personal": None}}, "parameter 'email': '@personal' is a built-in annotation, not one to pass through"),
    ({"email": {"not a name": 1}}, "parameter 'email': an annotation's name is a letter, then letters, digits and '_', not 'not a name'"),
], ids=["not an object", "a parameter's not an object", "an unknown parameter", "none carried", "a built-in name",
        "personal through the head", "not an identifier"])
def test_a_head_whose_annotations_are_not_annotations_is_refused(annotations: Any, sentence: str) -> None:
    document = _document()
    document["head"]["annotations"] = annotations
    with pytest.raises(ValueError, match=sentence):
        ProtocolDocument.from_json(document)


def test_the_printer_declares_each_annotation_once_ahead_of_the_protocol() -> None:
    text = _printed()
    assert text.splitlines()[:4] == ["annotation purpose;", "annotation retention;", "annotation reviewed;", ""]
    assert '    email: String @personal @purpose("support") @retention({"basis": "contract", "days": 30});' in text
    assert "    note: String @purpose @reviewed(true);" in text
    assert Charters().compile(text)["Signup"] == _signup()
    assert _printed(text) == text
    # Without the head the printer writes the protocol alone.
    assert "annotation" not in Printer(_signup()).text() and "@purpose" not in Printer(_signup()).text()


# -- @personal -------------------------------------------------------------------------------------------


def test_personal_is_on_the_parameter_and_part_of_the_hash() -> None:
    signup = _signup()
    assert [p.name for p in signup.parameters if p.personal] == ["email"]
    plain = _signup(CHARTER.replace(" @personal", ""))
    assert not _parameter(plain, "email").personal
    assert signup.content_hash != plain.content_hash
    by_name = {p["name"]: p for p in signup.to_body()["parameters"]}
    assert by_name["email"] == {"name": "email", "is": "out", "key": False, "type": {"type": "scalar", "name": "String"}, "personal": True}
    assert "personal" not in by_name["welcome"]              # absent when it is not, so other protocols keep their hash
    assert _parameter(Protocol.from_body(signup.to_body()), "email").personal


def test_a_personal_parameter_is_never_a_key() -> None:
    sentence = "a key is read by every step and can never be withheld, so it cannot be personal"
    assert _refused(CHARTER.replace("id: String @key;", "id: String @key @personal;")) == f"PAR-5: parameter 'id': {sentence}"
    with pytest.raises(ValueError, match=f"parameter 'id': {sentence}"):
        ParameterDefinition(name="id", key=True, personal=True)
    body = _signup().to_body()
    for entry in body["parameters"]:
        if entry["name"] == "id":
            entry["personal"] = True
    with pytest.raises(ValueError, match=f"parameter 'id': {sentence}"):
        Protocol.from_body(body)
    for wrong in ("yes", 1, None):
        with pytest.raises(ValueError, match="parameter 'email', personal: true or false is expected"):
            ParameterDefinition(name="email", personal=wrong)


def test_personal_takes_no_argument_and_goes_with_the_other_marks() -> None:
    assert _refused(CHARTER.replace("@personal ", "@personal(true) ")) == "CONF-8: binding 'email': @personal takes no argument"
    marked = Charters().compile("""protocol Marks {
      roles { a: Agent; b: Agent; }
      bindings {
        id: String @key @external;
        name: String @external @personal;
        salary: Decimal(12, 2) @private @personal;
        nickname: String @nilable @personal;
      }
      messages { a -> b.Tell { in id; in name; out salary; out nickname; } }
    }""")["Marks"]
    assert [p.name for p in marked.parameters if p.personal] == ["name", "nickname", "salary"]
    text = Printer(marked).text()
    assert "    name: String @external @personal;" in text
    assert "    salary: Decimal(12, 2) @private @personal;" in text
    assert "    nickname: String @nilable @personal;" in text
    assert Charters().compile(text)["Marks"] == marked


def test_in_a_composition_an_aliased_binding_is_personal_when_either_is_and_carries_the_annotations_of_both() -> None:
    parts = """annotation purpose;
annotation retention;
protocol Give {
  roles { giver: Agent; taker: Agent; }
  bindings { id: String @key; email: String @personal @purpose("contact"); }
  messages { giver -> taker.Hand { out id; out email; } }
}
protocol Use {
  roles { holder: Agent; user: Agent; }
  bindings { id: String @key @external; email: String @external RETENTION; used: String; }
  messages { holder -> user.Pass { in id; in email; } user -> holder.Done { in id; out used; } }
}
protocol Both {
  include Give as give;
  include Use as use;
  aliases {
    middle: give.taker | use.holder;
    id: give.id | use.id;
    email: give.email | use.email;
  }
}
"""
    composed = parts.replace("RETENTION", '@retention({"days": 7})')
    both = Charters().compile(composed)["Both"]
    assert _parameter(both, "email").personal
    assert _annotations(composed, "Both")["email"] == {"purpose": "contact", "retention": {"days": 7}}
    assert _refused(parts.replace("RETENTION", '@purpose("billing")')) == (
        "CONF-8: binding 'email' aliases two arguments of '@purpose'"
    )
    assert _annotations(parts.replace("RETENTION", '@purpose("contact")'), "Both")["email"] == {"purpose": "contact"}


# -- nothing in the core reads them ---------------------------------------------------------------------


def test_the_engine_answers_the_same_with_and_without_annotations() -> None:
    signup = _signup()
    bare = _signup(
        CHARTER.replace(' @retention({"days": 30, "basis": "contract"}) @purpose("support")', "")
        .replace(" @purpose @reviewed(true)", "")
    )
    plain = _signup(CHARTER.replace(" @personal", ""))
    answers = []
    for protocol in (signup, bare, plain):
        start = Engine(protocol).initial_record({})
        [template] = Engine(protocol).enabled(start, "visitor")
        outcome = Engine(protocol).decide(start, Engine.fill(template, {"id": "S-1", "email": "ada@example.org", "note": "hello"}))
        answers.append({"supply": template["supply"], "outcome": outcome})
    assert answers[0] == answers[1] == answers[2]
    assert answers[0]["outcome"]["outcome"] == "accepted"
    # and the loader and the verifier read the document as before
    loaded = load(ProtocolDocument(signup, {"verdicts": [verdict(signup, max_states=3_000)]}).to_json())
    assert loaded.content_hash == signup.content_hash


def test_a_check_by_annotation_is_a_plain_function_over_the_compiled_document() -> None:
    """No hook, nothing registered: whoever wants a rule of their own writes
    a function over the document, runs it, and gets a finding back as data."""
    def personal_data_has_a_retention(document: dict[str, Any]) -> dict[str, Any]:
        carried = document["head"].get("annotations", {})
        missing = sorted(
            p["name"] for p in document["body"]["parameters"]
            if p.get("personal", False) and "retention" not in carried.get(p["name"], {})
        )
        return {"check": "personal data has a retention", "protocol": document["head"]["hash"], "holds": not missing, "missing": missing}

    signup = _document()
    assert personal_data_has_a_retention(signup) == {
        "check": "personal data has a retention", "protocol": signup["head"]["hash"], "holds": True, "missing": [],
    }
    careless = _document(CHARTER.replace(' @retention({"days": 30, "basis": "contract"})', ""))
    finding = personal_data_has_a_retention(careless)
    assert (finding["holds"], finding["missing"]) == (False, ["email"])
    # the charter compiled all the same: what is in the language does not depend on who checked it
    assert careless["head"]["hash"] == signup["head"]["hash"]


def test_a_charter_whose_document_would_nest_deeper_than_64_is_refused() -> None:
    """What a compiler makes is a protocol document, and the depth of
    nesting of a document is 64 or less (the specification, the statements
    decided for section 7).  The argument of an annotation is in the head:
    the document, the head, the annotations and the parameter are four
    levels, so an argument nested 60 deep is at the limit."""
    charter = """annotation note;
protocol P {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @note(%s); p: String; }
  messages { a -> b.Open { out id; out p; } }
}"""
    [document] = Charters().documents(charter % ("[" * 60 + "]" * 60)).values()
    assert document["head"]["annotations"]["id"]["note"][0][0] is not None
    with pytest.raises(CharterError, match="the document: it is nested deeper than 64") as refused:
        Charters().documents(charter % ("[" * 61 + "]" * 61))
    assert refused.value.rules == ["CONF-8"]
