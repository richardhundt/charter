# Architecture and Design Record

This document records the architecture, design rationale, formal verification basis, prior art positioning, and open items for **Agent Interaction Language (AIL)** and the `charter` reference implementation.

## Core Architecture

**Agent Interaction Language** (with `charter` as its protocol document, engine, and verifier layer) implements BSPL under LoST without a database dependency or central coordinator:

1. **Decentralized peer semantics.** Each agent decides what it can send solely from its local record of messages it has sent and received. Messages may arrive in any order, late, multiple times, or never; no central sequencer, shared database, or FIFO transport is assumed (LoST III-B).
2. **Pure, store-free engine.** Whereas a LoST adapter maintains a local relational store (LoST III-E), an agent's enactment state here is a single JSON record, and the `charter` engine is a pure function over that record (`initial_record`, `decide`, `apply`, `step`, `receive`, `enabled`, `fill`, `done`). Storage, persistence, transport, authentication, and side effects remain the caller's responsibility.
3. **Monotonic growth and union.** Records only grow as messages are sent or received, and records for the same enactment merge cleanly by taking the union of their messages. A static verifier proves before deployment that no reachable peer state contains a second production, ensuring that peer records admit a valid union (`UNI-2`).
4. **Compact canonical cell records.** Records group parameter values and message names into canonically sorted `cells` keyed by non-entry keys so each parameter value is stored once. Two agents holding the same set of `(message, row)` slots hold byte-equal records (`UNI-1`).

## Two-Layer Architecture and Package Layout

[specification.md](specification.md) is divided into two strictly layered parts in a single document:

- **Part I (`charter`, Sections 2–10):** Protocol model, value types, canonical JSON protocol document (`charter.protocol/1`), verdicts, pure peer-model engine, and conformance vector format. Conformance classes: **protocol document**, **loader**, and **engine**. Part I never references charters or compilers.
- **Part II (Agent Interaction Language, Sections 11–15 & Appendix B):** Charter authoring syntax, composition (`include` / `aliases`), and lowering rules. Conformance class: **compiler** (`CONF-5`, `CONF-6`, `CONF-8`, `CONF-9`).

This separation allows surface language evolution (such as future syntactic sugar) without breaking conforming engines or loaders. Verifiers are intentionally non-normative: loaders require a safe verdict (`CONF-4`), and callers choose which verifiers to trust (Sections 3.2 and 8.2).

### Reference Implementation Packages

`charter` is a zero-dependency Python 3.13+ namespace package; callers import specific subpackages:

| Package | Responsibility |
|---|---|
| `charter.model` | Protocol model, value types, normalization, cross-language equality, key integrity, canonical form, and SHA-256 content hash |
| `charter.document` | Protocol document (`head` + `body`), verdict schema, and verdict-checking loader (zero dependency on `charter.verifier`) |
| `charter.engine` | Pure peer-model enactment engine (`Engine`) |
| `charter.verifier` | Reference static safety and completion verifier (`charter-reference/0.1`) |
| `charter.ail` | Hand-written recursive-descent parser, compiler, and charter printer |
| `charter.adapters` | Optional helpers layered over the core: JSON Schema generation (`schemas`, `json_schema`) and human-readable diagnostics (`texts`) |
| `charter.driver` | Optional stateless multi-role driver (`Driver`) over a single shared record and role-scoped mappers |

The entire repository (specification, source code, tests, conformance vectors, and documentation) is licensed under the Apache License, Version 2.0 ([LICENSE](../LICENSE)).

---

## Key Design Decisions

### Peer Model and Enactment Isolation

- **Per-agent records without modes.** There is no separate "central sequencer" mode. A caller running multiple roles in one process may store their messages in a single shared record under the exact same engine rules; for a safe protocol, this models immediate delivery among those collocated roles ([theory/enactment_key_proofs.md](theory/enactment_key_proofs.md), Section 6(b)). Separate per-agent records are required for asynchronous delivery.
- **No per-record ownership metadata.** Because the protocol fixes each message's sender and receiver, a record needs no extra metadata tracking who saw which message; engine rules inspect message names directly.
- **Enactment separation (`MSG-9`).** Every message must carry every entry key of the protocol (`[departs: BSPL L₃]`). Entry-key bindings identify the enactment on every message so callers can route messages to bounded per-enactment records and peer records agree on entry keys by construction (`UNI-2`). The rejected alternative—storing all enactments of a protocol in one unbounded per-agent record—would reintroduce database-scale payloads on every stateless engine call. `MSG-9` disallows two rare shapes (sub-scope messages omitting the entry key, and independently minted entry keys joined later), both of which have direct equivalent encodings.
- **Receiver record initialization.** Because every message carries all entry keys, a receiver's record may start with any message of an enactment, even if a later message arrives before the initiating message (`FirstReceipt`).

