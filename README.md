# Flint and Agent Interaction Language

Flint is a protocol document for multi-party workflows, a pure engine that runs it with no data store, and a reference verifier. Agent Interaction Language is what an author writes: a charter, which a compiler makes into a protocol document.

**Status, 2026-11-29:** a reference implementation in Python, written to be ported, and a specification that is written in part. Nothing is published. Start with [docs/founding.md](docs/founding.md).

**Decided, 2026-12-01: the peer model.** Each agent keeps its own record of an enactment, and no place holds the whole of it or decides an order. Since that day the engine, the reference verifier and sections 8 and 9 of the specification are for it: an agent sends with `decide` and receives with `receive`, a slot of a record has each value of its message, and a verdict says whether a protocol is safe and completes when each message can arrive late. The rest of this file and principle 3 still describe one record for a whole enactment; they change with the work that the founding note lists under "The peer model". The choices that were made in the two drafts are in [docs/section-9-for-peers.md](docs/section-9-for-peers.md) and [docs/section-8-for-peers.md](docs/section-8-for-peers.md); the rules are in the specification.

**Names.** The project was called Spall until 2026-11-26, and this directory still has that name. "The platform" is the prototype that the first code was copied from; it is being retired. The founding note has a table of the old and the new names.

## What it is

```python
from flint.ail import Charters
from flint.document import ProtocolDocument, load
from flint.engine import Engine
from flint.verifier.verdict import verdict

# An author's side: a charter becomes a protocol document, and a verifier adds its verdict.
document = ProtocolDocument.from_json(Charters().documents(charter_text)["Refund"])
document = document.with_verdict(verdict(document.protocol, max_states=3000))

# A consumer's side: load refuses a document that no verdict shows safe.
protocol = load(document.to_json())
engine = Engine(protocol)
record = engine.initial_record(seed)
templates = engine.enabled(record, role)        # what a role may send now
outcome = engine.decide(record, transaction)    # accepted, duplicate, refused, malformed or conflict
record = engine.apply(record, outcome)
engine.done(record)
```

- The **record** of an enactment is one JSON document.
- The engine does no I/O, reads no clock and keeps nothing between calls. Each answer is data.
- The caller decides everything else: where the record is kept, what order transactions arrive in, what is done with an answer.

## The artifacts

| Artifact | Where | State |
|---|---|---|
| Specification | [docs/specification.md](docs/specification.md) | Part I (Flint): sections 1 to 5 are written; sections 6 (types and values), 7 (the protocol document), 8 (the verdict, safety and completion), 9 (the engine), 10 (the form of a vector) and Appendix A (where the rules depart from BSPL and LoST) are drafts. Part II (Agent Interaction Language): sections 11 to 13 and the grammar are written; sections 14 (the charter) and 15 (what a compiler makes) are drafts. |
| Model, loader and engine | `src/flint/model/`, `src/flint/document/`, `src/flint/engine/` | built |
| Compiler and printer of a charter | `src/flint/ail/` | built |
| Reference verifier | `src/flint/verifier/` | built; there is one, and it is not meant to be ported |
| Test vectors | `tests/engine/vectors/`, `tests/wire/vectors/`, `tests/bspl/vectors/` | JSON files that a second implementation can check itself against: for an engine, one call of one function each |
| Proofs | [docs/theory/](docs/theory/) | hand proofs by a proof reader; not mechanically checked |
| Adapters | `src/flint/adapters/` | built: the JSON Schema of what a role may send, and sentences for a malformed transaction. Not built: transaction signing, hash chain, capsules. |
| Paper | | not started |

## What it is not

- **Not BSPL.** It is a restriction of BSPL's language with a different enactment model: one line of succession in place of asynchronous local histories. It gives up order insensitivity and concurrent sends inside a line. BSPL and LoST are Munindar Singh's work; this project credits them and does not use their names for itself.
- **Not a framework.** There is no hook registry, no plugin loader and no runtime to live inside. The engine returns data.
- **Not a platform.** No tenancy, no access control, no store, no transport. Those are a caller's.
- **Not the platform it came from.** It borrowed code from the prototype by copying and has no dependency on it in either direction. The prototype's principles do not govern it; its own are in [PRINCIPLES.md](PRINCIPLES.md).

## Layout

| Path | What |
|---|---|
| `docs/founding.md` | what was decided, in whose words and when, what each decision rests on, and what is open |
| `docs/specification.md` | the specification |
| `docs/portability-review.md` | a review of the reference for a port to another language, and what became of each finding |
| `docs/borrowed.md` | what was copied from the platform, what was changed since, and how each step was checked |
| `docs/theory/` | the proof questions and the proof reader's answers |
| `src/flint/model/` | the protocol: roles, parameters, messages, types, key integrity, the canonical form and the hash |
| `src/flint/document/` | the protocol document and the loader |
| `src/flint/engine/` | the engine |
| `src/flint/driver/` | a first driver: holds a record, calls the user's mappers, hands what they return to the engine |
| `src/flint/ail/` | Agent Interaction Language: the grammar, the compiler and the printer of a charter |
| `src/flint/verifier/` | the reference verifier |
| `src/flint/adapters/` | optional conveniences around the core |
| `tests/` | the tests, the vectors and the fixture charters |
| `specs/` | one more charter that the tests read |
| `experiments/` | the scripts that checked the proof reader's answers; they run against this code |
| `examples/returns-desk/` | a workflow run end to end: charter, verified protocol document, three recorded runs |
| `examples/mailroom/` | a role filled by a rule, written as a pure function and run by the driver |
| `PRINCIPLES.md` | this project's rules |

## Licence

Not chosen yet.
