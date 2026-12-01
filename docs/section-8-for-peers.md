# Sections 8.3 and 8.4 for the peer model: a draft

**Status:** draft of 2026-12-01, by Claude, on Richard's word of that day ("Yes, write them"). **Sections 8.3 and 8.4 moved into `specification.md` on 2026-12-01, when the reference verifier followed them** (Richard: "Yes, start it"). The specification is now the place to read and to change them. Section 8.4 there says what the verifier writes; the sentences below that say "not built" were true until that day. What stays only here: the choices that Claude made. Richard has not reviewed the text.

**Where it is.** This file is beside `specification.md` and not in it, as `section-9-for-peers.md` is. The reference verifier and its vectors are for section 8 as it stands, for one record of a whole enactment. When the verifier follows this draft, the text moves into the specification.

**What it rests on.** The definitions rest on nothing: they are definitions. Each note and each property says what it rests on. Three answers of the proof reader give it: the eleventh, the twelfth and the thirteenth (`theory/peer_records_proofs.md`, `theory/enactment_key_proofs.md`, `theory/peer_completion_proofs.md`). They are proofs by hand that no machine checked. The thirteenth is the answer to the question about completion (`theory/peer-completion-proof-question.md`), 2026-12-01.

**Corrected after the thirteenth answer, 2026-12-01.** One definition was wrong and is corrected in place: a peer state was "for one seed and one enactment value", with the two chosen freely. The enactment value has the seed's value for each external key (`SeedMismatch`, below). The three statements about completion that rested on an argument of Claude's are proved, and one cell of the table that said "run" now says "proved".

**What was read.** The LoST paper, section III before III-A, and section III-G, in the platform's transcription (`docs/theory/lost_paper.md` of the platform checkout). For Definitions 14 and 15 of Singh's paper of 2012 ("Semantics and Verification of Information-Based Protocols"), the platform's notes on the paper (`docs/theory/singh2012_notes.md`), and not the paper: the paper is not in either repository. The first answer of the proof reader, section 2 (`theory/forked_line_proofs.md`), for what is known of completion with one record and with LoST.

This file gives sections 8.3 and 8.4 in full. Sections 8.1 and 8.2 stay as they are in `specification.md`.

## What changes

| Part | | In one line |
|---|---|---|
| 8.1, the form of a verdict (`VER-1` to `VER-5`) | stays | |
| 8.2, the loader (`VER-6`) | stays | |
| 8.3, the terms "first record", "next record" | stay | |
| 8.3, "reached from", "reached record" | change | A peer state takes their place: a record for each agent, and the sent messages. |
| 8.3, "safe" | changes | No second production is reached. It was: no outcome `conflict` for a reached record. |
| 8.3, "completes" | changes | From each reached peer state, a state is reached in which the sent messages make a done record. It was the same sentence about one record. |
| 8.4, `SAF-1` (mutual visibility) | goes | It is not true when a message can arrive late. |
| 8.4, the property of safe protocols | changes | It is `UNI-2` of the draft of section 9: the records of the agents have a union. |
| 8.4, the checks `mutual visibility` and `exposed pairs` | go | They show safety on one record only. |
| 8.4, the check `transfer` | stays | It is the one check of the reference verifier for "safe". |
| 8.4, the six ways that decide completion | go | They decide completion on one record. |
| 8.4, a verdict on completion for peers | not built | The search with the histories of LoST gave one until 2026-11-30. It comes back when the verifier follows this draft. |

## 8.3 What a verdict says

These terms are definitions. They are not rules. Each term is about one protocol and the functions of an engine for that protocol (section 9).

