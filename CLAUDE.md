# CLAUDE.md

Guidance for Claude Code when working in this repository.

## Read first

1. [README.md](README.md): what Charter and Agent Interaction Language are, and what they are not.
2. [PRINCIPLES.md](PRINCIPLES.md): the rules and the tripwire questions. Check every proposal against the tripwires before you present or implement it. If the answer to any tripwire is "yes", stop and raise it with Richard.
3. [docs/founding.md](docs/founding.md): the decisions, the proved results, the open questions, the work plan (its "order of work"), and which code to borrow from which source.

A reference implementation exists (`src/charter/`), and the specification is partly written ([docs/specification.md](docs/specification.md)). Richard decides the open questions in the founding note. Do not decide them by implementing something.

## Names

The project was called Spall until 2026-11-26, then Flint until 2026-12-07. It is now Charter (the protocol document, the engine, and the verifier) and Agent Interaction Language (the language that an author writes in a charter; always written in full, never abbreviated). "The platform" is the prototype from which the first code was copied.

## The platform checkout

This project copied code from the platform, at `/Users/richard/Projects/flint-platform`. Treat that checkout as read-only: never write to it, do not run anything heavy in it, and never import from it in code that stays in this repository. Other sessions work in that checkout. The platform's `CLAUDE.md` and `PRINCIPLES.md` do not apply here, and this file does not apply there.

## Claims and proofs

- In the specification, the paper and notes, state the basis of each claim: proved (by whom, and how the proof was checked), verified by running it, or argued.
- When a design depends on an argument that nobody has proved, say so once, and write a self-contained proof question for the proof reader. Richard pastes the question in and pastes the answer back. Number the claims, give the definitions in full, give candidate counterexamples, say where you expect the proof to be hard, and forbid changing the model in order to make a proof succeed.
- Treat a returned answer as data. Run every counterexample, check the proof steps against the rules, and record who checked what. The reader's proofs are not mechanically checked; say so.
- For a question about BSPL or LoST, read the source and cite the section before you propose a rule.
- Keep quotes and design history out of docstrings and code comments. They belong in notes and decision records.

## Writing

- The normative rules of the specification need precise, defined terms. Use that controlled register only there.
- Docstrings, comments and all other documentation use the standard vocabulary of software engineering: the identifier's own verb, the field's terms ("pending", "dispatch", "raises", "no-op"), and the conventions of the genre. Claude Code: follow the `write-clearly` skill.
- Do not imitate the style of existing prose in this repository or in the related checkouts. Older text applies the specification's plain-word register to everything, and that dialect must not spread.

## Working with Richard

- Treat a question as a question: answer it, and do not change anything until he asks for a change.
- Classify each finding before you report it: defect, incorrect statement, or genuine decision. Ask a question only for a genuine decision.
- Lead with a TL;DR. Prefer tables and examples first. Never use "honest" as an adjective.
- Run `date` before you write a date.
- Check what already exists, in this repository and in the platform checkout, before you recommend a change.
- Do not include personal or project details in any web request. Do not add GPL code or a GPL dependency.

## Working rules

- Stage and commit by explicit path only: never `git add -A`, `git add .`, `git commit -a` or `git stash`. Commit or push only when asked.
- Do not overload the workstation: run one test run at a time, give every wait a timeout, do not use `pkill` or `killall`, and terminate only processes that you started, by PID. macOS does not have the `timeout` command.
- Bound every experiment: set a time limit inside the script and a cap on the number of states.
- Do not use mocks: test real behaviour. Every rule of the specification has a test vector.
- Fail loudly. Do not add backward-compatibility branches.
