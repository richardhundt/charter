"""Functional tests for the Refund protocol fixture.

Refund is the worked example used in the Verilon brief, essay and landing
page: five roles, nine messages, two exclusive choices and a gate (Payments
cannot be asked to pay before the Carrier has confirmed receipt).  These tests
pin the behaviour the page shows:

* ``refund.charter`` is shown safe and completes.  It is written the BSPL way: the
  public parameters are what every enactment ends by binding (``decision``
  from Approve or Reject, ``settlement`` from Reject or, at the end,
  Refunded); what one branch alone binds is private.
* ``refund_unsafe.charter`` (the earlier, all-public contract, except
  ``Refunded`` binds ``amount`` as ``out``) is shown safe (Payments only
  learns a ``returnId`` through a message that also carries ``amount``, so
  ``Refunded`` is never enabled) and does not complete, because
  ``transactionId`` can then never be produced: the verdict on completion is
  ``refuted``, from the start.
"""

from pathlib import Path

import pytest

from charter.ail import Charters
from charter.model.protocol import Protocol
from charter.verifier.verdict import verdict

PROTOCOLS_DIR = Path(__file__).parent / "protocols"
ROLES = ["carrier", "customer", "finance", "payments", "support"]
"""The roles of the refund protocol, in the order of names."""


@pytest.fixture
def refund() -> Protocol:
    return Charters().read_file(PROTOCOLS_DIR / "refund.charter")


@pytest.fixture
def refund_unsafe() -> Protocol:
    return Charters().read_file(PROTOCOLS_DIR / "refund_unsafe.charter")


class TestRefundVerdict:
    def test_refund_is_shown_safe_and_completes(self, refund: Protocol):
        said = verdict(refund, max_states=3_000)
        assert said["safe"]["shown"] is True
        assert said["completes"]["verdict"] == "proved"

    def test_unsafe_refund_is_shown_safe_and_does_not_complete(self, refund_unsafe: Protocol):
        said = verdict(refund_unsafe, max_states=3_000)
        assert said["safe"] == {"shown": True, "by": ["transfer"]}
        assert said["completes"]["verdict"] == "refuted"
        # a run to a state from which no done state is reached: the request, and its rejection
        assert [(step["move"], step["message"]) for step in said["completes"]["run"]] == [
            ("send", "RequestReturn"), ("receive", "RequestReturn"), ("send", "Reject"), ("receive", "Reject"),
        ]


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