| Term | Definition | Source |
|---|---|---|
| first record | A record that has no slot. | ours |
| next record | For a record, and a transaction or a sent message whose outcome for that record is `accepted`: the record that ENG-2 gives. | ours |
| enactment value | One value for each entry key of the protocol. Each message has each entry key (MSG-9), and thus each transaction and each sent message has an enactment value. | ours |
| peer state | For one seed, and one enactment value that has the seed's value for each external key: one record for each role, which is the record of the agent of that role, and a set of sent messages. | ours |
| start | The peer state in which each record is the first record with the seed, and the set has no sent message. | ours |
| send | A step from one peer state to the next. The agent of a role gives an engine its record and a transaction of a message whose sender is the role, with the enactment value. If the outcome is `accepted`, the agent has the next record, and the outcome, as a sent message (section 9.9), is one more member of the set. | LoST III-A, III-E |
| deliver | A step from one peer state to the next. The agent of the receiver of a sent message of the set gives an engine its record and that sent message. If the outcome is `accepted`, the agent has the next record. A sent message can be delivered at any time after it is sent, in any order with the others, more than once, or never. | LoST III-B, III-D |
| reached from | A peer state *B* is reached from a peer state *A* when *B* is *A*, or when a send or a delivery gives *B* from a peer state that is reached from *A*. | ours |
| reached peer state | A peer state that is reached from a start. | ours |
| second production | Two sent messages of one peer state, not equal, whose messages both have a parameter as an output: for a non-key, with equal values of each key of its home; for a key, with equal values of the key and of each key that both messages have. | LoST III, before III-A |
| safe | A protocol is safe when no reached peer state has a second production. | LoST III; Singh 2012, Definition 14 |
| record of the enactment | For a peer state: the record that has the seed and, as its slots, each sent message of the set, once. | ours |
| completes | A safe protocol completes when, from each reached peer state, a peer state is reached for whose record of the enactment the answer of DON-1 is `true`. | Singh 2012, Definition 15 |

The table gives the statement that a verifier makes with each value.

| Member | Value | Statement |
|---|---|---|
| `shown` of `safe` | `true` | The protocol is safe. |
| `shown` of `safe` | `false` | No statement. The verifier did not show that the protocol is safe. It did not show that the protocol is not safe. |
| `verdict` of `completes` | `proved` | The protocol is safe, and it completes. |
| `verdict` of `completes` | `refuted` | The protocol is safe, and it does not complete. |
| `verdict` of `completes` | `not established` | No statement. |

Note: a statement is the statement of the verifier that the verdict names. This document has no rule for a verifier (section 3.2). The caller decides which verifier to trust.

Note: the definitions are about every seed, every enactment value and every transaction. Thus they are about every value of every type. A verifier cannot try each value.

Note: the enactment value of a peer state has the seed's value for each external key. A message with another value for an external key is refused for each record that has the seed (OUT-7), so with such an enactment value nothing is ever sent, and the definition would ask whether the first record is done. Example: `t` is an external key, `g` is required, and the one message is `a -> b.Finish { in t; out g; }`. The seed has `T` for `t`. With the enactment value `J`, `Finish` is refused and no state is done; with `T`, the protocol completes. The first draft let the seed and the enactment value be chosen freely, and it was wrong. proved: a proof by hand, by the proof reader (`theory/peer_completion_proofs.md`, section 2, `SeedMismatch`). run: her `experiments/peer_completion/check.py`.

Note: the definitions are about one enactment. Two enactments do not meet: an agent keeps one record for each enactment, a message of one enactment changes no outcome for the record of another, and two sent messages of two enactments are never a second production. Thus a statement about each enactment by itself is a statement about a run with any number of enactments. proved: a proof by hand, by the proof reader, 2026-12-01 (`theory/enactment_key_proofs.md`, sections 3 and 4). No machine checked the proof.

Note: a peer state has one agent for each role, and each agent has its own record. A caller can keep the messages of several agents in one record (section 9). The definitions do not change for that: for a safe protocol, such a record is those agents with each message between them delivered at the moment it is sent, and each run of that kind is a run of the definitions. proved: a proof by hand, by the proof reader (`theory/enactment_key_proofs.md`, section 6 (b)). No machine checked the proof.