### Compact Cell-Based Records

Storing full message slots duplicates values read by many messages. An intermediate ungrouped design (splitting parameter values and slot key tuples into two lists) proved *larger* on short records (106%–125% on returns-desk runs) because keys repeated in both lists. Grouping values and message names into canonical sorted `cells` keyed by non-entry keys solves both duplication and arrival-order dependence:

- **Structure:** `{"protocol", "seed", "entry", "cells"}`, where each cell holds `{"keys", "values", "messages"}`. Every parameter value appears once, in the cell matching its home keys; `entry` holds non-external entry keys once.
- **Order invariance (`UNI-1`):** Cells and message names are canonically sorted, so two valid records with the same set of `(message, row)` slots are identical JSON values regardless of message arrival order.
- **Measured size reduction** (canonical JSON bytes, slot-list vs. cell format):

| Workload | Messages | Slot-List Bytes | Cell Format Bytes |
|---|---:|---:|---:|
| Returns desk, rejected | 2 | 563 | 435 (77%) |
| Returns desk, refunded | 6 | 988 | 522 (52%) |
| Returns desk, escalated | 7 | 1,313 | 668 (50%) |
| Negotiation, 10 rounds | 22 | 5,230 | 1,429 (27%) |
| Negotiation, 100 rounds | 202 | 48,484 | 11,311 (23%) |

Each additional negotiation round adds ~110 bytes in cell form versus ~480 bytes in slot-list form. A 300-round negotiation record is 33,275 bytes (~3.9 s cumulative pure-call cost); a 1,000-round record (2,002 messages) is 110,149 bytes.

### Protocol Language and Type System

- **`nil` preserves BSPL semantics.** `nil` means the sender does not know the parameter and binds nothing (BSPL L₅; LoST III-A). It is never overloaded as a tombstone.
- **Tombstones via nullable `out`.** Binding a `T?` parameter `out` to `null` is an ordinary binding that merges, conflicts, and verifies like any other value—representing "permanently absent" rather than "not yet known".
- **Exclusive choice via shared `out`.** Competing messages that bind the same parameter `out` express mutual exclusion (BSPL Listing 3; LoST Listing 1). Under asynchronous peers, distinct roles racing to produce the same parameter are unsafe; mutual exclusion requires a designated deciding role (for example, a coordinator in two-phase commit).
- **Key integrity (`MSG-8`).** Every producer of a non-key parameter must share one home key set, and every message mentioning that parameter must carry its home keys. This is weaker than LoST III-C's strict BCNF key rule—preserving "rounds until stopped" patterns—yet statically decidable from declarations and enforced directly in the protocol model.
- **Head-and-body protocol documents.** Documents have the form `{"head": ..., "body": ...}`. Only the canonical `body` is hashed; `head` carries `hash`, `roleTypes` metadata, message `instructions`, pass-through `annotations`, and `verdicts`, allowing metadata and verdicts to evolve without changing protocol identity.
- **Single-text charters and composition.** Charters compile to canonical JSON documents with comments and formatting stripped so SHA-256 hashes depend strictly on semantics. `include` and `aliases` flatten statically before hashing so engines never see composition; every included protocol must independently satisfy Section 5 rules.
- **Open role types and participant roles.** `Agent` is the sole built-in top type (`extends Agent` may be omitted); domain role types such as `User` or `Service` are ordinary `roleType` declarations whose names and parent chains are hashed in the body while metadata bodies travel unhashed in the head. `@role(R)` is retained for BSPL §6.2 late-bound roles (checked against declared roles and hashed, with runtime participant binding left to callers).
- **Value types and equality.** Twelve scalars (`String`, `Integer`, `Decimal(p, s)`, `Float`, `Boolean`, `UUID`, `Date`, `DateTime`, `Duration`, `Bytes`, `URI`, `JSON`) plus composites (`T?`, lists, structs, enums, `Ref<K>` with charter-declared kinds `kind K;`). All JSON numbers follow the IEEE 754 double model (RFC 8785 §3.1/§3.2.2.3), `Decimal` values are always JSON strings (`Decimal(p, s)` preserves exact scale `s`), charter string literals follow RFC 8259, and value equality is explicit cross-language JSON equality (`true != 1`, `1 == 1.0`).
- **Annotations and `@personal`.** Charters may declare pass-through annotations (`annotation retention;`) carrying zero or one strict JSON argument stored unhashed in the document head. Built-in `@personal` is hashed in the body and forbids a parameter from being a key, keeping personally identifying payloads out of structural keys for privacy/erasure workflows.
- **Deferred surface sugar (`flow` blocks).** Declarative flow constraints inspired by Langshaw (e.g., `one of Approve, Reject;`) are deferred beyond version 0.1; if added later, they would lower in Part II without changing Part I engine semantics.

