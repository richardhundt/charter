"""Tests for BSPL protocol verification: the structural checks."""

import json
import sys
from pathlib import Path
from typing import Any

import pytest

from tests.support import as_dict, from_dict
from flint.ail import Charters
from flint.ail import Charters
from flint.model.models import (
    Scalar,
    ScalarType,
    Adornment,
    MessageDefinition,
    MessageParameter,
    ParameterDefinition,
    RoleDefinition,
)
from flint.model.protocol import Protocol
from flint.verifier.verify import (
    Severity,
    check_completeness,
    check_enactability,
    check_liveness,
    check_safety,
    verify,
)

PROTOCOLS_DIR = Path(__file__).parent / "protocols"
ROOT = Path(__file__).parents[2]


# ---------------------------------------------------------------------------
# Well-formed protocols
# ---------------------------------------------------------------------------


def _purchase_protocol() -> Protocol:
    return Protocol(
        name="Purchase",
        roles=[
            RoleDefinition(name="B", type="Agent"),
            RoleDefinition(name="S", type="Agent"),
        ],
        parameters=[
            ParameterDefinition(name="ID", key=True),
            ParameterDefinition(name="item"),
            ParameterDefinition(name="price", type=ScalarType(name=Scalar.DECIMAL)),
            from_dict(ParameterDefinition, {"name": "outcome", "is": "out", "type": {"type": "scalar", "name": "String"}}),
            from_dict(ParameterDefinition, {"name": "accepted", "is": "out", "type": {"type": "scalar", "name": "Boolean"}, "private": True}),
            from_dict(ParameterDefinition, {"name": "reason", "is": "out", "type": {"type": "scalar", "name": "String"}, "private": True}),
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
                    from_dict(MessageParameter, {"name": "outcome", "is": "out"}),
                    MessageParameter(name="accepted", adornment=Adornment.OUT),
                    MessageParameter(name="reason", adornment=Adornment.NIL),
                ],
            ),
            MessageDefinition(
                name="Reject", sender="B", receiver="S",
                parameters=[
                    MessageParameter(name="ID", adornment=Adornment.IN),
                    MessageParameter(name="price", adornment=Adornment.IN),
                    from_dict(MessageParameter, {"name": "outcome", "is": "out"}),
                    MessageParameter(name="accepted", adornment=Adornment.NIL),
                    MessageParameter(name="reason", adornment=Adornment.OUT),
                ],
            ),
        ],
    )


def _negotiation_protocol() -> Protocol:
    return Protocol(
        name="Negotiation",
        roles=[
            RoleDefinition(name="B", type="Agent"),
            RoleDefinition(name="S", type="Agent"),
        ],
        parameters=[
            ParameterDefinition(name="ID", key=True),
            ParameterDefinition(name="item"),
            ParameterDefinition(name="round", key=True, type=ScalarType(name=Scalar.INTEGER)),
            ParameterDefinition(name="price", type=ScalarType(name=Scalar.DECIMAL)),
            ParameterDefinition(name="accepted", type=ScalarType(name=Scalar.BOOLEAN)),
            ParameterDefinition(name="counter", type=ScalarType(name=Scalar.DECIMAL)),
            ParameterDefinition(name="deal", type=ScalarType(name=Scalar.BOOLEAN)),
        ],
        messages=[
            MessageDefinition(
                name="Propose", sender="B", receiver="S",
                parameters=[
                    MessageParameter(name="ID", adornment=Adornment.OUT),
                    MessageParameter(name="item", adornment=Adornment.OUT),
                ],
            ),
            MessageDefinition(
                name="Offer", sender="S", receiver="B",
                parameters=[
                    MessageParameter(name="ID", adornment=Adornment.IN),
                    MessageParameter(name="round", adornment=Adornment.OUT),
                    MessageParameter(name="price", adornment=Adornment.OUT),
                ],
            ),
            MessageDefinition(
                name="Accept", sender="B", receiver="S",
                parameters=[
                    MessageParameter(name="ID", adornment=Adornment.IN),
                    MessageParameter(name="round", adornment=Adornment.IN),
                    MessageParameter(name="price", adornment=Adornment.IN),
                    MessageParameter(name="accepted", adornment=Adornment.OUT),
                    MessageParameter(name="counter", adornment=Adornment.NIL),
                ],
            ),
            MessageDefinition(
                name="Counter", sender="B", receiver="S",
                parameters=[
                    MessageParameter(name="ID", adornment=Adornment.IN),
                    MessageParameter(name="round", adornment=Adornment.IN),
                    MessageParameter(name="price", adornment=Adornment.IN),
                    MessageParameter(name="accepted", adornment=Adornment.NIL),
                    MessageParameter(name="counter", adornment=Adornment.OUT),
                ],
            ),
            MessageDefinition(
                name="Close", sender="B", receiver="S",
                parameters=[
                    MessageParameter(name="ID", adornment=Adornment.IN),
                    MessageParameter(name="deal", adornment=Adornment.OUT),
                ],
            ),
        ],
    )


