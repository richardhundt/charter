"""Annotations: named, passed through as data, and ``@personal``.

Decided on 2026-11-25 (``docs/founding.md``, "The language").  A charter may
declare annotations of its own, ``annotation retention;``, and a binding then
carries one as ``@retention`` or ``@retention(<JSON>)``.  The compiler passes
it through and reads nothing into it: it is on the model, it travels in the
head of the protocol's document, and it is no part of the protocol's hash.
``@personal`` is built in: a personal parameter is never a key, and the mark
is part of the hash.  Nothing registers with the compiler: whoever checks a
protocol by its annotations runs a function of their own over it.
"""

from __future__ import annotations

from typing import Any

import pytest

from flint.ail import CharterError, compile_charter, library_from_sources, to_charter
from flint.document import load, protocol_document, protocol_from_body, read_document
from flint.engine import decide, enabled, fill, initial_record
from flint.model.identity import canonical_form
from flint.model.models import BUILTIN_ANNOTATIONS, Designation, ParameterDefinition, Protocol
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
    return compile_charter(source)["Signup"]


def _refused(source: str) -> str:
    with pytest.raises(CharterError) as raised:
        compile_charter(source)
    return f"{raised.value.code}: {raised.value.message}"


def _parameter(protocol: Protocol, name: str) -> ParameterDefinition:
    return next(p for p in protocol.parameters if p.name == name)


# -- an annotation the charter declares is passed through ---------------------------------------------


def test_a_declared_annotation_is_on_the_parameter_with_its_json_argument() -> None:
    signup = _signup()
    assert _parameter(signup, "id").annotations == {}
    assert _parameter(signup, "email").annotations == {"retention": {"days": 30, "basis": "contract"}, "purpose": "support"}
    assert _parameter(signup, "note").annotations == {"purpose": None, "reviewed": True}      # none, and true: two things
    assert _parameter(signup, "welcome").annotations == {}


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
    signup = _signup(source)
    assert _parameter(signup, "note").annotations == {"purpose": argument}
    assert compile_charter(to_charter(signup))["Signup"] == signup


def test_what_is_not_a_declared_annotation_is_refused() -> None:
    assert _refused(CHARTER.replace("welcome: String;", "welcome: String @ui;")) == (
        "UnknownAnnotation: binding 'welcome': unknown annotation '@ui'; "
        "one that is not built in is declared first, as in 'annotation ui;'"
    )
    # a misspelt built-in is an error, not a silent tag
    assert _refused(CHARTER.replace("welcome: String;", "welcome: String @privat;")).startswith(
        "UnknownAnnotation: binding 'welcome': unknown annotation '@privat'"
    )
    assert _refused(CHARTER.replace("@purpose @reviewed(true)", "@purpose @purpose")) == (
        "InvalidAnnotation: binding 'note': '@purpose' is written twice"
    )
    assert _refused(CHARTER.replace('@purpose("support")', "@purpose(support)")) == (
        "InvalidAnnotation: binding 'email': the argument of '@purpose' is one JSON value, not 'support'"
    )
    assert _refused(CHARTER.replace('@purpose("support")', '@purpose("a", "b")')) == (
        "InvalidAnnotation: binding 'email': the argument of '@purpose' is one JSON value, not '\"a\", \"b\"'"
    )
    assert _refused(CHARTER.replace("@reviewed(true)", "@reviewed(null)")) == (
        "InvalidAnnotation: binding 'note': '@reviewed(null)' has no argument; write '@reviewed'"
    )
    assert _refused(CHARTER.replace("annotation purpose;", "annotation purpose;\nannotation purpose;")) == (
        "DuplicateDeclaration: annotation 'purpose' is already declared"
    )


@pytest.mark.parametrize("name", sorted(BUILTIN_ANNOTATIONS))
def test_a_built_in_annotation_is_not_one_to_declare(name: str) -> None:
    assert _refused(f"annotation {name};\n" + CHARTER) == f"DuplicateDeclaration: annotation '{name}' is a built-in annotation"


def test_an_annotation_declared_in_a_library_is_one_annotation() -> None:
    library = library_from_sources("annotation retention;\nannotation purpose;\nannotation reviewed;\n")
    body = CHARTER.split("\n\n", 1)[1]                      # the protocol, without its own declarations
    assert "annotation" not in body
    assert _refused(body).startswith("UnknownAnnotation")
    assert compile_charter(body, library)["Signup"] == _signup()
    # declared here and in the library: nominal, without a body, so one annotation
    assert compile_charter(CHARTER, library)["Signup"] == _signup()


# -- what travels where ------------------------------------------------------------------------------


def test_a_passed_through_annotation_is_no_part_of_the_hash_and_travels_in_the_head() -> None:
    signup = _signup()
    bare = _signup(
        CHARTER.replace(' @retention({"days": 30, "basis": "contract"}) @purpose("support")', "")
        .replace(" @purpose @reviewed(true)", "")
    )
    assert _parameter(bare, "email").annotations == {} and _parameter(bare, "email").personal
    assert signup.content_hash == bare.content_hash
    assert canonical_form(signup) == canonical_form(bare)
    document = protocol_document(signup)
    assert document["head"] == {
        "hash": signup.content_hash,
        "annotations": {
            "email": {"retention": {"days": 30, "basis": "contract"}, "purpose": "support"},
            "note": {"purpose": None, "reviewed": True},
        },
    }
    assert "annotations" not in protocol_document(bare)["head"]
    whole = read_document(document)
    read = whole.protocol
    assert whole.verdicts == []
    assert {p.name: p.annotations for p in read.parameters} == {p.name: p.annotations for p in signup.parameters}
    assert protocol_document(read) == document
    # the body alone has none of it
    assert all(p.annotations == {} for p in protocol_from_body(document["body"]).parameters)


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
    document = protocol_document(_signup())
    document["head"]["annotations"] = annotations
    with pytest.raises(ValueError, match=sentence):
        read_document(document)


