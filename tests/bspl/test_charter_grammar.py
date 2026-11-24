"""Charter grammar: parsing, spans, doc comments, extensions and errors."""

import re
from pathlib import Path

import pytest

from spall.charter import CharterError, parse_charter
from spall.charter.ast import (
    Adornment,
    ListType,
    NamedType,
    OptionalType,
    RecordType,
    RefType,
)

PROTOCOLS_DIR = Path(__file__).parent / "protocols"


class TestDeclarations:
    def test_refund_shape(self):
        module = parse_charter((PROTOCOLS_DIR / "refund.charter").read_text())
        [refund] = module.protocols
        assert refund.name == "Refund"
        assert [r.name for r in refund.roles] == ["customer", "support", "carrier", "payments", "finance"]
        assert [r.type for r in refund.roles] == ["User", "Agent", "Service", "Service", "User"]
        assert [b.name for b in refund.bindings if b.is_key] == ["returnId"]
        assert [m.name for m in refund.messages][:3] == ["RequestReturn", "Approve", "Reject"]
        approve = refund.messages[1]
        assert [(p.adornment, p.name) for p in approve.params] == [
            (Adornment.IN, "returnId"), (Adornment.OUT, "decision"), (Adornment.OUT, "label"),
            (Adornment.NIL, "rejection"),
        ]
        private = [b.name for b in refund.bindings if any(a.name == "private" for a in b.annotations)]
        assert private == [
            "label", "rejection", "shippedAt", "receivedAt", "amount", "escalation", "authorization", "transactionId",
        ]

    def test_doc_comment_attaches_to_the_following_message(self):
        source = (PROTOCOLS_DIR / "refund.charter").read_text()
        [refund] = parse_charter(source).protocols
        assert refund.messages[0].doc == "Open a return for an item on an order."
        assert refund.messages[1].doc == ""
        assert refund.doc.startswith("The Refund contract from the Verilon brief")

    def test_spans_give_line_numbers(self):
        source = (PROTOCOLS_DIR / "refund.charter").read_text()
        [refund] = parse_charter(source).protocols
        lines = source.splitlines()
        line, col = refund.messages[2].span.line_col(source)
        assert lines[line - 1].strip() == "support -> customer.Reject {"
        assert col == 5
        line, _ = refund.bindings[0].span.line_col(source)
        assert lines[line - 1].strip() == "returnId: String @key;"

    def test_type_expressions(self):
        module = parse_charter("""
            type Money = { amount: Decimal; currency: String; };
            type Tags = String[];
            type MaybeRef = Ref<Reviewer>?;
            type Attachment = Ref<Document>;
        """)
        money, tags, maybe, attachment = module.types
        assert money.type == RecordType((("amount", NamedType("Decimal")), ("currency", NamedType("String"))))
        assert tags.type == ListType(NamedType("String"))
        assert maybe.type == OptionalType(RefType(of="Reviewer"))
        assert attachment.type == RefType(of="Document")

    def test_role_type_metadata(self):
        [rt] = parse_charter('roleType RulesEngine extends Logic { deterministic: true; label: "x (y)"; }').role_types
        assert rt.base == "Logic"
        assert rt.metadata == (("deterministic", True), ("label", "x (y)"))

    def test_annotation_arguments_are_kept_raw(self):
        # The grammar takes any annotation name and keeps its arguments raw;
        # which names mean something is the compiler's business (``@ui``
        # does not: test_charter_compile.py).
        [p] = parse_charter("""
            protocol P {
              roles { a: Agent; b: Agent; }
              bindings {
                id: UUID @key;
                when: Date @ui({ label: "Date (local)", control: "date" });
              }
              messages { a -> b.M { out id; out when; } }
            }
        """).protocols
        when = p.bindings[1]
        assert [a.name for a in when.annotations] == ["ui"]
        assert when.annotations[0].args == '{ label: "Date (local)", control: "date" }'

    def test_comments_are_whitespace(self):
        [p] = parse_charter("""
            // leading
            protocol P { /* block */ roles { a: Agent; b: Agent; } // trailing
              bindings { id: UUID @key; }
              messages { a -> b.M { out id; } }
            }
        """).protocols
        assert p.name == "P"

    def test_composition_and_extension_blocks(self):
        [p] = parse_charter("""
            protocol Composite {
              include Collection as collect;
              include Review as review;
              aliases { itemId: collect.itemId | review.itemId; }
              align { collect.collector == review.requester; }
              keys { Item(itemId); }
              constraints { approved is false implies rationale is bound; }
              project for reviewer into Knowledge { review: Review(itemId) require; }
            }
        """).protocols
        assert [(i.protocol, i.alias) for i in p.includes] == [("Collection", "collect"), ("Review", "review")]
        assert p.aliases[0].members == ("collect.itemId", "review.itemId")
        assert (p.aligns[0].left, p.aligns[0].right) == ("collect.collector", "review.requester")
        assert p.keys[0].params == ("itemId",)
        kinds = [(e.kind, e.header) for e in p.extensions]
        assert kinds == [("constraints", ""), ("project", "for reviewer into Knowledge")]
        assert "implies" in p.extensions[0].body


class TestParseErrors:
    def test_error_names_line_and_token(self):
        source = "protocol P {\n  roles { a: Agent; b: Agent }\n}\n"
        with pytest.raises(CharterError) as info:
            parse_charter(source)
        err = info.value
        assert err.code == "ParseError"
        assert err.span is not None and err.span.line_col(source) == (2, 30)
        assert "';'" in err.message and "'}'" in err.message

    def test_unknown_adornment(self):
        source = "protocol P { roles { a: Agent; b: Agent; } bindings { id: UUID @key; } messages { a -> b.M { inn id; } } }"
        with pytest.raises(CharterError, match="in, out or nil"):
            parse_charter(source)
