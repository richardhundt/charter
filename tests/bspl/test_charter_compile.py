"""Charter compiler: lowering to Protocol, composition, and section 27 errors."""

from pathlib import Path

import pytest

from spall.charter import (
    CharterError,
    compile_charter,
    library_from_sources,
    load_charter_file,
    to_charter,
)
from spall.history import History, Instance, insert
from spall.document import load_protocol_file
from spall.models import Designation, Protocol, ScalarType
from spall.verify import verify

PROTOCOLS_DIR = Path(__file__).parent / "protocols"

MINIMAL = """
roleType User
protocol P {{
  roles {{ a: Agent; b: User; }}
  bindings {{ {bindings} }}
  messages {{ {messages} }}
}}
"""


NO_KEY = """protocol NoKey {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; v: String; }
  messages {
    a -> b.Open { out id; }
    a -> b.Loose { out v; }
  }
}
"""


def _compile_one(bindings: str, messages: str, **kwargs) -> Protocol:
    return compile_charter(MINIMAL.format(bindings=bindings, messages=messages), **kwargs)["P"]


def _error(source: str) -> CharterError:
    with pytest.raises(CharterError) as info:
        compile_charter(source)
    return info.value


class TestRefund:
    @pytest.fixture
    def refund(self) -> Protocol:
        return load_charter_file(PROTOCOLS_DIR / "refund.charter")

    def test_compiles_and_verifies_clean(self, refund: Protocol):
        assert verify(refund) == []

    def test_types_are_the_declared_types(self, refund: Protocol):
        defs = refund.param_defs
        assert defs["shippedAt"].datatype == ScalarType(name="DateTime")
        assert defs["amount"].datatype == ScalarType(name="Decimal")
        assert defs["orderId"].datatype == ScalarType(name="String")

    def test_doc_comment_becomes_instruction(self, refund: Protocol):
        assert refund.messages[0].instruction == "Open a return for an item on an order."

    def test_load_protocol_file_dispatches_on_suffix(self):
        assert load_protocol_file(PROTOCOLS_DIR / "refund.charter").name == "Refund"


class TestCanonicalExamples:
    @pytest.fixture(scope="class")
    def protocols(self) -> dict[str, Protocol]:
        return compile_charter((PROTOCOLS_DIR / "canonical.charter").read_text())

    def test_five_verify_clean(self, protocols: dict[str, Protocol]):
        assert set(protocols) == {"PingPong", "Purchase", "Review", "Approval", "Fulfilment", "BuyerOrSellerOffer"}
        for name in ("PingPong", "Purchase", "Review", "Approval", "Fulfilment"):
            assert verify(protocols[name]) == [], name

    def test_offer_is_safe_by_knowledge(self, protocols: dict[str, Protocol]):
        """Section 30.5 is safe by knowledge: after RfqWithBid the seller
        knows ``price`` and QuoteGenerated (``out price``) is never enabled.
        The occurrence check explores reachable states, so it sees that."""
        assert verify(protocols["BuyerOrSellerOffer"]) == []

    def test_type_aliases_resolve_to_builtins(self, protocols: dict[str, Protocol]):
        ping = protocols["PingPong"]
        assert ping.param_defs["sessionId"].datatype == ScalarType(name="UUID")
        amount = protocols["Purchase"].param_defs["amount"]
        assert amount.datatype == ScalarType(name="Decimal")
        assert [p.name for p in ping.key_params] == ["sessionId", "n"]

    def test_external_lowers_to_protocol_level_in(self, protocols: dict[str, Protocol]):
        assert protocols["Fulfilment"].param_defs["orderId"].is_ is Designation.IN
        assert protocols["Purchase"].param_defs["orderId"].is_ is Designation.OUT

    def test_a_role_keeps_its_declared_type(self, protocols: dict[str, Protocol]):
        assert protocols["Purchase"].role_defs["bank"].type == "Service"
        assert protocols["Review"].role_defs["reviewer"].type == "User"

    def test_multi_protocol_file_needs_a_name(self):
        with pytest.raises(CharterError, match="pass name="):
            load_charter_file(PROTOCOLS_DIR / "canonical.charter")
        assert load_charter_file(PROTOCOLS_DIR / "canonical.charter", name="Approval").name == "Approval"


