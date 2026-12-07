"""Declared parameter types: the structured ``datatype`` on a parameter, its
lowered ``type``/``format`` view, JSON Schema, value checking through a
compliant validator (spec 6.10, docs/refs.md section 10), and lossless
charter round trips (spec sections 6 and 9.7)."""

from decimal import Decimal as HostDecimal
from typing import Any

import pytest

from tests.support import as_dict, both_accept, from_dict
from charter.ail import CharterError, Charters, Printer
from charter.verifier.history import History, Instance, enabled_candidates, insert
from charter.model.models import (
    RuleBroken,
    Adornment,
    ListType,
    OptionalType,
    ParamType,
    ParameterDefinition,
    StructField,
    StructType,
    RefType,
    Scalar,
    ScalarType,
)
from charter.model.identity import canonical_json
from charter.model.patterns import PLAIN_DECIMAL_PATTERN
from charter.ail.printer import describe_type
from charter.adapters.json_schema import json_schema, message_schema
from charter.model.normal_form import normalize_value
from charter.model.patterns import UUID_PATTERN
from tests.support import validate_out_values

UUID = ScalarType(name=Scalar.UUID)
MONEY = StructType(fields=[StructField(name="amount", type=ScalarType(name=Scalar.DECIMAL)),
                           StructField(name="currency", type=ScalarType(name=Scalar.STRING))])
DECIMAL_SCHEMA = {"type": "string", "pattern": PLAIN_DECIMAL_PATTERN, "x-type": "Decimal"}
UUID_SCHEMA = {"type": "string", "pattern": UUID_PATTERN, "x-type": "UUID"}
INTEGER_SCHEMA = {"type": "integer", "minimum": -(2**53 - 1), "maximum": 2**53 - 1, "x-type": "Integer"}
JSON_ALTERNATIVES = [{"type": "string"}, {"type": "number"}, {"type": "boolean"}, {"type": "object"}, {"type": "array"}]


def accepts(value: Any, t: ParamType) -> bool:
    """Is *value* a value of *t*, by the engine's check and by the published schema alike?"""
    return both_accept(value, t)


class TestTheModelHasOnlyTheDeclaredType:
    def test_the_older_type_and_format_pair_is_refused(self):
        """The platform wrote a type as two strings, ``type`` and ``format``,
        and converted them.  Here ``type`` is the declared type and nothing
        is converted: a string is refused, and the class has no ``format``."""
        with pytest.raises(RuleBroken, match="a parameter type is expected, not 'string'"):
            ParameterDefinition(name="when", type="string")  # type: ignore[arg-type]
        with pytest.raises(TypeError, match="unexpected keyword argument 'format'"):
            ParameterDefinition(name="when", format="date")  # type: ignore[call-arg]

    def test_the_fields_are_the_declared_type_and_no_legacy_pair(self):
        p = ParameterDefinition(name="x", type=OptionalType(inner=UUID))
        written = as_dict(p)
        assert written["type"] == {"type": "optional", "inner": {"type": "scalar", "name": "UUID"}}
        assert "datatype" not in written and "format" not in written
        assert from_dict(ParameterDefinition, written) == p


def test_text_is_not_a_scalar():
    """``Text`` was a second name for ``String`` (the same schema, another
    hash); the model has one name (decided 2026-11-24)."""
    with pytest.raises(RuleBroken):
        ScalarType(name="Text")  # type: ignore[arg-type]
    assert json_schema(ScalarType(name=Scalar.STRING)) == {"type": "string"}


