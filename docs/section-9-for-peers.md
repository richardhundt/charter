# Section 9 for the Peer Model (Design Draft)

**Status:** Superseded design draft from 2026-12-01. The rules below were integrated into [specification.md](specification.md) on 2026-12-01 along with the peer-model engine and `MSG-9` in Section 5.5. Later the same day, Section 9.1's slot-list format was superseded by the cell-based record format documented in [record-as-cells.md](record-as-cells.md). Treat [specification.md](specification.md) as the authoritative reference for current rules. This document is preserved for its design rationale, rule-change summary, and the analysis behind `MSG-9`. The earlier single-record version of Section 9 is archived at commit `afc2d70`.

**Formal basis:** The rules and properties below were evaluated by two formal proof reviews:
- **11th proof review** ([theory/peer_records_proofs.md](theory/peer_records_proofs.md), answering [theory/peer-records-proof-question.md](theory/peer-records-proof-question.md)), with counterexamples checked against a standalone implementation of the draft rules in `experiments/peer_records/draft_checks.py` (see [founding.md](founding.md)).
- **12th proof review** ([theory/enactment_key_proofs.md](theory/enactment_key_proofs.md), answering [theory/enactment-key-proof-question.md](theory/enactment-key-proof-question.md)), evaluating `MSG-9`, with verification scripts in `experiments/enactment_key/`.

**Revisions after the 11th proof review (2026-12-01):** Corrected two overstatements in the initial draft without changing any operational rule:
1. `UNI-2` requires the merged records to agree on every entry key (`ForkEntry`).
2. A shared record holding multiple agents' messages does not behave identically to separate per-agent records; it models immediate delivery among those agents (`EarlyKnowledge`, `OnlyOpen`).

