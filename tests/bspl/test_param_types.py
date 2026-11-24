"""Declared parameter types: the structured ``datatype`` on a parameter, its
lowered ``type``/``format`` view, JSON Schema, value checking through a
compliant validator (spec 6.10, docs/refs.md section 10), and lossless
charter round trips (spec sections 6 and 9.7)."""

from decimal import Decimal
from typing import Any

import pytest

from spall.charter import CharterError, compile_charter, to_charter
from spall.history import History, Instance, enabled_candidates, insert
from spall.models import (
    Designation,
    ListType,
    OptionalType,
    ParamType,
    ParameterDefinition,
    RecordField,
    RecordType,
    RefType,
    ScalarType,
    lower_param_type,
    param_type_from_legacy,
)
from spall.identity import PLAIN_DECIMAL_PATTERN, CanonicalFloat, canonical_json
from spall.schema import (
    UUID_PATTERN,
    describe_type,
    json_schema,
    message_schema,
    normalize_value,
    type_validator,
    validate_out_values,
)

UUID = ScalarType(name="UUID")
MONEY = RecordType(fields=[RecordField(name="amount", type=ScalarType(name="Decimal")),
                           RecordField(name="currency", type=ScalarType(name="String"))])
DECIMAL_SCHEMA = {
    "anyOf": [{"type": "number"}, {"type": "string", "pattern": PLAIN_DECIMAL_PATTERN}], "x-type": "Decimal",
}
UUID_SCHEMA = {"type": "string", "pattern": UUID_PATTERN, "x-type": "UUID"}
INTEGER_SCHEMA = {"type": "integer", "minimum": -(2**53 - 1), "maximum": 2**53 - 1, "x-type": "Integer"}
JSON_ALTERNATIVES = [{"type": "string"}, {"type": "number"}, {"type": "boolean"}, {"type": "object"}, {"type": "array"}]


def accepts(value: Any, t: ParamType) -> bool:
    """Does the validator accept *value* against *t*'s schema?"""
    return type_validator(t).is_valid(value)


class TestLegacyView:
    @pytest.mark.parametrize("legacy, declared", [
        (("string", None), ScalarType(name="String")),
        (("text", None), ScalarType(name="Text")),
        (("string", "uuid"), UUID),
        (("string", "date-time"), ScalarType(name="DateTime")),
        (("number", None), ScalarType(name="Decimal")),
        (("number", "float"), ScalarType(name="Float")),
        (("integer", None), ScalarType(name="Integer")),
        (("boolean", None), ScalarType(name="Boolean")),
        (("object", None), ScalarType(name="JSON")),
        (("array", None), ListType(item=ScalarType(name="JSON"))),
        (("object", "ref:Reviewer"), RefType(of="Reviewer")),
        (("object", "ref:Document"), RefType(of="Document")),
    ])
    def test_legacy_pair_round_trips(self, legacy, declared):
        assert param_type_from_legacy(*legacy) == declared
        assert lower_param_type(declared) == legacy

    def test_legacy_keys_are_accepted_on_input(self):
        p = ParameterDefinition(name="when", is_=Designation.OUT, type="string", format="date")  # type: ignore[call-arg]
        assert p.datatype == ScalarType(name="Date")
        assert (p.type, p.format) == ("string", "date")

    def test_unknown_legacy_type_is_refused(self):
        with pytest.raises(ValueError, match="unknown parameter type 'blob'"):
            ParameterDefinition(name="x", is_=Designation.OUT, type="blob")  # type: ignore[call-arg]

    def test_dump_carries_datatype_not_the_legacy_pair(self):
        p = ParameterDefinition(name="x", is_=Designation.OUT, datatype=OptionalType(inner=UUID))  # type: ignore[call-arg]
        dumped = p.model_dump(mode="json")
        assert dumped["datatype"] == {"kind": "optional", "inner": {"kind": "scalar", "name": "UUID"}}
        assert "type" not in dumped and "format" not in dumped
        assert ParameterDefinition.model_validate(dumped) == p

    def test_optional_lowers_like_its_inner(self):
        assert lower_param_type(OptionalType(inner=ScalarType(name="Text"))) == ("text", None)
        assert lower_param_type(MONEY) == ("object", None)