class TestComposition:
    @pytest.fixture(scope="class")
    def source(self) -> str:
        return (PROTOCOLS_DIR / "composition.charter").read_text()

    @pytest.fixture(scope="class")
    def composite(self, source: str) -> Protocol:
        return compile_charter(source)["ReviewedCollection"]

    def test_normalized_shape(self, composite: Protocol):
        assert [r.name for r in composite.roles] == ["collector", "reviewer", "collect.source"]
        assert [p.name for p in composite.parameters] == ["itemId", "item", "review.approved"]
        assert [m.name for m in composite.messages] == ["collect.Submit", "review.Request", "review.Decision"]
        request = composite.messages[1]
        assert (request.sender, request.receiver) == ("collector", "reviewer")
        assert [(p.name, p.is_) for p in request.parameters] == [("itemId", Designation.IN), ("item", Designation.IN)]

    def test_external_is_dropped_once_a_component_produces_it(self, composite: Protocol):
        assert composite.param_defs["itemId"].is_ is Designation.OUT
        assert composite.param_defs["itemId"].key is True

    def test_a_declared_role_type_keeps_its_name_and_its_chain(self, composite: Protocol):
        assert composite.role_defs["reviewer"].type == "Reviewer"
        assert composite.role_type_chain("Reviewer") == ["Reviewer", "User", "Agent"]

    def test_composite_verifies_clean(self, composite: Protocol):
        assert verify(composite) == []

    def test_aliasing_does_not_disclose(self, composite: Protocol):
        """Appendix A vector 8: composition unifies meaning, not knowledge.
        The collector, who receives the decision, knows it; the source, who
        only sent the item, does not (each over its own history)."""
        item = "00000000-0000-0000-0000-000000492d31"
        submit = Instance("collect.Submit", {"itemId": item, "item": "paper"})
        decision = Instance("review.Decision", {"itemId": item, "review.approved": True})
        source = insert(composite, History(), submit)
        collector = insert(composite, insert(composite, History(), submit), decision)

        def knows(history: History) -> set[str]:
            return {p for instance in history.instances if instance.values["itemId"] == item for p in instance.values}

        assert "review.approved" in knows(collector)
        assert "review.approved" not in knows(source)

    def test_align_is_equivalent_to_aliases(self, source: str):
        library = library_from_sources(source)
        aligned = compile_charter("""
            protocol Aligned {
              include Collection as collect;
              include Review as review;
              align {
                collect.collector == review.requester;
                collect.itemId == review.itemId;
                collect.item == review.item;
              }
            }
        """, library)["Aligned"]
        assert [r.name for r in aligned.roles] == ["collect.collector", "collect.source", "review.reviewer"]
        assert [p.name for p in aligned.key_params] == ["collect.itemId"]
        assert verify(aligned) == []

    def test_incompatible_binding_types_are_refused(self, source: str):
        library = library_from_sources(source)
        with pytest.raises(CharterError) as info:
            compile_charter("""
                protocol Bad {
                  include Collection as collect;
                  include Review as review;
                  aliases { x: collect.item | review.approved; }
                }
            """, library)
        assert info.value.code == "TypeMismatch"

    def test_key_with_non_key_is_refused(self):
        library = library_from_sources(
            "protocol A { roles { x: Agent; y: Agent; } bindings { k: UUID @key; v: UUID; }"
            " messages { x -> y.M { out k; out v; } } }"
        )
        with pytest.raises(CharterError) as info:
            compile_charter("""
                protocol Bad {
                  include A as p;
                  include A as q;
                  aliases { z: p.k | q.v; }
                }
            """, library)
        assert info.value.code == "KeyConflict"

    def test_same_protocol_included_twice(self):
        library = library_from_sources(
            "protocol A { roles { x: Agent; y: Agent; } bindings { k: UUID @key; v: UUID; }"
            " messages { x -> y.M { out k; out v; } } }"
        )
        twice = compile_charter(
            "protocol Twice { include A as p; include A as q; aliases { k: p.k | q.k; } }", library,
        )["Twice"]
        assert [m.name for m in twice.messages] == ["p.M", "q.M"]
        assert [p.name for p in twice.key_params] == ["k"]

    def test_library_error_points_into_the_library_source(self, source: str):
        broken = source.replace("reviewer: Reviewer;", "reviewer: Nobody;")
        with pytest.raises(CharterError) as info:
            compile_charter("protocol C { include Review as review; }", library_from_sources(broken))
        err = info.value
        assert err.code == "UnknownType" and err.source == broken
        assert err.span is not None
        line, _ = err.span.line_col(broken)
        assert "reviewer: Nobody;" in broken.splitlines()[line - 1]

    def test_role_aliased_with_binding_is_refused(self, source: str):
        library = library_from_sources(source)
        with pytest.raises(CharterError) as info:
            compile_charter("""
                protocol Bad {
                  include Collection as collect;
                  include Review as review;
                  aliases { x: collect.collector | review.item; }
                }
            """, library)
        assert info.value.code == "InvalidAlias"

    def test_missing_component_and_cycles(self):
        err = _error("protocol C { include Missing as m; }")
        assert err.code == "UnknownProtocol"
        err = _error("protocol A { include B as b; }  protocol B { include A as a; }")
        assert err.code == "CyclicInclude"


