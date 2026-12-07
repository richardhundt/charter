"""Tests for BSPL Pydantic models and validation."""

import pytest

from tests.support import as_dict, from_dict
from charter.model.models import (
    RuleBroken,
    Scalar,
    ScalarType,
    Adornment,
    MessageDefinition,
    MessageParameter,
    ParameterDefinition,
    RoleDefinition,
    RoleTypeDefinition,
)
from charter.model.protocol import Protocol


def _make_purchase_protocol(**overrides):
    """Helper to build a valid Purchase protocol with optional overrides."""
    defaults = dict(
        name="Purchase",
        roles=[
            RoleDefinition(name="B", type="Agent"),
            RoleDefinition(name="S", type="Agent"),
        ],
        parameters=[
            ParameterDefinition(name="ID", key=True),
            ParameterDefinition(name="item"),
            ParameterDefinition(name="price", type=ScalarType(name=Scalar.DECIMAL)),
            ParameterDefinition(name="accepted", type=ScalarType(name=Scalar.BOOLEAN)),
        ],
        messages=[
            MessageDefinition(
                name="Request", sender="B", receiver="S",
                parameters=[
                    MessageParameter(name="ID", adornment=Adornment.OUT),
                    MessageParameter(name="item", adornment=Adornment.OUT),
                ],
            ),
            MessageDefinition(
                name="Offer", sender="S", receiver="B",
                parameters=[
                    MessageParameter(name="ID", adornment=Adornment.IN),
                    MessageParameter(name="item", adornment=Adornment.IN),
                    MessageParameter(name="price", adornment=Adornment.OUT),
                ],
            ),
            MessageDefinition(
                name="Accept", sender="B", receiver="S",
                parameters=[
                    MessageParameter(name="ID", adornment=Adornment.IN),
                    MessageParameter(name="price", adornment=Adornment.IN),
                    MessageParameter(name="accepted", adornment=Adornment.OUT),
                ],
            ),
        ],
    )
    defaults.update(overrides)
    return Protocol(**defaults)


class TestProtocolValidation:
    def test_valid_protocol(self):
        proto = _make_purchase_protocol()
        assert proto.name == "Purchase"
        assert len(proto.roles) == 2
        assert len(proto.key_parameters()) == 1

    def test_missing_key_param_raises(self):
        with pytest.raises(RuleBroken, match="at least one key parameter"):
            Protocol(
                name="Bad",
                roles=[
                    RoleDefinition(name="A", type="Agent"),
                    RoleDefinition(name="B", type="Agent"),
                ],
                parameters=[
                    ParameterDefinition(name="x"),
                ],
                messages=[
                    MessageDefinition(
                        name="M", sender="A", receiver="B",
                        parameters=[MessageParameter(name="x", adornment=Adornment.OUT)],
                    ),
                ],
            )

    def test_unknown_role_in_message_raises(self):
        with pytest.raises(RuleBroken, match="sender 'X' not in roles"):
            _make_purchase_protocol(
                messages=[
                    MessageDefinition(
                        name="Bad", sender="X", receiver="S",
                        parameters=[MessageParameter(name="ID", adornment=Adornment.OUT)],
                    ),
                ],
            )

    def test_unknown_param_in_message_raises(self):
        with pytest.raises(RuleBroken, match="parameter 'unknown'"):
            _make_purchase_protocol(
                messages=[
                    MessageDefinition(
                        name="Bad", sender="B", receiver="S",
                        parameters=[MessageParameter(name="unknown", adornment=Adornment.OUT)],
                    ),
                ],
            )

    def test_sender_equals_receiver_raises(self):
        with pytest.raises(RuleBroken, match="sender and receiver must differ"):
            MessageDefinition(
                name="Bad", sender="B", receiver="B",
                parameters=[MessageParameter(name="x", adornment=Adornment.OUT)],
            )

    def test_param_role_referencing_nonexistent_role_raises(self):
        with pytest.raises(RuleBroken, match="role 'Ghost' not in roles"):
            Protocol(
                name="Bad",
                roles=[
                    RoleDefinition(name="A", type="Agent"),
                    RoleDefinition(name="B", type="Agent"),
                ],
                parameters=[
                    ParameterDefinition(name="ID", key=True),
                    ParameterDefinition(name="x", role="Ghost"),
                ],
                messages=[
                    MessageDefinition(
                        name="M", sender="A", receiver="B",
                        parameters=[
                            MessageParameter(name="ID", adornment=Adornment.OUT),
                            MessageParameter(name="x", adornment=Adornment.OUT),
                        ],
                    ),
                ],
            )

    def test_a_role_of_an_undeclared_type_raises(self):
        proto = _make_purchase_protocol()
        roles = [{"name": r.name, "type": "invalid"} for r in proto.roles]
        with pytest.raises(RuleBroken, match="the role type 'invalid' is neither 'Agent' nor declared"):
            from_dict(Protocol, {**as_dict(proto), "roles": roles})

    def test_a_parameter_is_found_by_its_name(self):
        proto = _make_purchase_protocol()
        assert proto.parameter("ID").name == "ID"
        assert proto.parameter("ID").key is True
        assert proto.parameter("ID") is [p for p in proto.parameters if p.name == "ID"][0]
        with pytest.raises(KeyError):
            proto.parameter("absent")

    def test_the_key_parameters_are_the_parameters_that_are_keys(self):
        proto = _make_purchase_protocol()
        assert proto.key_parameters() == [p for p in proto.parameters if p.key]
        assert [p.name for p in proto.key_parameters()] == ["ID"]