class TestWellFormedProtocols:
    def test_purchase_no_violations(self):
        violations = verify(_purchase_protocol())
        errors = [v for v in violations if v.severity == Severity.ERROR]
        assert errors == [], f"Unexpected errors: {errors}"

    def test_negotiation_no_errors(self):
        violations = verify(_negotiation_protocol())
        errors = [v for v in violations if v.severity == Severity.ERROR]
        assert errors == [], f"Unexpected errors: {errors}"


# ---------------------------------------------------------------------------
# Safety violations
# ---------------------------------------------------------------------------


class TestSafetyChecks:
    def test_safe_by_knowledge_offer_verifies_clean(self):
        """Spec 30.5: RfqWithBid (buyer) and QuoteGenerated (seller) both
        declare ``out price`` at the same scope; no structural check finds
        anything."""
        proto = Charters().read_file(PROTOCOLS_DIR / "offer.charter")
        assert verify(proto) == []

    def test_key_not_produced(self):
        """A key that no message adorns out is refused by the model (BSPL
        section 3.3), so the verifier never sees one.  Until 2026-11-26 the
        verifier reported it as ``safety:key_completeness``."""
        with pytest.raises(ValueError, match="Parameter 'ID' is not external and no message adorns it out"):
            Protocol(
                name="Bad",
                roles=[
                    RoleDefinition(name="A", type="Agent"),
                    RoleDefinition(name="B", type="Agent"),
                ],
                parameters=[
                    from_dict(ParameterDefinition, {"name": "ID", "is": "out", "key": True}),
                    ParameterDefinition(name="x"),
                ],
                messages=[
                    MessageDefinition(
                        name="M1", sender="A", receiver="B",
                        parameters=[
                            MessageParameter(name="ID", adornment=Adornment.IN),
                            MessageParameter(name="x", adornment=Adornment.OUT),
                        ],
                    ),
                ],
            )


# ---------------------------------------------------------------------------
# Completeness violations
# ---------------------------------------------------------------------------


class TestCompletenessChecks:
    def test_uncovered_parameter(self):
        """A parameter that no message mentions is refused by the model for
        the same cause.  Until 2026-11-26 the verifier reported it as
        ``completeness:parameter_coverage``."""
        with pytest.raises(ValueError, match="Parameter 'orphan' is not external and no message adorns it out"):
            Protocol(
                name="Bad",
                roles=[
                    RoleDefinition(name="A", type="Agent"),
                    RoleDefinition(name="B", type="Agent"),
                ],
                parameters=[
                    from_dict(ParameterDefinition, {"name": "ID", "is": "out", "key": True}),
                    ParameterDefinition(name="x"),
                    ParameterDefinition(name="orphan"),
                ],
                messages=[
                    MessageDefinition(
                        name="M1", sender="A", receiver="B",
                        parameters=[
                            MessageParameter(name="ID", adornment=Adornment.OUT),
                            MessageParameter(name="x", adornment=Adornment.OUT),
                        ],
                    ),
                ],
            )

    def test_unused_role(self):
        """Role declared but not used in any message."""
        proto = Protocol(
            name="Bad",
            roles=[
                RoleDefinition(name="A", type="Agent"),
                RoleDefinition(name="B", type="Agent"),
                RoleDefinition(name="Ghost", type="Agent"),
            ],
            parameters=[
                from_dict(ParameterDefinition, {"name": "ID", "is": "out", "key": True}),
            ],
            messages=[
                MessageDefinition(
                    name="M1", sender="A", receiver="B",
                    parameters=[
                        MessageParameter(name="ID", adornment=Adornment.OUT),
                    ],
                ),
            ],
        )
        violations = check_completeness(proto)
        role_warnings = [
            v for v in violations if v.check == "completeness:role_participation"
        ]
        assert len(role_warnings) == 1
        assert role_warnings[0].severity == Severity.WARNING
        assert "Ghost" in role_warnings[0].message


# ---------------------------------------------------------------------------
# Enactability violations
# ---------------------------------------------------------------------------