class TestJsonSchema:
    def test_scalars(self):
        # The pattern is the validity (record 0029); ``x-type`` is an
        # annotation nothing relies on, and there is no ``format`` (record 0034).
        assert json_schema(UUID) == UUID_SCHEMA
        assert json_schema(ScalarType(name=Scalar.DECIMAL)) == DECIMAL_SCHEMA
        assert json_schema(ScalarType(name=Scalar.INTEGER)) == INTEGER_SCHEMA
        assert json_schema(ScalarType(name=Scalar.FLOAT)) == {"type": "number", "x-type": "Float"}
        assert json_schema(ScalarType(name=Scalar.STRING)) == {"type": "string"}
        assert json_schema(ScalarType(name=Scalar.JSON)) == {"anyOf": JSON_ALTERNATIVES, "x-type": "JSON"}

    def test_optional_admits_null(self):
        assert json_schema(OptionalType(inner=UUID)) == {**UUID_SCHEMA, "type": ["string", "null"]}
        assert json_schema(OptionalType(inner=ScalarType(name=Scalar.JSON))) == {
            "anyOf": [*JSON_ALTERNATIVES, {"type": "null"}], "x-type": "JSON",
        }
        assert json_schema(OptionalType(inner=ScalarType(name=Scalar.DECIMAL))) == {**DECIMAL_SCHEMA, "type": ["string", "null"]}

    def test_list_struct_ref(self):
        assert json_schema(ListType(item=ScalarType(name=Scalar.INTEGER))) == {"type": "array", "items": INTEGER_SCHEMA}
        assert json_schema(MONEY) == {
            "type": "object",
            "properties": {"amount": DECIMAL_SCHEMA, "currency": {"type": "string"}},
            "required": ["amount", "currency"],
            "additionalProperties": False,
        }
        assert json_schema(RefType(of="Reviewer"))["x-ref"] == "Reviewer"

    def test_message_schema_uses_declared_types(self):
        [p] = Charters().compile("""
            roleType User
            protocol P {
              roles { a: Agent; b: User; }
              bindings { id: UUID @key; note: String?; total: { amount: Decimal; currency: String; }; }
              messages { a -> b.M { out id; out note; out total; } }
            }
        """).values()
        schema = message_schema(p.messages[0], p)
        assert schema["properties"]["note"] == {"type": ["string", "null"]}
        assert schema["properties"]["total"]["required"] == ["amount", "currency"]


