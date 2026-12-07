# Architecture and Design Record

This document records the core architecture, engineering decisions, formal verification results, and evolution of **Agent Interaction Language** and the `charter` reference implementation through version 0.1 (2026-12-02).

## Core Architecture

**Agent Interaction Language** (with `charter` as its protocol document, engine, and verifier layer) implements BSPL under LoST without a database dependency:

1. **Decentralized LoST semantics.** Each agent decides what it can send solely from the messages it has sent and received. No central sequencer holds the entire enactment, and no message ordering between agents is assumed.
2. **Stateless, database-free engine.** Whereas a LoST adapter maintains a local relational store (LoST III-E), here an agent's enactment state is a single JSON record, and the `charter` engine is a pure function over that record. Storage, transport, durability, authentication, and side effects belong to the caller.
3. **Monotonic growth and union.** Records only grow as messages are sent or received, and records for the same enactment merge by taking the union of their messages. A static verifier proves before deployment that no protocol run can produce conflicting values for the same parameter, ensuring that peer records admit a valid union (`UNI-2`).
4. **Semantics first, then compaction.** The record carries everything required by the operational rules and is then compacted into a canonical cell representation ([record-as-cells.md](record-as-cells.md)) where each parameter value is stored once.

*Historical note:* Initial work (2026-11-24 through 2026-11-30) targeted a single-record-per-enactment ("one line") model, which implicitly required a central sequencer to order concurrent writes. On 2026-12-01, the project reversed that model and adopted the decentralized peer model throughout the specification, engine, and verifier. Historical sections below preserve the single-record rationale and proofs where relevant.

## Naming, Package Layout, and Releases

On 2026-11-26, the project replaced its temporary working name (`spall`) and retired the legacy Flint platform prototype (`flint-platform`); on 2026-12-07, the package and format were renamed from `flint` (`flint-lang`) to `charter`, adopting a two-layer naming scheme:

| Legacy Name | Current Name |
|---|---|
| `spall` (pre-2026-11-26), `flint` / `flint-lang` (pre-2026-12-07) | `charter` (Part I: protocol document, engine, verifier) and **Agent Interaction Language** (Part II: charter syntax) |
| Flint platform prototype | Retired upstream prototype (`flint-platform`, copied at `0e5660f7`) |
| `src/flint/…`, `flint.protocol/1`, `flint-reference/0.1` | `src/charter/…`, `charter.protocol/1`, `charter-reference/0.1` (form rename changed all protocol hashes) |

### Namespace Package Layout

`charter` is a clean namespace package with no top-level module; callers import specific subpackages:

| Package | Responsibility | Earlier Modules |
|---|---|---|
| `charter.model` | Protocol model, value types, normalization, equality, canonical form, SHA-256 hash | `models`, `schema`, `values`, `errors`, `identity`, `synthetic`, `integrity` |
| `charter.document` | Protocol document (`head` + `body`), verdict schema, loader | `document` |
| `charter.engine` | Pure enactment engine (`Engine`) | `engine` |
| `charter.verifier` | Safety and completion verification, constraint solver, search | `verdict`, `line_safety`, `search`, `verify`, `history`, `rounds`, `runs`, `analysis`, `constraints/` |
| `charter.ail` | Charter parser, compiler, printer (Agent Interaction Language) | `charter/` |
| `charter.adapters` | Optional adapters (`json_schema`, `schemas`, `texts`) | `adapters/` |
| `charter.driver` | Optional stateless mapper driver (`Driver`) | `driver` |

*(Four experiment scripts from the 5th proof review retain `spall_…_checks.py` filenames for historical continuity.)*

### Licensing and Branching (2026-12-02)

- **License:** Apache License, Version 2.0 (`LICENSE`, 11,358 bytes, SHA-256 `cfc7749b…3d30`), chosen over MIT for its explicit contributor patent grant and defensive patent termination, aligning with neighboring agent standards (A2A uses Apache 2.0; Agent Spec uses Apache 2.0 / UPL). Configured in `pyproject.toml` (`setuptools >= 77.0.3`); applies to the specification, vectors, and reference code. No `NOTICE` file or per-file copyright header is included.
- **Branching:** `main` was fast-forwarded to version 0.1 and the `borrow-engine` working branch was retired.

### Release Milestones

| Version | Criteria | Status |
|---|---|---|
| **0.1** | Complete, self-contained specification ([specification.md](specification.md), Parts I and II, Appendices A–B) matched by the reference implementation, test vectors, and full review of specification text and Appendix A rationale. | **Reached (2026-12-02)** at commit `2510fd3` (`pyproject.toml` `0.1.0`). |
| **1.0** | Five to ten ported real-world workflows (Step 6); an independent second engine built solely from the specification and test vectors (Step 7); independent review or mechanization of the formal proofs underlying specification properties. | Planned. |

Shelved single-record verifier extensions (key chains, multi-kind rounds, tighter bounds, additional one-round checks, `MixedPairs`) are archived in [proofs-and-code.md](proofs-and-code.md) outside version 0.1.

---

## Peer Model Evolution (2026-12-01)

### Transition from Single-Record to Per-Agent Records

An architectural review noted that a single enactment-wide record requires a sequencer to serialize concurrent writes across roles. Adopting the peer model restored full decentralized BSPL/LoST semantics:

- Each agent maintains its own record of messages it sent and received.
- Messages may arrive in any order, late, multiple times, or never; no point-to-point FIFO ordering is assumed (LoST III-B).
- There is no secondary "single-sequencer mode". A host running multiple roles locally may place their messages in one shared record, which models immediate delivery between those co-located roles under the same engine rules.
- Because the message schema fixes each message's sender and receiver, a record does not need extra metadata tracking who saw which message; the rules inspect message names directly.

**Expressiveness impact (measured 2026-12-01 on 356 test protocols at budget 3,000):**

| Category | Count |
|---|---|
| Safe under LoST (`transfer` in `safe.by`) | 246 |
| Safe on a single record only (38 unsafe under LoST, 10 hit budget 3,000) | 48 |
| Not shown safe | 62 |