def test_the_printer_declares_each_annotation_once_ahead_of_the_protocol() -> None:
    text = to_charter(_signup())
    assert text.splitlines()[:4] == ["annotation purpose;", "annotation retention;", "annotation reviewed;", ""]
    assert '    email: String @personal @purpose("support") @retention({"basis": "contract", "days": 30});' in text
    assert "    note: String @purpose @reviewed(true);" in text
    assert compile_charter(text)["Signup"] == _signup()
    assert to_charter(compile_charter(text)["Signup"]) == text


# -- @personal -------------------------------------------------------------------------------------------


def test_personal_is_on_the_parameter_and_part_of_the_hash() -> None:
    signup = _signup()
    assert [p.name for p in signup.parameters if p.personal] == ["email"]
    plain = _signup(CHARTER.replace(" @personal", ""))
    assert not _parameter(plain, "email").personal
    assert signup.content_hash != plain.content_hash
    by_name = {p["name"]: p for p in canonical_form(signup)["parameters"]}
    assert by_name["email"] == {"name": "email", "is": "out", "key": False, "type": {"type": "scalar", "name": "String"}, "personal": True}
    assert "personal" not in by_name["welcome"]              # absent when it is not, so other protocols keep their hash
    assert _parameter(protocol_from_body(canonical_form(signup)), "email").personal


def test_a_personal_parameter_is_never_a_key() -> None:
    sentence = "a key is read by every step and can never be withheld, so it cannot be personal"
    assert _refused(CHARTER.replace("id: String @key;", "id: String @key @personal;")) == f"KeyConflict: binding 'id': {sentence}"
    with pytest.raises(ValueError, match=f"parameter 'id': {sentence}"):
        ParameterDefinition(name="id", is_=Designation.OUT, key=True, personal=True)
    body = canonical_form(_signup())
    for entry in body["parameters"]:
        if entry["name"] == "id":
            entry["personal"] = True
    with pytest.raises(ValueError, match=f"parameter 'id': {sentence}"):
        protocol_from_body(body)
    for wrong in ("yes", 1, None):
        with pytest.raises(ValueError, match="parameter 'email', personal: true or false is expected"):
            ParameterDefinition(name="email", is_=Designation.OUT, personal=wrong)


def test_personal_takes_no_argument_and_goes_with_the_other_marks() -> None:
    assert _refused(CHARTER.replace("@personal ", "@personal(true) ")) == "InvalidAnnotation: binding 'email': @personal takes no argument"
    marked = compile_charter("""protocol Marks {
      roles { a: Agent; b: Agent; }
      bindings {
        id: String @key @external;
        name: String @external @personal;
        salary: Decimal(12, 2) @private @personal;
        nickname: String @nilable @personal;
      }
      messages { a -> b.Tell { in id; in name; out salary; out nickname; } }
    }""")["Marks"]
    assert [p.name for p in marked.parameters if p.personal] == ["name", "salary", "nickname"]
    text = to_charter(marked)
    assert "    name: String @external @personal;" in text
    assert "    salary: Decimal(12, 2) @private @personal;" in text
    assert "    nickname: String @nilable @personal;" in text
    assert compile_charter(text)["Marks"] == marked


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
    both = compile_charter(parts.replace("RETENTION", '@retention({"days": 7})'))["Both"]
    email = _parameter(both, "email")
    assert email.personal
    assert email.annotations == {"purpose": "contact", "retention": {"days": 7}}
    assert _refused(parts.replace("RETENTION", '@purpose("billing")')) == (
        "InvalidAnnotation: binding 'email' aliases two arguments of '@purpose'"
    )
    same = compile_charter(parts.replace("RETENTION", '@purpose("contact")'))["Both"]
    assert _parameter(same, "email").annotations == {"purpose": "contact"}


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
        start = initial_record(protocol, {})
        [template] = enabled(protocol, start, "visitor")
        outcome = decide(protocol, start, fill(template, {"id": "S-1", "email": "ada@example.org", "note": "hello"}))
        answers.append({"supply": template["supply"], "outcome": outcome})
    assert answers[0] == answers[1] == answers[2]
    assert answers[0]["outcome"]["outcome"] == "accepted"
    # and the loader and the verifier read the document as before
    loaded = load(protocol_document(signup, [verdict(signup, max_states=3_000)]))
    assert _parameter(loaded, "email").annotations == _parameter(signup, "email").annotations


def test_a_check_by_annotation_is_a_plain_function_over_the_compiled_protocol() -> None:
    """No hook, nothing registered: whoever wants a rule of their own writes
    a function, runs it, and gets a finding back as data."""
    def personal_data_has_a_retention(protocol: Protocol) -> dict[str, Any]:
        missing = sorted(p.name for p in protocol.parameters if p.personal and "retention" not in p.annotations)
        return {"check": "personal data has a retention", "protocol": protocol.content_hash, "holds": not missing, "missing": missing}

    signup = _signup()
    assert personal_data_has_a_retention(signup) == {
        "check": "personal data has a retention", "protocol": signup.content_hash, "holds": True, "missing": [],
    }
    careless = _signup(CHARTER.replace(' @retention({"days": 30, "basis": "contract"})', ""))
    finding = personal_data_has_a_retention(careless)
    assert (finding["holds"], finding["missing"]) == (False, ["email"])
    # the charter compiled all the same: what is in the language does not depend on who checked it
    assert careless.content_hash == signup.content_hash