class TestValueChecking:
    """The validator decides; normalisation only rewrites what it accepted."""

    def test_null_only_under_optional(self):
        assert not accepts(None, UUID)
        assert accepts(None, OptionalType(inner=UUID))
        assert not accepts(None, ScalarType(name=Scalar.JSON))
        assert accepts(None, OptionalType(inner=ScalarType(name=Scalar.JSON)))
        assert accepts("0193b8a2-7c1e-7d3a-9f00-1c2d3e4f5a6b", OptionalType(inner=UUID))
        assert not accepts("x", OptionalType(inner=UUID))

    def test_scalars(self):
        assert accepts(3, ScalarType(name=Scalar.INTEGER)) and not accepts(True, ScalarType(name=Scalar.INTEGER))
        for value in ({"a": 1}, "s", 1.5, False, [1, None]):
            assert accepts(value, ScalarType(name=Scalar.JSON)), value

    def test_integers_are_within_two_to_the_53(self):
        integer = ScalarType(name=Scalar.INTEGER)
        assert accepts(2**53 - 1, integer) and accepts(-(2**53 - 1), integer)
        assert not accepts(2**53, integer) and not accepts(-(2**53), integer)
        assert not accepts(3.5, integer)

    def test_an_integral_float_is_an_integer(self):
        """JSON Schema's ``integer`` is a number with a zero fraction, so
        ``3.0`` is accepted; it is stored as the integer it is."""
        integer = ScalarType(name=Scalar.INTEGER)
        assert accepts(3.0, integer)
        assert normalize_value(3.0, integer) == 3 and type(normalize_value(3.0, integer)) is int

    def test_a_decimal_is_a_string_and_never_a_number(self):
        decimal = ScalarType(name=Scalar.DECIMAL)
        for accepted in ("3.5", "-0.25", "0", "3.50", "12345678901234567890123"):
            assert accepts(accepted, decimal), accepted
        # A JSON number is a double and cannot carry exact digits.
        for refused in (3.5, 3, 0.1 + 0.2, 12345678901234567890123, "3.5e2", "abc", ".5", "", "3.5\n", True, [1], None):
            assert not accepts(refused, decimal), refused
        # The host's own decimal type is not a JSON value.  This is asked of
        # the package's check alone: the validator of the published schema
        # takes the host's type for a number.
        from charter.model.check import type_problem
        assert type_problem(HostDecimal("3.500"), decimal, []) is not None
        assert normalize_value("9.99", decimal) == "9.99"
        assert normalize_value("9.990", decimal) == "9.99"
        assert normalize_value("-0.0", decimal) == "0"
        assert normalize_value("12345678901234567890123", decimal) == "12345678901234567890123"

    def test_a_float_is_a_double_that_canonical_json_writes(self):
        number = ScalarType(name=Scalar.FLOAT)
        for accepted in (0.5, 3, -1e21, 0.0):
            assert accepts(accepted, number), accepted
        for refused in ("0.5", True, None):
            assert not accepts(refused, number), refused
        assert normalize_value(3, number) == 3 and type(normalize_value(3, number)) is int
        assert normalize_value(3.0, number) == 3 and type(normalize_value(3.0, number)) is int
        assert canonical_json({"score": normalize_value(3.0, number)}) == b'{"score":3}'
        assert canonical_json({"score": normalize_value(0.1, number)}) == b'{"score":0.1}'

    def test_non_finite_numbers_are_not_json(self):
        """NaN and the infinities are not JSON values, so the check of a
        value refuses them as a number of any type.  Until 2026-11-26 the
        check let them through and left canonical JSON to refuse them where
        they would be hashed, which a state that is never hashed did not
        reach.  A JSON Schema has no keyword for this; the package's own
        check does not need one."""
        from charter.model.check import type_problem

        # asked of the package's check alone: the published schema, which the
        # helper ``accepts`` holds the check to, cannot say this
        for t in (ScalarType(name=Scalar.DECIMAL), ScalarType(name=Scalar.FLOAT), ScalarType(name=Scalar.JSON)):
            for value in (float("nan"), float("inf"), float("-inf")):
                assert type_problem(value, t, []) is not None

    def test_json_values_are_untyped(self):
        """``JSON`` is any value but ``null``, and a ``null`` inside one is
        data.  A number inside one is a double, as a number alone is, and
        canonical JSON writes it."""
        untyped = ScalarType(name=Scalar.JSON)
        assert accepts({"a": [1, "b", None, True]}, untyped)
        assert accepts({"a": 0.5}, untyped)
        assert canonical_json({"v": normalize_value({"a": 0.5}, untyped)}) == b'{"v":{"a":0.5}}'
        assert canonical_json({"v": normalize_value([2**53 + 1, 1.0], untyped)}) == b'{"v":[9007199254740992,1]}'

    def test_structs_and_lists_normalise_their_decimals(self):
        assert normalize_value({"amount": "9.50", "currency": "EUR"}, MONEY) == {"amount": "9.5", "currency": "EUR"}
        assert normalize_value(["1", "2.50"], ListType(item=ScalarType(name=Scalar.DECIMAL))) == ["1", "2.5"]
        assert normalize_value(None, OptionalType(inner=ScalarType(name=Scalar.DECIMAL))) is None

    def test_list_and_struct(self):
        assert accepts([1, 2], ListType(item=ScalarType(name=Scalar.INTEGER)))
        assert not accepts([1, "2"], ListType(item=ScalarType(name=Scalar.INTEGER)))
        assert accepts({"amount": "9.5", "currency": "EUR"}, MONEY)
        assert not accepts({"amount": 9.5, "currency": "EUR"}, MONEY)
        assert not accepts({"amount": "9.5"}, MONEY)
        assert not accepts({"amount": "9.5", "currency": "EUR", "x": 1}, MONEY)

    def test_validate_out_values_names_the_charter_type(self):
        [p] = Charters().compile("""
            roleType User
            protocol P {
              roles { a: Agent; b: User; }
              bindings { id: UUID @key; total: { amount: Decimal; currency: String; }; }
              messages { a -> b.M { out id; out total; } }
            }
        """).values()
        with pytest.raises(ValueError, match=r"expected type '\{ amount: Decimal; currency: String; \}'"):
            validate_out_values(p.messages[0], p, {"id": "00000000-0000-0000-0000-000000492d31", "total": "nine"})
        assert validate_out_values(p.messages[0], p, {"id": "00000000-0000-0000-0000-000000492d31", "total": {"amount": "9", "currency": "EUR"}})

    def test_describe(self):
        assert describe_type(OptionalType(inner=ListType(item=RefType(of="Item")))) == "Ref<Item>[]?"