### Engine, Templates, Driver, and Portability

- **Stateless `Engine` facade.** `Engine(protocol)` caches derived per-message rules (`MessageRules`) while holding no enactment state across calls. `step` composes `decide` and `apply`.
- **Message templates.** `enabled(record, role)` returns templates `{"protocol", "message", "keys", "in", "supply"}` binding declared `in` parameters and listing all `out` parameters (including minted keys) in `supply`, so `fill(template, values)` builds a valid transaction without consulting the protocol. JSON Schema generation for constrained decoding and UI forms lives in `charter.adapters.schemas` rather than the core engine.
- **`done` as a level trigger.** `done(record)` evaluates only the record passed to it and can transition from `true` back to `false` when new rounds open; edge-trigger notifications belong to caller side channels.
- **Stateless `Driver`.** `charter.driver.Driver` (`hop`, `drive`, `run`) orchestrates role-scoped mappers `(protocol, role, fn)` over a shared record. Mappers receive templates rather than raw records.
- **Cross-language portability invariants.** Every list returned by the engine, internal `Protocol` collections, and canonical JSON keys follow RFC 8785 §3.2.3 UTF-16 code-unit sorting. Document readers enforce strict RFC 8259 JSON, reject duplicate keys, `NaN`/`Infinity`, and lone surrogates, and cap JSON nesting depth at **64** (matching `.NET System.Text.Json`'s default). All refusals and malformed-transaction diagnostics are structured JSON data; human-readable formatting lives in `charter.adapters.texts`.

### Static Verification

- **Safety (`safe`).** Defined over peer states: no reached peer state contains a second production. Verified by `transfer` (state-space search under asynchronous per-role LoST histories), which is sound across arbitrary numbers of enactments under `MSG-9` though conservatively incomplete (`PartialPickW`).
- **Completion (`completes`).** Defined for safe protocols: from every reached peer state, a state whose sent messages form a `done` record remains reachable—proved equivalent to Singh's LoST liveness (Singh 2012, Definition 15) when enactment values agree with `seed` on external keys. Decided via constraint-based strategies (`one enactment`, `one round`, `histories`, `one path`, `one child of the task`, `series`), bounded state-space `search`, and an explicit empty-record check (`first record`), with every `refuted` witness trace replayed step-by-step through the engine before returning.

---

## Formal Verification Basis

The operational semantics of Sections 8 and 9 and key-shape verifier cutoffs rest on five manual formal proof documents in [theory/](theory/README.md) (none are mechanically checked yet):

| Proof Document | Scope & Key Results |
|---|---|
| [peer_records_proofs.md](theory/peer_records_proofs.md) | Per-agent records preserve invariants and never return `conflict` on sends; every accepted send/receipt is a LoST step; `transfer` suffices for peer safety (not necessary: `PartialPick`, `SplitReceivers`); `UNI-2` holds iff merged records agree on entry keys (`ForkEntry`); multi-role shared records model immediate delivery (`EarlyKnowledge`, `OnlyOpen`); every accepted send has a unique template (`TPL-3`). |
| [enactment_key_proofs.md](theory/enactment_key_proofs.md) | Under `MSG-9`, every message belongs to one enactment; initiating messages vs. receiver first-receipt order (`FirstReceipt`); per-enactment records yield identical outcomes to global histories; cross-enactment isolation lifts `UNI-2` and `transfer` to arbitrary concurrent enactments; `TPL-3` clause 4 eliminates dead opening templates. |
| [peer_completion_proofs.md](theory/peer_completion_proofs.md) | Global `done` depends solely on sent messages and is non-monotonic (`UnseenRound`); for safe protocols with seed-matched external keys (`SeedMismatch`), peer-model `completes` is equivalent to LoST liveness; settled states suffice (`ReceiveOrder`). |
| [compact_record_proofs.md](theory/compact_record_proofs.md) | Bidirectional equivalence between slot-list and cell records across all key shapes (including unreachable records); `UNI-1` requires `(message, row)` pairs (`NameOnly`); `ENG-2` uniquely exists preserving `seed`; all engine decisions are invariant; `REC-15`–`REC-22` are mutually independent. |
| [key_shapes_proofs.md](theory/key_shapes_proofs.md) | Fixed-palette and deletion cutoff proofs for the verifier's key-shape classes (hierarchical key chains and unbridged sibling round keys). |

---

## Prior Art and Positioning

- **BSPL & LoST** (Singh, *AAMAS 2011*, pp. 491–498; *ICWS 2011*, pp. 57–64; *AAMAS 2012*): Direct theoretical foundation. Charter adopts BSPL's information-driven bindings (`in`, `out`, `nil`, keys) and LoST's decentralized per-agent enactment semantics, adding a typed value system, canonical hashed protocol documents, database-free compact cell records, mandatory load-time safety verdicts, and language-agnostic conformance vectors. Every departure from the papers is cataloged in Appendix A of [specification.md](specification.md).
- **Langshaw (*IJCAI 2024*, pp. 202–210), Peach (*AAMAS 2026*), and Strabo (Christie, Chopra, Singh, *EMAS@AAMAS 2026*, arXiv 2606.05043):** From the BSPL authors. Langshaw models synchronous social-state actions compiled to BSPL; Peach provides `feasible`/`attempt` adapters (converging independently with `enabled`/`step`); Strabo applies Langshaw + Peach to commerce checkout over HTTP. Charter complements this lineage with typed values, a pure store-free engine with no server requirement, content-hashed protocol documents with load-time safety verdicts, explicit message receivers, and a vector-backed cross-language standard.
- **Agent interoperability standards:** Agent Spec (`https://standardagentspec.org/`, v0.2.0) standardizes individual agent definitions (prompts, tools, hooks, two-party loops); A2A and MCP cover transport and tool interfaces. **Agent Interaction Language** fills the decentralized multi-party coordination layer with static safety and completion guarantees.

---

## Roadmap and Open Items

### Milestones

- **Version 0.1 (Reached):** Complete specification ([specification.md](specification.md), Parts I–II, Appendices A–B), zero-dependency reference implementation, reference verifier, conformance test vectors, initial worked examples (`examples/returns-desk/`, `examples/mailroom/`), and the academic paper preprint ([paper.md](paper.md), [paper/charter.pdf](../paper/charter.pdf)).
- **Version 1.0 (Planned):** Five to ten ported real-world workflows; an independent second engine built solely from the specification and conformance vectors; independent review or mechanization of the formal proofs; and peer-reviewed publication of the paper.

### Active Open Items

1. **Prior art survey (for the paper):** Complete systematic comparison with multiparty session types, synchronous choreographies, synchronizability, arXiv 2604.17612 ("Provable Coordination for LLM Agents via Message Sequence Charts"), arXiv 2606.20615 ("Specifying AI-SDLC Processes: A Protocol Language for Human-Agent Boundaries"), and W3C `public-agentprotocol` discussions.
2. **Proof review and mechanization:** Independently review or mechanize the manual proofs underlying Sections 8 and 9 ([theory/](theory/README.md)), plus formalize the constraint-based LoST liveness reductions used by the reference verifier.
3. **Privacy / encrypted capsule wire format:** Define an interoperable wire format for sealed/encrypted non-key values (complementing `@personal`) compatible with Section 6 equality and `REC-9`.
4. **Verifier `domain_size` unification:** Reconcile `charter.verifier.domain` with `synthetic.domain_size` used by LoST searches.
5. **Pair-budget fairness in safety search:** Under a finite state budget, `constraints/safety.py` checks message pairs in canonical name order, allowing an expensive safe pair to exhaust the budget before a cheap unsafe pair is checked. Needs per-pair budget sharing or round-robin scheduling so finite-budget verdicts do not depend on message renaming.
