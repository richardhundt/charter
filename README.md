# Spall

A small protocol language for multi-party workflows, a verifier for it, and a pure engine that runs it with no data store.

**Status, 2026-11-24:** nothing of Spall's own is built. This repository holds the founding notes, the proofs they rest on, the experiments that checked them, and the code Spall starts from, copied from Flint and not yet cut down ([docs/borrowed.md](docs/borrowed.md)). Start with [docs/founding.md](docs/founding.md).

## What it is

```text
verify(charter)                 -> protocol + verdicts     # once, at load
step(protocol, state, message)  -> state', signals         # pure, no I/O
enabled(protocol, state, role)  -> messages                # pure
```

- The **state** of an enactment is one serialisable JSON document.
- `step` is a transducer: feed it a sequence of messages and it returns the new state and what happened, as data.
- The caller decides everything else: where state is kept, what order messages arrive in, what is done with the signals.

## The artifacts

| Artifact | Content |
|---|---|
| Language specification | the constrained language, its key shapes, and the checks a protocol must pass |
| Verifier | parser, compiler, and the verdicts the engine relies on |
| Proofs | where the language goes beyond BSPL and LoST, and where it departs from them |
| Engine | the pure transducer, as a library |
| Test vectors | protocol, state and message in; state and signals out. They let a second implementation check itself. |
| Paper | the definitions, the theorems, and what is given up relative to BSPL and LoST |
| Adapters (optional, separate) | transaction signing, hash chain, capsules, a Kafka source and sink |

## What it is not

- **Not BSPL.** It is a restriction of BSPL's language with a different enactment model: one line of succession in place of asynchronous local histories. It gives up order insensitivity and concurrent sends inside a line. BSPL and LoST are Munindar Singh's work; Spall credits them and does not use their names for itself.
- **Not a framework.** There is no hook registry, no plugin loader and no runtime to live inside. `step` returns data.
- **Not a platform.** No tenancy, no access control, no store, no transport. Those are a caller's.
- **Not Flint.** It was struck off the Flint platform (a spall is a flake knapped off a flint core). It borrows code by copying and has no dependency on it in either direction. Flint's principles do not govern it; its own are in [PRINCIPLES.md](PRINCIPLES.md).

## Layout

| Path | What |
|---|---|
| `docs/founding.md` | what was decided, what is proved, what is open, and the order of work |
| `docs/theory/` | the proof question and the proof reader's answers |
| `experiments/` | the scripts that checked the answers; they run here against the borrowed code |
| `docs/borrowed.md` | what was copied from Flint, what was changed in the copies, and how the copy was checked |
| `src/spall/` | the borrowed code: charter parser and compiler, the protocol model, LoST's rules, the verifier. Uncut. |
| `tests/` | the borrowed tests, vectors and fixture protocols |
| `examples/returns-desk/` | the first workflow run end to end: charter, verified protocol document, three recorded runs |
| `examples/mailroom/` | the second: a role filled by a rule, written as a pure function and run by the driver |
| `src/spall/adapters/` | optional conveniences around the core; the first writes what a role may send as JSON Schema |
| `src/spall/driver.py` | a first driver: holds a record, calls the user's mappers, hands what they return to the engine |
| `PRINCIPLES.md` | this project's rules |

## Licence

Not chosen yet.