Note: "safe" is about the messages that are sent, not about their values. Two messages that both produce one parameter under the same keys are a second production also when the two values are equal. LoST says it of one enactment: one message at most with the same `out` parameter is sent (LoST III, before III-A). read: in the platform's transcription.

Note: what "safe" gives is the property `UNI-2` of section 9. In a safe protocol no delivery has the outcome `conflict`, and the records of the agents have a union that is a record. So the record of the enactment keeps each rule of section 9.1, and DON-1 has an answer for it. proved: a proof by hand, by the proof reader, 2026-12-01 (`theory/peer_records_proofs.md`, sections 5 (a) and 6; `theory/enactment_key_proofs.md`, section 4). No machine checked the proofs.

Note: "safe" is more than "no outcome is `conflict`". A protocol can reach a second production while no engine gives the outcome `conflict`: when the two messages go to two receivers, or when the two values are equal. Thus no agent sees every failure of safety, and an engine cannot stand in for a verifier. Example: `a` sends `p` to `c`, and `b` sends `p` to `d`, under the same key. proved: the same answer, section 5 (b) (`SplitReceivers`). run: `experiments/peer_records/draft_checks.py`.

Note: an engine does not read a verdict. OUT-10 and RCV-5 apply to every protocol.

Note: "completes" is defined for a safe protocol. For a protocol that is not safe, the sent messages can have two values for one parameter. Then they make no record (REC-13), and DON-1 has no answer.

Note: whether an enactment is done is a fact about the messages that were sent. It does not depend on which of them were delivered: each sent message is in the record of its sender. proved: `theory/peer_records_proofs.md`, section 6 (c). No machine checked the proof. The same for a list of sent messages of which some were never delivered: `theory/peer_completion_proofs.md`, section 1.

Note: a send can change whether an enactment is done in the two directions. A message that completes a round makes it done. A message that begins a new round makes it not done, until that round has each required parameter. proved: the same answer, section 1 (d) (`UnseenRound`). run: her `check.py`: 32 steps of that protocol go from a done state to a state that is not done.

Note: no agent needs to know that an enactment is done (LoST III-G). The function of section 9.7 answers for the record that it is given. For the record of one agent, the answer can be `false` when the enactment is done, and `true` when it is not. proved: the same answer, section 6 (d) (`Purchase`, `UnseenRound`). A party that must know whether an enactment is done collects the sent messages of the agents; their union is a record (`UNI-2`).

Note: a protocol can be safe and not complete. A loader accepts a document whose protocol is not shown to complete (section 8.2).

Note: "completes" says that a done state can be reached. It does not say that the agents reach one. Each agent decides which message it sends, and the definition lets each sent message be delivered. A message that is never delivered can keep an enactment from being done; this document does not say how a message moves (section 2).

Note: each transaction that an engine accepts is made from exactly one message template of its sender (section 9.6). Thus, when a protocol completes, a done state can be reached with transactions that are made from message templates only. proved: `theory/peer_records_proofs.md`, section 8, and `theory/enactment_key_proofs.md`, section 6 (a). No machine checked the proofs.

Note: "completes" is the liveness of Singh's paper of 2012 (Definition 15), for one enactment: each state that sends and receptions reach can be made complete by more sends and receptions. read: in the platform's notes on the paper, not in the paper. A safe protocol completes exactly when it is live with the histories of LoST: the steps that change a state are the same in the two, one for one, and so is "done". The proof needs "safe" only; it does not need the verdict `transfer`. It is about every run of LoST in which each sent message has each of its values. A search that stops at a limit, a search with each message delivered at once, and a search that stops where it reports a conflict do not decide it. proved: a proof by hand, by the proof reader, 2026-12-01 (`theory/peer_completion_proofs.md`, sections 1 and 2). No machine checked the proof. run: her `check.py`, on 11 protocols and 1,133 states: each send and each delivery has the same answer by the draft's rules and by LoST's rules in `history.py`, and "done" computed from the sent messages is `is_done` of the histories.

