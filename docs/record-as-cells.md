# The Record as Cells (Design Draft)

**Status:** Superseded design draft from 2026-12-01. After the 14th proof review, the rules below were integrated into [specification.md](specification.md) on 2026-12-01, and the reference engine, vectors, examples, driver, and verifier were updated to match. Treat [specification.md](specification.md) as the authoritative reference for current rules. This document is preserved for its byte-size benchmarks, tradeoffs, validation runs, and design rationale.

**Motivation:** Under the initial peer-model record format ([section-9-for-peers.md](section-9-for-peers.md)), each slot embeds all values carried by its message, so a value read by five messages is stored five times. This design stores each parameter value once, grouped by key bindings, fulfilling the fourth goal in [founding.md](founding.md): get the peer semantics right first, then compact the record representation.

**Formal basis:** Proved in the 14th proof review ([theory/compact_record_proofs.md](theory/compact_record_proofs.md), 2026-12-01), establishing bidirectional equivalence with slot-list records, existence and uniqueness of the next record, and invariance of engine decisions. Empirically checked on 2,779 engine-generated records in `experiments/compact_record/draft_checks.py` and on hand-authored cell records in `experiments/compact_record/proof_reader/`.

**Revisions after the 14th proof review (2026-12-01):**
1. Corrected `UNI-1`: the first draft equated records having the same rows (in one direction), omitting message names. Because two distinct messages can share an identical row (`NameOnly`), `UNI-1` now states bidirectional equivalence on `(message, row)` pairs.
2. Fixed a host-equality bug in the experiment script (`draft_checks.py`), which used Python equality where `True == 1` (`JsonRound`). The draft rules themselves were sound; `REC-20` explicitly references Section 6 value equality, and a note highlights the pitfall.

