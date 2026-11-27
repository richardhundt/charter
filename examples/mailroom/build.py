"""The author's side of the mailroom: charter in, verified protocol document out.

    python examples/mailroom/build.py            # print the document
    python examples/mailroom/build.py --write    # write mail.protocol.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import flint.ail
import flint.document
import flint.verifier.verdict

HERE = Path(__file__).parent
CHARTER = HERE / "mail.charter"
DOCUMENT = HERE / "mail.protocol.json"
BUDGET = 3000
"""The cap on states the verifier may visit; it is recorded in the verdict."""


def build() -> dict:
    source = CHARTER.read_text(encoding="utf-8")
    # The compiler makes the document: the body, and a head with the hash
    # and the instructions.  The verifier reads the protocol and gives a
    # verdict, which is put into the head.
    document = flint.ail.compile_documents(source)["Mail"]
    protocol = flint.ail.compile_charter(source)["Mail"]
    return flint.document.with_verdict(document, flint.verifier.verdict.verdict(protocol, max_states=BUDGET))


def text(document: dict) -> str:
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
