# Sections 8.3 and 8.4 for the Peer Model (Design Draft)

**Status:** Superseded design draft from 2026-12-01. Sections 8.3 and 8.4 were integrated into [specification.md](specification.md) on 2026-12-01 when the reference verifier moved to the peer model. Treat [specification.md](specification.md) as the authoritative source for current rules and verifier behavior. This document is preserved for its transition summary and design rationale; statements below noting that peer-model verification is "not built" reflect the state prior to that integration.

**Formal basis:** The terms in Section 8.3 are definitions. The properties and notes rest on three formal proof reviews: the 11th ([theory/peer_records_proofs.md](theory/peer_records_proofs.md)), 12th ([theory/enactment_key_proofs.md](theory/enactment_key_proofs.md)), and 13th ([theory/peer_completion_proofs.md](theory/peer_completion_proofs.md), answering [theory/peer-completion-proof-question.md](theory/peer-completion-proof-question.md)).

**Revision after the 13th proof review (2026-12-01):** Corrected the definition of *peer state* so that its enactment value must match the seed on every external key (`SeedMismatch`, below), rather than allowing the seed and enactment value to vary independently. Three previously conjectured completion properties were upgraded to proved, and the `CrossStuck` comparison cell moved from empirical to proved.

**Primary references consulted:**
- LoST paper, Section III (introduction and Section III-G), consulted via the upstream platform's notes.
- Munindar P. Singh, "Semantics and Verification of Information-Based Protocols" (AAMAS 2012), Definitions 14 and 15, consulted via the upstream platform's reading notes (`singh2012_notes.md`).
- First proof review, Section 2 ([theory/forked_line_proofs.md](theory/forked_line_proofs.md)), comparing single-record completion with LoST liveness.

Sections 8.1 and 8.2 remain unchanged from [specification.md](specification.md).

## Summary of Changes from the Single-Record Model

| Section / Item | Status | Summary |
|---|---|---|
| 8.1 Verdict format (`VER-1`–`VER-5`) | Unchanged | — |
| 8.2 Loader behavior (`VER-6`) | Unchanged | — |
| 8.3 Terms `first record`, `next record` | Unchanged | — |
| 8.3 `reached from`, `reached record` | Changed | Replaced by *peer state*: one record per agent plus the set of sent messages. |
| 8.3 `safe` | Changed | No second production is reached (previously: no `conflict` outcome on any reached record). |
| 8.3 `completes` | Changed | From every reached peer state, a peer state is reachable whose sent messages form a `done` record (previously stated over a single record). |
| 8.4 `SAF-1` (mutual visibility) | Removed | Unsound when messages can be delayed. |
| 8.4 Property of safe protocols | Changed | Replaced by `UNI-2` from [section-9-for-peers.md](section-9-for-peers.md): peer records admit a valid union. |
| 8.4 Checks `mutual visibility`, `exposed pairs` | Removed | Sound only under the single-record model. |
| 8.4 Check `transfer` | Retained | Sole safety check in the reference verifier. |
| 8.4 Six single-record completion strategies | Removed | Valid only for single-record execution. |
| 8.4 Peer-model completion verdict | Deferred at draft time | Restored from the LoST history search (present until 2026-11-30) when the verifier moved to the peer model. |

## 8.3 What a Verdict Claims

The following terms are definitions rather than rules. Each applies to a single protocol and the engine functions defined in Section 9.

| Term | Definition | Source |
|---|---|---|
| first record | A record with no slots. | ours |
| next record | Given a record and a transaction or sent message whose outcome is `accepted`, the record returned by `ENG-2`. | ours |
| enactment value | One value for each entry key of the protocol. Because every message carries every entry key (`MSG-9`), every transaction and sent message has an enactment value. | ours |
| peer state | For a given seed and an enactment value matching that seed on every external key: one record per role (representing that role's agent) and a set of sent messages. | ours |
| start | The peer state in which every role holds the first record for the seed and the set of sent messages is empty. | ours |
| send | A transition from one peer state to the next. A role's agent evaluates a transaction (with the state's enactment value and that role as sender) against its own record. If the outcome is `accepted`, the agent updates its record to the next record and the accepted outcome, as a sent message (Section 9.9), is added to the sent set. | LoST III-A, III-E |
| deliver | A transition from one peer state to the next. The receiver's agent evaluates a sent message from the sent set against its own record. If the outcome is `accepted`, the agent updates its record to the next record. A sent message may be delivered at any time after being sent, in any order, multiple times, or never. | LoST III-B, III-D |
| reached from | A peer state *B* is reached from *A* if *B* is *A*, or if a `send` or `deliver` step produces *B* from a peer state reached from *A*. | ours |
| reached peer state | A peer state reached from a `start` state. | ours |
| second production | Two distinct sent messages in the same peer state that both bind a parameter `out`: for a non-key, with equal values on every key of its home; for a key, with equal values on that key and on every key shared by both messages. | LoST III (intro) |
| safe | A protocol is safe if no reached peer state contains a second production. | LoST III; Singh 2012, Definition 14 |
| record of the enactment | For a peer state, the record holding the seed and, as its slots, every sent message in the sent set once. | ours |
| completes | A safe protocol completes if, from every reached peer state, a peer state is reachable whose record of the enactment satisfies `DON-1` (`true`). | Singh 2012, Definition 15 |

