# CLAUDE.md

Guidance for coding agents working in this repository.

## Read first

1. [README.md](README.md): what Charter and Agent Interaction Language are, and what they are not.
2. [PRINCIPLES.md](PRINCIPLES.md): the rules and tripwire questions. Check every proposal against the tripwires before presenting or implementing it. If the answer to any tripwire is "yes", stop and raise it with Richard.
3. [docs/founding.md](docs/founding.md): the core architecture, design decisions, formal verification basis, prior art positioning, and active open items.

A reference implementation exists (`src/charter/`), alongside the full specification ([docs/specification.md](docs/specification.md)). Richard decides the open items in the architecture record—do not resolve them unilaterally by implementing something.

## Names

- **Charter**: Part I—the protocol document format (`charter.protocol/1`), pure peer-model engine, and static verifier (`charter-reference/0.1`).
- **Agent Interaction Language**: Part II—the charter authoring syntax.

## Claims and proofs

- In the specification, the paper, and design notes, state the basis of each claim: proved (citing the proof and noting that manual proofs are not mechanically checked), verified by running it, or argued.
- When a design depends on an unproved argument, state that explicitly and write a self-contained proof question (numbered claims, full definitions, candidate counterexamples, expected hard points, and no model changes to force a proof).
- For any question about BSPL or LoST, check the published papers directly and cite the exact section before proposing a rule.
- Keep quotes and design history out of docstrings and code comments; they belong in docs and decision records.

## Writing

- The normative rules of the specification use precise, defined terms and strict BCP 14 keywords (`MUST` / `MUST NOT`). Keep that register confined to [docs/specification.md](docs/specification.md).
- Docstrings, comments, and all other documentation use standard software engineering vocabulary.

## Working with Richard

- Treat a question as a question: answer it, and do not modify files until asked.
- Classify each finding before reporting it: defect, incorrect statement, or genuine decision. Ask a question only for a genuine decision.
- Lead with a TL;DR. Prefer tables and examples first. Never use "honest" as an adjective.
- Run `date` before writing a date.
- Do not include personal or project details in any web request. Do not add GPL code or a GPL dependency.

## Working rules

- Stage and commit by explicit path only: never `git add -A`, `git add .`, `git commit -a`, or `git stash`. Commit or push only when asked.
- Do not overload the workstation: run one test run at a time, give every wait a timeout, do not use `pkill` or `killall`, and terminate only processes you started, by PID. macOS does not have the `timeout` command.
- Bound any ad-hoc verification script with a time limit and a state cap.
- Do not use mocks: test real behavior. Every normative rule of the specification has a conformance test vector.
- Fail loudly. Do not add backward-compatibility branches.