Note: how this differs from one record. Section 8.3 as it stands is about one record of a whole enactment. Its runs are the runs of this section in which each message is delivered at the moment it is sent. The table gives what is known. In it, "on one record" is the sense of section 8.3 as it stands.

| | Known | Basis |
|---|---|---|
| Shown safe here, and safe on one record | Each protocol with the verdict `transfer` is safe on one record. | proved: `theory/safe_and_completes_proofs.md`, sections 5 and 6, for section 9 as it stands. |
| Safe on one record, and not safe here | Such protocols exist. In `Order`, the buyer cancels and the seller ships, each before it has the other's message. | run: `experiments/peer_completion/walk.py`; 2 of the 62 protocols walked (`Order`, `EitherOpens`). The reference verifier shows the two safe on one record, by `mutual visibility` and `exposed pairs`. |
| Completes here, and not on one record | Such a protocol exists: `RetryCross`. Its last message needs two messages that cross. | proved: `theory/peer_completion_proofs.md`, section 3 (c), for the definitions of this draft; `theory/forked_line_proofs.md`, section 2, for the histories of LoST. |
| Completes on one record, and not here | Such a protocol exists: `CrossStuck`, below. Also with types of one value each (`CrossStuckFinite`). | proved: a proof by hand, by the proof reader (`theory/peer_completion_proofs.md`, section 4 (b)). run: the walk, which has every peer state of it (31), her `check.py`, and the reference verifier, which writes `proved` for one record. |
| When the two agree | For a safe protocol they agree when this is true of the declarations: for each message *m*, and each message *n* that the sender of *m* receives, *n* has no parameter that *m* adorns `out` or `nil`. The condition is sufficient. It is not necessary. | proved: the same answer, section 4. run: the walk asserts it for the 18 protocols that have the condition, are safe in the walk and whose walk closed. |
| A protocol with finitely many messages for one enactment | If it completes here, it completes on one record. The reverse is not true (`CrossStuckFinite`). | proved: the same answer, section 4 (c). |

Example: the protocol `CrossStuck`. Each of two roles can take the first step, and each step forbids the other. The parameters `x` and `y` are nilable, and `g` is required.

```text
a -> b.Open { out id; }
a -> b.A    { in id; nil y; out x; }
b -> a.B    { in id; nil x; out y; }
a -> b.G    { in id; in x; nil y; out g; }
a -> b.G2   { in id; in y; nil x; out g; }
```

On one record, one of `A` and `B` is sent, because the other role has it at once; then `a` sends `G` or `G2`, and the record is done. Here, `a` sends `A` and `b` sends `B`, each before it has the other's message. When `B` arrives, `a` has `x` and `y`, and it can send neither `G` nor `G2`: no state after that is done. The protocol is safe, and it does not complete. One more message for the case that the two crossed mends it (`G3`, with `x` and `y` as inputs; `CrossMended` completes in the walk).

## 8.4 A property of safe protocols

The property of safe protocols is `UNI-2` of section 9. It is a property (section 1.5). It is not a rule.

`SAF-1` goes. It says that a protocol is safe when each two messages that produce one parameter are mutually visible: they have the same sender, or the sender of each is the receiver of the other. That is true for one record, where each message is received at the moment it is sent. It is not true here.

Example: the protocol `Order`. `Cancel` and `Ship` both produce `outcome`. The sender of each is the receiver of the other, so the two are mutually visible. The buyer sends `Cancel` and the seller sends `Ship`, each before the other's message arrives. The two are a second production.

```text
buyer -> seller.Place  { out id; out item; }
buyer -> seller.Cancel { in id; in item; out outcome; }
seller -> buyer.Ship   { in id; in item; out outcome; }
```

run: `experiments/peer_completion/walk.py`: of the 13 peer states of `Order` with one value of each parameter, 4 have a second production; the reference verifier's search with the histories of LoST says unsafe.

Note: the condition "the two messages have the same sender" stays sufficient for those two messages: an agent sees each message that it sent. This draft has no property for it, because the reference verifier does not use it by itself.