None of the 48 single-record-only protocols are among the ported examples (though the two protocols in `ping-pong-chain.charter` are among the 10 hitting budget). Author-level impact: protocols relying on "whoever acts first wins" across distinct roles—such as a buyer `Cancel` racing a seller `Ship` on shared output `outcome`—are unsafe under asynchronous peers and require a designated deciding role. Two-phase commit with a coordinator and two participants verifies safe (budgets 3,000 and 20,000); allowing a participant that voted yes to unilaterally produce `decision` verifies unsafe.

**Summary of transition:**
- **Retained:** Protocol model (Section 5), value types (Section 6), document format (Section 7), verdict format and loader (8.1–8.2), Part II and compiler, LoST safety search (`transfer`).
- **Updated:** Section 9 (peer records, `receive` function, sender-local knowledge); Sections 8.3–8.4 (peer-model `safe` and `completes`); engine vectors; Appendix A; `README.md`; `PRINCIPLES.md` (Principles 2, 3, 9, 11).
- **Removed:** `SAF-1` (mutual visibility), `mutual visibility` and `exposed pairs` checks, `OUT-11` (`already minted`), single-record completion verifier (`completion.py`, `line_safety.py`).
- **Restored:** LoST liveness verifier (removed on 2026-11-30 in `62e4247`, restored from `d3a0d5e` after proving equivalence to peer-model `completes`).

### Engine Rewrite for Peer Records (Commit `6748608`)

Detailed draft: [section-9-for-peers.md](section-9-for-peers.md); formal basis: 11th proof review ([theory/peer_records_proofs.md](theory/peer_records_proofs.md), commit `04b2256`).

| Aspect | Single-Record Model (at `afc2d70`) | Peer Slot-List Model (`6748608`) |
|---|---|---|
| Slot structure | `message`, `keys`, `out` (`in` looked up from record) | `message`, `keys`, `in`, `out` (`REC-5`, `REC-12`) |
| Record invariants | Single value per entry key (`REC-11`) | Also single value per parameter at home (`REC-13`) and no duplicate slots (`REC-14`) |
| Input lookup | Record-wide value | Value seen by the sender |
| `conflict` (`OUT-10`) | Any second production (including equal values) | Distinct second value at the parameter's home |
| `OUT-11` (`already minted`) | Enforced | Removed |
| Receiving messages | None (immediate delivery) | Fifth engine function `receive` (`RCV-1`–`RCV-6`, `OUT-12` `another seed`), plus `sent_message` helper |
| Templates (`TPL-3`) | Excluded messages minting an already-bound entry key | Evaluated against the record's existing entry-key value (`TPL-3` clause 4) |

Verification of the peer engine build:
- 87 engine vectors across 4 protocols (`tests/engine/vectors/engine.json`, covering all 50 rules of Section 9, including 20 `received` calls and the new `Desk` protocol; `OneRoundWins` removed with `OUT-11`; Section 10.4 updated).
- Independent literal-reading test (`tests/engine/test_section_9_reading.py`) rewritten from Section 9 and cross-checked on walked records, hand-crafted records, and sent messages; 4,582 tests passing.

### Enactment Separation (`MSG-9`, Commit `11a6c1b`)

The 11th proof review revealed that without an entry-key agreement condition, `UNI-2` failed on `ForkEntry`: two peers could independently bind different values to an entry key without violating local rules, preventing their records from merging. Two solutions were compared (full table in [section-9-for-peers.md](section-9-for-peers.md)):

1. **Protocol rule `MSG-9` (Chosen):** Every message MUST include every entry key of the protocol (`[departs: BSPL L₃]`). Entry keys identify the enactment on every message, callers route messages to per-enactment records, and records for an enactment agree on entry keys by construction.
2. **Unbounded multi-enactment records (Rejected):** Drop `REC-11`/`OUT-7` and store all enactments of a protocol in one per-agent record. Rejected because passing an unbounded multi-enactment store into a stateless pure engine on every decision reintroduces database-scale data movement and breaks single-enactment verification.

Impact and verification (12th proof review, [theory/enactment_key_proofs.md](theory/enactment_key_proofs.md)):
- Across 356 test protocols (349 with 1 entry key, 6 with 2, 1 with 0), all 246 protocols safe under `transfer` already satisfy `MSG-9`. Only 4 protocols break it (`MissingAbove`, `PairPartial`, `TwoEntries`, `EntryGrid`), all previously safe only on a single record.
- Implemented in `Protocol._check_msg_9` (`src/charter/model/protocol.py`), enforced by loader and compiler, documented in Section 5.5 and Appendix A.
- Removed the 4 violating protocols (43 entries) from 4 verifier vector files (`rounds.json`, `history.json`, `chain_safety.json`, `safety_text.json`) and `TwoOpenings` from engine vectors (85 vectors across 3 protocols); 5,238 tests passing.
- Subsequent verifier cleanup (`ff9db8a`): pruned unreachable `MSG-9`-forbidden key-shape branches ("a shape of keys the study does not list") from `verifier/rounds.py` and `verifier/safety_text.py`, added `MiddleKeyLeftOut` vector for the still-reachable skipped-middle-key condition, and verified identical results across 225 written protocols and 17,501 valid random protocols (out of 120,000 generated); 5,280 tests passing.

### Peer-Model Verification Verdicts (Commits `70a14b7` and `057eeaf`)

Detailed draft: [section-8-for-peers.md](section-8-for-peers.md); formal basis: 13th proof review ([theory/peer_completion_proofs.md](theory/peer_completion_proofs.md), commit `afc2d70`).