Verdict field meanings:

| Member | Value | Claim |
|---|---|---|
| `safe.shown` | `true` | The protocol is safe. |
| `safe.shown` | `false` | No claim. The verifier neither proved nor disproved safety. |
| `completes.verdict` | `proved` | The protocol is safe and completes. |
| `completes.verdict` | `refuted` | The protocol is safe and does not complete. |
| `completes.verdict` | `not established` | No claim. |

### Notes on Section 8.3

- **Responsibility:** Each claim belongs to the verifier named in the verdict. The specification imposes no conformance rules on verifiers (Section 3.2); callers decide which verifiers to trust.
- **Universal quantification:** These definitions quantify over all seeds, enactment values, and transactions—and thus over all values of all types. A verifier cannot enumerate every value directly.
- **External-key alignment:** A peer state's enactment value must match the seed on every external key. Any message carrying a different value for an external key is refused against records holding that seed (`OUT-7`); allowing mismatched enactment values would block all sends and reduce completion to whether the empty record is done. For example, with external key `t`, required `g`, and `a -> b.Finish { in t; out g; }`, a seed with `t = T` and an enactment value `t = J` can never send `Finish`, whereas `t = T` completes. The initial draft omitted this constraint. *Basis:* proved in [theory/peer_completion_proofs.md](theory/peer_completion_proofs.md), Section 2 (`SeedMismatch`); verified by `experiments/peer_completion/check.py`.
- **Enactment isolation:** Definitions are stated for a single enactment. Because each agent stores one record per enactment, a message of one enactment cannot affect outcomes in another, and two messages from distinct enactments can never form a second production. Single-enactment safety and completion therefore lift to arbitrary numbers of concurrent enactments. *Basis:* proved in [theory/enactment_key_proofs.md](theory/enactment_key_proofs.md), Sections 3–4.
- **Shared-record deployments:** Although a peer state gives each role its own record, a caller may store messages for several roles in a single record (Section 9). For a safe protocol, this corresponds to immediate delivery of messages exchanged among those roles, so every run of a shared-record deployment is already a run under these definitions. *Basis:* proved in [theory/enactment_key_proofs.md](theory/enactment_key_proofs.md), Section 6(b).
- **Value-independent safety:** Safety governs sent messages, not whether duplicate outputs happen to carry different values. Two messages binding the same parameter `out` under the same keys constitute a second production even if both bind identical values, matching LoST's requirement that at most one message binds a given `out` parameter per enactment (LoST III, intro).
- **Safety implies `UNI-2`:** In a safe protocol, no delivery produces `conflict` and the agents' records admit a valid union (`UNI-2`). Consequently, the record of the enactment satisfies Section 9.1 and `DON-1` is well-defined on it. *Basis:* proved in [theory/peer_records_proofs.md](theory/peer_records_proofs.md), Sections 5(a) and 6, and [theory/enactment_key_proofs.md](theory/enactment_key_proofs.md), Section 4.
- **Runtime `conflict` cannot substitute for verification:** A protocol can reach a second production without any agent's engine ever returning `conflict`—for instance, if the two conflicting messages go to different receivers (`a` sends `p` to `c`, `b` sends `p` to `d` under the same key), or if both bind equal values. *Basis:* proved in [theory/peer_records_proofs.md](theory/peer_records_proofs.md), Section 5(b) (`SplitReceivers`); verified by `experiments/peer_records/draft_checks.py`.
- **Engine independence:** Engines do not inspect verdicts; `OUT-10` and `RCV-5` apply uniformly to all protocols.
- **Safety precondition for `completes`:** Completion is defined only for safe protocols. In an unsafe protocol, sent messages may assign two different values to one parameter, violating `REC-13` so that the enactment has no valid combined record on which to evaluate `DON-1`.
- **Completion depends only on sent messages:** Whether an enactment is done depends solely on the set of sent messages, not on which messages have been delivered, because every sent message is already in its sender's record. *Basis:* proved in [theory/peer_records_proofs.md](theory/peer_records_proofs.md), Section 6(c), and [theory/peer_completion_proofs.md](theory/peer_completion_proofs.md), Section 1.
- **Non-monotonicity of `done`:** Sending a message can toggle `done` in either direction—finishing an open round makes an enactment done, whereas starting a new round makes it not done until that round's required parameters are bound. *Basis:* proved in [theory/peer_completion_proofs.md](theory/peer_completion_proofs.md), Section 1(d) (`UnseenRound`); verified by `experiments/peer_completion/check.py` (32 transitions from done to not-done).
- **Local vs. global `done`:** No agent is required to know when an enactment is done (LoST III-G). Section 9.7 evaluates `done` on whatever record it is given: a single agent's record may return `false` when the enactment is globally done, or `true` when another agent has opened an unseen round. *Basis:* proved in [theory/peer_records_proofs.md](theory/peer_records_proofs.md), Section 6(d) (`Purchase`, `UnseenRound`). A party that must determine global completion collects the agents' sent messages; their union is guaranteed to be a valid record by `UNI-2`.
- **Loader policy:** Safe protocols need not complete; loaders accept safe protocols regardless of their completion verdict (Section 8.2).
- **Reachability, not forced progress:** `completes` asserts that a done state remains reachable, not that agents will necessarily reach it. Agents choose which enabled messages to send, and message transport is outside the specification (Section 2).
- **Template sufficiency:** Every transaction accepted by an agent's engine matches exactly one message template for its sender (Section 9.6). Therefore, if a protocol completes, a done state is reachable using only transactions constructed from templates. *Basis:* proved in [theory/peer_records_proofs.md](theory/peer_records_proofs.md), Section 8, and [theory/enactment_key_proofs.md](theory/enactment_key_proofs.md), Section 6(a).
- **Equivalence to LoST liveness:** For a safe protocol, `completes` coincides with Singh's liveness (Singh 2012, Definition 15) over LoST histories for a single enactment: state-changing transitions and `done` match one-for-one. This equivalence requires only safety (not the stronger `transfer` verdict) and quantifies over all concrete LoST runs. Truncated searches, immediate-delivery searches, or searches that halt on reported conflicts do not decide it. *Basis:* proved in [theory/peer_completion_proofs.md](theory/peer_completion_proofs.md), Sections 1–2; empirically checked by `experiments/peer_completion/check.py` across 11 protocols and 1,133 states against `history.py` (`is_done`).

