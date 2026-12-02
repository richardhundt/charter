# Flint and Agent Interaction Language

Flint is a protocol document for multi-party workflows, a pure engine that runs it with no data store, and a reference verifier. Each agent keeps its own record of an enactment; no place holds the whole of it, and no place decides an order. Agent Interaction Language is what an author writes: a charter, which a compiler makes into a protocol document.

**Version 0.1, 2026-12-02.** A draft of the specification that someone else can read whole, with a reference implementation in Python that matches it and is written to be ported. Each section of the specification is written, several of them as drafts; Richard read the whole text on 2026-12-02 and accepted the state of the repository that day. Nothing is published. Start with [docs/founding.md](docs/founding.md).

**Decided, 2026-12-01: the peer model.** Each agent keeps its own record. Until that day the project had one record for a whole enactment, and whoever kept it decided the order of the messages. The engine, the reference verifier and the specification are for the peer model since then; the founding note has the decision and what was given up. The choices that were made in the two drafts are in [docs/section-9-for-peers.md](docs/section-9-for-peers.md) and [docs/section-8-for-peers.md](docs/section-8-for-peers.md); the rules are in the specification.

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

# An agent that sends: it decides with its own record.
mine = engine.initial_record(seed)
templates = engine.enabled(mine, role)          # what a role may send now
outcome = engine.decide(mine, transaction)      # accepted, duplicate, refused, malformed or conflict
mine = engine.apply(mine, outcome)
sent = engine.sent_message(outcome)             # what the sender passes on, by whatever way the caller has

# An agent that receives: at any later time, in any order, once or more than once.
theirs = engine.initial_record(seed)
outcome = engine.receive(theirs, sent)          # accepted, duplicate, refused, malformed or conflict
theirs = engine.apply(theirs, outcome)
engine.done(theirs)                             # about the record that is given
```

- A **record** is one JSON document: what one agent has of one enactment, which is the seed and the messages that it sent or received. It has each value once, however many messages have the value, and two agents with the same messages have equal records.
- The engine does no I/O, reads no clock and keeps nothing between calls. Each answer is data.
- The caller decides everything else: where a record is kept, how a message moves from one agent to another, what is done with an answer.
- A caller that runs several agents together can keep their messages in one record. Each message between them is then received at the moment it is sent.
- A **verdict** says whether a protocol is safe and whether it completes when each message can arrive late. A loader refuses a protocol that no verdict shows safe.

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

- **Not BSPL.** It is a restriction of BSPL's language, enacted as LoST enacts it: each agent keeps the messages that it sent or received, and a message can arrive late, in any order. What this project adds is an engine with no data store, a record that the caller keeps, a verdict that a loader asks for, and vectors for a second implementation. Appendix A of the specification lists where the rules depart from the two papers. BSPL and LoST are Munindar Singh's work; this project credits them and does not use their names for itself.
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
| `docs/record-as-cells.md` | the draft of the record with each value once, 2026-12-01, with what was measured and what is given up; the rules are in the specification |
| `docs/section-8-for-peers.md`, `docs/section-9-for-peers.md` | the drafts of sections 8.3, 8.4 and 9 for the peer model, with the choices that were made in them; the rules themselves are in the specification |
| `src/flint/model/` | the protocol: roles, parameters, messages, types, key integrity, the canonical form and the hash |
| `src/flint/document/` | the protocol document and the loader |
| `src/flint/engine/` | the engine |
| `src/flint/driver/` | a first driver: holds one record for the roles that it runs, calls the user's mappers, hands what they return to the engine |
| `src/flint/ail/` | Agent Interaction Language: the grammar, the compiler and the printer of a charter |
| `src/flint/verifier/` | the reference verifier |
| `src/flint/adapters/` | optional conveniences around the core |
| `tests/` | the tests, the vectors and the fixture charters |
| `specs/` | one more charter that the tests read |
| `experiments/` | the scripts that checked the proof reader's answers; `experiments/README.md` says for each one at which commit it runs |
| `examples/returns-desk/` | a workflow run end to end: charter, verified protocol document, three recorded runs |
| `examples/mailroom/` | a role filled by a rule, written as a pure function and run by the driver |
| `PRINCIPLES.md` | this project's rules |

## Licence

Apache License, Version 2.0 (Richard, 2026-12-02). The text is in [LICENSE](LICENSE). It is the licence of the whole repository: the specification, the code, the tests, the vectors and the notes.