class TestCharterIsLossless:
    SOURCE = """\
roleType User
type Money = { amount: Decimal; currency: String; };
kind Person;

protocol Typed {
  roles {
    a: Agent;
    b: User;
  }

  bindings {
    id: UUID @key;
    note: String?;
    tags: String[];
    total: Money;
    reviewer: Ref<Person>;
    body: String;
  }

  messages {
    a -> b.M {
      out id;
      out note;
      out tags;
      out total;
      out reviewer;
      out body;
    }
  }
}
"""

    def test_declared_types_survive_compile_and_print(self):
        typed = Charters().compile(self.SOURCE)["Typed"]
        assert typed.parameter("note").type == OptionalType(inner=ScalarType(name=Scalar.STRING))
        assert typed.parameter("tags").type == ListType(item=ScalarType(name=Scalar.STRING))
        assert typed.parameter("total").type == MONEY
        assert typed.parameter("reviewer").type == RefType(of="Person")
        assert typed.parameter("body").type == ScalarType(name=Scalar.STRING)
        printed = Printer(typed).text()
        assert "    total: { amount: Decimal; currency: String; };\n" in printed
        assert Charters().compile(printed)["Typed"] == typed

    def test_out_on_external_is_refused(self):
        with pytest.raises(CharterError) as info:
            Charters().compile("""
                roleType User
                protocol P {
                  roles { a: Agent; b: User; }
                  bindings { id: UUID @key @external; }
                  messages { a -> b.M { out id; } }
                }
            """)
        assert info.value.rules == ["MSG-6"] and "external parameter 'id'" in info.value.message


class TestNullIsAValue:
    """Spec 6.3: present-with-null is a bound fact, distinct from absent."""

    SOURCE = """
        roleType User
        protocol Notes {
          roles { a: Agent; b: User; c: Agent; }
          bindings { id: UUID @key; note: String?; echo: String; quiet: String; }
          messages {
            a -> b.Open { out id; out note; }
            b -> a.Echo { in id; in note; out echo; }
            b -> c.Again { in id; out note; }
            b -> c.Quiet { in id; nil note; out quiet; }
          }
        }
    """

    @pytest.fixture
    def notes(self):
        return Charters().compile(self.SOURCE)["Notes"]

    OPEN = Instance("Open", {"id": "00000000-0000-0000-0000-0000004e2d31", "note": None})

    def test_null_out_is_known_and_carried_as_an_input(self, notes):
        """b, which received a null note, knows it: Echo takes it ``in``
        (record 0014, over b's own history)."""
        b = insert(notes, History(), self.OPEN)
        [echo] = [c for c in enabled_candidates(notes, b, "b") if c.message == "Echo"]
        assert echo.inputs == {"id": "00000000-0000-0000-0000-0000004e2d31", "note": None}

    def test_null_blocks_out_and_nil_like_any_value(self, notes):
        b = insert(notes, History(), self.OPEN)
        assert {c.message for c in enabled_candidates(notes, b, "b")} == {"Echo"}

    def test_null_for_a_non_optional_type_is_still_refused(self, notes):
        [echo] = [m for m in notes.messages if m.name == "Echo"]
        with pytest.raises(ValueError, match="expected type 'String'"):
            validate_out_values(echo, notes, {"echo": None})

    def test_optional_key_is_refused(self):
        with pytest.raises(CharterError) as info:
            Charters().compile("""
                roleType User
                protocol P {
                  roles { a: Agent; b: User; }
                  bindings { id: UUID? @key; }
                  messages { a -> b.M { out id; } }
                }
            """)
        assert info.value.rules == ["PAR-4"] and "optional" in info.value.message