class TestEnactabilityChecks:
    def test_the_refund_draft_s_received_lacks_sender_knowledge(self):
        """The draft's carrier is never told returnId or label, which
        Received takes ``in``."""
        draft = Charters().read_file(PROTOCOLS_DIR / "refund_draft.charter")
        checks = {(v.check, v.context.get("message"), v.context.get("parameter")) for v in verify(draft)}
        assert ("enactability:sender_knowledge", "Received", "returnId") in checks
        assert ("enactability:sender_knowledge", "Received", "label") in checks

    def test_sender_lacks_knowledge(self):
        """Sender requires in-param it never receives or produces."""
        proto = Protocol(
            name="Bad",
            roles=[
                RoleDefinition(name="A", type="Agent"),
                RoleDefinition(name="B", type="Agent"),
                RoleDefinition(name="C", type="Agent"),
            ],
            parameters=[
                from_dict(ParameterDefinition, {"name": "ID", "is": "out", "key": True}),
                ParameterDefinition(name="secret"),
                from_dict(ParameterDefinition, {"name": "result", "is": "out"}),
            ],
            messages=[
                MessageDefinition(
                    name="Start", sender="A", receiver="B",
                    parameters=[
                        MessageParameter(name="ID", adornment=Adornment.OUT),
                    ],
                ),
                # A sends ID to C
                MessageDefinition(
                    name="Notify", sender="A", receiver="C",
                    parameters=[
                        MessageParameter(name="ID", adornment=Adornment.IN),
                    ],
                ),
                # C produces secret, sends to B
                MessageDefinition(
                    name="Whisper", sender="C", receiver="B",
                    parameters=[
                        MessageParameter(name="ID", adornment=Adornment.IN),
                        MessageParameter(name="secret", adornment=Adornment.OUT),
                    ],
                ),
                # A tries to use secret but never received it
                MessageDefinition(
                    name="Use", sender="A", receiver="B",
                    parameters=[
                        MessageParameter(name="ID", adornment=Adornment.IN),
                        MessageParameter(name="secret", adornment=Adornment.IN),
                        MessageParameter(name="result", adornment=Adornment.OUT),
                    ],
                ),
            ],
        )
        violations = check_enactability(proto)
        knowledge_errors = [
            v for v in violations if v.check == "enactability:sender_knowledge"
        ]
        assert len(knowledge_errors) == 1
        assert "secret" in knowledge_errors[0].message
        assert knowledge_errors[0].context["sender"] == "A"

    def test_dynamic_sender_role_must_be_causally_bound(self):
        """A dynamically bound role cannot send before its binding is produced."""
        proto = Protocol(
            name="BadDynamicSender",
            roles=[
                RoleDefinition(name="Manager", type="Agent"),
                RoleDefinition(name="Worker", type="Agent"),
            ],
            parameters=[
                ParameterDefinition(name="taskId", key=True),
                ParameterDefinition(
                    name="assignee", role="Worker"
                ),
                from_dict(ParameterDefinition, {"name": "result", "is": "out"}),
            ],
            messages=[
                MessageDefinition(
                    name="Complete", sender="Worker", receiver="Manager",
                    parameters=[
                        MessageParameter(name="taskId", adornment=Adornment.OUT),
                        MessageParameter(name="result", adornment=Adornment.OUT),
                    ],
                ),
                # the binding of Worker comes only after Worker has sent
                MessageDefinition(
                    name="Assign", sender="Manager", receiver="Worker",
                    parameters=[
                        MessageParameter(name="taskId", adornment=Adornment.IN),
                        MessageParameter(name="result", adornment=Adornment.IN),
                        MessageParameter(name="assignee", adornment=Adornment.OUT),
                    ],
                ),
            ],
        )
        violations = check_enactability(proto)
        role_errors = [
            v for v in violations
            if v.check == "enactability:sender_role_binding"
        ]
        assert len(role_errors) == 1
        assert role_errors[0].context["sender"] == "Worker"

    def test_dynamic_receiver_role_can_be_bound_by_message(self):
        """A message may select its dynamic receiver via an out role param."""
        proto = Protocol(
            name="Delegation",
            roles=[
                RoleDefinition(name="Manager", type="Agent"),
                RoleDefinition(name="Worker", type="Agent"),
            ],
            parameters=[
                ParameterDefinition(name="taskId", key=True),
                ParameterDefinition(
                    name="assignee", role="Worker"
                ),
                ParameterDefinition(name="task"),
            ],
            messages=[
                MessageDefinition(
                    name="Assign", sender="Manager", receiver="Worker",
                    parameters=[
                        MessageParameter(name="taskId", adornment=Adornment.OUT),
                        MessageParameter(name="assignee", adornment=Adornment.OUT),
                        MessageParameter(name="task", adornment=Adornment.OUT),
                    ],
                ),
            ],
        )
        violations = check_enactability(proto)
        role_errors = [
            v for v in violations
            if v.check in {
                "enactability:sender_role_binding",
                "enactability:receiver_role_binding",
            }
        ]
        assert role_errors == []


