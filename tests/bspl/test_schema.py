"""Tests for BSPL JSON Schema generation and protocol state."""

import pytest

from charter.ail import Charters

from charter.model.models import (
    Scalar,
    ScalarType,
    Adornment,
    MessageDefinition,
    MessageParameter,
    ParameterDefinition,
    RoleDefinition,
)
from charter.model.protocol import Protocol
from charter.adapters.json_schema import message_schema
from charter.model.patterns import UUID_PATTERN
from tests.support import validate_out_values


def _purchase_protocol() -> Protocol:
    return Protocol(
        name="Purchase",
        roles=[
            RoleDefinition(name="B", type="Agent"),
            RoleDefinition(name="S", type="Agent"),
        ],
        parameters=[
            ParameterDefinition(name="ID", key=True, type=ScalarType(name=Scalar.UUID)),
            ParameterDefinition(name="item", type=ScalarType(name=Scalar.STRING)),
            ParameterDefinition(name="price", type=ScalarType(name=Scalar.DECIMAL)),
            ParameterDefinition(name="accepted", type=ScalarType(name=Scalar.BOOLEAN)),
            ParameterDefinition(name="reason", type=ScalarType(name=Scalar.STRING)),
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
                    MessageParameter(name="reason", adornment=Adornment.NIL),
                ],
            ),
            MessageDefinition(
                name="Reject", sender="B", receiver="S",
                parameters=[
                    MessageParameter(name="ID", adornment=Adornment.IN),
                    MessageParameter(name="price", adornment=Adornment.IN),
                    MessageParameter(name="accepted", adornment=Adornment.NIL),
                    MessageParameter(name="reason", adornment=Adornment.OUT),
                ],
            ),
        ],
    )


def _message(protocol: Protocol, name: str) -> MessageDefinition:
    [found] = [m for m in protocol.messages if m.name == name]
    return found


class TestMessageSchema:
    def test_request_schema(self):
        proto = _purchase_protocol()
        msg = _message(proto, "Request")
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
        msg = _message(proto, "Offer")
        schema = message_schema(msg, proto)
        assert set(schema["properties"].keys()) == {"price"}
        # A decimal string only; stored as the normalised string.
        assert schema["properties"]["price"]["type"] == "string"
        assert "anyOf" not in schema["properties"]["price"]

    def test_reject_schema_excludes_nil_params(self):
        proto = _purchase_protocol()
        msg = _message(proto, "Reject")
        schema = message_schema(msg, proto)
        assert set(schema["properties"].keys()) == {"reason"}
        assert schema["required"] == ["reason"]


class TestValidateOutValues:
    def test_valid_values(self):
        proto = _purchase_protocol()
        msg = _message(proto, "Request")
        result = validate_out_values(msg, proto, {"ID": "00000000-0000-0000-0000-000000616263", "item": "widget"})
        assert result == {"ID": "00000000-0000-0000-0000-000000616263", "item": "widget"}

    def test_wrong_type_raises(self):
        proto = _purchase_protocol()
        msg = _message(proto, "Offer")  # price: number
        with pytest.raises(ValueError, match="expected type 'Decimal'"):
            validate_out_values(msg, proto, {"price": "not a number"})

    def test_a_decimal_is_a_string_held_as_the_normalised_string(self):
        proto = _purchase_protocol()
        msg = _message(proto, "Offer")
        assert validate_out_values(msg, proto, {"price": "42"})["price"] == "42"
        assert validate_out_values(msg, proto, {"price": "42.50"})["price"] == "42.5"
        # A JSON number is refused: it is a double and cannot carry exact digits.
        for number in (42, 42.5):
            with pytest.raises(ValueError, match="expected type 'Decimal'"):
                validate_out_values(msg, proto, {"price": number})

    def test_an_integer_beyond_two_to_the_53_is_refused_with_the_reason(self):
        [proto] = Charters().compile("""
            roleType User
            protocol Typed {
              roles { a: User; b: Agent; }
              bindings { id: String @key; count: Integer; }
              messages { a -> b.Init { out id; out count; } }
            }
        """).values()
        init = proto.messages[0]
        assert validate_out_values(init, proto, {"id": "00000000-0000-0000-0000-000000000078", "count": 2**53 - 1})["count"] == 2**53 - 1
        with pytest.raises(ValueError, match="expected type 'Integer'; wrong type at count"):
            validate_out_values(init, proto, {"id": "00000000-0000-0000-0000-000000000078", "count": 2**53})

    def test_boolean_validation(self):
        proto = _purchase_protocol()
        msg = _message(proto, "Accept")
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
                ParameterDefinition(name="ID", key=True),
                ParameterDefinition(name="count", type=ScalarType(name=Scalar.INTEGER)),
            ],
            messages=[
                MessageDefinition(
                    name="Init", sender="A", receiver="B",
                    parameters=[
                        MessageParameter(name="ID", adornment=Adornment.OUT),
                        MessageParameter(name="count", adornment=Adornment.OUT),
                    ],
                ),
            ],
        )
        with pytest.raises(ValueError, match="expected type 'Integer'"):
            validate_out_values(proto.messages[0], proto, {"ID": "00000000-0000-0000-0000-000000000078", "count": True})

    def test_number_rejects_bool(self):
        proto = _purchase_protocol()
        msg = _message(proto, "Offer")
        with pytest.raises(ValueError, match="expected type 'Decimal'"):
            validate_out_values(msg, proto, {"price": False})
