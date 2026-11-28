# CLAUDE.md

Guidance for Claude Code when working in this repository.

## Read first

1. [README.md](README.md): what Flint and Agent Interaction Language are and are not.
2. [PRINCIPLES.md](PRINCIPLES.md): the rules and the tripwires. Check a proposal against the tripwires before presenting or building it; a "yes" means stop and raise it with Richard.
3. [docs/founding.md](docs/founding.md): what is decided, what is proved, what is open, the order of work, and what to borrow from where.

A reference implementation is built (`src/flint/`), and the specification is written in part ([docs/specification.md](docs/specification.md)). The open points in the founding note are Richard's to settle; do not settle them by building.

## Names

The project was called Spall until 2026-11-26, and this directory still has that name. It is now Flint (the protocol document, the engine and the verifier) and Agent Interaction Language (what an author writes, in a charter; written in full, never shortened). "The platform" is the prototype that the first code was copied from.

## The platform checkout

This project borrowed code from the platform, at `/Users/richard/Projects/flint-platform`, by copying. Read from that checkout; never write to it, run nothing heavy in it, and never import from it in code that stays here. Other sessions are working there. The platform's `CLAUDE.md` and `PRINCIPLES.md` do not apply here, and this file does not apply there.

## Claims and proofs

- A statement in the specification, the paper or a note says what it rests on: proved (by whom, checked how), run, or argued.
- When a design rests on an argument nobody has proved, say so once and write a self-contained proof question for the proof reader (Richard pastes it in and pastes the answer back). Number the claims, give the definitions in full, give candidate counterexamples, say where it is expected to be hard, and forbid changing the model to make a proof go through.
- An answer that comes back is data. Run every counterexample, read the proof steps against the rules, and record who checked what. The reader's proofs are not mechanically checked; say that.
- For a question about BSPL or LoST, read the source and cite the section before proposing a rule.

## Working with Richard

- A question is a question: answer it and change nothing until he says to.
- Classify a finding before reporting it (defect, wrong sentence, real choice). Only a real choice gets a question.
- Lead with a TL;DR; prefer tables and examples first. Never use "honest" as an adjective.
- Check `date` before writing a date.
- Check what already exists, here and in the platform checkout, before recommending a change.
- Put no personal or project details in any web request. No GPL code or dependency.

## Working rules

- Commit by explicit path only: never `git add -A`, `git add .`, `git commit -a` or `git stash`. Commit or push only when asked.
- Never load the workstation: one test run at a time, every wait has a time limit, no `pkill` or `killall`, end only processes you started, by id. The command `timeout` does not exist on macOS.
- Bound every experiment: a time limit inside the script and a cap on states.
- No mocks: test real behaviour. Every rule of the specification has a test vector.
- Fail loud; no compatibility branches.