### Comparison with the Single-Record Model

The single-record semantics of the earlier Section 8.3 correspond to peer-model runs in which every message is delivered at the moment it is sent.

| Relationship | Result | Basis |
|---|---|---|
| Safe under `transfer` ⇒ safe on one record | Every protocol proved safe by `transfer` is safe on a single record. | Proof: [theory/safe_and_completes_proofs.md](theory/safe_and_completes_proofs.md), Sections 5–6. |
| Safe on one record ⇏ safe for peers | Fails (`Order`, `EitherOpens`): buyer cancels and seller ships concurrently before receiving each other's messages. | Empirical: `experiments/peer_completion/walk.py` (2 of 62 protocols); the single-record verifier proved both safe via `mutual visibility` and `exposed pairs`. |
| Completes for peers ⇏ completes on one record | Fails (`RetryCross`): its final message requires two messages that cross in flight. | Proof: [theory/peer_completion_proofs.md](theory/peer_completion_proofs.md), Section 3(c); [theory/forked_line_proofs.md](theory/forked_line_proofs.md), Section 2. |
| Completes on one record ⇏ completes for peers | Fails (`CrossStuck`, below; also with singleton domains, `CrossStuckFinite`). | Proof: [theory/peer_completion_proofs.md](theory/peer_completion_proofs.md), Section 4(b). Verified over all 31 peer states in the walk, `check.py`, and the single-record verifier (`proved`). |
| Sufficient condition for agreement | For a safe protocol, both completion definitions agree if for every message *m* and every message *n* received by *m*'s sender, *n* contains no parameter adorned `out` or `nil` in *m*. Sufficient, not necessary. | Proof: [theory/peer_completion_proofs.md](theory/peer_completion_proofs.md), Section 4. Verified on all 18 closed safe protocols satisfying the condition in the walk. |
| Finitely many messages per enactment | Peer-model completion implies single-record completion; the converse fails (`CrossStuckFinite`). | Proof: [theory/peer_completion_proofs.md](theory/peer_completion_proofs.md), Section 4(c). |

Example (`CrossStuck`), with `x` and `y` nilable and `g` required:

```text
a -> b.Open { out id; }
a -> b.A    { in id; nil y; out x; }
b -> a.B    { in id; nil x; out y; }
a -> b.G    { in id; in x; nil y; out g; }
a -> b.G2   { in id; in y; nil x; out g; }
```

On a single record, only one of `A` or `B` can occur because the other role observes it immediately; `a` then sends `G` or `G2` and the enactment finishes. Under the peer model, `a` can send `A` and `b` can send `B` concurrently. Once `B` arrives, `a` knows both `x` and `y` and can send neither `G` nor `G2`, leaving the enactment stuck. Adding a third closing message `G3` taking both `in x` and `in y` fixes the protocol (`CrossMended`).

