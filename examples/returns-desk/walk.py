"""The consumer's side of the returns desk: replay recorded runs through the engine.

Reads the protocol document through the loader (which refuses a document with
no verdict showing it safe) and then, for every step of a run: asks the engine
what the acting role is offered, decides the transaction, applies the outcome
and asks whether the line is done.  It uses the loader and the engine only.

    python examples/returns-desk/walk.py             # replay every run in runs/

Each step of a run file records what the engine is expected to answer; a
difference is printed and the script exits with status 1.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import spall

HERE = Path(__file__).parent
DOCUMENT = HERE / "refund.protocol.json"
RUNS = HERE / "runs"


def load_protocol() -> spall.Protocol:
    return spall.load(json.loads(DOCUMENT.read_text(encoding="utf-8")))


def offered(protocol: spall.Protocol, state: dict, role: str, transaction: dict) -> bool:
    """Whether the engine offers ``role`` this transaction's message at these
    keys, to be completed with exactly the values the transaction supplies."""
    keys = transaction["keys"]
    for offer in spall.enabled(protocol, state, role):
        if offer["message"] != transaction["message"]:
            continue
        if any(name not in keys or keys[name] != value for name, value in offer["keys"].items()):
            continue
        supplied = set(transaction["out"]) | (set(keys) - set(offer["keys"]))
        if supplied == set(offer["supply"]):
            return True
    return False


def replay(protocol: spall.Protocol, run: dict) -> tuple[dict, list[dict]]:
    """The state a run ends in, and what the engine answered at each step."""
    state = spall.initial_state(protocol, run["seed"])
    answers = []
    for step in run["steps"]:
        offer = offered(protocol, state, step["role"], step["transaction"])
        outcome = spall.decide(protocol, state, step["transaction"])
        state = spall.apply(state, outcome)
        answers.append({"offered": offer, "outcome": outcome, "done": spall.done(protocol, state)})
    return state, answers


def differences(run: dict, state: dict, answers: list[dict]) -> list[str]:
    found = []
    for number, (step, answer) in enumerate(zip(run["steps"], answers, strict=True), start=1):
        for member in ("offered", "outcome", "done"):
            if step[member] != answer[member]:
                found.append(f"step {number} ({step['transaction']['message']}): {member} is "
                             f"{json.dumps(answer[member])}, recorded {json.dumps(step[member])}")
    if run["state"] != state:
        found.append("the final state differs from the recorded one")
    return found


def main() -> int:
    protocol = load_protocol()
    failed = False
    for path in sorted(RUNS.glob("*.json")):
        run = json.loads(path.read_text(encoding="utf-8"))
        state, answers = replay(protocol, run)
        print(f"{path.name}: {run['about']}")
        for step, answer in zip(run["steps"], answers, strict=True):
            outcome = answer["outcome"]
            detail = ""
            if outcome["outcome"] == "refused":
                detail = ": " + ", ".join(f"{r['parameter']} {r['reason']}" for r in outcome["reasons"])
            elif outcome["outcome"] == "malformed":
                detail = ": " + "; ".join(outcome["problems"])
            print(f"  {step['role']:9} {step['transaction']['message']:14} {outcome['outcome']}{detail}"
                  f"{'  [done]' if answer['done'] else ''}")
        for line in differences(run, state, answers):
            failed = True
            print(f"  DIFFERENT: {line}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
