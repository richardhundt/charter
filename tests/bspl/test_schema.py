"""Tests for BSPL JSON Schema generation and protocol state."""

import pytest

from spall.charter import compile_charter

from spall.models import (
    ScalarType,
    Designation,
    MessageDefinition,
    MessageParameter,
    ParameterDefinition,
    Protocol,
    RoleDefinition,
)
from spall.schema import (
    UUID_PATTERN,
    message_schema,
    validate_out_values,
)


def _purchase_protocol() -> Protocol:
    return Protocol(
        name="Purchase",
        roles=[
            RoleDefinition(name="B", type="Agent"),
            RoleDefinition(name="S", type="Agent"),
        ],
        parameters=[
            ParameterDefinition(name="ID", is_=Designation.OUT, key=True, datatype=ScalarType(name="UUID")),
            ParameterDefinition(name="item", is_=Designation.OUT, datatype=ScalarType(name="String")),
            ParameterDefinition(name="price", is_=Designation.OUT, datatype=ScalarType(name="Decimal")),
            ParameterDefinition(name="accepted", is_=Designation.OUT, datatype=ScalarType(name="Boolean")),
            ParameterDefinition(name="reason", is_=Designation.OUT, datatype=ScalarType(name="String")),
        ],
        messages=[
            MessageDefinition(
                name="Request", sender="B", receiver="S",
                parameters=[
                    MessageParameter(name="ID", is_=Designation.OUT),
                    MessageParameter(name="item", is_=Designation.OUT),
                ],
            ),
            MessageDefinition(
                name="Offer", sender="S", receiver="B",
                parameters=[
                    MessageParameter(name="ID", is_=Designation.IN),
                    MessageParameter(name="item", is_=Designation.IN),
                    MessageParameter(name="price", is_=Designation.OUT),
                ],
            ),
            MessageDefinition(
                name="Accept", sender="B", receiver="S",
                parameters=[
                    MessageParameter(name="ID", is_=Designation.IN),
                    MessageParameter(name="price", is_=Designation.IN),
                    MessageParameter(name="accepted", is_=Designation.OUT),
                    MessageParameter(name="reason", is_=Designation.NIL),
                ],
            ),
            MessageDefinition(
                name="Reject", sender="B", receiver="S",
                parameters=[
                    MessageParameter(name="ID", is_=Designation.IN),
                    MessageParameter(name="price", is_=Designation.IN),
                    MessageParameter(name="accepted", is_=Designation.NIL),
                    MessageParameter(name="reason", is_=Designation.OUT),
                ],
            ),
        ],
    )


class TestMessageSchema:
    def test_request_schema(self):
        proto = _purchase_protocol()
        msg = proto.messages[0]  # Request
        schema = message_schema(msg, proto)
        assert schema["type"] == "object"
        assert "ID" in schema["properties"]
        # The pattern is the validity (record 0029); x-type annotates, and no format (record 0034).
        assert schema["properties"]["ID"] == {"type": "string", "pattern": UUID_PATTERN, "x-type": "UUID"}
        assert "item" in schema["properties"]
        assert schema["properties"]["item"]["type"] == "string"
        assert set(schema["required"]) == {"ID", "item"}
        assert schema["additionalProperties"] is False

    def test_offer_schema(self):
        proto = _purchase_protocol()
        msg = proto.messages[1]  # Offer
        schema = message_schema(msg, proto)
        assert set(schema["properties"].keys()) == {"price"}
        # A number or a decimal string; stored as the normalised string.
        assert [alt["type"] for alt in schema["properties"]["price"]["anyOf"]] == ["number", "string"]

    def test_reject_schema_excludes_nil_params(self):
        proto = _purchase_protocol()
        msg = proto.messages[3]  # Reject
        schema = message_schema(msg, proto)
        assert set(schema["properties"].keys()) == {"reason"}
        assert schema["required"] == ["reason"]


