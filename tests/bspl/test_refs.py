"""References: ``Ref<K>`` is a URI with a declared kind.

Decided on 2026-11-24 (``docs/founding.md``, "The language"):

* A reference is a pointer to something that is not carried inline.  Its
  value is a URI, a string, of any scheme.  The engine checks that it is a
  URI and compares it by equality; it never looks at the scheme or the path
  and never follows it.  A caller that wants to pin what is addressed can
  put a hash in the URI.
* ``K`` says what is addressed.  It is a kind the charter declares with
  ``kind K;``, so a mistyped kind is noticed.  No kind is built in, and
  nothing checks a value against ``K``.
* A pointer about which nothing is said is the scalar ``URI``.  There is no
  bare ``Ref``.

In Flint a reference was an object ``{uri, hash?}``, five kinds were built
in, a ``tag:`` URI had to begin with its kind's path segment, and only
``tag:``, ``http:`` and ``https:`` were accepted.  None of that is here.
"""

from pathlib import Path
from typing import Any

import pytest

from pydantic import ValidationError

from spall.charter import CharterError, compile_charter, parse_charter, to_charter
from spall.charter.ast import KindDecl
from spall.document import protocol_from_document
from spall.identity import canonical_form, content_hash
from spall.models import (
    ListType,
    MessageDefinition,
    OptionalType,
    ParamType,
    Protocol,
    RefType,
    ScalarType,
)
from spall.schema import URI_PATTERN, describe_type, json_schema, message_schema, type_validator, validate_out_values

PROTOCOLS_DIR = Path(__file__).parent / "protocols"
REFS = (PROTOCOLS_DIR / "refs.charter").read_text()

DOCUMENT = RefType(of="Document")
REVIEWER = RefType(of="Reviewer")
URI = ScalarType(name="URI")
HASH = "sha256:" + "6f1c" * 16
FORMER_BUILTINS = ["Document", "Blob", "Transaction", "Protocol", "Entity"]


def _submission() -> Protocol:
    return compile_charter(REFS)["Submission"]


def _message(p: Protocol, name: str) -> MessageDefinition:
    return next(m for m in p.messages if m.name == name)


def accepts(value: Any, t: ParamType) -> bool:
    """Does the validator accept *value* against the schema *t* lowers to?"""
    return type_validator(t).is_valid(value)


def _with(declarations: str, binding: str = "assignee: Ref<Reviewer>;") -> str:
    """A small protocol with *declarations* ahead of it and *binding* in it."""
    return f"""{declarations}
protocol P {{
  roles {{ a: Agent; b: Agent; }}
  bindings {{ id: UUID @key; {binding} }}
  messages {{ a -> b.M {{ out id; out {binding.split(":")[0].strip()}; }} }}
}}
"""


def _refused(source: str) -> CharterError:
    with pytest.raises(CharterError) as info:
        compile_charter(source)
    return info.value


class TestType:
    def test_compiles_and_prints_both_ways(self):
        p = _submission()
        assert p.kinds == ["Document", "Reviewer"]
        assert p.param_defs["manuscript"].datatype == DOCUMENT
        assert p.param_defs["assignee"].datatype == REVIEWER
        assert p.param_defs["report"].datatype == OptionalType(inner=DOCUMENT)
        printed = to_charter(p)
        assert printed.startswith("kind Document;\nkind Reviewer;\nroleType User { }\n\nprotocol Submission {\n")
        assert "    manuscript: Ref<Document>;\n" in printed
        assert "    assignee: Ref<Reviewer>;\n" in printed
        assert "    report: Ref<Document>?;\n" in printed
        assert compile_charter(printed)["Submission"] == p

    def test_describe(self):
        assert describe_type(DOCUMENT) == "Ref<Document>"
        assert describe_type(OptionalType(inner=REVIEWER)) == "Ref<Reviewer>?"

    def test_dump_round_trips(self):
        p = _submission()
        dumped = p.model_dump(mode="json", by_alias=True)
        manuscript = next(x for x in dumped["parameters"] if x["name"] == "manuscript")
        assert manuscript["datatype"] == {"kind": "ref", "of": "Document"}
        assert dumped["kinds"] == ["Document", "Reviewer"]
        assert type(p).model_validate(dumped) == p

    def test_the_kind_is_part_of_the_protocols_identity(self):
        as_document = compile_charter(_with("kind Document;\nkind Report;", "x: Ref<Document>;"))["P"]
        as_report = compile_charter(_with("kind Document;\nkind Report;", "x: Ref<Report>;"))["P"]
        as_uri = compile_charter(_with("", "x: URI;"))["P"]
        assert len({content_hash(as_document), content_hash(as_report), content_hash(as_uri)}) == 3

    def test_there_is_no_bare_ref_and_uri_is_the_pointer_to_anything(self):
        assert compile_charter(_with("", "x: URI;"))["P"].param_defs["x"].datatype == URI
        err = _refused(_with("", "x: Ref;"))
        assert (err.code, err.message) == ("UnknownType", "unknown type 'Ref'")