class TestErrors:
    def test_unknown_role_points_at_the_message(self):
        source = MINIMAL.format(bindings="id: UUID @key;", messages="a -> c.M { out id; }")
        err = _error(source)
        assert err.code == "UnknownRole"
        assert err.span is not None
        line, _ = err.span.line_col(source)
        assert "a -> c.M" in source.splitlines()[line - 1]

    def test_unknown_binding(self):
        assert _error(MINIMAL.format(bindings="id: UUID @key;", messages="a -> b.M { out id; out x; }")).code == "UnknownBinding"

    def test_unknown_type(self):
        assert _error(MINIMAL.format(bindings="id: Widget @key;", messages="a -> b.M { out id; }")).code == "UnknownType"

    @pytest.mark.parametrize("written", ["Robot", "Human"])
    def test_unknown_role_type(self, written: str):
        err = _error(f"protocol P {{ roles {{ a: {written}; b: Agent; }} bindings {{ id: UUID @key; }} messages {{ a -> b.M {{ out id; }} }} }}")
        assert err.code == "UnknownType" and err.message == f"unknown role type '{written}'"

    def test_duplicate_declarations(self):
        assert _error(MINIMAL.format(bindings="id: UUID @key; id: String;", messages="a -> b.M { out id; }")).code == "DuplicateDeclaration"
        assert _error(MINIMAL.format(bindings="id: UUID @key;", messages="a -> b.M { out id; } a -> b.M { in id; }")).code == "DuplicateDeclaration"
        assert _error(MINIMAL.format(bindings="id: UUID @key;", messages="a -> b.M { out id; in id; }")).code == "DuplicateDeclaration"

    def test_nil_on_a_key(self):
        assert _error(MINIMAL.format(bindings="id: UUID @key;", messages="a -> b.M { nil id; }")).code == "InvalidAdornment"

    def test_no_key(self):
        assert _error(MINIMAL.format(bindings="x: String;", messages="a -> b.M { out x; }")).code == "KeyConflict"

    def test_a_message_without_a_key(self):
        """Every message carries a key (R-11.1-2, record 0020); the error names the message."""
        err = _error(NO_KEY)
        assert err.code == "KeyConflict" and err.message == "message 'Loose' carries no @key binding"
        assert err.span is not None
        assert NO_KEY.splitlines()[err.span.line_col(NO_KEY)[0] - 1].strip().startswith("a -> b.Loose")

    def test_a_message_whose_only_key_is_out(self):
        p = _compile_one("id: UUID @key;", "a -> b.Open { out id; }")
        assert [m.name for m in p.messages] == ["Open"]

    def test_self_send(self):
        assert _error(MINIMAL.format(bindings="id: UUID @key;", messages="a -> a.M { out id; }")).code == "InvalidMessage"

    def test_unknown_annotation(self):
        assert _error(MINIMAL.format(bindings="id: UUID @key @primary;", messages="a -> b.M { out id; }")).code == "UnknownAnnotation"

    def test_ui_is_no_annotation(self):
        # Presentation is outside the language (spec 6.7): the grammar parses
        # the annotation and its arguments, the compiler refuses it.
        error = _error(MINIMAL.format(
            bindings='id: UUID @key; when: Date @ui({ label: "Date (local)", control: "date" });',
            messages="a -> b.M { out id; out when; }",
        ))
        assert error.code == "UnknownAnnotation"
        assert "binding 'when': unknown annotation '@ui'" in str(error)

    def test_role_annotation(self):
        p = _compile_one("id: UUID @key; who: String @role(b);", "a -> b.M { out id; out who; }")
        assert p.param_defs["who"].role == "b"
        assert _error(MINIMAL.format(bindings="id: UUID @key; who: String @role(c);", messages="a -> b.M { out id; out who; }")).code == "UnknownRole"
        assert _error(MINIMAL.format(bindings="id: UUID @key; who: String @role;", messages="a -> b.M { out id; out who; }")).code == "InvalidAnnotation"

    def test_text_is_not_a_type(self):
        """``Text`` validated exactly as ``String`` does and was a second
        name for it; ``String`` is the one name (decided 2026-11-24)."""
        refused = _error(MINIMAL.format(bindings="id: UUID @key; body: Text;", messages="a -> b.M { out id; out body; }"))
        assert refused.code == "UnknownType"
        assert "unknown type 'Text'" in str(refused)
        p = _compile_one("id: UUID @key; body: String;", "a -> b.M { out id; out body; }")
        assert p.param_defs["body"].datatype == ScalarType(name="String")

    def test_cyclic_type_alias(self):
        err = _error("type A = B; type B = A; " + MINIMAL.format(bindings="id: A @key;", messages="a -> b.M { out id; }"))
        assert err.code == "UnknownType" and "itself" in err.message

    @pytest.mark.parametrize("block", [
        "constraints { ok is true; }",
        "project for b into Knowledge { ok: Fact(id) require; }",
    ])
    def test_a_constraints_or_project_block_is_not_in_the_language(self, block):
        """Flint's two extensions are left out (Richard, 2026-11-26): there
        is no block for them and no flag that lets one through, so a charter
        that has one does not parse, and the error is at the block."""
        source = f"""
            roleType User
            protocol P {{
              roles {{ a: Agent; b: User; }}
              bindings {{ id: UUID @key; ok: Boolean; }}
              messages {{ a -> b.M {{ out id; out ok; }} }}
              {block}
            }}
        """
        err = _error(source)
        assert err.code == "ParseError"
        line, _ = err.span.line_col(source) if err.span else (0, 0)
        assert block.split()[0] in source.splitlines()[line - 1]
        assert compile_charter(source.replace(block, ""))["P"].name == "P"

    def test_error_string_has_position(self):
        source = MINIMAL.format(bindings="id: UUID @key;", messages="a -> b.M { out id; out x; }")
        assert str(_error(source)).startswith("UnknownBinding at line ")