**Primary references consulted:**
- LoST paper, Sections III-A through III-G (via the upstream platform's notes).
- BSPL paper, Section 2 ("Uniqueness"), rules L₁ and L₃ (Section 3), and listings in Sections 3.4.4 and 3.6.2 (via the upstream platform's notes).
- `src/charter/verifier/history.py`, implementing LoST per-role history semantics for the safety search.

Rules from Section 9 not listed below remain unchanged from [specification.md](specification.md).

## Peer Model Overview

1. Each participating agent maintains a record of an enactment: the seed, the messages it sent, and the messages it received.
2. An agent sends a message when its engine returns `accepted` for a transaction against its own record; the accepted outcome forms the sent message transmitted to the receiver.
3. The receiver submits that sent message to its engine against its own record. Messages may arrive late, out of order, or multiple times.
4. No central component holds the full enactment, and no ordering between agents is required.
5. A caller may store messages for multiple agents in a single record; in that deployment, messages between those agents are received immediately upon sending, and all share one entry-key binding. Separate records per agent are required to allow asynchronous delivery between them.
6. Every message carries every entry key of the protocol (`MSG-9`), allowing callers to route any message to the corresponding enactment record.

## Rule-by-Rule Change Summary

| Rule / Section | Change | Summary |
|---|---|---|
| `MSG-9` (Section 5.5) | Added | Every message must include every entry key of the protocol. |
| `REC-1`–`REC-4`, `REC-6`–`REC-9`, `REC-11` | Unchanged | — |
| `REC-5` | Changed | Slots have four members (`in` added). |
| `REC-12` | Added | Structure of a slot's `in` member. |
| `REC-13` | Added | At most one value per parameter under its home keys. |
| `REC-14` | Added | No duplicate equal slots in a record. |
| `REC-10` | Changed | Engine also refuses records violating `REC-12`–`REC-14`. |
| `TRN-1`–`TRN-6` | Unchanged | — |
| Section 9.3 terms | Changed | A slot's row is the slot itself; input values are drawn from what the sender has seen. |
| `OUT-1`–`OUT-3`, `OUT-6`, `OUT-9` | Changed | Wording retained; `conflict` now denotes a second distinct value. |
| `OUT-4`, `OUT-5`, `OUT-7`, `OUT-8` | Unchanged | — |
| `OUT-10` | Changed | Collision requires a distinct second value under the parameter's home keys. |
| `OUT-11` | Removed | Depended on inspecting slots unseen by the sender. |
| `OUT-12` | Added | Refuses a received message whose external parameter differs from the seed. |
| `RCV-1`–`RCV-6` | Added | Engine function for receiving a sent message. |
| `ENG-1` | Unchanged | — |
| `ENG-2` | Changed | Appended slot includes `in`. |
| `TPL-1`, `TPL-2` | Unchanged | — |
| `TPL-3` | Changed | Old clause 2 removed; a minted entry key is evaluated against the record's existing value. |
| `DON-1` | Unchanged | Notes updated to clarify that `done` applies to the given record only. |
| `ORD-1`, `ORD-3`, `ORD-5` | Unchanged | — |
| `ORD-2`, `ORD-4` | Changed | Problem ordering for sent messages; arrival order of slots. |
| `UNI-1`, `UNI-2` | Added | Properties (not rules) governing order independence and record union. |

## 5.5 Messages: New Rule (`MSG-9`)

**MSG-9.** Each message MUST have each entry key of the protocol among its parameters. `[departs: BSPL L₃, which requires only one or more keys of the declaration]`

A loader refuses any protocol violating `MSG-9` (`PRO-1`).

Example satisfying `MSG-9` (from BSPL Section 3.4.4, written in charter syntax; `policy` is the sole entry key because `claim` is minted by a message with a key input):

```text
vendor -> subscriber.Create  { out policy; out details; }
subscriber -> vendor.Request { in policy; out claim; }
vendor -> subscriber.Answer  { in policy; in claim; out response; }
```

Example violating `MSG-9` (`id` is the entry key, omitted by `Note`):

```text
a -> b.Open  { out id; }
a -> b.Start { in id; out r; }
b -> a.Note  { in r; out v; }
```

### Notes on `MSG-9`

- **Enactment routing:** Entry-key values identify the enactment to which a message belongs. Callers route each transaction or sent message to the matching enactment record (or to an empty record); the engine does not perform routing and refuses messages sent to the wrong enactment (`OUT-7`).
- **Union precondition:** Every non-empty record fixes a value for every entry key because every slot carries all entry keys (`REC-5`). Two records with equal seeds and equal entry-key values belong to the same enactment, which is the domain of `UNI-2`.
- **Relation to BSPL:** BSPL L₃ requires each message to carry at least one declared key, and LoST III-C defines a message's key as whichever declared keys it carries. `MSG-9` is strictly stronger and therefore rejects some valid BSPL protocols, while preserving the semantics of all accepted protocols. In BSPL Section 2 ("Uniqueness"), an enactment is one binding of all keys; here an enactment is one binding of the entry keys, and lower keys distinguish rounds within it (`REC-11`). The listings in BSPL Sections 3.4.4 and 3.6.2 and LoST Listing 1 all satisfy `MSG-9`.
- **Expressiveness cost:** Two protocol patterns are disallowed:
  1. Messages carrying only a round key without the enactment's entry key (`Note`, `MissingAbove`, `PairPartial`). Adding the entry key as `in` preserves the protocol's behavior.
  2. Multi-origin enactments where two agents mint independent entry keys (`OpenX` minting `x`, `OpenY` minting `y`) later joined by a third message (`TwoEntries`, `EntryGrid`, `ForkEntry`). Under per-agent records, nothing coordinates two independent agents to pick matching key pairs. Consolidating into a single opening message resolves the issue.
  - Across the 356 test protocols, 4 violate `MSG-9` (`MissingAbove`, `PairPartial`, `TwoEntries`, `EntryGrid`), all of which were safe only under the single-record model. Among the 20 protocols of the 11th proof review, 4 violate `MSG-9` (`ForkEntry`, `PartialPick`, `HeldEntryStamp`, `Again`).
- **Proof basis for enactment properties:** Proved in [theory/enactment_key_proofs.md](theory/enactment_key_proofs.md), Sections 1 and 4; empirically checked via bounded per-enactment walks in `experiments/peer_records/way1_checks.py` (`way1_checks.txt`) and `experiments/enactment_key/check.py`.
- **Opening messages:** In a protocol with external keys, those keys are the entry keys, every message takes them `in`, and the seed supplies them. Without external keys, every accepted message either takes all entry keys `in`, or takes no key `in` and mints all entry keys; the first message sent in an enactment is always of the second kind. A message that takes a key `in` while minting an entry key can never be accepted. *Basis:* proved in [theory/enactment_key_proofs.md](theory/enactment_key_proofs.md), Section 2; checked in `way1_checks.py` (`Ping` in `PingPongChain`, `Half` in `TwoEntryKeys`).
- **Receiver record initialization:** A receiver's record need not start with the opening message. If `Open` mints `id` and `Use` takes `in id`, and `Use` arrives before `Open`, the receiver's record starts with `Use` (`FirstReceipt`). Because every message carries all entry keys, the enactment identifier is fixed from the first slot regardless of arrival order.
- **Cross-enactment isolation:** For any message whose external keys match the seed, evaluating it against the single-enactment record yields the exact same outcome, reasons, collisions, and `in` values as evaluating it against a combined record of all enactments with `OUT-7` disabled. Thus `MSG-9` with per-enactment records neither adds nor removes runs. *Basis:* proved in [theory/enactment_key_proofs.md](theory/enactment_key_proofs.md), Section 3; verified by `way1_checks.py` and `experiments/enactment_key/menus_corpus.py` (33 protocols, 12,845 transactions, and 3,892 received messages compared with zero discrepancies).
- **Empty-record routing:** For a protocol without external keys, an empty record has no entry-key bindings yet and will accept the first message of any enactment ([theory/enactment_key_proofs.md](theory/enactment_key_proofs.md), Section 1(c)).
- **Templates and empty records:** Templates are computed per record (`TPL-3`). For a protocol without external keys, querying an empty record yields the templates that start a new enactment. For a protocol with external keys, the seed fixes the single enactment, so once its record is non-empty a caller must not union in templates from an empty record—doing so offers messages the non-empty record will refuse (`ExternalLimit`, [theory/enactment_key_proofs.md](theory/enactment_key_proofs.md), Section 3).

## 9.1 The Record

A record holds what one caller knows of one enactment and is represented as a JSON object.

**REC-5.** A slot MUST have exactly four members: `message`, `keys`, `in`, and `out`. `[ours]`

**REC-12.** The member `in` of a slot MUST be an object with one member for each non-key input parameter of the message (keyed by parameter name) and no other members. `[LoST III-C]`

**REC-13.** A record MUST store at most one value for each parameter under the keys of its home. For a non-external non-key parameter: if two rows both contain a value for the parameter and agree on every key of its home, those two values MUST be equal. For an external non-key parameter: every row containing it MUST have the value from the seed. `[LoST III-A]`

**REC-14.** Two slots of a record MUST NOT be equal. Two slots are equal if they have the same `message` and equal values under `keys`, `in`, and `out` (Section 6). `[LoST III-E, Algorithm 1, lines 5–6]`

**REC-10.** If a record violates any of `REC-1`–`REC-8` or `REC-11`–`REC-14`, an engine MUST refuse the record and MUST NOT return an outcome, a next record, or message templates. `[ours]`

Example record for the receiver of `Quote` (input `item`, output `price`):

```json
{"protocol": "sha256:5f0c…",
 "seed": {},
 "slots": [{"message": "Quote", "keys": {"id": "R-1"}, "in": {"item": "fig"}, "out": {"price": "5"}}]}
```

Notes:
- Because a slot carries every value of its message, an agent that receives `Quote` without having seen the message that produced `item` still has `item`'s value in the slot.
- A record does not identify which agent owns it or which role that agent plays; it may store one agent's messages or several.
- No engine produces a record violating `REC-13` or `REC-14` (`OUT-5`, `OUT-10`, `RCV-5`), though a caller can construct one manually (for example, by concatenating slots from incompatible records).
- The previous note stating that slots omit non-key inputs is removed; all other Section 9.1 notes remain.

## 9.3 What a Role Knows

Two terms change; all others remain as in [specification.md](specification.md).

| Term | Definition | Source |
|---|---|---|
| row of a slot | The combined members of `keys`, `in`, and `out` of the slot. | LoST III-C |
| value that a role has seen for a parameter at keys | For a non-key parameter *p*, a role, and a key binding *K*: if *p* is external, its value in the seed; otherwise, if *K* binds every key of *p*'s home, the value of *p* in any row the role has seen that contains *p* and matches *K* on *p*'s home; otherwise none. | LoST III-A |

The term "value of a parameter at keys" is removed. In the definition of *candidate*, each non-key input takes the value the sender has seen for it at the candidate's keys.

Notes:
- A role can have seen at most one value for a parameter at a given home binding (`REC-13`).
- A single agent's record corresponds directly to its local history of sent and received messages in LoST III-A.
- If a record stores messages for multiple agents, any role listed as receiver of a slot sees that slot immediately upon insertion. This models immediate delivery between those agents rather than independent per-agent records: a role may become enabled earlier than with its own record, and a transaction may be refused on an entry-key value the role has not yet seen. *Basis:* 11th proof review, Section 7 (`EarlyKnowledge`, `OnlyOpen`, and `ForkEntry` with two roles sharing a record); checked in `experiments/peer_records/draft_checks.py`.

## 9.4 The Outcome

The transaction function takes a record and a transaction; the receive function (Section 9.9) takes a record and a sent message. Both return an outcome.

**OUT-1.** An outcome MUST have the member `outcome` set to one of the five values below, together with the exact additional members listed for that value and no others. `[ours]`

| `outcome` | Meaning | Additional Members |
|---|---|---|
| `accepted` | The message may be added to the record. | `message`, `keys`, `in`, `out` |
| `duplicate` | The record already contains an equal slot. | none |
| `refused` | The sender cannot send the message now, or the message does not belong to this record. | `reasons` |
| `malformed` | The transaction or sent message violates structural or type rules. | `problems` |
| `conflict` | The record holds a different value for a parameter of the message. | `collisions` |

**OUT-2.** The outcome of a transaction MUST be the first applicable case in order: `malformed` (`OUT-4`); `refused` for another enactment (`OUT-7`); `duplicate` (`OUT-5`); `refused` for sender knowledge (`OUT-8`); `conflict` (`OUT-10`); `accepted`. `[LoST III-E, Algorithm 3]`

**OUT-3.** In an `accepted` outcome, `message` MUST be the message name, `keys` MUST bind every key of the message, `in` MUST bind every non-key input (for a transaction, the value seen by the sender), and `out` MUST bind every non-key output. Every value MUST be in normal form (Section 6). `[ours]`

**OUT-6.** Unchanged, with the following table of reasons: `[ours]`

| `reason` | Meaning | Source |
|---|---|---|
| `unknown` | Parameter is `in`, and the sender does not know a value. | LoST III-A |
| `already known` | Parameter is `out`, and the sender already knows a value. | LoST III-A |
| `must be unknown` | Parameter is `nil`, and the sender knows a value. | LoST III-A |
| `another enactment` | Parameter is an entry key, and the record holds a different value for it. | ours |
| `another seed` | Parameter is an external non-key, and the seed holds a different value for it. | ours |

**OUT-9.** In a `conflict` outcome, `collisions` MUST be a non-empty list of collision objects, each with exactly three members: `parameter`, `message`, and `keys`. `parameter` names the conflicting parameter; `message` and `keys` identify the colliding slot. `[ours]`

**OUT-10.** A slot collides with a message on a parameter if all five conditions hold. The outcome MUST contain one collision for every colliding `(slot, parameter)` pair and no others; if at least one collision exists, the outcome MUST be `conflict`. For a transaction, the message's values are those of its candidate. `[departs: LoST III-E, Algorithm 1, lines 8–13]`

1. The parameter is neither a key nor external.
2. The message carries a value for the parameter (`in` or `out`).
3. The slot's row carries a value for the parameter.
4. The slot's row and the message agree on every key of the parameter's home.
5. Their values for the parameter are not equal.

Notes on `OUT-10`:
- LoST performs its conflict check on insertion (Algorithm 1, called at Algorithm 3 line 17) by matching stored messages on all shared keys. `OUT-10` matches on the parameter's home keys instead, catching conflicts between messages in different rounds that both carry a task-homed parameter.
- A collision requires a *different* value. A second production carrying an equal value is accepted by the engine; preventing duplicate productions is the verifier's responsibility (Section 8.3).
- Against a record containing only the sender's own messages, no transaction can yield `conflict`: any slot binding the output already makes it known, so `OUT-8` refuses the transaction earlier. *Basis:* proved in [theory/peer_records_proofs.md](theory/peer_records_proofs.md), Section 2; verified across 20 protocols in `experiments/peer_records/draft_checks.py`. This does not hold for a multi-agent record (`ThirdProducer`).
- Collisions do not embed the conflicting values.

**`OUT-11` removed:** The rule forbidding a record from minting an entry key twice, its reason `already minted`, and its associated notes are deleted.

**OUT-12.** For each external non-key parameter of a sent message whose value differs from the seed, the outcome MUST include a reason with that parameter and `another seed`. `[ours]`

Note: `OUT-12` applies only to sent messages (`RCV-5`). Transaction candidates always pull external parameters directly from the seed.

## 9.5 The Next Record

**ENG-2.** If the outcome is `accepted`, the function MUST append a single slot to `slots` containing the `message`, `keys`, `in`, and `out` members of the outcome, leaving `protocol`, `seed`, and all prior slots unchanged. `[ours]`

Note: The accepted outcome may come from either the transaction function or the receive function (Section 9.9). The earlier note stating that `in` is omitted from slots is removed.

## 9.6 Message Templates of a Role

**TPL-3.** The template list MUST contain exactly one template for each message *m* and key choice *K* satisfying all four conditions: `[LoST III-E, Algorithm 3; ours]`

1. The role is the sender of *m*.
2. *K* binds every `in` key of *m* to a value appearing for that key in a row the role has seen.
3. For every non-key `in` parameter of *m*, the role has seen a value at *K*.
4. Forming a candidate from *K*, the values from clause 3, and (for each entry key *m* mints that the record already binds) the record's value for that entry key produces no `OUT-8` reason.

Notes:
- Because a record holds at most one value per entry key (`REC-11`), any transaction minting a different value would fail `OUT-7` (`another enactment`). Clause 4 tests the sole value the engine could accept without exposing it in the template (the sender still supplies all minted keys).
- Against a single agent's record, every accepted transaction corresponds to exactly one template (matching `message`, input `keys`, and `in`). *Basis:* proved in [theory/peer_records_proofs.md](theory/peer_records_proofs.md), Section 8; checked at every accepted send in `experiments/peer_records/draft_checks.py`.
- A template may still have no acceptable transaction—for example, `PartialPick`, where a message mints two keys, the first has a singleton type, and the sender already sent that value in another message (Section 8 of the 11th proof review gives the exact criterion).

## 9.7 Whether a Record Is Done

`DON-1` and its definitions remain unchanged. New notes:
- `done` evaluates only the record supplied. On a combined record containing all messages of the enactment, it reports global completion.
- A single agent's record may omit messages between other roles, so `done` may remain `false` even when the enactment is globally complete (LoST III-G). Protocols where an agent must know completion explicitly signal it with a message.
- Conversely, a single agent's record may report `true` while another agent has opened a round the first agent has not seen.
- *Basis:* 11th proof review, Section 6(c)–(d) (`Purchase`, `UnseenRound`). For any valid record formed from slots of several agents, `DON-1` matches LoST's completion predicate over their histories, even with messages still in flight.

## 9.8 List Ordering

**ORD-2.** Unchanged for transactions. For a sent message: in stage 1, `missing` problems by name followed by `not expected` problems by name; in stage 4, key-name problems for `keys`, `in`, then `out` (each `missing` then `not expected` by name), followed by `wrong type` problems for `keys`, `in`, then `out` (each by name). `[ours]`

**ORD-4.** Slots MUST remain in the order the record received them, with each `accepted` outcome appending at the end (`ENG-2`). `[ours]`

Note: Two agents may store the same slots in different orders; acceptance and refusal decisions are independent of slot order (`UNI-1`).

## 9.9 Receiving a Message

The fifth engine function takes a record and a sent message (a JSON object) and returns an outcome.

**RCV-1.** A sent message MUST have exactly five members: `protocol`, `message`, `keys`, `in`, and `out`. `[ours]`

**RCV-2.** `protocol` MUST equal the protocol's hash, and `message` MUST name a message of the protocol. `[ours]`

**RCV-3.** `keys`, `in`, and `out` MUST be objects holding exactly the keys, non-key inputs, and non-key outputs of the message, respectively, with no extra members. `[ours]`

**RCV-4.** Every value under `keys`, `in`, and `out` MUST conform to its parameter's type (Section 6). `[ours]`

**RCV-5.** The outcome MUST be the first applicable case in order: `malformed` (violates `RCV-1`–`RCV-4`); `refused` (with all reasons from `OUT-7` and `OUT-12` and no others); `duplicate` (the record contains an equal slot, `REC-14`); `conflict` (`OUT-10`); `accepted`. `[LoST III-E, Algorithms 1 and 2]`

**RCV-6.** In an `accepted` outcome, `message`, `keys`, `in`, and `out` MUST match those of the sent message, normalized per Section 6. `[ours]`

Malformed sent-message problems follow `OUT-4`'s four stages using the five members of `RCV-1` in stage 1 and `keys`, `in`, `out` in stage 4.

Example sent message produced from an accepted `Quote`:

```json
{"protocol": "sha256:5f0c…", "message": "Quote", "keys": {"id": "R-1"}, "in": {"item": "fig"}, "out": {"price": "5"}}
```

Notes:
- A sent message carries the `message`, `keys`, `in`, and `out` fields from the sender's `accepted` outcome plus the `protocol` hash.
- Receiving checks nothing about role knowledge: messages may arrive in any order, even before the messages that produced their inputs (LoST III-D).
- The function does not validate which role is receiving; callers route each message to its receiver's record.
- Re-delivery returns `duplicate` without changing the record (LoST III-F).
- `refused` with `another enactment` indicates the message belongs to a different enactment's record.
- Transport, authentication, and integrity are outside the specification (Section 2).

## Properties (`UNI-1` and `UNI-2`)

Both are derived properties (Section 1.5), not operational rules.

**UNI-1.** Given two valid records with the same protocol, equal seeds, and the same set of slots in different orders, every engine function returns equal results up to collision order (`ORD-3`) and template/key-value order (`ORD-5`), and the resulting next records contain the same set of slots.

**UNI-2.** A *second production* consists of two sent messages both binding a parameter `out` (at equal home keys for a non-key, or at equal values of the key and all shared keys for a key). Suppose no second production is reachable, each agent maintains a record with an equal seed, each agent sends only messages accepted against its record, and sent messages may be delivered in any order, any number of times, or never. Then no received message returns `conflict` or `another seed`. Moreover, for any set of records **with equal values on every entry key**, the deduplicated union of their slots forms a valid Section 9.1 record, and replaying every slot from one record as a sent message into another in any order yields only `accepted` or `duplicate`.

- *Basis of `UNI-1`:* proved in [theory/peer_records_proofs.md](theory/peer_records_proofs.md), Section 3; verified in `experiments/peer_records/draft_checks.py` (`DeliveryOrder`, `CollisionOrder`).
- *Basis of `UNI-2`:* proved in [theory/peer_records_proofs.md](theory/peer_records_proofs.md), Sections 5(a) and 6; the entry-key equality condition is both necessary and sufficient. Checked across all walked states of 20 protocols (two values per parameter) in `draft_checks.py`.
- *Counterexample without the entry-key condition (`ForkEntry`):* Without `MSG-9`, no second production occurs across 313 peer states, yet 40 states produce agent records whose combined slot list violates `REC-11`.
- *Relation to `transfer`:* "No second production is reachable" defines `safe` in Section 8.3. The verifier's `transfer` check is sufficient for safety across any number of enactments under `MSG-9` ([theory/enactment_key_proofs.md](theory/enactment_key_proofs.md), Sections 4(c) and 5(a)), but not necessary: `PartialPick` and `PartialPickW` (which satisfies `MSG-9`) reach 9 states with no second production while the search reports unsafe (11th proof review Section 5(c); 12th proof review Section 5(b); verified in `check.py` and `own_checks.py`).

## Design Decisions in This Draft

1. **Drafted beside the specification:** Maintained separately until the reference engine and its vectors were updated.
2. **Unified record schema for single- and multi-agent records:** Keeping the same "what a role has seen" rule avoids a second record format, with the documented distinction that a multi-agent record models immediate delivery among its roles (Section 9.3).
3. **Home-key conflict comparison:** `OUT-10` retains home-key comparison rather than LoST's shared-key comparison, staying consistent with the earlier `OUT-10`.
4. **Equal-value second productions allowed at runtime:** A single agent cannot detect equal-value conflicts across unseen peers, and LoST does not flag them; keeping one rule for all records leaves duplicate-production prevention to the verifier.
5. **Full removal of `OUT-11`:** A sender-local variant ("do not mint an entry key the sender has already seen") would diverge from the LoST safety search, causing the engine to refuse sends that the verifier explores.
6. **Arrival-ordered slots (in this draft):** Retained until the cell-based sorted format in [record-as-cells.md](record-as-cells.md) replaced slot lists.
7. **`another seed` as `refused`:** Aligns external non-key mismatches with external key mismatches (`OUT-7`).
8. **Knowledge-free receive:** Matches LoST III-D; sender enabledness is enforced by the sender's engine.
9. **`MSG-9` as a protocol rule, routing left to callers:** Placed in Section 5.5 so loaders reject non-conforming protocols while engines remain pure functions over a single record (`OUT-7`).
10. **Retaining clause 4 of `TPL-3`:** Although the 12th proof review (Section 6(a)) proved that dropping minted entry-key values from `TPL-3` preserves one-template-per-accepted-transaction, omitting clause 4 generates dead templates for enactment-opening messages on already-started records. Verified across 37 protocols in `experiments/enactment_key/own_checks.py`: every extra template produced by the shorter clause has no accepted transaction.

## Enactment Separation Decision (`MSG-9`)

Under a single record for an entire enactment, `REC-11` and `OUT-7` enforced one binding per entry key globally. Under per-agent records, each agent enforces `REC-11` only locally, allowing two agents in a protocol like `ForkEntry` to bind different values for an entry key without breaking any local rule; their records then reject each other's messages as `another enactment` and have no union.

Two designs were evaluated:

| Aspect | Option 1: Protocol rule (`MSG-9`) — **Chosen** | Option 2: Unbounded multi-enactment record (plain LoST) |
|---|---|---|
| Rule | Every message carries every entry key; protocols violating this are refused. | Drop `REC-11`, `OUT-7`, and `another enactment`; one record holds all enactments of a protocol for an agent. |
| Record union | Valid for records sharing entry-key values (`UNI-2`). | Valid unconditionally on non-keys (11th proof review, Section 6). |
| Expressiveness cost | Disallows round-only messages lacking entry keys (`MissingAbove`, `PairPartial` — fixed by adding the entry key `in`) and multi-origin enactments (`TwoEntries`, `EntryGrid`, `ForkEntry` — fixed by using a single opening message). | None. |
| Operational & verification cost | One static model rule and test vector. | `done` and `enabled` span all enactments; record size grows unboundedly across unrelated enactments and must be passed to the pure engine on every call; the verifier's single-enactment search cannot reason about cross-enactment interactions unless protocols already obey Option 1 (6th proof review, Sections 5–6). |

Option 2 was rejected because passing an unbounded multi-enactment store into a stateless engine on every decision reintroduces database-scale data movement. Under Option 1, every message carries the full enactment identifier, callers route directly to per-enactment records, and records for an enactment agree on entry keys by construction. Note that while the first *sent* message fixes an enactment's entry keys, a receiver's record may begin with a later message arriving out of order (`FirstReceipt`), which still carries the full entry-key binding.

**Corpus impact (2026-12-01):** Across 356 test protocols (verdicts from 2026-11-30), all 246 protocols proved safe by `transfer` already satisfy `MSG-9`. Only 4 protocols omit an entry key from some message (`MissingAbove`, `TwoEntries`, `EntryGrid`, `PairPartial`), and all 4 belonged to the 48 protocols safe only on a single record. Three additional protocols have a message that both takes a key `in` and mints an entry key (`MintedAbove` plus two of the 48); all three include every entry key in every message and remain valid under Option 1. Of the 356 protocols, 349 have one entry key, 6 have two, and 1 has none.
