"""The author's side of the returns desk: charter in, verified protocol document out.

Compiles ``refund.charter``, asks the reference verifier for its verdict and
writes the protocol document with that verdict in its head.  A consumer needs
only the document (see ``walk.py``); it never runs the verifier.

    python examples/returns-desk/build.py            # print the document
    python examples/returns-desk/build.py --write    # write refund.protocol.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import charter.verifier.verdict
from charter.ail import Charters
from charter.document import Document, ProtocolDocument

HERE = Path(__file__).parent
CHARTER = HERE / "refund.charter"
DOCUMENT = HERE / "refund.protocol.json"
BUDGET = 3000
"""The cap on states the verifier may visit; it is recorded in the verdict."""


def build() -> Document:
    source = CHARTER.read_text(encoding="utf-8")
    # The compiler makes the document: the body, and a head with the hash
    # and the instructions.  The verifier reads the protocol and gives a
    # verdict, which is added to the document.
    document = ProtocolDocument.from_json(Charters().documents(source)["Refund"])
    verdict = charter.verifier.verdict.verdict(document.protocol, max_states=BUDGET)
    return document.with_verdict(verdict).to_json()


def text(document: Document) -> str:
    return json.dumps(document, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


if __name__ == "__main__":
    out = text(build())
    if sys.argv[1:] == ["--write"]:
        DOCUMENT.write_text(out, encoding="utf-8")
        print(f"wrote {DOCUMENT}")
    elif sys.argv[1:]:
        sys.exit(f"unknown arguments: {sys.argv[1:]}")
    else:
        sys.stdout.write(out)