class TestBuiltinRoleTypes:
    """``Agent`` is the one built-in role type; every other is declared, and
    a role keeps the type it was declared with."""

    SOURCE = """\
roleType User
roleType Logic
roleType Service
roleType RulesEngine extends Logic {
  deterministic: true;
}

protocol Claims {
  roles {
    claimant: User;
    triage: Agent;
    policy: Logic;
    rules: RulesEngine;
    insurer: Service;
  }

  bindings {
    claimId: String @key;
    risk: String;
    covered: Boolean;
    verdict: Boolean;
    paid: Boolean;
  }

  messages {
    claimant -> triage.File { out claimId; }
    triage -> policy.Assess { in claimId; out risk; }
    policy -> rules.Check { in claimId; in risk; out covered; }
    rules -> insurer.Decide { in claimId; in covered; out verdict; }
    insurer -> claimant.Pay { in claimId; in verdict; out paid; }
  }
}
"""

    def test_each_role_keeps_its_declared_type(self):
        claims = compile_charter(self.SOURCE)["Claims"]
        assert {r.name: r.type for r in claims.roles} == {
            "claimant": "User",
            "triage": "Agent",
            "policy": "Logic",
            "rules": "RulesEngine",
            "insurer": "Service",
        }
        assert claims.role_type_chain("RulesEngine") == ["RulesEngine", "Logic", "Agent"]

    def test_declared_types_print_back_as_themselves(self):
        printed = to_charter(compile_charter(self.SOURCE)["Claims"])
        assert "policy: Logic;" in printed
        assert "rules: RulesEngine;" in printed  # a declared type prints as itself
        # the declaration prints with its body, which travels outside the hash
        assert "roleType RulesEngine extends Logic { deterministic: true; }" in printed
        assert "insurer: Service;" in printed
        assert compile_charter(printed)["Claims"].role_defs["policy"].type == "Logic"