class TestValidateOutValues:
    def test_valid_values(self):
        proto = _purchase_protocol()
        msg = proto.messages[0]  # Request
        result = validate_out_values(msg, proto, {"ID": "00000000-0000-0000-0000-000000616263", "item": "widget"})
        assert result == {"ID": "00000000-0000-0000-0000-000000616263", "item": "widget"}

    def test_missing_param_raises(self):
        proto = _purchase_protocol()
        msg = proto.messages[0]  # Request
        with pytest.raises(ValueError, match="Message 'Request': a value for 'item' is required"):
            validate_out_values(msg, proto, {"ID": "00000000-0000-0000-0000-000000616263"})

    def test_wrong_type_raises(self):
        proto = _purchase_protocol()
        msg = proto.messages[1]  # Offer (price: number)
        with pytest.raises(ValueError, match="expected type 'Decimal'"):
            validate_out_values(msg, proto, {"price": "not a number"})

    def test_extra_param_raises(self):
        proto = _purchase_protocol()
        msg = proto.messages[0]  # Request
        with pytest.raises(ValueError, match="Message 'Request': 'extra' is not a parameter the message produces"):
            validate_out_values(msg, proto, {"ID": "00000000-0000-0000-0000-000000616263", "item": "w", "extra": 1})

    def test_decimal_ingests_int_float_and_string_as_the_normalised_string(self):
        proto = _purchase_protocol()
        msg = proto.messages[1]  # Offer
        assert validate_out_values(msg, proto, {"price": 42})["price"] == "42"
        assert validate_out_values(msg, proto, {"price": 42.5})["price"] == "42.5"
        assert validate_out_values(msg, proto, {"price": "42.50"})["price"] == "42.5"

    def test_an_integer_beyond_two_to_the_53_is_refused_with_the_reason(self):
        [proto] = compile_charter("""
            roleType User
            protocol Typed {
              roles { a: User; b: Agent; }
              bindings { id: String @key; count: Integer; }
              messages { a -> b.Init { out id; out count; } }
            }
        """).values()
        init = proto.messages[0]
        assert validate_out_values(init, proto, {"id": "00000000-0000-0000-0000-000000000078", "count": 2**53 - 1})["count"] == 2**53 - 1
        with pytest.raises(ValueError, match=r"expected type 'Integer'; \$\.count: 9007199254740992 is beyond 9007199254740991 either way"):
            validate_out_values(init, proto, {"id": "00000000-0000-0000-0000-000000000078", "count": 2**53})

    def test_boolean_validation(self):
        proto = _purchase_protocol()
        msg = proto.messages[2]  # Accept
        assert validate_out_values(msg, proto, {"accepted": True})["accepted"] is True
        with pytest.raises(ValueError, match="expected type 'Boolean'"):
            validate_out_values(msg, proto, {"accepted": "yes"})

    def test_integer_rejects_bool(self):
        proto = Protocol(
            name="Typed",
            roles=[
                RoleDefinition(name="A", type="Agent"),
                RoleDefinition(name="B", type="Agent"),
            ],
            parameters=[
                ParameterDefinition(name="ID", is_=Designation.OUT, key=True),
                ParameterDefinition(name="count", is_=Designation.OUT, datatype=ScalarType(name="Integer")),
            ],
            messages=[
                MessageDefinition(
                    name="Init", sender="A", receiver="B",
                    parameters=[
                        MessageParameter(name="ID", is_=Designation.OUT),
                        MessageParameter(name="count", is_=Designation.OUT),
                    ],
                ),
            ],
        )
        with pytest.raises(ValueError, match="expected type 'Integer'"):
            validate_out_values(proto.messages[0], proto, {"ID": "00000000-0000-0000-0000-000000000078", "count": True})

    def test_number_rejects_bool(self):
        proto = _purchase_protocol()
        msg = proto.messages[1]  # Offer
        with pytest.raises(ValueError, match="expected type 'Decimal'"):
            validate_out_values(msg, proto, {"price": False})