- **`safe`:** No reached peer state contains a second production; verified by `transfer` alone.
- **`completes`:** For a safe protocol, every reached peer state can reach a state whose sent messages form a `done` record (equivalent to LoST liveness per 13th proof review, Section 2; unsafe protocols get `not established`).
- **Restored LoST liveness verifier (`70a14b7`):** Reverted `62e4247` cleanly (restoring 2,448 lines across `constraints/sets.py`, `histories.py`, `answers.py`, and `search.py`, supporting strategies `one enactment`, `one round`, `histories`, `search`, `one path`, `one child of the task`, and `series`), rewrote `verifier/verdict.py` (227 lines), and added an explicit engine check on the empty first record (`refuted` by `first record` for protocols like `NoEntryKey` and `NothingToSend` where nothing can be sent from a non-done start state). `refuted` witness runs are validated step-by-step through the engine before returning.
- **Cross-check (`tests/verdict/test_peer_verdict.py`):** Exhaustive engine walk over 51 protocols (5,247 peer states, all closed): zero safe protocols reached a second production; across 34 protocols with verdicts and no round-key exhaustion, every `proved`/`refuted` verdict matched the walk and every refutation run replayed cleanly. Across 45 charter fixtures: 42 safe (37 `proved`, 5 `refuted`; `RetryCross` moved `refuted` → `proved`, `CrossStuck` moved `proved` → `refuted`; the two `ping-pong-chain.charter` protocols lost `mutual visibility` safety). 5,631 tests passing (~7 min suite).
- **Single-record verifier removal (`057eeaf`):** Removed unused `verifier/completion.py` (686 lines), `verifier/line_safety.py` (236 lines), `only` parameter in safety constraints (26 lines), and three test files (1,855 lines). Retained `verifier/domain.py` (type cardinality, independent of single-record semantics), relocated key-integrity reading tests to `tests/wire/test_key_integrity_reading.py`, and migrated template-uniqueness tests to `test_peer_verdict.py`. Source reduced from 15,408 to 14,472 lines; 5,277 tests passing.

### Compact Cell-Based Records (Commits `6a4b29e` and `2510fd3`)

Detailed draft and benchmarks: [record-as-cells.md](record-as-cells.md); formal basis: 14th proof review ([theory/compact_record_proofs.md](theory/compact_record_proofs.md)).

An intermediate ungrouped idea (storing values under parameter+home keys and slots separately as message+keys) measured *larger* than slot lists on short records (106%–125% on returns-desk runs) because keys were repeated on both sides. Grouping values and message names into canonical sorted `cells` keyed by non-entry key bindings solved this:

- **Specification:** Section 9.1 rewritten with `protocol`, `seed`, `entry`, and `cells` (`REC-1`, `REC-4`, `REC-15`–`REC-22`; retiring `REC-5`–`REC-8`, `REC-11`–`REC-14`, `ORD-4`; 49 rules in Section 9, down from 50). `UNI-1` strengthened to exact JSON equality on equal `(message, row)` sets.
- **Engine (`src/charter/engine/reading.py`, `cells.py`):** Validates cell rules at ingress using RFC 8785 canonical JSON for Section 6 key equality, reconstructs slot views internally so decision logic stays unchanged, and constructs canonical next records via `ENG-2` (now protocol-aware, failing loudly if an accepted outcome conflicts with the record).
- **Benchmarks and tests:** Returns-desk runs shrunk to 77%, 52%, and 50% of slot-list bytes; 100-round negotiation shrunk to 23% (11,311 vs. 48,484 bytes). A 1,000-round negotiation (2,002 messages into one record) dropped from >100s timeout to 42s (110,149 bytes); 300 rounds took 3.9s (33,275 bytes), remaining quadratic in record length because each pure call re-reads the full record. 96 engine vectors; literal-reading test matched the engine across 6,009 hand-authored records (2,992 invalid); 5,308 tests passing.
- **Not added:** A sixth engine function to unpack a cell record back into per-message payloads for inspection (remains optional; callers needing full message views use the protocol definition).

### Documentation and Principles Alignment (Commit `4ba26db` and 2026-12-01/02)