class TestKindDeclarations:
    """``kind K;`` declares the kinds ``Ref<K>`` may name.  None is built in,
    so any other name is a compile error that names the kind."""

    def test_grammar(self):
        module = parse_charter("/// Who reviews.\nkind Reviewer;\nkind Editor;\ntype Id = UUID;\n")
        assert [e.name for e in module.kinds] == ["Reviewer", "Editor"]
        assert isinstance(module.kinds[0], KindDecl)
        assert module.kinds[0].span.line_col(module.source or "") == (1, 1)
        assert [t.name for t in module.types] == ["Id"]

    @pytest.mark.parametrize("kind", FORMER_BUILTINS)
    def test_no_kind_is_built_in(self, kind: str):
        err = _refused(_with("", f"x: Ref<{kind}>;"))
        assert err.code == "UnknownType"
        assert err.message == f"unknown kind '{kind}' in Ref<{kind}>: declare it with 'kind {kind};'"
        assert compile_charter(_with(f"kind {kind};", f"x: Ref<{kind}>;"))["P"].kinds == [kind]

    def test_only_the_kinds_a_protocol_names_enter_it(self):
        source = _with("kind Reviewer;\nkind Editor;\nkind Unused;\nkind Entity;",
                       "assignee: { lead: Ref<Reviewer>; second: Ref<Editor>[]; extra: Ref<Entity>?; };")
        p = compile_charter(source)["P"]
        assert p.kinds == ["Editor", "Entity", "Reviewer"]
        assert compile_charter(to_charter(p))["P"] == p

    def test_a_kind_may_be_named_through_an_alias(self):
        p = compile_charter(_with("kind Reviewer;\ntype Assignee = Ref<Reviewer>?;", "assignee: Assignee;"))["P"]
        assert p.param_defs["assignee"].datatype == OptionalType(inner=REVIEWER)
        assert p.kinds == ["Reviewer"]

    def test_an_undeclared_kind_is_an_error_naming_it(self):
        err = _refused(_with("kind Reviewer;", "assignee: Ref<Reveiwer>;"))
        assert err.code == "UnknownType"
        assert err.message == "unknown kind 'Reveiwer' in Ref<Reveiwer>: declare it with 'kind Reveiwer;'"

    def test_an_undeclared_kind_in_an_alias_is_an_error(self):
        err = _refused(_with("type Assignee = Ref<Reviewer>;", "assignee: Assignee;"))
        assert err.code == "UnknownType" and "unknown kind 'Reviewer'" in err.message

    def test_a_kinds_name_is_matched_as_written(self):
        err = _refused(_with("kind Document;", "manuscript: Ref<document>;"))
        assert err.code == "UnknownType"
        assert err.message == "unknown kind 'document' in Ref<document>: declare it with 'kind document;'"

    @pytest.mark.parametrize("declaration, message", [
        pytest.param("kind String;", "kind 'String' is a built-in type", id="scalar"),
        pytest.param("type Reviewer = { id: UUID; };\nkind Reviewer;",
                     "kind 'Reviewer' is already declared as a type; a name is a type or a kind, not both",
                     id="type-first"),
        pytest.param("kind Reviewer;\ntype Reviewer = String;",
                     "kind 'Reviewer' is already declared as a type; a name is a type or a kind, not both",
                     id="kind-first"),
        pytest.param("kind Reviewer;\nkind Reviewer;", "kind 'Reviewer' is already declared", id="twice"),
    ])
    def test_declarations_that_clash_are_errors(self, declaration, message):
        err = _refused(_with(declaration))
        assert (err.code, err.message) == ("DuplicateDeclaration", message)

    def test_a_kind_is_not_a_type(self):
        err = _refused(_with("kind Reviewer;", "assignee: Reviewer;"))
        assert err.code == "UnknownType"
        assert err.message == "'Reviewer' is a kind, not a type; a binding refers to one as Ref<Reviewer>"

    def test_library_modules_share_kinds(self):
        library = parse_charter("kind Reviewer;\n" + _with("", "assignee: Ref<Reviewer>;").replace("protocol P", "protocol Q"))
        p = compile_charter(_with("kind Reviewer;"), [library])["P"]
        assert p.kinds == ["Reviewer"]
        # A kind declared only in the library resolves too.
        assert compile_charter(_with(""), [library])["P"].kinds == ["Reviewer"]

    def test_the_model_checks_the_kinds_line_up(self):
        p = _submission()
        dumped = p.model_dump(mode="json", by_alias=True)
        with pytest.raises(ValidationError, match=r"Parameter 'assignee': Ref<Reviewer> names a kind the protocol does not declare"):
            Protocol.model_validate({**dumped, "kinds": ["Document"]})
        with pytest.raises(ValidationError, match="Kind 'Reviewer' is listed twice"):
            Protocol.model_validate({**dumped, "kinds": ["Document", "Reviewer", "Reviewer"]})