class TestJsonSchema:
    def test_scalars(self):
        # The pattern is the validity (record 0029); ``x-type`` is an
        # annotation nothing relies on, and there is no ``format`` (record 0034).
        assert json_schema(UUID) == UUID_SCHEMA
        assert json_schema(ScalarType(name="Decimal")) == DECIMAL_SCHEMA
        assert json_schema(ScalarType(name="Integer")) == INTEGER_SCHEMA
        assert json_schema(ScalarType(name="Float")) == {"type": "number", "x-type": "Float"}
        assert json_schema(ScalarType(name="Text")) == {"type": "string"}
        assert json_schema(ScalarType(name="JSON")) == {"anyOf": JSON_ALTERNATIVES, "x-type": "JSON"}

    def test_optional_admits_null(self):
        assert json_schema(OptionalType(inner=UUID)) == {**UUID_SCHEMA, "type": ["string", "null"]}
        assert json_schema(OptionalType(inner=ScalarType(name="JSON"))) == {
            "anyOf": [*JSON_ALTERNATIVES, {"type": "null"}], "x-type": "JSON",
        }
        assert json_schema(OptionalType(inner=ScalarType(name="Decimal"))) == {
            "anyOf": [*DECIMAL_SCHEMA["anyOf"], {"type": "null"}], "x-type": "Decimal",
        }

    def test_list_record_ref(self):
        assert json_schema(ListType(item=ScalarType(name="Integer"))) == {"type": "array", "items": INTEGER_SCHEMA}
        assert json_schema(MONEY) == {
            "type": "object",
            "properties": {"amount": DECIMAL_SCHEMA, "currency": {"type": "string"}},
            "required": ["amount", "currency"],
            "additionalProperties": False,
        }
        assert json_schema(RefType(of="Reviewer"))["x-entity"] == "Reviewer"

    def test_message_schema_uses_declared_types(self):
        [p] = compile_charter("""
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
        assert not accepts(None, ScalarType(name="JSON"))
        assert accepts(None, OptionalType(inner=ScalarType(name="JSON")))
        assert accepts("0193b8a2-7c1e-7d3a-9f00-1c2d3e4f5a6b", OptionalType(inner=UUID))
        assert not accepts("x", OptionalType(inner=UUID))

    def test_scalars(self):
        assert accepts(3, ScalarType(name="Integer")) and not accepts(True, ScalarType(name="Integer"))
        for value in ({"a": 1}, "s", 1.5, False, [1, None]):
            assert accepts(value, ScalarType(name="JSON")), value

    def test_integers_are_within_two_to_the_53(self):
        integer = ScalarType(name="Integer")
        assert accepts(2**53 - 1, integer) and accepts(-(2**53 - 1), integer)
        assert not accepts(2**53, integer) and not accepts(-(2**53), integer)
        assert not accepts(3.5, integer)

    def test_an_integral_float_is_an_integer(self):
        """JSON Schema's ``integer`` is a number with a zero fraction, so
        ``3.0`` is accepted; it is stored as the integer it is."""
        integer = ScalarType(name="Integer")
        assert accepts(3.0, integer)
        assert normalize_value(3.0, integer) == 3 and type(normalize_value(3.0, integer)) is int

    def test_a_decimal_is_a_string_and_ingest_accepts_numbers(self):
        decimal = ScalarType(name="Decimal")
        for accepted in ("3.5", "-0.25", "0", "3.50", 3.5, 3, Decimal("3.500")):
            assert accepts(accepted, decimal), accepted
        for refused in ("3.5e2", "abc", ".5", "", "3.5\n", True, [1], None):
            assert not accepts(refused, decimal), refused
        assert normalize_value(9.99, decimal) == "9.99"
        assert normalize_value("9.990", decimal) == "9.99"
        assert normalize_value(Decimal("-0.00"), decimal) == "0"
        assert normalize_value(0.1 + 0.2, decimal) == "0.30000000000000004"

    def test_a_float_is_a_number_marked_for_canonical_json(self):
        number = ScalarType(name="Float")
        for accepted in (0.5, 3, -1e21, 0.0):
            assert accepts(accepted, number), accepted
        for refused in ("0.5", True, None):
            assert not accepts(refused, number), refused
        marked = normalize_value(3, number)
        assert isinstance(marked, CanonicalFloat) and marked == 3.0
        assert canonical_json({"score": normalize_value(0.1, number)}) == b'{"score":0.1}'

    def test_non_finite_numbers_are_not_json(self):
        """The validator reads JSON values; NaN and the infinities are none,
        so it has no keyword to refuse them by.  Normalisation leaves them as
        they are and canonical JSON refuses them where they would be hashed."""
        for t in (ScalarType(name="Decimal"), ScalarType(name="Float")):
            for value in (float("nan"), float("inf")):
                assert accepts(value, t)
                with pytest.raises((TypeError, ValueError)):
                    canonical_json({"v": normalize_value(value, t)})

    def test_json_values_are_untyped(self):
        """``JSON`` is any value but ``null``, and a ``null`` inside one is
        data: the subset has no recursion, so it cannot say "no floats at
        any depth".  Canonical JSON refuses a float
        or an unsafe integer inside one when the record is hashed."""
        untyped = ScalarType(name="JSON")
        assert accepts({"a": [1, "b", None, True]}, untyped)
        assert accepts({"a": 0.5}, untyped)
        with pytest.raises(TypeError):
            canonical_json({"v": normalize_value({"a": 0.5}, untyped)})
        with pytest.raises(ValueError):
            canonical_json({"v": normalize_value([2**53], untyped)})

    def test_records_and_lists_normalise_their_decimals(self):
        assert normalize_value({"amount": 9.5, "currency": "EUR"}, MONEY) == {"amount": "9.5", "currency": "EUR"}
        assert normalize_value([1, 2.50], ListType(item=ScalarType(name="Decimal"))) == ["1", "2.5"]
        assert normalize_value(None, OptionalType(inner=ScalarType(name="Decimal"))) is None

    def test_list_and_record(self):
        assert accepts([1, 2], ListType(item=ScalarType(name="Integer")))
        assert not accepts([1, "2"], ListType(item=ScalarType(name="Integer")))
        assert accepts({"amount": 9.5, "currency": "EUR"}, MONEY)
        assert not accepts({"amount": 9.5}, MONEY)
        assert not accepts({"amount": 9.5, "currency": "EUR", "x": 1}, MONEY)

    def test_validate_out_values_names_the_charter_type(self):
        [p] = compile_charter("""
            roleType User
            protocol P {
              roles { a: Agent; b: User; }
              bindings { id: UUID @key; total: { amount: Decimal; currency: String; }; }
              messages { a -> b.M { out id; out total; } }
            }
        """).values()
        with pytest.raises(ValueError, match=r"expected type '\{ amount: Decimal; currency: String; \}'"):
            validate_out_values(p.messages[0], p, {"id": "00000000-0000-0000-0000-000000492d31", "total": "nine"})
        assert validate_out_values(p.messages[0], p, {"id": "00000000-0000-0000-0000-000000492d31", "total": {"amount": 9, "currency": "EUR"}})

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
    body: Text;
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
        typed = compile_charter(self.SOURCE)["Typed"]
        defs = typed.param_defs
        assert defs["note"].datatype == OptionalType(inner=ScalarType(name="String"))
        assert defs["tags"].datatype == ListType(item=ScalarType(name="String"))
        assert defs["total"].datatype == MONEY
        assert defs["reviewer"].datatype == RefType(of="Person")
        assert defs["body"].datatype == ScalarType(name="Text")
        printed = to_charter(typed)
        assert "    total: { amount: Decimal; currency: String; };\n" in printed
        assert compile_charter(printed)["Typed"] == typed

    def test_out_on_external_is_refused(self):
        with pytest.raises(CharterError) as info:
            compile_charter("""
                roleType User
                protocol P {
                  roles { a: Agent; b: User; }
                  bindings { id: UUID @key @external; }
                  messages { a -> b.M { out id; } }
                }
            """)
        assert info.value.code == "InvalidAdornment" and "@external" in info.value.message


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
        return compile_charter(self.SOURCE)["Notes"]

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
            compile_charter("""
                roleType User
                protocol P {
                  roles { a: Agent; b: User; }
                  bindings { id: UUID? @key; }
                  messages { a -> b.M { out id; } }
                }
            """)
        assert info.value.code == "TypeMismatch" and "optional" in info.value.message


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
        return compile_charter(ENUM_SOURCE)["Triage"]

    def test_inline_and_aliased_enumerations_compile(self):
        from spall.models import EnumType

        p = self._triage()
        assert p.param_defs["priority"].datatype == EnumType(values=["low", "normal", "high"])
        assert p.param_defs["decision"].datatype == EnumType(values=["approve", "reject"])
        assert p.param_defs["note"].datatype == OptionalType(inner=EnumType(values=["short", "long"]))
        assert lower_param_type(p.param_defs["decision"].datatype) == ("string", None)

    def test_json_schema_and_description(self):
        p = self._triage()
        assert json_schema(p.param_defs["decision"].datatype) == {"type": "string", "enum": ["approve", "reject"]}
        # An optional enumeration lists null among its values: ``enum`` is read
        # beside ``type``, and both must admit it.
        assert json_schema(p.param_defs["note"].datatype) == {"type": ["string", "null"], "enum": ["short", "long", None]}
        assert describe_type(p.param_defs["priority"].datatype) == '"low" | "normal" | "high"'
        decide = next(m for m in p.messages if m.name == "Decide")
        assert message_schema(decide, p)["properties"]["decision"]["enum"] == ["approve", "reject"]

    def test_values_outside_the_set_are_rejected(self):
        p = self._triage()
        decision = p.param_defs["decision"].datatype
        assert accepts("approve", decision)
        assert not accepts("maybe", decision)
        assert not accepts(None, decision)
        assert accepts(None, p.param_defs["note"].datatype)

        decide = next(m for m in p.messages if m.name == "Decide")
        assert validate_out_values(decide, p, {"decision": "reject", "note": None}) == {"decision": "reject", "note": None}
        with pytest.raises(ValueError, match="expected type '\"approve\" \\| \"reject\"'"):
            validate_out_values(decide, p, {"decision": "maybe", "note": None})

    def test_round_trips_through_the_printer(self):
        p = self._triage()
        printed = to_charter(p)
        assert 'priority: "low" | "normal" | "high";' in printed
        assert 'note: ("short" | "long")?;' in printed or 'note: "short" | "long"?;' in printed
        assert compile_charter(printed)["Triage"] == p

    def test_repeated_values_are_an_error(self):
        broken = ENUM_SOURCE.replace('"low" | "normal" | "high"', '"low" | "high" | "low"')
        with pytest.raises(CharterError, match="repeats the value 'low'"):
            compile_charter(broken)

    def test_enumerations_in_composition_must_match_exactly(self):
        from spall.charter import compile_charter as compile_all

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
            compile_all(source)
        agreeing = source.replace('("approve" | "reject" | "defer") @external', 'Decision @external')
        assert "Audited" in compile_all(agreeing)
