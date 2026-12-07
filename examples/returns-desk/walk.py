"""The consumer's side of the returns desk: replay recorded runs through the engine.

Reads the protocol document through the loader (which refuses a document with
no verdict showing it safe) and then, for every step of a run: asks the engine
what the acting role is offered, decides the transaction, applies the outcome
and asks whether the enactment is done.  It uses the loader and the engine, and
one adapter that writes a problem of a malformed outcome as a sentence.

    python examples/returns-desk/walk.py             # replay every run in runs/

Each step of a run file records what the engine is expected to answer; a
difference is printed and the script exits with status 1.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import charter.document
import charter.model.protocol
from charter.adapters.texts import Diagnostics
from charter.engine import Engine

HERE = Path(__file__).parent
DOCUMENT = HERE / "refund.protocol.json"
RUNS = HERE / "runs"


def load_protocol() -> charter.model.protocol.Protocol:
    return charter.document.load(json.loads(DOCUMENT.read_text(encoding="utf-8")))


def offered(engine: Engine, record: dict, role: str, transaction: dict) -> bool:
    """Whether the engine's answer for ``role`` has a message template that
    this transaction fills: the same message at the same keys, with ``out``
    naming exactly what the template asks the sender to supply."""
    for template in engine.enabled(record, role):
        if (template["message"] == transaction["message"] and template["keys"] == transaction["keys"]
                and set(template["supply"]) == set(transaction["out"])):
            return True
    return False


def replay(protocol: charter.model.protocol.Protocol, run: dict) -> tuple[dict, list[dict]]:
    """The record a run ends in, and what the engine answered at each step."""
    engine = Engine(protocol)
    record = engine.initial_record(run["seed"])
    answers = []
    for step in run["steps"]:
        offer = offered(engine, record, step["role"], step["transaction"])
        outcome = engine.decide(record, step["transaction"])
        record = engine.apply(record, outcome)
        answers.append({"offered": offer, "outcome": outcome, "done": engine.done(record)})
    return record, answers


def differences(run: dict, record: dict, answers: list[dict]) -> list[str]:
    found = []
    for number, (step, answer) in enumerate(zip(run["steps"], answers, strict=True), start=1):
        for member in ("offered", "outcome", "done"):
            if step[member] != answer[member]:
                found.append(f"step {number} ({step['transaction']['message']}): {member} is "
                             f"{json.dumps(answer[member])}, recorded {json.dumps(step[member])}")
    if run["record"] != record:
        found.append("the final record differs from the recorded one")
    return found


def main() -> int:
    protocol = load_protocol()
    failed = False
    for path in sorted(RUNS.glob("*.json")):
        run = json.loads(path.read_text(encoding="utf-8"))
        record, answers = replay(protocol, run)
        print(f"{path.name}: {run['about']}")
        for step, answer in zip(run["steps"], answers, strict=True):
            outcome = answer["outcome"]
            detail = ""
            if outcome["outcome"] == "refused":
                detail = ": " + ", ".join(f"{r['parameter']} {r['reason']}" for r in outcome["reasons"])
            elif outcome["outcome"] == "malformed":
                detail = ": " + "; ".join(Diagnostics(protocol, step["transaction"], outcome).sentences())
            print(f"  {step['role']:9} {step['transaction']['message']:14} {outcome['outcome']}{detail}"
                  f"{'  [done]' if answer['done'] else ''}")
        for line in differences(run, record, answers):
            failed = True
            print(f"  DIFFERENT: {line}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
