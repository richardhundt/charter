"""Tests for BSPL Pydantic models and validation."""

import pytest

from tests.support import as_dict, from_dict
from spall.models import (
    ScalarType,
    Designation,
    MessageDefinition,
    MessageParameter,
    ParameterDefinition,
    Protocol,
    RoleDefinition,
)


def _make_purchase_protocol(**overrides):
    """Helper to build a valid Purchase protocol with optional overrides."""
    defaults = dict(
        name="Purchase",
        roles=[
            RoleDefinition(name="B", type="Agent"),
            RoleDefinition(name="S", type="Agent"),
        ],
        parameters=[
            ParameterDefinition(name="ID", is_=Designation.OUT, key=True),
            ParameterDefinition(name="item", is_=Designation.OUT),
            ParameterDefinition(name="price", is_=Designation.OUT, datatype=ScalarType(name="Decimal")),
            ParameterDefinition(name="accepted", is_=Designation.OUT, datatype=ScalarType(name="Boolean")),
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
        ],
    )
    defaults.update(overrides)
    return Protocol(**defaults)


class TestProtocolValidation:
    def test_valid_protocol(self):
        proto = _make_purchase_protocol()
        assert proto.name == "Purchase"
        assert len(proto.roles) == 2
        assert len(proto.key_params) == 1

    def test_missing_key_param_raises(self):
        with pytest.raises(ValueError, match="at least one key parameter"):
            Protocol(
                name="Bad",
                roles=[
                    RoleDefinition(name="A", type="Agent"),
                    RoleDefinition(name="B", type="Agent"),
                ],
                parameters=[
                    ParameterDefinition(name="x", is_=Designation.OUT),
                ],
                messages=[
                    MessageDefinition(
                        name="M", sender="A", receiver="B",
                        parameters=[MessageParameter(name="x", is_=Designation.OUT)],
                    ),
                ],
            )

    def test_unknown_role_in_message_raises(self):
        with pytest.raises(ValueError, match="sender 'X' not in roles"):
            _make_purchase_protocol(
                messages=[
                    MessageDefinition(
                        name="Bad", sender="X", receiver="S",
                        parameters=[MessageParameter(name="ID", is_=Designation.OUT)],
                    ),
                ],
            )

    def test_unknown_param_in_message_raises(self):
        with pytest.raises(ValueError, match="parameter 'unknown'"):
            _make_purchase_protocol(
                messages=[
                    MessageDefinition(
                        name="Bad", sender="B", receiver="S",
                        parameters=[MessageParameter(name="unknown", is_=Designation.OUT)],
                    ),
                ],
            )

    def test_sender_equals_receiver_raises(self):
        with pytest.raises(ValueError, match="sender and receiver must differ"):
            MessageDefinition(
                name="Bad", sender="B", receiver="B",
                parameters=[MessageParameter(name="x", is_=Designation.OUT)],
            )

    def test_param_role_referencing_nonexistent_role_raises(self):
        with pytest.raises(ValueError, match="role 'Ghost' not in roles"):
            Protocol(
                name="Bad",
                roles=[
                    RoleDefinition(name="A", type="Agent"),
                    RoleDefinition(name="B", type="Agent"),
                ],
                parameters=[
                    ParameterDefinition(name="ID", is_=Designation.OUT, key=True),
                    ParameterDefinition(name="x", is_=Designation.OUT, role="Ghost"),
                ],
                messages=[
                    MessageDefinition(
                        name="M", sender="A", receiver="B",
                        parameters=[
                            MessageParameter(name="ID", is_=Designation.OUT),
                            MessageParameter(name="x", is_=Designation.OUT),
                        ],
                    ),
                ],
            )

    def test_a_role_of_an_undeclared_type_raises(self):
        proto = _make_purchase_protocol()
        roles = [{"name": r.name, "type": "invalid"} for r in proto.roles]
        with pytest.raises(ValueError, match="the role type 'invalid' is neither 'Agent' nor declared"):
            from_dict(Protocol, {**as_dict(proto), "roles": roles})

    def test_param_defs_property(self):
        proto = _make_purchase_protocol()
        defs = proto.param_defs
        assert "ID" in defs
        assert defs["ID"].key is True

    def test_role_defs_property(self):
        proto = _make_purchase_protocol()
        defs = proto.role_defs
        assert defs["B"].type == "Agent"
        assert defs["S"].type == "Agent"


class TestDesignation:
    def test_values(self):
        assert Designation.IN == "in"
        assert Designation.OUT == "out"
        assert Designation.NIL == "nil"