**Primary reference consulted:** LoST paper, Section III-C and the start of Section III-E (via the upstream platform's notes).

Rules from Section 9 not listed below remain unchanged from [specification.md](specification.md).

## Format Overview

1. A record stores the seed, the non-external entry-key values once under `entry`, and a list of `cells`.
2. Each cell corresponds to one binding of non-entry keys.
3. Each cell stores the non-key values homed at those keys (under `values`) and the names of the messages sent or received at those keys (under `messages`).
4. Every value appears once in the record, inside the cell matching its home keys.
5. Cells and message names follow a canonical sort order, so two records containing the same messages are equal as JSON values.

## Worked Example

Consider a negotiation protocol with entry key `id` and round key `round` (minted by `Offer`). Parameters `item` and `deal` are homed at `id`; `price` and `answer` are homed at `(id, round)`.

```text
buyer  -> seller.Open   { out id; out item; }
seller -> buyer.Offer   { in id; in item; out round; out price; }
buyer  -> seller.Answer { in id; in round; in item; in price; out answer; }
buyer  -> seller.Close  { in id; in item; out deal; }
```

Buyer's record after two rounds in the previous slot-list format:

```json
{"protocol": "sha256:0cf8…",
 "seed": {},
 "slots": [
  {"message": "Open",   "keys": {"id": "h-17"},                 "in": {},                                  "out": {"item": "lamp"}},
  {"message": "Offer",  "keys": {"id": "h-17", "round": "r-0"}, "in": {"item": "lamp"},                    "out": {"price": "140.00"}},
  {"message": "Answer", "keys": {"id": "h-17", "round": "r-0"}, "in": {"item": "lamp", "price": "140.00"}, "out": {"answer": "too high"}},
  {"message": "Offer",  "keys": {"id": "h-17", "round": "r-1"}, "in": {"item": "lamp"},                    "out": {"price": "139.00"}},
  {"message": "Answer", "keys": {"id": "h-17", "round": "r-1"}, "in": {"item": "lamp", "price": "139.00"}, "out": {"answer": "too high"}},
  {"message": "Close",  "keys": {"id": "h-17"},                 "in": {"item": "lamp"},                    "out": {"deal": "none"}}]}
```

The same record in cell format:

```json
{"protocol": "sha256:0cf8…",
 "seed": {},
 "entry": {"id": "h-17"},
 "cells": [
  {"keys": {},               "values": {"deal": "none", "item": "lamp"},              "messages": ["Close", "Open"]},
  {"keys": {"round": "r-0"}, "values": {"answer": "too high", "price": "140.00"},    "messages": ["Answer", "Offer"]},
  {"keys": {"round": "r-1"}, "values": {"answer": "too high", "price": "139.00"},    "messages": ["Answer", "Offer"]}]}
```

A protocol with only entry keys has a single cell containing all non-key values and message names.

## Size Benchmarks

Canonical JSON byte sizes for records produced by the reference engine:

| Record | Messages | Slot-List Bytes | Cell Format Bytes |
|---|---|---|---|
| Returns desk, rejected | 2 | 563 | 435 (77%) |
| Returns desk, refunded | 6 | 988 | 522 (52%) |
| Returns desk, escalated | 7 | 1,313 | 668 (50%) |
| Negotiation, 10 rounds | 22 | 5,230 | 1,429 (27%) |
| Negotiation, 100 rounds | 202 | 48,484 | 11,311 (23%) |

- Each additional negotiation round adds ~480 bytes in slot-list form versus ~110 bytes in cell form.
- Across all 2,779 records in the validation corpus (mostly short state-walk records with brief values), cell records average 78% of slot-list size.
- Under general-purpose compression, the gap narrows: 300 negotiation rounds compress to 2,692 bytes (slot-list) versus 1,375 bytes (cells); the refunded returns-desk run compresses to 372 versus 344 bytes (one-off measurement). The primary win is smaller uncompressed records passed into the engine on every call.
- Integer indexing for field and message names would shrink records further, but sacrifices human readability and duplicates work a general compressor already handles when storage size matters.

## Rule-by-Rule Change Summary

| Rule / Section | Slot-List Form | Cell Form |
|---|---|---|
| `REC-1` | Three members: `protocol`, `seed`, `slots` | Four members: `protocol`, `seed`, `entry`, `cells` |
| `REC-2`, `REC-3`, `REC-9` | — | Unchanged |
| `REC-4` | `slots` is a list of slots | `cells` is a list of cells |
| `REC-5`–`REC-8`, `REC-12` | Slot object structure | Removed; slots are no longer explicit objects |
| `REC-11` | Single value per entry key | Removed; enforced structurally by `entry` |
| `REC-13` | Single value per parameter at its home | Removed; enforced structurally by cells |
| `REC-14` | No duplicate slots | Subsumed by `REC-22` (strictly sorted `messages`) |
| `REC-15`–`REC-22` | — | Added: `entry`, cells, value/message consistency, canonical order |
| `REC-10` | Refuses violations of `REC-1`–`REC-8`, `REC-11`–`REC-14` | Refuses violations of `REC-1`–`REC-4`, `REC-15`–`REC-22` |
| Section 9.3 | Slot row taken directly from slot members | Slot row reconstructed from cells |
| `OUT-5`, `OUT-7`, `OUT-9`, `RCV-5` | Referenced slot members directly | Reference the row of a slot; semantics unchanged |
| `ENG-2` | Appended one slot to `slots` | Returns the canonical cell record with the new slot included |
| `ORD-3`, `ORD-5` | Ordered by slot arrival | Text unchanged; slot order is now cell order then message name |
| `ORD-4` | Slots ordered by arrival | Removed; `REC-22` fixes the order |
| `UNI-1` | Order-invariant up to two lists | Two records with the same `(message, row)` pairs are equal |
| `UNI-2` | "list containing each slot" | "record containing each slot"; semantics unchanged |
| Section 10.4 | Engine vectors carry slot records | Engine vectors carry cell records |
| Appendix A | — | Updates the "state of an enactment" row |

No acceptance, refusal, or conflict decision changes.

## 9.1 The Record

A record holds what one caller knows of one enactment and is a JSON object.

**REC-1.** A record MUST have exactly four members: `protocol`, `seed`, `entry`, and `cells`. `[ours]`

`REC-2` and `REC-3` remain unchanged.

**REC-15.** `entry` MUST be an object. If `cells` is empty, `entry` MUST be empty. Otherwise `entry` MUST have exactly one member for each non-external entry key of the protocol, keyed by parameter name, and no other members. `[ours]`

**REC-4.** `cells` MUST be a list of cells. `[ours]`

A cell holds all values and messages at one binding of non-entry keys, represented as a JSON object.

| Term | Definition |
|---|---|
| cell keys of a message | The non-entry keys of the message. |
| cell keys of a parameter | For a non-external non-key parameter, the non-entry keys of its home. |
| slot | A message name in a cell's `messages` list paired with that cell. |
| keys of a slot | The binding of every key of the slot's message: external keys from `seed`, other entry keys from `entry`, and non-entry keys from the cell's `keys`. |

**REC-16.** A cell MUST have exactly three members: `keys` (object), `values` (object), and `messages` (list). `[ours]`

**REC-17.** Each item of `messages` MUST name a message of the protocol whose cell keys are the exact set of member names in the cell's `keys`. `[ours]`

**REC-18.** Each member name in `values` MUST name a non-external non-key parameter of the protocol whose cell keys are the exact set of member names in the cell's `keys`. `[ours]`

**REC-19.** A cell MUST have at least one item in `messages` or at least one member in `values`. `[ours]`

**REC-20.** For every slot in the record and every non-external non-key parameter (`in` or `out`) of its message, the record MUST contain a value for that parameter at the slot's keys: a cell whose `keys` match the slot's keys (under Section 6 equality) on the parameter's exact cell keys, with the parameter present in `values`. `[LoST III-C]`

**REC-21.** For every cell and every parameter in its `values`, the record MUST contain at least one slot carrying that parameter (`in` or `out`) whose keys match the cell's `keys` (under Section 6 equality) on every key in the cell. `[ours]`

**REC-22.** `cells` MUST be strictly ordered as follows: a cell with fewer members in `keys` precedes one with more; cells with equal key counts are ordered by the canonical JSON of their `keys` (RFC 8785), compared as Section 7.3 compares names. Within each cell, `messages` MUST be strictly ordered by name (Section 7.3). `[ours]`

`REC-9` continues to apply to all values in `seed`, `entry`, and `cells`.

**REC-10.** If a record violates any of `REC-1`–`REC-4` or `REC-15`–`REC-22`, an engine MUST refuse the record and MUST NOT return an outcome, a next record, or message templates. `[ours]`

### Notes on Section 9.1

- Because every message includes every entry key (`MSG-9`), a message's keys are the entry keys plus its cell keys, and every parameter's home includes all entry keys.
- Strict ordering in `REC-22` guarantees that no two cells have equal `keys` and no message name appears twice in the same cell.
- Cell equality uses Section 6 value equality, which coincides with identical RFC 8785 canonical JSON of `keys`. Engines must not use host-language equality: for a `JSON`-typed key, `true` and `1` are distinct values occupying distinct cells, even though host languages such as Python treat them as equal (`JsonRound` in [theory/compact_record_proofs.md](theory/compact_record_proofs.md)).
- The cell with `keys: {}` always comes first and holds values homed solely at the entry keys.
- A cell may contain values with an empty `messages` list—for example, if the seller in the negotiation example receives `Answer` for round `r-0` before any opening message:

```json
{"protocol": "sha256:0cf8…",
 "seed": {},
 "entry": {"id": "h-17"},
 "cells": [
  {"keys": {},               "values": {"item": "lamp"},                             "messages": []},
  {"keys": {"round": "r-0"}, "values": {"answer": "too high", "price": "140.00"},    "messages": ["Answer"]}]}
```

- Because each entry key and each parameter at its home has a single structural slot, a record cannot express duplicate entry-key values or conflicting values at a home; `REC-11` and `REC-13` are therefore retired.
- External parameter values appear only in `seed`, never in cells.
- `REC-20` and `REC-21` guarantee consistency between `values` and `messages`: every message has all of its values, and every stored value is justified by a message. Engines never violate these rules (`ENG-2`), but callers editing records manually might.
- `REC-22` discards arrival order and sorts `keys` lexicographically as canonical JSON text (so numeric key `10` precedes `9`).
- Remaining Section 9.1 notes (tampering, initial records, agent ownership, sender/timestamp exclusion) remain unchanged, with "empty list of slots" updated to "no cells".

## 9.3 What a Role Knows

| Term | Definition | Source |
|---|---|---|
| row of a slot | The keys of the slot together with, for every non-key `in` and `out` parameter of the slot's message: the seed value if external, otherwise the record's value for that parameter at the slot's keys (`REC-20`). | LoST III-C |
| rows of the record | The seed row, followed by the row of each slot in cell order, and within each cell in `messages` order. | ours |

All other terms (*what a role has seen*, *value seen*, *candidate*, *agrees*, *knows*) are unchanged and continue to operate on rows. Each slot row has the exact same bindings that `keys`, `in`, and `out` held in the slot-list format.

## 9.4 The Outcome

**OUT-5.** If the record contains a slot for the same message whose row matches the transaction on every key and every non-key output (under Section 6 equality after normalization), the outcome MUST be `duplicate`. `[LoST III-E, Algorithm 1, lines 5–6]`

**OUT-7.** Second sentence updated to: "The value that the record holds for a key is its value in `seed`, or else its value in `entry`." Unchanged otherwise.

**OUT-9.** Final sentence updated to: "`message` is the message of the colliding slot, and `keys` are the keys of that slot." Unchanged otherwise.

`OUT-10` is unchanged: every slot whose row carries a conflicting value produces a collision entry.

## 9.5 The Next Record

`ENG-1` is unchanged.

**ENG-2.** If the outcome is `accepted`, the function MUST return the valid Section 9.1 record containing all existing slots plus one slot for the outcome's message with the row given by `keys`, `in`, and `out`. `protocol` and `seed` MUST NOT change. `[ours]`

Notes:
- This record is unique by `UNI-1`.
- Unlike slot-list appending, `ENG-2` now reads the protocol to determine entry keys and parameter homes.
- Values already present in the record are guaranteed equal to those in an `accepted` outcome (`OUT-10`) and need not be overwritten.

## 9.8 List Ordering

`ORD-3` and `ORD-5` keep their text; slot ordering now follows Section 9.3 (by cell, then by message name). `ORD-4` is removed because `REC-22` determines canonical order.

## 9.9 Receiving a Message

**RCV-5.** Third branch updated to: "`duplicate`, if the record contains a slot for the message whose row equals the sent message on every key, input, and output." Unchanged otherwise.

Sent messages retain their full five-member format (`RCV-1`); only stored records use cells.

## 9.10 Properties

**UNI-1.** Two valid Section 9.1 records with the same protocol and equal seeds are equal if and only if they contain the same set of `(message, row)` pairs (up to Section 6 equality).

Notes:
- An agent's record is independent of message arrival order, and every engine function returns identical outputs including list ordering.
- Message names must be included in `UNI-1`: if messages `A` and `B` both take only key `t`, a record holding `A` and a record holding `B` have identical rows yet differ (a transaction for `A` is `duplicate` on the first and `accepted` on the second).

**UNI-2.** Final sentence updated to: "For each set of records with equal values on every entry key, there exists a valid Section 9.1 record whose slots are the union of their slots; delivering every slot of one record to another in any order yields `accepted` or `duplicate` at every step." Unchanged otherwise.

*Basis of `UNI-1`:* proved in [theory/compact_record_proofs.md](theory/compact_record_proofs.md), Sections 2–3, refuting the initial row-only phrasing (`NameOnly`); empirically verified across 2,779 records in three message orders (`experiments/compact_record/draft_checks.py`).

## Appendix A Updates

In Appendix A.3, the row "The state of an enactment" notes that each value is stored once under its parameter and home keys alongside sent/received message names, contrasting with LoST III-C (which maintains one relation per message schema and does not store the protocol relation directly).

The source annotations for `REC-13` `[LoST III-A]` and `REC-14` `[LoST III-E, Algorithm 1, lines 5–6]` are retired with those rules; their semantics persist in `OUT-10`, `OUT-5`, and `RCV-5`.

## Tradeoffs

1. **Loss of arrival order:** The record no longer preserves message arrival sequence. Acceptance rules never depended on arrival order (`UNI-1`), and the two ordering rules (`ORD-3`, `ORD-5`) switch to canonical cell/name order. Callers requiring an arrival log store sent/received messages separately.
2. **Protocol required for inspection:** Reading the complete payload of a message such as `Answer` at round `r-0` requires the protocol definition to identify its parameters.
3. **Protocol-aware next-record function:** Section 9.5 can no longer append blindly to a list; it requires the protocol to route values into cells.
4. **Departure from LoST's table layout:** LoST stores one tuple per message schema rather than a normalized cell map (documented in Appendix A).

## Validation Runs

Standalone implementation of the draft rules in `experiments/compact_record/draft_checks.py` (output in `experiments/compact_record/results.txt`), tested across 2,779 records:

| Record Source | Count |
|---|---|
| Valid records from the engine test vectors | 19 |
| Recorded returns-desk runs | 3 |
| Engine-generated negotiations (2, 10, and 100 rounds) | 3 |
| Per-agent walk records from `tests/verdict/test_peer_verdict.py` (51 protocols) plus 6 non-tree key protocols from `tests/wire/vectors/rounds.json` | 2,754 |

Checks performed on all 2,779 records:
1. Converting each record to cell form satisfies `REC-1`–`REC-4` and `REC-15`–`REC-22`, and reconstructing slots reproduces the original slot rows identically.
2. The reference engine produces identical `done` and `enabled` outputs on the original and reconstructed slot lists.
3. Replaying accepted messages into the cell builder in original, reversed, and random orders produces identical cell records.

Additional validation:
- 15 invalid records targeting `REC-1` and `REC-15`–`REC-22` individually, each refused with the exact violated rule.
- Three post-review regression cases: distinct cells for `JSON` keys `true` vs. `1`; `REC-20`/`REC-21` refusal for a message at `true` with value at `1`; distinct records for equal rows under different message names (`NameOnly`).
- Independent verification scripts (`experiments/compact_record/proof_reader/check.py` and `rule_witnesses.py`): 86 hand-authored valid cell records (12 unreachable by any run), 642 transactions, 716 received messages across two slot orderings, 340 next-record transitions, and 8 rule-independence witnesses isolating `REC-15` through `REC-22`.

## Design Decisions

| Decision | Alternatives Considered | Rationale |
|---|---|---|
| Store non-external entry keys once in `entry` | Repeat in every cell, or place inside the root cell's `values` | Every record has one value per entry key (`REC-11`), and keys are distinct from non-key values. |
| Keep external entry keys in `seed` only | Duplicate under `entry` | Single source of truth per value. |
| Flat list of `{keys, values, messages}` cells | Nested tree of cells following key hierarchy | Protocol key shapes need not form a tree (a message can carry incomparable keys); a flat list handles all key shapes uniformly. |
| Order by key count first, then canonical JSON of `keys` | Canonical JSON alone | Canonical JSON alone places `{}` after non-empty key objects; key-count ordering keeps the root cell first. |
| Refuse empty cells (`REC-19`) | Allow empty cells | Guarantees canonical uniqueness (`UNI-1`) for equal message sets. |
| Refuse unreferenced values (`REC-21`) | Allow and ignore | Fail loud; prevents `ENG-2` from encountering stray pre-existing values. |
| Keep the term "slot" for a `(cell, message)` pair | Coin a new term | Preserves the wording of Sections 9.3–9.10 with minimal churn. |
| Allocate new IDs `REC-15`–`REC-22` instead of reusing retired IDs | Renumber `REC-5`–`REC-8`, `REC-11`–`REC-14` | Prevents rule IDs from changing meaning across specification versions. |
| Keep field and message names as text | Integer indices | Preserves human readability; compression handles repeated identifiers when needed. |

## Implementation Checklist (Completed 2026-12-01)

1. Update Section 9.1 and affected rules in Sections 9.3–9.10, 10.4, and Appendix A of [specification.md](specification.md).
2. Update engine record parsing (`REC-1`–`REC-4`, `REC-15`–`REC-22`) and `ENG-2` using Section 6 equality (via canonical JSON) for cell lookups; leave decision logic unchanged.
3. Migrate the 85 existing engine vectors (expanded to 96), returns-desk run fixtures, and hand-authored record tests.
4. Update the driver and reference verifier wherever records are constructed.