# ── Enumerations (spec 6.9) ──────────────────────────────────────────

ENUM_SOURCE = """\
roleType User
type Decision = "approve" | "reject";

protocol Triage {
  roles {
    nurse: User;
    doctor: User;
  }

  bindings {
    caseId: UUID @key;
    priority: "low" | "normal" | "high";
    decision: Decision;
    note: ("short" | "long")?;
  }

  messages {
    nurse -> doctor.Present {
      out caseId;
      out priority;
    }

    doctor -> nurse.Decide {
      in caseId;
      out decision;
      out note;
    }
  }
}
"""


class TestEnum:
    def _triage(self):
        return Charters().compile(ENUM_SOURCE)["Triage"]

    def test_inline_and_aliased_enumerations_compile(self):
        from charter.model.models import EnumType

        p = self._triage()
        assert p.parameter("priority").type == EnumType(values=["low", "normal", "high"])
        assert p.parameter("decision").type == EnumType(values=["approve", "reject"])
        assert p.parameter("note").type == OptionalType(inner=EnumType(values=["short", "long"]))

    def test_json_schema_and_description(self):
        p = self._triage()
        assert json_schema(p.parameter("decision").type) == {"type": "string", "enum": ["approve", "reject"]}
        # An optional enumeration lists null among its values: ``enum`` is read
        # beside ``type``, and both must admit it.
        assert json_schema(p.parameter("note").type) == {"type": ["string", "null"], "enum": ["short", "long", None]}
        assert describe_type(p.parameter("priority").type) == '"low" | "normal" | "high"'
        decide = next(m for m in p.messages if m.name == "Decide")
        assert message_schema(decide, p)["properties"]["decision"]["enum"] == ["approve", "reject"]

    def test_values_outside_the_set_are_rejected(self):
        p = self._triage()
        decision = p.parameter("decision").type
        assert accepts("approve", decision)
        assert not accepts("maybe", decision)
        assert not accepts(None, decision)
        assert accepts(None, p.parameter("note").type)

        decide = next(m for m in p.messages if m.name == "Decide")
        assert validate_out_values(decide, p, {"decision": "reject", "note": None}) == {"decision": "reject", "note": None}
        with pytest.raises(ValueError, match="expected type '\"approve\" \\| \"reject\"'"):
            validate_out_values(decide, p, {"decision": "maybe", "note": None})

    def test_round_trips_through_the_printer(self):
        p = self._triage()
        printed = Printer(p).text()
        assert 'priority: "low" | "normal" | "high";' in printed
        assert 'note: ("short" | "long")?;' in printed or 'note: "short" | "long"?;' in printed
        assert Charters().compile(printed)["Triage"] == p

    def test_repeated_values_are_an_error(self):
        broken = ENUM_SOURCE.replace('"low" | "normal" | "high"', '"low" | "high" | "low"')
        with pytest.raises(CharterError, match="an enumeration: the value 'low' is listed twice"):
            Charters().compile(broken)

    def test_enumerations_in_composition_must_match_exactly(self):

        source = ENUM_SOURCE + """
protocol Review {
  roles {
    doctor: User;
    auditor: User;
  }

  bindings {
    caseId: UUID @key @external;
    decision: ("approve" | "reject" | "defer") @external;
    verdict: Boolean;
  }

  messages {
    doctor -> auditor.Submit { in caseId; in decision; }
    auditor -> doctor.Verdict { in caseId; out verdict; }
  }
}

protocol Audited {
  include Triage as triage;
  include Review as review;

  aliases {
    doctor: triage.doctor | review.doctor;
    caseId: triage.caseId | review.caseId;
    decision: triage.decision | review.decision;
  }
}
"""
        with pytest.raises(CharterError, match="decision"):
            Charters().compile(source)
        agreeing = source.replace('("approve" | "reject" | "defer") @external', 'Decision @external')
        assert "Audited" in Charters().compile(agreeing)
