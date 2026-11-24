"""References (spec 6.10): ``Ref<K>`` over a built-in kind or a declared
declared kind, the ``kind`` declaration and the closed namespace the
compiler resolves ``K`` in, the value ``{uri, hash?}``, the schema it lowers
to (which is the acceptance rule: spec 6.10, docs/refs.md section 10), the
legacy YAML spelling, and the engine refusing a malformed reference."""

from pathlib import Path
from typing import Any

import pytest

from pydantic import ValidationError

from spall.charter import CharterError, compile_charter, parse_charter, to_charter
from spall.charter.ast import KindDecl
from spall.document import protocol_from_document
from spall.identity import canonical_form
from spall.models import (
    BUILTIN_REF_KINDS,
    MessageDefinition,
    OptionalType,
    ParamType,
    Protocol,
    RefType,
    lower_param_type,
    param_type_from_legacy,
)
from spall.refs import HASH_PATTERN, HTTP_URI_PATTERN, URI_KINDS, parse_tag_uri, ref_problem, tag_uri_pattern
from spall.schema import describe_type, json_schema, message_schema, type_validator, validate_out_values

PROTOCOLS_DIR = Path(__file__).parent / "protocols"
REFS = (PROTOCOLS_DIR / "refs.charter").read_text()

DOCUMENT = RefType(of="Document")
REVIEWER = RefType(of="Reviewer")
HASH = "sha256:" + "6f1c" * 16
DOC_URI = "tag:default,2026:document/01M6H125J37Y04QS16X3GR49NZ"
ENTITY_URI = "tag:default,2026:entity/Reviewer/01M6H12HX7"


def _submission():
    return compile_charter(REFS)["Submission"]


def _message(p: Protocol, name: str) -> MessageDefinition:
    return next(m for m in p.messages if m.name == name)


def accepts(value: Any, t: ParamType) -> bool:
    """Does the validator accept *value* against the schema *t* lowers to?"""
    return type_validator(t).is_valid(value)


class TestType:
    def test_two_vocabularies(self):
        # Type names, capitalised like every built-in type ...
        assert BUILTIN_REF_KINDS == {"Document", "Blob", "Transaction", "Protocol", "Entity"}
        # ... and the lower-case path segments of a tag URI.
        assert URI_KINDS == {"document", "blob", "transaction", "protocol", "entity"}
        assert {RefType(of=k).uri_kind for k in BUILTIN_REF_KINDS} == URI_KINDS

    def test_builtin_or_declared(self):
        assert DOCUMENT.is_builtin and not DOCUMENT.is_declared and DOCUMENT.uri_kind == "document"
        assert RefType(of="Entity").is_builtin and not RefType(of="Entity").is_declared
        assert RefType(of="Entity").uri_kind == "entity"
        assert REVIEWER.is_declared and not REVIEWER.is_builtin and REVIEWER.uri_kind == "entity"

    def test_compiles_and_prints_both_ways(self):
        p = _submission()
        assert p.kinds == ["Reviewer"]
        assert p.param_defs["manuscript"].datatype == DOCUMENT
        assert p.param_defs["assignee"].datatype == REVIEWER
        assert p.param_defs["report"].datatype == OptionalType(inner=DOCUMENT)
        printed = to_charter(p)
        assert printed.startswith("kind Reviewer;\nroleType User { }\n\nprotocol Submission {\n")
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
        assert dumped["kinds"] == ["Reviewer"]
        assert type(p).model_validate(dumped) == p


def _with(declarations: str, binding: str = "assignee: Ref<Reviewer>;") -> str:
    """A small protocol with *declarations* ahead of it and *binding* in it."""
    return f"""{declarations}
roleType User
protocol P {{
  roles {{ a: Agent; b: User; }}
  bindings {{ id: UUID @key; {binding} }}
  messages {{ a -> b.M {{ out id; out {binding.split(":")[0].strip()}; }} }}
}}
"""


def _refused(source: str) -> CharterError:
    with pytest.raises(CharterError) as info:
        compile_charter(source)
    return info.value