# ---------------------------------------------------------------------------
# Liveness violations
# ---------------------------------------------------------------------------


class TestLivenessChecks:
    def test_unreachable_message(self):
        """Messages whose in-params can never be known: each waits for the other."""
        proto = Protocol(
            name="Bad",
            roles=[
                RoleDefinition(name="A", type="Agent"),
                RoleDefinition(name="B", type="Agent"),
            ],
            parameters=[
                from_dict(ParameterDefinition, {"name": "ID", "is": "out", "key": True}),
                ParameterDefinition(name="phantom"),
                from_dict(ParameterDefinition, {"name": "result", "is": "out"}),
            ],
            messages=[
                MessageDefinition(
                    name="Start", sender="A", receiver="B",
                    parameters=[
                        MessageParameter(name="ID", adornment=Adornment.OUT),
                    ],
                ),
                # Unreachable: it requires phantom, which only Later produces,
                # and Later requires result, which only Unreachable produces
                MessageDefinition(
                    name="Unreachable", sender="A", receiver="B",
                    parameters=[
                        MessageParameter(name="ID", adornment=Adornment.IN),
                        MessageParameter(name="phantom", adornment=Adornment.IN),
                        MessageParameter(name="result", adornment=Adornment.OUT),
                    ],
                ),
                MessageDefinition(
                    name="Later", sender="B", receiver="A",
                    parameters=[
                        MessageParameter(name="ID", adornment=Adornment.IN),
                        MessageParameter(name="result", adornment=Adornment.IN),
                        MessageParameter(name="phantom", adornment=Adornment.OUT),
                    ],
                ),
            ],
        )
        violations = check_liveness(proto)
        reach_errors = [
            v for v in violations if v.check == "liveness:reachability"
        ]
        assert sorted(v.message.split("'")[1] for v in reach_errors) == ["Later", "Unreachable"]

    def test_guarded_choice_branch_cannot_omit_required_output(self):
        """A guarded-choice branch must not strand protocol-level outputs."""
        proto = Protocol(
            name="IncompleteChoice",
            roles=[
                RoleDefinition(name="A", type="Agent"),
                RoleDefinition(name="B", type="Agent"),
            ],
            parameters=[
                from_dict(ParameterDefinition, {"name": "ID", "is": "out", "key": True}),
                ParameterDefinition(name="decision"),
                ParameterDefinition(name="receipt"),
            ],
            messages=[
                MessageDefinition(
                    name="Start", sender="A", receiver="B",
                    parameters=[
                        MessageParameter(name="ID", adornment=Adornment.OUT),
                    ],
                ),
                MessageDefinition(
                    name="Accept", sender="A", receiver="B",
                    parameters=[
                        MessageParameter(name="ID", adornment=Adornment.IN),
                        MessageParameter(name="decision", adornment=Adornment.OUT),
                        MessageParameter(name="receipt", adornment=Adornment.OUT),
                    ],
                ),
                MessageDefinition(
                    name="Reject", sender="A", receiver="B",
                    parameters=[
                        MessageParameter(name="ID", adornment=Adornment.IN),
                        MessageParameter(name="decision", adornment=Adornment.OUT),
                    ],
                ),
            ],
        )

        violations = check_liveness(proto)
        choice_errors = [
            v for v in violations
            if v.check == "liveness:guarded_choice_completion"
        ]
        assert len(choice_errors) == 1
        assert choice_errors[0].context["message"] == "Reject"
        assert choice_errors[0].context["missing_outputs"] == ["receipt"]
        # The branches share ``decision``, and the violation names it (issue 97).
        assert choice_errors[0].context["choice_parameters"] == ["decision"]
        assert choice_errors[0].message == (
            "Message 'Reject' is a guarded-choice branch on ['decision'] that can leave "
            "required protocol outputs unavailable: ['receipt']"
        )


def test_the_shopping_cart_verifies_clean() -> None:
    """The talk's Shopping Cart passes every structural check."""
    cart = Charters().compile((ROOT / "tests/wire/fixtures/cart.charter").read_text())["Cart"]
    assert verify(cart) == []