class TestSchemaView:
    def test_a_reference_is_a_uri_with_its_kind_as_an_annotation(self):
        assert json_schema(DOCUMENT) == {"type": "string", "pattern": URI_PATTERN, "x-ref": "Document"}
        assert json_schema(REVIEWER) == {"type": "string", "pattern": URI_PATTERN, "x-ref": "Reviewer"}
        # The scalar URI is the same string, with nothing said of what it addresses.
        assert json_schema(URI) == {"type": "string", "pattern": URI_PATTERN, "x-type": "URI"}

    def test_optional_list_and_message_schema(self):
        assert json_schema(OptionalType(inner=DOCUMENT)) == {
            "type": ["string", "null"], "pattern": URI_PATTERN, "x-ref": "Document",
        }
        assert json_schema(ListType(item=DOCUMENT)) == {"type": "array", "items": json_schema(DOCUMENT)}
        p = _submission()
        props = message_schema(_message(p, "Submit"), p)["properties"]
        assert props["manuscript"]["x-ref"] == "Document"
        assert props["assignee"]["x-ref"] == "Reviewer"


class TestValues:
    @pytest.mark.parametrize("value", [
        "https://example.org/papers/7",
        "http://example.org/papers/7",
        "https://example.org/papers/7#" + HASH,
        "tag:example.org,2026:document/01M6H125J37Y04QS16X3GR49NZ",
        "urn:isbn:0451450523",
        "ftp://example.org/papers/7.pdf",
        "mailto:reviewer@example.org",
        "file:///papers/7.pdf",
    ], ids=["https", "http", "a hash in the fragment", "tag", "urn", "ftp", "mailto", "file"])
    def test_a_uri_of_any_scheme_is_a_reference(self, value: str):
        assert accepts(value, DOCUMENT)
        assert accepts(value, REVIEWER)

    @pytest.mark.parametrize("value", [
        {"uri": "https://example.org/papers/7"},
        {"uri": "tag:example.org,2026:document/7", "hash": HASH},
        "not a uri",
        "",
        "/papers/7",
        "https://example.org/a b",
        "https://example.org/papers/7\n",
        7,
        None,
    ], ids=["Flint's object form", "the object form with a hash", "no scheme", "empty", "a path alone",
            "a space", "a trailing newline", "a number", "null"])
    def test_what_is_not_a_uri_is_refused(self, value: Any):
        assert not accepts(value, DOCUMENT)

    def test_the_kind_is_not_read_from_the_value(self):
        """A value is not checked against ``K``: the same URIs are a
        ``Ref<Document>``, a ``Ref<Reviewer>`` and a ``URI``."""
        for value in ("tag:example.org,2026:blob/7", "https://example.org/reviewers/7"):
            assert accepts(value, DOCUMENT) and accepts(value, REVIEWER) and accepts(value, URI)

    def test_null_under_optional(self):
        assert accepts(None, OptionalType(inner=DOCUMENT))

    def test_a_message_carries_references_as_given(self):
        """The engine passes a reference through: what was accepted is what
        is stored, character for character."""
        p = _submission()
        values = {
            "submissionId": "0193b8a2-7c1e-7d3a-9f00-1c2d3e4f5a6b",
            "manuscript": "https://Example.org/Papers/7#" + HASH,
            "assignee": "tag:example.org,2026:entity/Reviewer/01M6H12HX7",
        }
        assert validate_out_values(_message(p, "Submit"), p, values) == values


class TestDocument:
    def test_document_protocol_agrees_with_charter(self):
        p = protocol_from_document(canonical_form(_submission()))
        assert p.param_defs["manuscript"].datatype == DOCUMENT
        assert p.param_defs["assignee"].datatype == REVIEWER
        assert p.kinds == ["Document", "Reviewer"]
        assert "    assignee: Ref<Reviewer>;\n" in to_charter(p)

    def test_document_protocol_must_declare_its_kinds(self):
        document = canonical_form(_submission())
        document["kinds"] = ["Document"]
        with pytest.raises(ValidationError, match="Ref<Reviewer> names a kind the protocol does not declare"):
            protocol_from_document(document)