class TestAdornment:
    def test_values(self):
        assert Adornment.IN == "in"
        assert Adornment.OUT == "out"
        assert Adornment.NIL == "nil"


class TestWellFormedAsBsplSaysIt:
    """Two requirements of the BSPL paper that the model did not hold until
    2026-11-26 (Richard: "Yes, refuse both"): ``PRO-2`` and ``MSG-7`` of the
    specification."""

    KEY = ParameterDefinition(name="id", key=True)
    OPEN = MessageDefinition(name="Open", sender="a", receiver="b", parameters=[MessageParameter(name="id", adornment=Adornment.OUT)])
    TWO = [RoleDefinition(name="a"), RoleDefinition(name="b")]

    @pytest.mark.parametrize("roles", [[], [RoleDefinition(name="a")]], ids=["no role", "one role"])
    def test_fewer_than_two_roles_is_refused(self, roles):
        """BSPL L1: "two or more roles"."""
        with pytest.raises(RuleBroken, match="Protocol 'P' must have two or more roles"):
            Protocol(name="P", roles=roles, parameters=[self.KEY], messages=[])

    def test_no_message_is_refused(self):
        """BSPL L1: "one or more references to constituent protocols or messages"."""
        with pytest.raises(RuleBroken, match="Protocol 'P' must have one or more messages"):
            Protocol(name="P", roles=self.TWO, parameters=[self.KEY], messages=[])

    def test_a_non_key_that_no_message_adorns_out_is_refused(self):
        """BSPL section 3.3: "a parameter that is adorned out in the
        declaration must be out in at least one reference".  ``x`` is read
        and tested for, and never produced."""
        use = MessageDefinition(name="Use", sender="b", receiver="a", parameters=[
            MessageParameter(name="id", adornment=Adornment.IN), MessageParameter(name="x", adornment=Adornment.IN)])
        clear = MessageDefinition(name="Clear", sender="b", receiver="a", parameters=[
            MessageParameter(name="id", adornment=Adornment.IN), MessageParameter(name="x", adornment=Adornment.NIL)])
        with pytest.raises(RuleBroken, match="Parameter 'x' is not external and no message adorns it out"):
            Protocol(name="P", roles=self.TWO, parameters=[self.KEY, ParameterDefinition(name="x")],
                     messages=[self.OPEN, use, clear])

    def test_a_key_that_no_message_adorns_out_is_refused(self):
        with pytest.raises(RuleBroken, match="Parameter 'round' is not external and no message adorns it out"):
            Protocol(name="P", roles=self.TWO,
                     parameters=[self.KEY, ParameterDefinition(name="round", key=True)], messages=[self.OPEN])

    def test_a_parameter_that_no_message_mentions_is_refused_for_the_same_cause(self):
        with pytest.raises(RuleBroken, match="Parameter 'spare' is not external and no message adorns it out"):
            Protocol(name="P", roles=self.TWO, parameters=[self.KEY, ParameterDefinition(name="spare")],
                     messages=[self.OPEN])

    def test_an_external_parameter_needs_no_producer(self):
        """Its value is in the seed; a message may only adorn it in."""
        key = ParameterDefinition(name="id", external=True, key=True)
        given = ParameterDefinition(name="spec", external=True)
        note = ParameterDefinition(name="note")
        read = MessageDefinition(name="Read", sender="a", receiver="b", parameters=[
            MessageParameter(name="id", adornment=Adornment.IN), MessageParameter(name="spec", adornment=Adornment.IN),
            MessageParameter(name="note", adornment=Adornment.OUT)])
        assert Protocol(name="P", roles=self.TWO, parameters=[key, given, note], messages=[read]).name == "P"


