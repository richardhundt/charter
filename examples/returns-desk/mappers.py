"""The returns desk run by a driver: five mappers, one for each role.

A mapper is a pure function from the message templates its role may fill to
a transaction, or to ``None`` for no move.  It sees only its templates, which
carry what its role may know, and it writes values and no structure:
``fill(template, values)`` makes the transaction.  The driver
(``charter.driver``) holds the record, asks the engine what each role may
send, calls the mappers and passes on each record the engine builds.

    python examples/returns-desk/mappers.py          # run one return to its end
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import charter.document
import charter.model.protocol
from charter.driver import Driver
from charter.engine import Engine

HERE = Path(__file__).parent
DOCUMENT = HERE / "refund.protocol.json"


def _named(templates: list[dict], message: str) -> dict | None:
    return next((t for t in templates if t["message"] == message), None)


def customer(templates: list[dict]) -> dict | None:
    if (t := _named(templates, "RequestReturn")) is not None:
        return Engine.fill(t, {
            "returnId": "R-5521", "orderId": "O-5521",
            "item": "Trail Runner shoes, size 44", "reason": "A full size too small",
        })
    if (t := _named(templates, "Ship")) is not None:
        return Engine.fill(t, {"shippedAt": "2026-11-04T09:00:00Z"})
    return None


def support(templates: list[dict]) -> dict | None:
    """Decides on what the charter says each message reads: the item and
    the reason for the decision, the receipt for the refund."""
    if (t := _named(templates, "Approve")) is not None:
        if "worn" in t["in"]["reason"].lower():
            reject = _named(templates, "Reject")
            return Engine.fill(reject, {"decision": "rejected", "rejection": "The item has been worn.", "settlement": "none"})
        return Engine.fill(t, {"decision": "approved", "label": "DHL-RET-0001"})
    if (t := _named(templates, "Refund")) is not None:
        return Engine.fill(t, {"amount": "89.90"})
    return None


def carrier(templates: list[dict]) -> dict | None:
    if (t := _named(templates, "Received")) is not None:
        return Engine.fill(t, {"receivedAt": "2026-11-05T15:30:00Z"})
    return None


def payments(templates: list[dict]) -> dict | None:
    if (t := _named(templates, "Refunded")) is not None:
        return Engine.fill(t, {"transactionId": "TX-5521", "settlement": "refunded"})
    return None


def finance(templates: list[dict]) -> dict | None:
    if (t := _named(templates, "Authorize")) is not None:
        return Engine.fill(t, {"authorization": "FIN-0001"})
    return None


def mappers(protocol: charter.model.protocol.Protocol) -> list[tuple]:
    return [
        (protocol, "customer", customer), (protocol, "support", support), (protocol, "carrier", carrier),
        (protocol, "payments", payments), (protocol, "finance", finance),
    ]


def main() -> int:
    protocol = charter.document.load(json.loads(DOCUMENT.read_text(encoding="utf-8")))
    engine = Engine(protocol)
    driver = Driver(mappers(protocol))
    record = engine.initial_record({})
    for result in driver.run(record, limit=20):
        outcome, record = result["outcome"], result["record"]
        sent = outcome["message"] if outcome["outcome"] == "accepted" else "-"
        messages = sum(len(cell["messages"]) for cell in record["cells"])
        print(f"{outcome['outcome']:9} {sent:14} messages: {messages}  done: {engine.done(record)}")
    return 0 if engine.done(record) else 1


if __name__ == "__main__":
    sys.exit(main())
