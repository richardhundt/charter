"""Functional tests for the Refund protocol fixture.

Refund is the worked example used in the Verilon brief, essay and landing
page: five roles, nine messages, two exclusive choices and a gate (Payments
cannot be asked to pay before the Carrier has confirmed receipt).  These tests
pin the behaviour the page shows:

* ``refund.bspl.yaml`` verifies clean.  It is written the BSPL way: the
  public parameters are what every enactment ends by binding (``decision``
  from Approve or Reject, ``settlement`` from Reject or, at the end,
  Refunded); what one branch alone binds is private.
* ``refund_unsafe.bspl.yaml`` (the earlier, all-public contract, except
  ``Refunded`` binds ``amount`` as ``out``) is rejected: it is safe by
  knowledge (Payments only learns a ``returnId`` through a message that also
  carries ``amount``, so ``Refunded`` is never enabled) but not live, because
  ``transactionId`` can then never be produced.  The verifier reports the
  stranded outputs as errors.
"""

from pathlib import Path

import pytest

from flint.ail import Charters
from flint.model.protocol import Protocol
from flint.verifier.verify import Severity, verify

PROTOCOLS_DIR = Path(__file__).parent / "protocols"
ROLES = ["carrier", "customer", "finance", "payments", "support"]
"""The roles of the refund protocol, in the order of names."""


@pytest.fixture
def refund() -> Protocol:
    return Charters().read_file(PROTOCOLS_DIR / "refund.charter")


@pytest.fixture
def refund_unsafe() -> Protocol:
    return Charters().read_file(PROTOCOLS_DIR / "refund_unsafe.charter")


class TestRefundShape:
    def test_loads_with_expected_shape(self, refund: Protocol):
        assert refund.name == "Refund"
        assert [r.name for r in refund.roles] == ROLES
        assert [p.name for p in refund.key_parameters()] == ["returnId"]
        assert len(refund.messages) == 9

    def test_public_and_private(self, refund: Protocol):
        assert [p.name for p in refund.parameters if not p.private] == [
            "decision", "item", "orderId", "reason", "returnId", "settlement",
        ]

    def test_unsafe_differs_only_in_refunded_amount(self, refund: Protocol, refund_unsafe: Protocol):
        # The unsafe contract predates the shared outcome: set decision and
        # settlement aside and the one difference is Refunded's amount.
        shared = {"decision", "settlement"}
        good = {
            m.name: {p.name: p.adornment for p in m.parameters if p.name not in shared}
            for m in refund.messages
        }
        bad = {m.name: {p.name: p.adornment for p in m.parameters} for m in refund_unsafe.messages}
        assert good.keys() == bad.keys()
        diffs = {name for name in good if good[name] != bad[name]}
        assert diffs == {"Refunded"}
        assert good["Refunded"]["amount"].value == "in"
        assert bad["Refunded"]["amount"].value == "out"


class TestRefundVerification:
    def test_refund_verifies_clean(self, refund: Protocol):
        assert verify(refund) == []

    def test_unsafe_refund_is_safe_by_knowledge_but_not_live(self, refund_unsafe: Protocol):
        violations = verify(refund_unsafe)
        errors = [v for v in violations if v.severity == Severity.ERROR]
        warnings = [v for v in violations if v.severity == Severity.WARNING]
        assert errors, "the unsafe contract must be refused"

        assert warnings == []

        # The real defect is liveness: Refunded is a third branch of the
        # Refund/Escalate choice on amount, so transactionId is stranded
        # whichever branch support takes.  Every parameter of this contract
        # is public, and a nil binds nothing, so each branch also leaves the
        # other's outputs unbound.
        guarded = [v for v in errors if v.check == "liveness:guarded_choice_completion"]
        assert {v.context["message"]: v.context["missing_outputs"] for v in guarded} == {
            "Refund": ["authorization", "escalation", "transactionId"],
            "Escalate": ["transactionId"],
            "Refunded": ["authorization", "escalation"],
        }
        assert len(guarded) == len(errors)