class TestWhatTheModelRefusedTooLittleOf:
    """Found by the review of 2026-11-26: each of these was accepted by the
    model, though the compiler or the specification refuses it."""

    def test_a_struct_type_with_two_fields_of_one_name(self):
        from charter.model.models import STRING_TYPE, StructField, StructType

        with pytest.raises(RuleBroken, match="a struct type: the field 'a' is listed twice"):
            StructType(fields=[StructField("a", STRING_TYPE), StructField("a", STRING_TYPE)])

    def test_an_enumeration_that_repeats_a_value(self):
        from charter.model.models import EnumType

        with pytest.raises(RuleBroken, match="an enumeration: the value 'x' is listed twice"):
            EnumType(values=["x", "y", "x"])

    def test_a_parameter_of_a_protocol_is_in_or_out_and_never_nil(self):
        string = {"type": "scalar", "name": "String"}
        with pytest.raises(RuleBroken, match="a parameter of a protocol is in or out, not nil"):
            ParameterDefinition.from_body({"name": "p", "is": "nil", "key": False, "type": string})
        assert ParameterDefinition.from_body({"name": "p", "is": "in", "key": False, "type": string}).external is True
        assert ParameterDefinition.from_body({"name": "p", "is": "out", "key": False, "type": string}).external is False

    def test_the_model_holds_nothing_of_the_head(self):
        """An annotation, an instruction and the entries of a role type are
        in the head of the document: the model's classes do not take them."""
        with pytest.raises(TypeError):
            ParameterDefinition(name="p", annotations={"retention": 30})
        with pytest.raises(TypeError):
            MessageDefinition(name="M", sender="a", receiver="b", parameters=[], instruction="x")
        with pytest.raises(TypeError):
            RoleTypeDefinition(name="Human", metadata={"interactive": True})

    @pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
    @pytest.mark.parametrize("name", ["Float", "Decimal", "JSON"])
    def test_a_number_that_json_cannot_write_is_not_a_value(self, name, value):
        from charter.model.models import Scalar, ScalarType
        from charter.model.check import type_problem

        assert type_problem(value, ScalarType(Scalar(name)), []) is not None
        if name == "JSON":
            assert type_problem({"deep": [1, value]}, ScalarType(Scalar(name)), []) is not None

    def test_a_decimal_string_ends_where_it_ends(self):
        """Python's ``$`` also matches before a final newline, so ``"1.50\\n"``
        was normalised to ``"1.5"`` while the type check refused it."""
        from charter.model.normal_form import normalize_decimal

        with pytest.raises(ValueError):
            normalize_decimal("1.50\n")
        assert normalize_decimal("1.50") == "1.5"
