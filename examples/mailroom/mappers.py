"""The mailroom run by a driver: a role filled by a rule, as a pure function.

On the platform the policy role is a rule set: "a mail filed under the folder its
subject names is urgent".  Here it is a mapper: a pure function from the
message templates the role may fill to a transaction, or to ``None``.  It
can decide because the charter says ``Flag`` reads the folder and the
subject, so its template carries both.  Like the rule, it says only when a
mail is urgent: for any other mail it makes no move, and the line stops
there, not done.

The mailer and the sorter are people on the platform; here each is a mapper that
answers from a small table.

    python examples/mailroom/mappers.py          # run two mails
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
DOCUMENT = HERE / "mail.protocol.json"

MAILS = {
    "M-1": {"sender": "ada@example.org", "subject": "invoices", "folder": "invoices"},
    "M-2": {"sender": "bo@example.org", "subject": "lunch on friday", "folder": "social"},
}
"""Two mails: what arrives, and where the sorter files it."""


def mailer(mail: str):
    """The mailer for one mail: it arrives once."""
    def arrive(templates: list[dict]) -> dict | None:
        [template] = templates
        return Engine.fill(template, {"mailId": mail, "sender": MAILS[mail]["sender"], "subject": MAILS[mail]["subject"]})
    return arrive


def sorter(templates: list[dict]) -> dict | None:
    """Files a mail in the folder the table gives for it."""
    [template] = templates
    return Engine.fill(template, {"folder": MAILS[template["keys"]["mailId"]]["folder"]})


def policy(templates: list[dict]) -> dict | None:
    """The rule: a mail filed under the folder its subject names is urgent."""
    [template] = templates
    if template["in"]["folder"] == template["in"]["subject"]:
        return Engine.fill(template, {"urgent": True})
    return None


def mappers(protocol: charter.model.protocol.Protocol, mail: str) -> list[tuple]:
    return [(protocol, "mailer", mailer(mail)), (protocol, "sorter", sorter), (protocol, "policy", policy)]


def main() -> int:
    protocol = charter.document.load(json.loads(DOCUMENT.read_text(encoding="utf-8")))
    engine = Engine(protocol)
    for mail in MAILS:
        driver = Driver(mappers(protocol, mail))
        record = engine.initial_record({})
        sent = []
        for result in driver.run(record, limit=10):
            record = result["record"]
            sent.append(result["outcome"]["message"] if result["outcome"]["outcome"] == "accepted" else result["outcome"]["outcome"])
        print(f"{mail}: {', '.join(sent)}; done: {engine.done(record)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