Note: the reference verifier has the name `flint-reference/0.1`. When it follows this draft, it writes one name in `by` of `safe`. The proof is a proof by hand, and no machine checked it.

| Name | The check | Basis |
|---|---|---|
| `transfer` | A search for one enactment found no second production, and no message that mints a key that another role has minted, when each role decides with its own history and a message can arrive late (LoST III-A). | proved: `theory/peer_records_proofs.md`, section 5 (a), and `theory/enactment_key_proofs.md`, section 5 (a): a protocol with this verdict is safe, for any number of enactments. |

Note: the check is sufficient. It is not necessary. The search can report a conflict for a protocol in which no second production is reached (`PartialPickW` of `theory/enactment_key_proofs.md`, section 5 (b)). For such a protocol the verifier writes `false` under `shown`, which is no statement.

Note: each search of the reference verifier examines at most `budget` states. A search that stops at that limit shows nothing.

Note: the reference verifier does not decide completion in the sense of this draft. The six ways of section 8.4 as it stands (`one level`, `one round`, `rounds`, `round messages`, `chosen round`, `every value`) decide completion on one record, and each goes. Until 2026-11-30 the verifier had a verdict on completion from the search with the histories of LoST; the code was removed at commit `62e4247` and is in the history of the repository at `d3a0d5e`. "Completes" of this draft is liveness with the histories of LoST (the note in 8.3; proved). Whether the removed code decides that liveness for each protocol that it gave a verdict for is a matter of its own proofs, which are in the platform and not in this repository; it is examined when the verdict is built. Not built: nothing of the verifier is changed for this draft.

run: `experiments/peer_completion/walk.py`, 2026-12-01, by Claude. 62 protocols that have MSG-9, from the charters of the experiments and of `tests/wire/protocols/`. For each: every peer state of one enactment, with two values of each key that is not an entry key and one value of each other parameter; 61 walks close, and one stops at 12,000 states. Of the 46 that the search with the histories of LoST shows safe, 26 complete in the walk, 19 have a state that reaches no done state, and one walk did not close; for two of the 46, `CrossStuck` and `CrossStuckFinite`, the answer differs from the answer with each message delivered at once. The walk says for each protocol whether a second production is reached, and whether each state reaches a done state. It uses a reading of the draft's rules of section 9, not an engine. `experiments/peer_completion/walk.txt` is what it printed. Two values of a key can give out, and then a state is stuck only because the walk has no third value; the output says for which protocols that can be so.

## Choices that Claude made in this draft

None was put to Richard as a question. Each can be changed.

1. **The draft is beside the specification**, as the draft of section 9 is.
2. **"Safe" is "no second production is reached"**, and not "no outcome is `conflict`". It is what `UNI-2` needs, it is what LoST says, and it is what the search tests. The other sense is weaker: with it, the records of the agents can have no union (`SplitReceivers`).
3. **A second production with two equal values counts.** The union of the records is still a record then. LoST and the search count it, and a definition that does not count it would be one that no check of this project decides.
4. **"Completes" is defined for a safe protocol only**, so that DON-1 always has a record to answer for. The statements of `proved` and `refuted` say "the protocol is safe" for that reason.
5. **"Done" is asked of the sent messages**, not of the record of one agent and not of the delivered messages. It follows LoST III-G: no agent needs to know.
6. **The definitions are about one enactment.** The twelfth answer shows that this is enough.
7. **`SAF-1` goes whole.** The half of it that stays true (two messages of one sender) is left out, because no check uses it by itself.
8. **Section 8.4 says what the reference verifier writes when it follows the draft**, and says plainly that this is not built. The verifier of today writes `mutual visibility` and `exposed pairs` in `by` of `safe`, and decides completion on one record.
9. **The enactment value of a peer state has the seed's values for the external keys.** Corrected after the thirteenth answer. The answer gives a second way: keep the free choice, and ask also that the first record is done for each choice that does not agree. Claude took the first, because a caller never gives a message of another seed to a record.