- **Appendix A (`4ba26db`):** Rewritten against LoST III-A–III-G and Algorithms 1–3. Added 6 rows to A.3 (record invariants `REC-10`/`REC-13`/`REC-14`, outcome-returning vs. forwarding adapters, external `seed`/`OUT-12`, engine-supplied input values, non-key outputs excluded from `agrees`, message templates), updated the completion row for LoST III-G, and added a note clarifying three points that match LoST (asynchronous delivery, idempotent duplicates, equal-value second productions).
- **`PRINCIPLES.md`:** Updated Principles 2, 3, 9, and 11 for the peer model. Principle 3 states the core deployment invariant: an agent must send from a single linear copy of its own record (forking one agent's own record allows two copies to accept conflicting sends).
- **`README.md`:** Updated examples to show sender and receiver agents with separate records and clarified that enactment semantics are LoST's while `charter` contributes the stateless engine, compact JSON record, verifiable loader contract, and test vectors.

---

## Language, Model, and Two-Layer Architecture

### Two-Layer Specification Split (2026-11-26)

[specification.md](specification.md) is divided into two strictly layered parts in one document:
- **Part I (`charter`, Sections 2–10):** Protocol model, value types, canonical JSON protocol document (`charter.protocol/1`), verdicts, pure engine, and test vectors. Conformance classes: **protocol document**, **loader**, **engine**. Part I never mentions charters or compilers.
- **Part II (Agent Interaction Language, Sections 11–15):** Charter authoring syntax, composition, and lowering rules. Conformance class: **compiler** (`CONF-5`, `CONF-6`, `CONF-8`, `CONF-9`).

This separation allows surface language evolution (including future syntactic sugar) without breaking conforming engines or loaders.

### Core Language Semantics

- **`nil` preserves BSPL semantics:** Indicates the sender does not know the parameter and binds nothing (BSPL L₅; LoST III-A); never overloaded as a tombstone.
- **Tombstones via nullable `out`:** Binding a `T?` parameter `out` to `null` is an ordinary binding that merges, conflicts, and verifies like any other value ("permanently absent" rather than "not yet known").
- **Exclusive choice via shared `out`:** Follows BSPL Listing 3 and LoST Listing 1; enforced statically by the verifier.
- **Key integrity (`MSG-8`):** Initially tightened to LoST III-C's strict BCNF key rule (2026-11-24; 1 of 47 upstream protocols violated it, `ReaderWithHome`), then relaxed the same day to key integrity (every producer of a non-key shares one home key set, and every message mentioning it carries its home keys) to preserve "rounds until stopped" (`StopAbove`). Promoted from a verifier check to model rule `MSG-8` on 2026-11-29 because the engine's home-key semantics are undefined without it and it is statically decidable from declarations alone.
- **Single authoring syntax and canonical JSON IR:** Dropped upstream YAML syntax in favor of `.charter` source files compiling to a canonical JSON protocol document. Comments and formatting are stripped so SHA-256 hashes depend strictly on semantics.
- **Head-and-body protocol documents:** Documents have the form `{"head": ..., "body": ...}`. Only `body` (the canonical form) is hashed; `head` carries `hash`, `roleTypes` metadata, message `instructions`, pass-through `annotations`, and `verdicts`, allowing verdicts and annotations to evolve without altering protocol identity.
- **Composition and single-text charters (2026-11-30):** Retained `include` and `aliases` (flattened before hashing so engines never see composition). Removed `align` (duplicate way to equate members) and external charter libraries so every charter is a self-contained single text producing deterministic documents. Every included protocol must independently satisfy all Section 5 model rules (following BSPL §2 and L₁).
- **Participant roles (`@role(R)`):** Retained for BSPL §6.2 late-bound roles. Part of protocol identity and checked against declared roles, but ignored by engine enablement/completion rules; runtime participant binding belongs to callers.
- **Open role types:** `Agent` is the sole built-in top type (`extends Agent` may be omitted); `User`, `Logic`, and `Service` are declared as ordinary `roleType`s. Declared role-type names and parent chains are part of the hashed body (committing participants to role constraints), while `{ ... }` metadata bodies travel unhashed in the document head.
- **Value types:** 12 scalars (`String`, `Integer`, `Decimal(p, s)`, `Float`, `Boolean`, `UUID`, `Date`, `DateTime`, `Duration`, `Bytes`, `URI`, `JSON`) plus composites (`T?`, lists, structs, enums, `Ref<K>`). Dropped redundant `Text` scalar; flattened `Ref<K>` to plain URI strings of any scheme with charter-declared kinds (`kind K;`) and no built-in kinds; retained `JSON` as the open "any" type alongside explicit cross-language value equality (`same_value`, where `true != 1` and `1 == 1.0`).
- **Numbers, decimals, and strings:** Every JSON number is an IEEE 754 double per RFC 8785 §3.1/§3.2.2.3, RFC 8259 §6, and RFC 7493 §2.2 (eliminating `CanonicalFloat` and Python's big-int/float split). `Decimal` (with or without precision/scale) must always be a JSON string; `Decimal(p, s)` normalizes to exact scale `s` (`"9.9"` → `"9.90"`). Charter string literals follow RFC 8259 JSON string syntax.
- **Annotations and `@personal`:** Charters may declare pass-through annotations (`annotation retention;`) carrying zero or one strict JSON argument, stored in the document head outside the hash (no compiler validation hooks; external validators inspect documents as data). Built-in `@personal` is hashed in the body and forbids a parameter from being a key (supporting privacy/GDPR modeling).
- **Removed constructs:** Extension blocks (`constraints { }`, `project { }`), `keys { }` blocks, and built-in `@fresh` were removed because unmodeled or no-op constructs create ambiguity and hidden modes.
- **Deferred syntax (`flow` block):** A declarative `flow` block (`one of Approve, Reject;`, `Ship after Approve;`, `ends with Reject or Refunded;`) inspired by Langshaw was sketched as compile-time checking or lowering sugar (using a singleton-enum generated parameter so engine semantics stay untouched), and deferred beyond version 0.1.

### Engine, Driver, Adapters, and Privacy Model

- **Stateless engine with facade class (`Engine`):** Conceptually pure mathematical functions over JSON values (`initial_record`, `decide`, `apply`, `step`, `receive`, `enabled`, `fill`, `done`), packaged as `Engine(protocol)` to cache derived per-protocol `MessageRules` without storing enactment state between calls. `step` composes `decide` and `apply` so callers can fold over message streams or subclass for logging.
- **Message templates and Option A:** `enabled` returns message templates `{"protocol", "message", "keys", "in", "supply"}` binding only declared `in` parameters. Under Option A, transactions place read keys in `keys` and *all* produced parameters (including minted keys) in `out`, so filling a template yields a valid transaction without consulting the protocol.
- **Schemas adapter (`charter.adapters.schemas`):** Moved out of the engine (`71af6a2` → `6d2a494`) to keep the core free of JSON Schema generation. Provides `supply_schema` and `transaction_schema` (`anyOf` with `const` discriminators for LLM constrained decoders and UI forms).
- **`done` as a level trigger:** `done(record)` returns a level predicate that can transition from `true` back to `false` when new rounds open. Edge-trigger notifications belong to caller side channels (matching upstream record 0040), not the core engine.
- **Driver and mappers (`charter.driver`):** Stateless `Driver` (`hop`, `drive`, `run`) manages role-scoped mappers (`(protocol, role, fn)`). Mappers receive templates rather than raw multi-role records. Because templates carry only declared `in` parameters (and declaring `in` also discloses values to the message receiver), decisions that depend on private role history cannot rely on templates alone.
- **Trust, disclosure, and erasure (2026-11-25):** The threat model targets permissioned counterparties and GDPR compliance rather than public Byzantine blockchains. Engines run in the clear inside trusted boundaries; keys and protocol structure remain visible (sensitive data must stay in non-key values, enforced via `@personal`). The 5th proof review ([theory/sealed_values_proofs.md](theory/sealed_values_proofs.md)) established that on reached single-line states, sealing all non-keys unseen by a role preserves every engine decision, template, and `done` result, and cryptographic erasure (key shredding) never turns a refusal into an acceptance or permits a second production. A concrete wire representation for sealed capsule tokens remains open (Open Item 3).

---

## Reference Implementation, Portability, and Specification (2026-11-26 to 2026-11-30)

### Specification Style and Conformance

[specification.md](specification.md) follows four conventions:
1. **Reference-only structure (Diátaxis):** Normative rules only; rationale lives in this document and Appendix A (explicitly noted as the sole exception in Section 1.7).
2. **Strict BCP 14 keywords (`MUST` / `MUST NOT` only):** RFC 2119 and RFC 8174; `SHOULD` and `MAY` are avoided because every rule must map to concrete pass/fail test vectors.
3. **Explicit conformance classes (W3C QA Framework):** Protocol document, loader, engine (Part I), and compiler (Part II); verifiers are intentionally non-normative (`CONF-4` requires a safe verdict, and Sections 3.2/8.2 clarify that the loading party is responsible for verifying or trusting verdicts).
4. **Low-cognitive-load technical prose (informed by ASD-STE100):** Avoids stacked noun clusters, verbified nouns, animate verbs on inanimate subjects, and dropped relative connectors, without claiming formal ASD-STE100 dictionary compliance. Rules use stable topic-based IDs (`PRO-1`, `ENG-2`, etc.) tagged with primary sources (BSPL, LoST, RFCs, or `[ours]`).

### Portability Audit and Codebase Hardening

The portability audit ([portability-review.md](portability-review.md), commit `6f98acb`) identified 91 findings (17 defects, 48 clarity issues, 26 design choices) and drove a systematic hardening pass:

- **Structured diagnostics (`E2`, `CONF-7`, `CONF-8`, `CONF-9`):** Replaced Python-formatted prose strings with structured data: engine problems as `{"problem": kind, "at": path}` (prose moved to `charter.adapters.texts.Diagnostics`), loader refusals as `{"document": "refused", "rules": [...]}` (36 vectors in `refusals.json`), compiler refusals as `{"charter": "refused", "rules": [...]}` (36 vectors in `charter_refusals.json`), and engine record/role refusals naming `REC-n` / `TPL-1`.
- **Deterministic canonical ordering (`E1`, `M5`):** Standardized all engine output lists, schema `required` lists, internal `Protocol` lists (`model/names.py`), and canonical JSON object keys on RFC 8785 §3.2.3 UTF-16 code-unit order (`sorted_names`). Document bodies must exactly equal canonical form. Fixing internal protocol order exposed a hash/verdict divergence on `RelayRows` (14 candidate supports in source order vs. 255,213 in name order; test cap raised to 300,000, ~6s).
- **Terminology cleanup (`E12`, `E17`, `M24`, `A10`, `PRO-4`):** Standardized on `record` (enactment state), `struct` (composite value type), `type` (canonical type discriminator, reserving `kind` for `Ref<K>`), `Adornment`/`external`/`adornment`/`type` on model fields, `*Expr` on AST type nodes, flattened `accepted` outcomes (`{outcome, message, keys, in, out}`), flattened `conflict` collisions (`{parameter, message, keys}`), and dot-separated identifier grammar `PRO-4`.
- **Zero runtime dependencies (`A1`, `D1`/`V5`, `M1`, `M2`, `M8`, `M9`, `M13`, `A9`):**
  - Specified the charter grammar in Appendix B and replaced `parsita` with a hand-written recursive-descent parser (49 syntax vectors in `charter_syntax.json`; verified identical ASTs and error spans across 127 texts and byte-identical output on 50 documents).
  - Moved verdict schema validation to `charter.document.verdict` so loaders import 7 modules instead of 24 (zero verifier imports).
  - Restricted `Protocol` to hashed body content only (`M23`), computed `content_hash` eagerly in `charter.model.protocol` (`M1`; benchmarks on returns desk over 2,000 reps: hash 176 µs, engine call 52 µs, compile 573 µs, document read 484 µs), and replaced `__post_init__`/`object.__setattr__` across all 13 model classes with explicit constructors (`M2`).
  - Consolidated `KeyIntegrity` in `charter.model.integrity` (`E6`, verified identical across 33,763 accepted protocols out of 4,000,000 generated small protocols; removed duplicate `_homes` in `rounds.py` after checking 276 protocols / 757 non-keys).
  - Split `schema.py` into `patterns.py`, `check.py`, `normal_form.py`, and `adapters/json_schema.py` (`M9`), moved verifier-only `synthetic.py`/`Violation`/`Severity` out of `charter.model` (`M13`), introduced the 12-member `Scalar` enum (`M8`), and removed 15 duplicated Section 5 checks from the compiler using `RuleBroken.subject` (`A9`).
- **Document text and nesting limits (`D3`):** Enforced strict RFC 8259 JSON, no duplicate keys, no `NaN`/`Infinity`, no lone surrogates in body or head, and an exact maximum nesting depth of **64** (matching the lowest mainstream default among `.NET System.Text.Json` 64, Rust `serde_json` 128, Java Jackson 1000, Go `encoding/json` 10000; repository documents nest 5–9 deep, and 64 supports 19 nested structs).
- **Readability pass (2026-11-28):** Replaced `isinstance` ladders with exhaustive `match`/`case`, eliminated nested closures and lambdas across compiler, model, document, engine, and verifier, introduced `ProtocolDocument`, `Engine`, `Driver`, `Charters`, `Printer`, `MessageRules`, and TypedDict schemas, and cleaned all `__init__.py` files to re-export only. Verified zero behavioral regressions against recorded corpora (729 charter texts, 1,530 document calls, 15,891 engine calls, 4,120 verifier calls; `same_value` `match` overhead measured at 621 ns vs. 559 ns, with heavy verifier tests unchanged at 8.0s vs. 8.1s).
- **Specification drafting and literal-reading tests (2026-11-28 to 2026-11-30):** Drafted Sections 5 (`PRO-1`–`MSG-8`, one check per rule ID in spec order), 6 (`TYP-1`–`TYP-6`, RFCs 3339/3986/4648/9562; tested on 6,496 type/value pairs, 712 normal forms, 38,809 equality pairs), 7 (`DOC-1`–`DOC-18`, RFC 8785; tested on 2,153 mutated bodies), 8 (`VER-1`–`VER-6`, refusing negative budgets and requiring `by` on `proved`; tested on 501 verdicts / 1,002 documents), 9 (`REC`/`TRN`/`OUT`/`ENG`/`TPL`/`DON`/`ORD`; tested on 52 protocols, 770 records, 11,454 outcomes), 10 (vector formats), 14–15 (`CHA-1`–`CHA-24`, `CMP-1`–`CMP-8`, 84 refusal vectors, 8 document vectors, fixing 6 silent compiler picks), and Appendix A.

---

## Formal Verification Record (Proof Reviews 1–14)

All 14 formal reviews below consist of formal proofs accompanied by executable counterexample and validation scripts.

### Execution Models Studied

Defined formally in [theory/fork-on-a-new-key-proof-question.md](theory/fork-on-a-new-key-proof-question.md):

| Model | State | Decision Basis | Concurrency |
|---|---|---|---|
| **L** (LoST — **active peer model**) | One local history per role | Role's sent/received messages + seed | Arbitrary: delayed, reordered, lost, duplicated messages |
| **S** (Single line — *archived*) | Single ordered sequence + seed | Messages sent or received by role in the sequence + seed | None within an enactment (synchronous immediate delivery) |
| **F** (Forking lines — *archived*) | One sequence per opened key tuple | Role's view of its line (parent line on mint) | Concurrent across key tuples via `Down` and `Join` |

### Active Peer-Model Proof Reviews (#11–#14, 2026-12-01)

| # | Topic & Files | Key Results | Empirical Checks |
|---|---|---|---|
| **11** | **Peer records & engine rules**<br>[peer-records-proof-question.md](theory/peer-records-proof-question.md)<br>[peer_records_proofs.md](theory/peer_records_proofs.md) | Per-agent records preserve `REC-11`/`REC-13`/`REC-14` and never return `conflict` on sends (multi-agent records can: `ThirdProducer`). `UNI-1` holds up to list order. Every accepted send/delivery is a LoST step; `transfer` suffices for peer safety (not necessary: `PartialPick`, `SplitReceivers`, `OneValue`). **`UNI-2` requires entry-key agreement** (`ForkEntry`). Multi-role shared records model immediate delivery, not independent peers (`EarlyKnowledge`, `OnlyOpen`). Every accepted send has exactly one template (`TPL-3`). | Checked at `04b2256` on 20 charters (`experiments/peer_records/draft_checks.py`, max 1,353 states; `ForkEntry` 313 states / 40 breaking `REC-11`; `PartialPick` 9 states). |
| **12** | **Enactment key rule (`MSG-9`)**<br>[enactment-key-proof-question.md](theory/enactment-key-proof-question.md)<br>[enactment_key_proofs.md](theory/enactment_key_proofs.md) | Every message belongs to one enactment (empty non-external records cannot detect caller misrouting). First *sent* message opens an enactment, though a receiver's record may start with a later message (`FirstReceipt`). Per-enactment records yield identical outcomes to global agent histories with `OUT-7` removed (templates differ for external-key protocols if empty records are re-queried: `TwoStarts`, `ExternalLimit`). Cross-enactment isolation lifts `UNI-2` and `transfer` to arbitrary enactments (`PartialPickW` shows `transfer` remains non-necessary). Keeping `TPL-3` clause 4 eliminates dead opening templates. | `experiments/peer_records/way1_checks.py` (33 protocols, 24 closed / 9 capped at 3,000); `experiments/enactment_key/menus_corpus.py` (33 protocols, 12,845 tx, 3,892 receipts); `own_checks.py` (37 protocols, 25 closed / 12 capped at 1,500; `PartialPickW` 9 states). |
| **13** | **Peer-model completion**<br>[peer-completion-proof-question.md](theory/peer-completion-proof-question.md)<br>[peer_completion_proofs.md](theory/peer_completion_proofs.md) | Global `done` depends solely on sent messages; sends can toggle `done` both ways (`UnseenRound`). For safe protocols, peer-model `completes` is equivalent to LoST liveness provided enactment values agree with the seed on external keys (`SeedMismatch`). Settled states suffice (`ReceiveOrder`). Peer completion and single-record completion are incomparable (`RetryCross` vs. `CrossStuck`/`CrossStuckFinite`), agree under a sufficient declaration condition, and for finite-message protocols peer completion implies single-record completion. | Checked at `afc2d70` (`experiments/peer_completion/check.py`: 11 protocols, 1,133 states vs. `history.py`; `walk.py`: 62 protocols, 25 meeting condition, 18 safe & closed agreeing). |
| **14** | **Compact cell records**<br>[compact-record-proof-question.md](theory/compact-record-proof-question.md)<br>[compact_record_proofs.md](theory/compact_record_proofs.md) | Bidirectional equivalence between slot-list and cell records across all key shapes (no tree required), including unreachable cell records. `UNI-1` requires `(message, row)` pairs (`NameOnly`). `ENG-2` uniquely exists preserving `seed` (`NextSeed`). All engine decisions are invariant; `REC-15`–`REC-22` are mutually independent. Caught Python host-equality bug (`True == 1` on `JSON` keys, `JsonRound`) in the draft script. | `experiments/compact_record/draft_checks.py` (2,779 records); `proof_reader/` scripts (86 hand-authored valid cell records, 642 tx, 716 receipts, 340 next records, 8 independence witnesses). Runs at `6a4b29e`. |

### Superseded Single-Record and Fork-Model Proof Reviews (#1–#10, 2026-11-24 to 2026-11-30)

Preserved for historical completeness and theoretical results (e.g., sealed values, key-integrity rebuild, undecidability of multi-key bounds):

1. **Forked and single-line models** ([fork-on-a-new-key-proof-question.md](theory/fork-on-a-new-key-proof-question.md), [forked_line_proofs.md](theory/forked_line_proofs.md), [forked_line_coverability.md](theory/forked_line_coverability.md)): Every run of **S** is a run of **L** (transferring LoST safety via upstream R-17A-7). **S** does not preserve LoST liveness (`RetryCross`), with two sufficient transfer conditions (no forbidden receipts; finitely many emissions per task). Forked model **F** breaks union (`ForkConflict`) and replay (`ForkCycle`) via stale `nil` guards (`StopAbove`, `LearnedBelow`); `uncertified` in `experiments/fork_line_certificate.py` gives a sufficient text check.
2. **Direct single-line safety** ([one-line-safety-proof-question.md](theory/one-line-safety-proof-question.md), [one_line_safety_proofs.md](theory/one_line_safety_proofs.md), at `fcd7e51b`): Proved mutual visibility (`SAF-1`) sufficient on one line under key integrity and uniform seed (`SplitSeed`, `LostHome`), though not necessary (`TokenChoice`). Proved conservative `exposed pairs` solver sound (`RaceAndChoice`, `Coincident`) while identifying `MixedPairs` as needing an exact support formulation (shelved). Refuted per-role-sends-only ordering (`Forget`).
3. **Bindings as state under strict key rule** ([bindings-state-proof-question.md](theory/bindings-state-proof-question.md), [one_line_bindings_proofs.md](theory/one_line_bindings_proofs.md), at `0e5660f7`): Bindings + role views decide enablement and completion (438 states, 21,435 probes, 582 differing blocker lists) and guarantee fork safety on rooted trees (`KeyRelay`), but cannot distinguish exact repeats (`Echo`, `EchoBits`) or arbitrary-shape duplicate key mints (`Project`, `SameBindings`) without tracking occupied slots.
4. **Line reconstruction from slots under key integrity** ([slots-rebuild-proof-question.md](theory/slots-rebuild-proof-question.md), [slot_rebuild_proofs.md](theory/slot_rebuild_proofs.md), at `0e5660f7`): Seed + home values + occupied slots uniquely reconstruct the message set and all engine decisions up to value equality (2,113 states, 6,433 edges, 43,152 transaction / 159,637 blocker / 93,048 insertion comparisons; `slot_rebuild_checks.py`: 3,010 lines). Exposed host-equality hazard (`JsonRead`: `True == 1`), motivating `same_value`, and showed message names in slots are essential (`RoundCarrier`, `Shorter`, `ReportOrder`, `RoundOrder`).
5. **Sealed values and cryptographic erasure** ([sealed-values-proof-question.md](theory/sealed-values-proof-question.md), [sealed_values_proofs.md](theory/sealed_values_proofs.md), at `58690bf`): On reached single-line states, sealing every non-key unseen by a role preserves all engine outputs; keys cannot be sealed (`Echo`); senders can always reveal to receivers; erasure alters only displayed reads and repeat detection on erased outputs (`DoubleRead` shows reachability is required). Checked on 47 protocols, 758 lines, 1,174 templates, 5,769 transactions (1,933/2,569 repeats unrecognized when all non-keys sealed; 636 key-only repeats still recognized). Exposed unproduced-parameter `KeyError` (fixed via `MSG-7`).
6. **Single-record Section 8 & 9 correspondence** ([safe-and-completes-proof-question.md](theory/safe-and-completes-proof-question.md), [safe_and_completes_proofs.md](theory/safe_and_completes_proofs.md), at `9fc5280`): Proved `SAF-1` directly for the Section 9 engine and mapped reached records to single-task **S** runs (`SplitOpen`, `EntryRescue`, `ExternalWhole`, `Sources`). Found template/outcome mismatch on re-minted entry keys (`HeldEntryStamp`, `LaterMint`, `RivalRoot`), closing it with `OUT-11` (under the single-record model) and `REC-11`.
7. **Single-record entry-key mint-once rule (`OUT-11`)** ([mint-once-proof-question.md](theory/mint-once-proof-question.md), [mint_once_proofs.md](theory/mint_once_proofs.md), at `edcc0f3`): Proved `OUT-11` preserved safety (`ExclusiveMint`: 8 conflicts → 0) and restored 1-to-1 template correspondence, while changing completion in both directions (`HeldEntryStamp` 25/25 → 11/19; `SaveOneFinisher` 140/144 → 120/120; `EarlierCollision`). Qualified single-round selection (`ChosenRound`, `TwoCandidates`, `Quotes`, `QuotesItemAtOpening`). Retired when moving to peers.
8. **Bounded single-record completion walks** ([one-line-walk-proof-question.md](theory/one-line-walk-proof-question.md), [one_line_walk_proofs.md](theory/one_line_walk_proofs.md), at `342d923`): Proved finite cutoff bounds for single-record completion on one non-entry key (`1 + S`/`a + S` with round mints, `1 + D`/`a + D + 1` without; `SealTask`, `GuardedBridge`, `TwoTeachers`, `TwoLessons`, `ThreePicks`, `NestedLessons`, `ReusedChild`, `ReadShape`), full enumeration for finite keys (`FiniteLessons`), and **undecidability of bounds** for two infinite-domain keys in one message (via Kieroński, CSL 2011).
9. **Single-record constraint solver (Stage A)** ([one-record-solver-proof-question.md](theory/one-record-solver-proof-question.md), [one_record_solver_proofs.md](theory/one_record_solver_proofs.md), at `2d1e85c`): Proved immediate-delivery constraint solver sound and complete for single-level and task+rounds shapes (0.008s for 50 fixtures vs. 20.7s engine walk), catching `SeenTrap` (test before mark), `DelayedWitness` (engine-acceptable witness order), `NothingToSend` (empty-set check), `DecimalLessons` (`Decimal(1,0)` has 19 values, fixing `domain.py`), `PairedLesson`, `MoreWork`, `MixedEntry`, `BothNeeded`.
10. **Round-mint single-record solver (Stage B)** ([round-mint-solver-proof-question.md](theory/round-mint-solver-proof-question.md), [round_mint_solver_proofs.md](theory/round_mint_solver_proofs.md), at `7a09aee`): Extended single-record solver to round mints with tighter bounds `S` and `c + S − u` (`SharpTwo`, `ChargedStarts`; `SealTask` 2,222 vs. 4,732 sets; `ChosenRound` 29 sets; `Quotes` 44 sets) and `chosen round` one-round check (`GuardedBridge`, `JoinElsewhere`). Archived at `70a14b7` in [proofs-and-code.md](proofs-and-code.md).

---

## Prior Art and Positioning

- **BSPL & LoST** (Singh, AAMAS 2011, pp. 491–498; ICWS 2011, pp. 57–64; AAMAS 2012): Direct theoretical foundation. `charter` adopts BSPL's information-driven bindings (`in`, `out`, `nil`, keys) and LoST's decentralized per-agent enactment semantics, adding a typed value system, canonical hashed protocol documents, database-free cell records, mandatory load-time safety verdicts, and conformance test vectors.
- **Langshaw (IJCAI 2024, pp. 202–210), Peach (AAMAS 2026), and Strabo (Christie, Chopra, Singh, EMAS@AAMAS 2026, arXiv 2606.05043):** From the BSPL authors. Langshaw models synchronous social-state actions with ranked `sayso` priorities, `nono`/`nogo` exclusions, and BSPL compilation; Peach provides `feasible`/`attempt` adapters (converging independently with `enabled`/`step` from Kiko/Peach); Strabo applies Langshaw+Peach to commerce checkout over HTTP. Unlike Strabo/Peach, `charter` provides typed values, a pure stateless engine with no server requirement, hashed protocol documents with mandatory pre-deployment safety verdicts, explicit message receivers, and a vector-backed cross-language standard.
- **Agent interoperability specs:** Agent Spec (`https://standardagentspec.org/`, v0.2.0) standardizes individual agent definitions (prompts, tools, hooks, two-party conversations) without multi-party interaction ordering; A2A and MCP cover transport/tool interfaces. **Agent Interaction Language** fills the multi-party coordination layer with static safety and liveness guarantees.
- **Additional literature to survey (Open Item 1):** Multiparty session types, synchronous choreographies, synchronizability, arXiv 2604.17612 ("Provable Coordination for LLM Agents via Message Sequence Charts"), arXiv 2606.20615 ("Specifying AI-SDLC Processes: A Protocol Language for Human-Agent Boundaries"), and the W3C `public-agentprotocol` discussions.

---

## Roadmap, Open Items, and Backlog

### Order of Work

1. Repository, principles, and design record — **Done.**
2. Import theory proofs and experiment scripts — **Done.**
3. Settle foundational model questions — **Done** (revised to peer model 2026-12-01).
4. Copy and trim upstream `charter-wire` (~10,400 Python / ~14,000 Rust lines at `0e5660f7`) — **Done** ([borrowed.md](borrowed.md)).
5. Draft complete specification and test vectors — **Done for v0.1** ([specification.md](specification.md)).
6. Port 5–10 real-world workflows as a usefulness test — **In progress:**
   - [examples/returns-desk/README.md](../examples/returns-desk/README.md) (ported 2026-11-25; surfaced `Decimal(p, s)` scale preservation and explicit `in` declarations).
   - [examples/mailroom/README.md](../examples/mailroom/README.md) (ported 2026-11-25; demonstrates pure policy mapper).
   - Probed candidate: multi-charter software-factory workflows (`WorkItem`, `Reconcile`, `Integration`, `Project` — all compiled and verified safe/complete after adding `User`/`Logic`/`Service` role types; highlighted explicit `nil` guards for mutual exclusion).
7. Independent second engine implementation from [specification.md](specification.md) and test vectors alone — **Planned for v1.0.**
8. Formal paper — **Planned.**

### Active Open Items

1. **Prior art survey:** Complete comparison with multiparty session types, choreographies, and recent agent-protocol papers (arXiv 2604.17612, 2606.20615).
2. **Proof mechanization / independent review:** Independently verify or mechanize the formal proofs underlying Sections 8 and 9 (reviews #11–#14, plus upstream LoST constraint-verifier proofs).
3. **Capsule wire format:** Define an interoperable wire representation for sealed/encrypted non-key values compatible with Section 6 equality and `REC-9` (building on Proof Review #5).
4. **Verifier `domain_size` unification:** Reconcile `verifier/domain.py` with legacy `synthetic.domain_size` used by LoST searches.
5. **Pair-budget fairness in safety search:** Under a state budget, `constraints/safety.py` checks message pairs in canonical name order, allowing a safe pair to exhaust the cap before an unsafe pair is checked (`RelayRows`: 255,213 vs. 14 supports). Needs per-pair budget allocation or round-robin scheduling so verdicts under finite budgets do not depend on message renaming.

### Historical Backlog Status

| # | Item | Status |
|---|---|---|
| 1 | Verify `MixedPairs` safe on one line (2nd proof review, §3) | Shelved (single-record model superseded; archived in [proofs-and-code.md](proofs-and-code.md)). |
| 2 | Report all transaction problems and refusal reasons | **Done** (2026-11-25; canonicalized by name 2026-11-26). |
| 3 | Verdicts in document head | **Done** (2026-11-25). |
| 4 | Replace upstream report with `charter` verdict | **Done** (2026-11-25; legacy report cut 2026-11-30). |
| 5 | Reference loader requiring safe verdict (`CONF-4`) | **Done** (2026-11-25). |
| 6 | Single-record completion verification | **Built & archived** (Stages A–C 2026-11-30; replaced by peer-model LoST completion 2026-12-01). |
| 7 | Per-pair budget sharing in safety search | **Open** (see Open Item 5 above). |