## 8.4 Property of Safe Protocols

The defining property of safe protocols is `UNI-2` (Section 9)—a mathematical property (Section 1.5), not an operational rule.

`SAF-1` (mutual visibility) is removed. It stated that a protocol is safe if every pair of messages producing the same parameter shares a sender or exchanges messages directly. That holds only under immediate delivery, not under asynchronous peer delivery.

Example (`Order`):

```text
buyer -> seller.Place  { out id; out item; }
buyer -> seller.Cancel { in id; in item; out outcome; }
seller -> buyer.Ship   { in id; in item; out outcome; }
```

Although `Cancel` and `Ship` are mutually visible, the buyer can send `Cancel` and the seller can send `Ship` before either receives the other's message, causing a second production of `outcome`. In `experiments/peer_completion/walk.py`, 4 of 13 peer states (with singleton parameter domains) contain a second production, and the LoST history search reports the protocol unsafe.

Note: Sharing the same sender remains sufficient for a specific pair of producers (an agent always sees its own sends), but no standalone property is defined for it because the reference verifier does not use it independently.

### Reference Verifier (`charter-reference/0.1`)

Under the peer model, the reference verifier records a single check name in `safe.by`:

| Check Name | Method | Basis |
|---|---|---|
| `transfer` | Single-enactment search over per-role asynchronous histories (LoST III-A) finds no second production and no duplicate key minting across roles. | Proof: [theory/peer_records_proofs.md](theory/peer_records_proofs.md), Section 5(a); [theory/enactment_key_proofs.md](theory/enactment_key_proofs.md), Section 5(a) (lifts to arbitrary numbers of enactments). |

- **Sufficient, not necessary:** The search can report a conflict on a protocol that never reaches a second production (`PartialPickW` in [theory/enactment_key_proofs.md](theory/enactment_key_proofs.md), Section 5(b)). In that case `safe.shown` is `false` (no claim).
- **Budget limit:** Each search explores at most `budget` states; exhausting the budget proves nothing.
- **Completion at draft time:** The six single-record completion strategies (`one level`, `one round`, `rounds`, `round messages`, `chosen round`, `every value`) were removed. LoST-history liveness (present at `d3a0d5e`, removed in `62e4247`) matches peer-model `completes` by Section 2 of [theory/peer_completion_proofs.md](theory/peer_completion_proofs.md) and was subsequently restored into the verifier after checking its upstream proof assumptions.

### Empirical Walk of Peer States

Script: `experiments/peer_completion/walk.py` (output in `experiments/peer_completion/walk.txt`), run across 62 protocols satisfying `MSG-9` from the experiment charters and `tests/wire/protocols/`, using two values per non-entry key and one value per other parameter against a standalone reading of the Section 9 draft rules:
- 61 walks closed; 1 hit the 12,000-state cap.
- Of the 46 protocols proved safe by the LoST history search: 26 completed in the walk, 19 had a stuck state, and 1 did not close.
- For 2 of the 46 (`CrossStuck`, `CrossStuckFinite`), peer-model completion differed from immediate-delivery completion.
- Because a walk with two key values can exhaust round keys prematurely, the output flags protocols where key exhaustion may have caused an artificial stuck state.

## Design Decisions in This Draft

1. **Drafted beside the specification:** Kept separate until the reference verifier and its vectors matched the peer-model rules.
2. **Safety defined as no second production (not no runtime `conflict`):** Required for `UNI-2`, aligned with LoST, and matched by the verifier's search. Defining safety as "no `conflict`" is strictly weaker and allows peer records with no valid union (`SplitReceivers`).
3. **Equal-value duplicate productions still count as unsafe:** Although two equal values do not break record union, LoST and the verifier treat any second production as unsafe; excluding equal-value duplicates would create a property no verifier check decides.
4. **`completes` defined only for safe protocols:** Ensures `DON-1` always evaluates on a valid enactment record. Consequently, `proved` and `refuted` both imply safety.
5. **`done` evaluated on the sent-message set:** Follows LoST III-G, where global completion does not depend on local agent awareness or delivery progress.
6. **Single-enactment definitions:** Justified by the 12th proof review, which proves isolation across enactments under `MSG-9`.
7. **Complete removal of `SAF-1`:** The same-sender special case is omitted because no verifier check relies on it in isolation.
8. **Explicit status of Section 8.4:** Drafted to describe the target peer-model verifier while noting that the live verifier still used single-record checks until implementation caught up.
9. **External-key alignment in peer states:** Chosen over the alternative suggested in the 13th proof review (allowing arbitrary enactment values while requiring empty records to be done on mismatches), because callers never route messages from one seed to a record initialized with another.