class TestKindDeclarations:
    """``kind K;`` declares the kinds ``Ref<K>`` may name; the namespace is
    closed, so anything else is a compile error that names the kind."""

    def test_grammar(self):
        module = parse_charter("/// Who reviews.\nkind Reviewer;\nkind Editor;\ntype Id = UUID;\n")
        assert [e.name for e in module.kinds] == ["Reviewer", "Editor"]
        assert isinstance(module.kinds[0], KindDecl)
        assert module.kinds[0].span.line_col(module.source or "") == (1, 1)
        assert [t.name for t in module.types] == ["Id"]

    def test_only_the_kinds_a_protocol_names_enter_it(self):
        source = _with("kind Reviewer;\nkind Editor;\nkind Unused;",
                       "assignee: { lead: Ref<Reviewer>; second: Ref<Editor>[]; extra: Ref<Entity>?; };")
        p = compile_charter(source)["P"]
        assert p.kinds == ["Editor", "Reviewer"]
        assert compile_charter(to_charter(p))["P"] == p

    def test_a_kind_may_be_named_through_an_alias(self):
        p = compile_charter(_with("kind Reviewer;\ntype Assignee = Ref<Reviewer>?;", "assignee: Assignee;"))["P"]
        assert p.param_defs["assignee"].datatype == OptionalType(inner=REVIEWER)
        assert p.kinds == ["Reviewer"]

    def test_an_undeclared_kind_is_an_error_naming_it(self):
        err = _refused(_with("kind Reviewer;", "assignee: Ref<Reveiwer>;"))
        assert err.code == "UnknownType"
        assert err.message == (
            "unknown kind 'Reveiwer' in Ref<Reveiwer>: declare it with 'kind Reveiwer;' "
            "or use one the spec declares (Blob, Document, Entity, Protocol, Transaction)"
        )

    def test_an_undeclared_kind_in_an_alias_is_an_error(self):
        err = _refused(_with("type Assignee = Ref<Reviewer>;", "assignee: Assignee;"))
        assert err.code == "UnknownType" and "unknown kind 'Reviewer'" in err.message

    def test_lower_case_builtin_is_now_an_unknown_kind(self):
        err = _refused(_with("", "manuscript: Ref<document>;"))
        assert err.code == "UnknownType"
        assert err.message == "unknown kind 'document' in Ref<document>; the spec declares it as 'Document'"

    @pytest.mark.parametrize("declaration, message", [
        pytest.param("kind Document;",
                     "kind 'Document' is a kind the spec declares; Ref<Document> needs no declaration", id="builtin"),
        pytest.param("kind Entity;",
                     "kind 'Entity' is a kind the spec declares; Ref<Entity> needs no declaration", id="any-entity"),
        pytest.param("kind document;",
                     "kind 'document' differs only in case from 'Document', a kind the spec declares", id="case"),
        pytest.param("kind String;", "kind 'String' is a built-in type", id="scalar"),
        pytest.param("type Reviewer = { id: UUID; };\nkind Reviewer;",
                     "kind 'Reviewer' is already declared as a type; a name is a type or a kind, not both",
                     id="type-first"),
        pytest.param("kind Reviewer;\ntype Reviewer = String;",
                     "kind 'Reviewer' is already declared as a type; a name is a type or a kind, not both",
                     id="kind-first"),
        pytest.param("kind Reviewer;\nkind Reviewer;", "kind 'Reviewer' is already declared", id="twice"),
        pytest.param("type Blob = String;\nkind Reviewer;",
                     "type 'Blob' is a kind the spec declares; Ref<Blob> needs no declaration", id="type-builtin"),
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

    def test_the_model_holds_the_namespace_closed(self):
        p = _submission()
        dumped = p.model_dump(mode="json", by_alias=True)
        with pytest.raises(ValidationError, match=r"Parameter 'assignee': Ref<Reviewer> names neither"):
            Protocol.model_validate({**dumped, "kinds": []})
        with pytest.raises(ValidationError, match="Kind 'Document' is 'Document', a kind the spec declares"):
            Protocol.model_validate({**dumped, "kinds": ["Reviewer", "Document"]})
        with pytest.raises(ValidationError, match="Kind 'Reviewer' is listed twice"):
            Protocol.model_validate({**dumped, "kinds": ["Reviewer", "Reviewer"]})


def _ref(uri_kind: str, x_ref: str) -> dict:
    hash_schema = {"type": "string", "pattern": HASH_PATTERN}
    return {
        "type": "object",
        "properties": {"uri": {"type": "string"}, "hash": hash_schema},
        "additionalProperties": False,
        "anyOf": [
            {"properties": {"uri": {"type": "string", "pattern": tag_uri_pattern(uri_kind)}, "hash": hash_schema},
             "required": ["uri", "hash"]},
            {"properties": {"uri": {"type": "string", "pattern": HTTP_URI_PATTERN}, "hash": hash_schema},
             "required": ["uri"]},
        ],
        "x-ref": x_ref,
    }


class TestSchemaView:
    def test_patterns(self):
        assert tag_uri_pattern("blob") == r"^[Tt][Aa][Gg]:[^,:\s]+,[0-9]{4}(-[0-9]{2}){0,2}:blob/\S+$"
        assert HTTP_URI_PATTERN == r"^[Hh][Tt][Tt][Pp][Ss]?://\S+$"
        with pytest.raises(ValueError):
            tag_uri_pattern("Document")

    def test_builtin_kind(self):
        assert json_schema(DOCUMENT) == _ref("document", "Document")
        assert json_schema(RefType(of="Blob")) == _ref("blob", "Blob")
        assert json_schema(RefType(of="Entity")) == _ref("entity", "Entity")

    def test_declared_kind_carries_x_entity_and_the_entity_grammar(self):
        assert json_schema(REVIEWER) == {**_ref("entity", "Reviewer"), "x-entity": "Reviewer"}

    def test_optional_and_message_schema(self):
        assert json_schema(OptionalType(inner=DOCUMENT)) == {"anyOf": [_ref("document", "Document"), {"type": "null"}]}
        p = _submission()
        submit = next(m for m in p.messages if m.name == "Submit")
        props = message_schema(submit, p)["properties"]
        assert props["manuscript"]["x-ref"] == "Document"
        assert props["assignee"]["x-entity"] == "Reviewer"


class TestValues:
    @pytest.mark.parametrize("value, t, ok", [
        pytest.param({"uri": DOC_URI, "hash": HASH}, DOCUMENT, True, id="tag-with-hash"),
        pytest.param({"uri": DOC_URI}, DOCUMENT, False, id="tag-without-hash"),
        pytest.param({"uri": "https://example.org/paper.pdf"}, DOCUMENT, True, id="https-without-hash"),
        pytest.param({"uri": "https://example.org/paper.pdf", "hash": HASH}, DOCUMENT, True, id="https-with-hash"),
        pytest.param({"uri": "http://example.org/paper.pdf"}, DOCUMENT, True, id="http-without-hash"),
        # The spec owns the tag grammar, the kind segment included
        # (docs/refs.md section 10): a tag URI in a Ref<K> slot carries K's.
        pytest.param({"uri": "tag:default,2026:blob/01M6", "hash": HASH}, DOCUMENT, False, id="other-kind-segment"),
        pytest.param({"uri": "tag:default,2026:document", "hash": HASH}, DOCUMENT, False, id="kind-without-id"),
        pytest.param({"uri": DOC_URI, "hash": HASH, "size": 3}, DOCUMENT, False, id="extra-key"),
        pytest.param({"uri": ENTITY_URI, "hash": HASH}, REVIEWER, True, id="declared-kind-entity-segment"),
        pytest.param({"uri": DOC_URI, "hash": HASH}, REVIEWER, False, id="declared-kind-document-segment"),
        pytest.param({"uri": ENTITY_URI, "hash": HASH}, RefType(of="Entity"), True, id="entity-kind"),
        pytest.param({"uri": "tag:default,2026:Document/01M6", "hash": HASH}, DOCUMENT, False,
                     id="type-name-as-path-segment"),
        pytest.param({"uri": ENTITY_URI, "hash": HASH}, DOCUMENT, False, id="document-kind-entity-segment"),
        pytest.param({"uri": DOC_URI, "hash": HASH}, RefType(of="Blob"), False, id="blob-kind-document-segment"),
        pytest.param({"uri": "tag:default,2026:blob/01M6", "hash": HASH}, RefType(of="Blob"), True,
                     id="blob-kind-blob-segment"),
        pytest.param({"uri": "tag:acme,2026-11-03:protocol/Refund", "hash": HASH}, RefType(of="Protocol"), True,
                     id="tag-with-full-date"),
        pytest.param({"uri": "tag:acme,2026-11:protocol/Refund", "hash": HASH}, RefType(of="Protocol"), True,
                     id="tag-with-month"),
        pytest.param({"uri": "tag:acme,2026-11-03-01:protocol/Refund", "hash": HASH}, RefType(of="Protocol"), False,
                     id="tag-with-overlong-date"),
        pytest.param({"uri": DOC_URI, "hash": "sha256:ABC"}, DOCUMENT, False, id="malformed-hash"),
        pytest.param({"uri": DOC_URI, "hash": HASH.upper().replace("SHA256", "sha256")}, DOCUMENT, False,
                     id="upper-case-hash"),
        pytest.param({"uri": "https://example.org/x", "hash": "sha256:ABC"}, DOCUMENT, False,
                     id="https-malformed-hash"),
        pytest.param({"uri": "", "hash": HASH}, DOCUMENT, False, id="empty-uri"),
        pytest.param({"uri": "paper.pdf"}, DOCUMENT, False, id="no-scheme"),
        # Schemes are enumerated: tag, https, http.
        pytest.param({"uri": "urn:isbn:0451450523"}, DOCUMENT, False, id="other-scheme"),
        pytest.param({"uri": "ftp://example.org/x"}, DOCUMENT, False, id="ftp-scheme"),
        # A scheme is case-insensitive, as parse_tag_uri reads it.
        pytest.param({"uri": "TAG:default,2026:document/01M6", "hash": HASH}, DOCUMENT, True, id="upper-case-tag"),
        pytest.param({"uri": "TAG:default,2026:document/01M6"}, DOCUMENT, False, id="upper-case-tag-without-hash"),
        pytest.param({"uri": "HTTPS://example.org/x"}, DOCUMENT, True, id="upper-case-https"),
        pytest.param({"uri": "tag:nodate:document/1", "hash": HASH}, DOCUMENT, False, id="malformed-tag"),
        # ECMA-262 anchoring: ``$`` does not match before a final newline.
        pytest.param({"uri": DOC_URI + "\n", "hash": HASH}, DOCUMENT, False, id="trailing-newline"),
        pytest.param({"uri": DOC_URI, "hash": HASH + "\n"}, DOCUMENT, False, id="hash-trailing-newline"),
        pytest.param({"hash": HASH}, DOCUMENT, False, id="no-uri"),
        pytest.param(DOC_URI, DOCUMENT, False, id="bare-string"),
        pytest.param(None, DOCUMENT, False, id="null"),
    ])
    def test_the_schema_decides(self, value, t, ok):
        assert accepts(value, t) is ok

    def test_null_under_optional(self):
        assert accepts(None, OptionalType(inner=DOCUMENT))

    def test_reasons(self):
        assert ref_problem({"uri": DOC_URI}) == f"a tag URI names a platform asset and needs its 'hash': {DOC_URI!r}"
        assert ref_problem({"uri": DOC_URI}, require_hash=False) is None
        assert ref_problem({"uri": ENTITY_URI, "hash": HASH}) is None

    @pytest.mark.parametrize("t", [DOCUMENT, REVIEWER, RefType(of="Entity"), RefType(of="Protocol"), RefType(of="Blob")])
    def test_every_kind_takes_its_own_segment_and_any_web_uri(self, t):
        """The tag rule and the web shape, identically for every kind; the
        kind segment is the kind's own."""
        tag = f"tag:default,2026:{t.uri_kind}/01M6"
        assert accepts({"uri": tag, "hash": HASH}, t)
        assert not accepts({"uri": tag}, t)
        assert accepts({"uri": "https://example.org/x"}, t)
        others = URI_KINDS - {t.uri_kind}
        for other in others:
            assert not accepts({"uri": f"tag:default,2026:{other}/01M6", "hash": HASH}, t), other

    def test_parse_tag_uri(self):
        tag = parse_tag_uri(ENTITY_URI)
        assert (tag.authority, tag.date, tag.kind) == ("default", "2026", "entity")
        assert tag.specific == "entity/Reviewer/01M6H12HX7"
        with pytest.raises(ValueError, match="not a tag URI"):
            parse_tag_uri("https://example.org/x")


class TestLegacyYaml:
    def test_object_spelling_both_ways(self):
        assert lower_param_type(DOCUMENT) == ("object", "ref:Document")
        assert lower_param_type(REVIEWER) == ("object", "ref:Reviewer")
        assert param_type_from_legacy("object", "ref:Document") == DOCUMENT
        assert param_type_from_legacy("object", "ref:Reviewer") == REVIEWER

    def test_old_string_spelling_still_loads(self):
        assert param_type_from_legacy("string", "ref:Reviewer") == REVIEWER

    def test_document_protocol_agrees_with_charter(self):
        p = protocol_from_document(canonical_form(_submission()))
        assert p.param_defs["manuscript"].datatype == DOCUMENT
        assert p.param_defs["assignee"].datatype == REVIEWER
        assert (p.param_defs["assignee"].type, p.param_defs["assignee"].format) == ("object", "ref:Reviewer")
        assert p.kinds == ["Reviewer"]
        assert "    assignee: Ref<Reviewer>;\n" in to_charter(p)

    def test_document_protocol_must_declare_its_kinds(self):
        document = canonical_form(_submission())
        del document["kinds"]
        with pytest.raises(ValidationError, match="Ref<Reviewer> names neither"):
            protocol_from_document(document)
