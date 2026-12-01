# Section 9 for the peer model: a draft

**Status:** draft of 2026-12-01, by Claude, on Richard's word of that day ("Yes, record the peer model as decided and start with section 9"). **The rules of section 9 moved into `specification.md` on 2026-12-01, with the engine** (Richard: "Yes, build it"). The text of each rule below is the text that moved; the specification is now the place to read and to change it. `MSG-9` moved into section 5.5 of the specification the same day, when a loader checked it (Richard: "Yes, add it"). What stays only here: the choices that Claude made, and the account of the decision on entry keys. Since 2026-12-01 a record has cells, and section 9.1 below is not the record of the specification any more: `record-as-cells.md` has that change. Richard has not reviewed the text.

**Where it is.** This file is beside `specification.md`. Until the engine followed it, the specification had section 9 for one record of a whole enactment; that text is in the history of the repository at commit `afc2d70`.

**What it rests on.** The eleventh proof question (`theory/peer-records-proof-question.md`) was answered on 2026-12-01: `theory/peer_records_proofs.md`. The proofs are by hand, by the proof reader, and no machine checked them. Claude ran each counterexample of the answer against a reading of this draft's rules (`experiments/peer_records/draft_checks.py`). The founding note says what was checked. The twelfth proof question (`theory/enactment-key-proof-question.md`), about `MSG-9`, was answered the same day: `theory/enactment_key_proofs.md`, also proofs by hand that no machine checked. Its two scripts print what she sent, and Claude ran a check of its own (`experiments/enactment_key/`).

**Corrected after the answer, 2026-12-01.** Two statements of the first draft were false, and each is corrected in place: `UNI-2`, which needs the records to agree on each entry key (`ForkEntry`); and the statement that a record of several agents follows the same rules as their own records (`EarlyKnowledge`, `OnlyOpen`). No rule changed.

**Decided after the answer, 2026-12-01.** The answer left one choice, how one enactment is told from another. Richard decided it: each message has each entry key (`MSG-9`, a new rule of section 5.5, given below). The account is at the end.

**What was read.** The LoST paper, sections III-A to III-G, in the platform's transcription (`docs/theory/lost_paper.md` of the platform checkout), not in the PDF. For `MSG-9`, the BSPL paper in the platform's transcription (`docs/theory/bspl.md`): section 2 ("Uniqueness"), the rules L₁ and L₃ of section 3, and the listings of sections 3.4.4 and 3.6.2. And `src/flint/verifier/history.py`, which has LoST's rules for the history of one role and which the safety search uses.

This file gives each rule of section 9 that changes, in full. A rule that it does not name stays as it is in `specification.md`.

## The model in six sentences

1. Each agent that takes part in an enactment keeps a record of it: the seed, the messages that it sent and the messages that it received.
2. An agent sends a message when the engine accepts the transaction for the agent's own record. The accepted outcome is the message that the agent passes on.
3. The receiver gives that message to the engine with its own record. The message can arrive late, after a later message, or more than once.
4. No place has the whole enactment, and no rule needs an order between two agents.
5. A caller can keep the messages of two or more agents in one record. Then a message between two of those agents is received at the moment it is sent, and the record has one value of each entry key for all of them. To let agents receive at different times, a caller keeps one record for each.
6. Each message has the values of the entry keys of its enactment (`MSG-9`). By those values a caller finds the record that a message is for.

## What changes, rule by rule

| Rule | | In one line |
|---|---|---|
| `MSG-9` (section 5.5) | new | Each message has each entry key. |
| `REC-1` to `REC-4`, `REC-6` to `REC-9`, `REC-11` | stay | |
| `REC-5` | changes | A slot has four members: `in` is new. |
| `REC-12` | new | The member `in` of a slot. |
| `REC-13` | new | A record has one value for a parameter under the keys of its home. |
| `REC-14` | new | No two slots of a record are equal. |
| `REC-10` | changes | An engine refuses a record that breaks `REC-12` to `REC-14` also. |
| `TRN-1` to `TRN-6` | stay | |
| 9.3, the terms | change | A row is the slot itself. The value of an input is one that the sender has seen. |
| `OUT-1`, `OUT-2`, `OUT-3`, `OUT-6`, `OUT-9` | change | The words stay. `conflict` means a second value. |
| `OUT-4`, `OUT-5`, `OUT-7`, `OUT-8` | stay | |
| `OUT-10` | changes | A second value for a parameter under the keys of its home, with a value that is not equal. |
| `OUT-11` | goes | It reads slots that the sender has not seen. |
| `OUT-12` | new | A received message that has another value for an external parameter. |
| `RCV-1` to `RCV-6` | new | The function that receives a message. |
| `ENG-1` | stays | |
| `ENG-2` | changes | The slot has the member `in` also. |
| `TPL-1`, `TPL-2` | stay | |
| `TPL-3` | changes | Statement 2 goes; a minted entry key takes the value that the record has. |
| `DON-1` | stays | The notes change: the answer is about the record that is given. |
| `ORD-1`, `ORD-3`, `ORD-5` | stay | |
| `ORD-2`, `ORD-4` | change | The problems of a sent message; the order in which a record got its slots. |
| `UNI-1`, `UNI-2` | new | Properties, not rules: the union of records. |

## 5.5 The messages: one new rule

**MSG-9.** Each message MUST have each entry key of the protocol among its parameters. [departs: BSPL L₃, where a message has one key of the declaration or more]

Decided by Richard, 2026-12-01 ("So yes, way 1 is the only choice"; the account is at the end). A loader refuses a protocol that breaks the rule (PRO-1).

Example: a protocol that keeps the rule. The entry key is `policy`. The key `claim` is not an entry key, because the message that mints it has a key among its inputs. It is the listing of BSPL section 3.4.4 with the names of a charter.

```text
vendor -> subscriber.Create  { out policy; out details; }
subscriber -> vendor.Request { in policy; out claim; }
vendor -> subscriber.Answer  { in policy; in claim; out response; }
```

Example: a protocol that breaks the rule. The entry key is `id`. The message `Note` has the key `r` of a round and does not have `id`.

```text
a -> b.Open  { out id; }
a -> b.Start { in id; out r; }
b -> a.Note  { in r; out v; }
```

Note: the values of the entry keys in a message say which enactment the message is of. A caller gives a transaction, or a sent message, to the record that has those values, or to a record with no slot. No rule of an engine does this for the caller. An engine refuses a message that is given to the record of another enactment (OUT-7).

Note: a record that has a slot has a value for each entry key, because the slot has each key of its message (REC-5). Two records with equal seeds and equal values for each entry key are records of one enactment, and `UNI-2` is about such records.

Note: what BSPL says. A message has one key of the declaration or more (BSPL L₃), and the key of a message is the keys of the declaration that the message has (LoST III-C). `MSG-9` asks for more, and thus this document refuses protocols that BSPL permits. The meaning of a protocol that it does not refuse stays. In BSPL an enactment is one binding of all the keys (BSPL section 2, "Uniqueness"). In this document an enactment is one value for each entry key, and each other key tells the rounds of the enactment apart (REC-11). The listings of BSPL sections 3.4.4 and 3.6.2 and Listing 1 of the LoST paper keep `MSG-9`. read: by Claude, in the platform's transcriptions; the other listings of the BSPL paper were not checked against the rule.

Note: what an author loses. Two shapes. (1) A message names a round and not the enactment, as `Note` above. The author adds the entry key as an input, and the protocol says the same thing. (2) Two agents each begin by themselves, and a later message joins the two beginnings: `OpenX` mints `x`, `OpenY` mints `y`, and `Cell` has the two as inputs. With a record for each agent, nothing makes two agents take the same pair of values (`ForkEntry` has this shape). The author gives the protocol one beginning: one message mints the two keys. run: of the 356 protocols of the tests, four break the rule (`MissingAbove`, `PairPartial`; `TwoEntries`, `EntryGrid`), and each of the four is safe on one record only. Of the 20 protocols of the eleventh answer, four break it: `ForkEntry`, `PartialPick`, `HeldEntryStamp` and `Again`.

Basis of the two notes on enactments: proved: a proof by hand, by the proof reader, 2026-12-01 (`theory/enactment_key_proofs.md`, sections 1 and 4). No machine checked the proof. run: `experiments/peer_records/way1_checks.py`, at each state of bounded walks in which each agent keeps a record for each enactment (`way1_checks.txt`); and the proof reader's `experiments/enactment_key/check.py`.

Note: which message begins an enactment (the same answer, section 2). In a protocol with an external key, the entry keys are the external keys, each message has each of them as an input, and the seed gives the enactment its values. In a protocol with no external key, an accepted message either has each entry key as an input, or has no key among its inputs and mints each entry key; the first message that is sent in an enactment is of the second kind. A message that has a key among its inputs and mints an entry key is never accepted. proved: by hand, the proof reader. run: `way1_checks.py` (`Ping` of `PingPongChain`, `Half` of `TwoEntryKeys`).

Note: the record of a receiver can begin with a later message. `Open` mints `id`, and `Use` has `id` as an input. An agent sends `Open` and then `Use`, and `Use` arrives first: the receiver's record begins with `Use` (`FirstReceipt` of the answer). Each message has the whole enactment value, so the record has it from its first slot, whichever message that is. Claude's sentence to Richard, "the first message fixes it", is true of the first message that is sent, and not of the first slot of each record.

Note: two enactments do not meet (the same answer, section 3). For a message that has the seed's values for the external keys, the outcome for the record of its enactment is the outcome for everything that the agent has of the protocol, in one list, with `OUT-7` taken out: the same word, the same reasons, the same collisions and the same `in`. So `MSG-9` with a record for each enactment adds no run and loses none. proved: by hand, the proof reader. run: `way1_checks.py`, and her `menus_corpus.py` (33 protocols, 12,845 transactions and 3,892 received messages compared, no difference).

Note: an engine does not always see a caller's mistake. A record with no slot, for a protocol with no external key, has no value for an entry key, and it accepts the first message of any enactment (the same answer, section 1 (c)).

Note: the message templates are of one record (TPL-3). For the messages that begin a new enactment, a caller asks for the templates of a record with no slot. That is right only for a protocol with no external key. With an external key the seed gives the one enactment, and when the record of that enactment has a slot, the templates of a record with no slot are not to be added: they offer again a message that the record refuses (`ExternalLimit`; the same answer, section 3). The answer gives the exact list of templates for everything an agent has; this document has no rule for it.

Not built: the loader does not check the rule, and the rule has no vector. Each comes when the rule moves into the specification.

Basis of what an author loses, and of the notes on BSPL: run and read, as each note says.

## 9.1 The record

A record is what one caller has of one enactment. A record is a JSON object.

**REC-5.** A slot MUST have exactly four members: `message`, `keys`, `in` and `out`. [ours]

**REC-12.** The member `in` of a slot MUST be an object. It MUST have one member for each input of the message that is not a key, under the name of the parameter. It MUST have no other member. [LoST III-C]

**REC-13.** A record MUST have one value at most for a parameter under the keys of its home. For a non-key that is not external: if two rows of the record each have a value for the parameter, and the two rows have equal values for each key of the home of the parameter, the two values of the parameter MUST be equal. For an external parameter that is not a key: each row that has a value for the parameter MUST have the value of the seed. [LoST III-A]

**REC-14.** Two slots of a record MUST NOT be equal. Two slots are equal when they have the same message and equal values under `keys`, under `in` and under `out` (section 6). [LoST III-E, Algorithm 1, lines 5 to 6]

**REC-10.** If a record breaks one of the rules REC-1 to REC-8, or one of the rules REC-11 to REC-14, an engine MUST refuse the record. For such a record, an engine MUST NOT return an outcome, a record or a list of message templates. [ours]

Example: a record of the receiver of `Quote`, which has the input `item` and the output `price`.

```json
{"protocol": "sha256:5f0c…",
 "seed": {},
 "slots": [{"message": "Quote", "keys": {"id": "R-1"}, "in": {"item": "fig"}, "out": {"price": "5"}}]}
```

Note: a slot has each value of its message. An agent that received `Quote` and did not receive the message that produced `item` has the value of `item` in this slot.

Note: a record does not say which agent keeps it, and it does not say which role the agent has. A record can have the messages of one agent, or of several.

Note: no engine makes a record that breaks REC-13 or REC-14 (OUT-5, OUT-10, RCV-5). A caller can make one, for example when it puts the slots of two records in one list.

The notes of section 9.1 that this draft does not replace stay. The note "a slot does not contain the values of the inputs that are not keys" goes.

## 9.3 What a role knows

Two terms change. The others stay as they are.

| Term | Definition | Source |
|---|---|---|
| row of a slot | The members of `keys`, of `in` and of `out` of the slot. | LoST III-C |
| value that a role has seen for a parameter at keys | For a parameter *p* that is not a key, a role, and a set of values of keys *K*. If *p* is external: the value of *p* in the seed. Otherwise, if *K* has a value for each key of the home of *p*: the value of *p* in a row that the role has seen, when that row has a value for *p* and has, for each key of the home of *p*, the value of *K*. In every other case, the role has seen no value of *p* at *K*. | LoST III-A |

The term "value of a parameter at keys" goes. In the definition of "candidate", the value of an input that is not a key is the value that the sender has seen for it at the keys of the candidate.

Note: the role has seen one value at most (REC-13).

Note: in LoST each agent keeps its own history of the messages that it sent or received (LoST III-A). A record of one agent is that history.

Note: when a record has the messages of several agents, a role has seen each message of the record that it is the receiver of, from the moment the message is in the record. Such a record is those agents with each message between them received at once. It is not those agents with a record each: a role can send earlier than it could with its own record, and a transaction can be refused for the value of an entry key that the role has not seen. Basis: the eleventh answer, section 7 (`EarlyKnowledge`, `OnlyOpen`, and `ForkEntry` with two of its roles in one record); run, `experiments/peer_records/draft_checks.py`.

## 9.4 The outcome

The first function of an engine takes a record and a transaction. The function of section 9.9 takes a record and a sent message. Each returns an outcome.

**OUT-1.** An outcome MUST have the member `outcome`. The value MUST be one of the five words in the table. An outcome MUST have the other members that the table gives for that word, and no other member. [ours]

| `outcome` | Meaning | Other members |
|---|---|---|
| `accepted` | The message can be added to the record. | `message`, `keys`, `in`, `out` |
| `duplicate` | The record already has a slot that is equal to this message. | none |
| `refused` | The sender cannot send the message now. Or the message is not a message of this record. | `reasons` |
| `malformed` | The transaction or the sent message breaks a rule of its form. | `problems` |
| `conflict` | The record has another value for a parameter of the message. | `collisions` |

**OUT-2.** The outcome of a transaction MUST be the first of these that applies: `malformed` (OUT-4); `refused` because of another enactment (OUT-7); `duplicate` (OUT-5); `refused` because of what the sender knows (OUT-8); `conflict` (OUT-10); `accepted`. [LoST III-E, Algorithm 3]

**OUT-3.** In an `accepted` outcome, `message` MUST be the name of the message. `keys` MUST have the value of each key of the message. `in` MUST have the value of each input that is not a key: for a transaction, the value that the sender has seen. `out` MUST have the value of each output that is not a key. Each value MUST be in its normal form (section 6). [ours]

**OUT-6.** As it is, with this table of reasons. [ours]

| `reason` | Meaning | Source |
|---|---|---|
| `unknown` | The parameter is an input, and the sender does not know a value. | LoST III-A |
| `already known` | The parameter is an output, and the sender already knows a value. | LoST III-A |
| `must be unknown` | The parameter is adorned `nil`, and the sender knows a value. | LoST III-A |
| `another enactment` | The parameter is an entry key, and the record has another value for it. | ours |
| `another seed` | The parameter is external and is not a key, and the seed has another value for it. | ours |

**OUT-9.** In a `conflict` outcome, the member `collisions` MUST be a list of one or more collisions. A collision MUST be an object with exactly three members: `parameter`, `message` and `keys`. `parameter` is the name of a parameter of the message for which the record has another value. `message` and `keys` are the members `message` and `keys` of the slot that has the other value. [ours]

**OUT-10.** A slot collides with a message on a parameter when the five statements that follow are true. For each slot of the record and each parameter on which the slot collides with the message, the outcome MUST have one collision, and no other. If there is one or more collision, the outcome MUST be `conflict`. For a transaction, the values of the message are the values of its candidate. [departs: LoST III-E, Algorithm 1, lines 8 to 13]

1. The parameter is not a key, and it is not external.
2. The message has a value for the parameter, as an input or as an output.
3. The row of the slot has a value for the parameter.
4. For each key of the home of the parameter, the row and the message have equal values.
5. The two values of the parameter are not equal.

Note: LoST makes this check when an adapter inserts a message, for a message that the agent sends and for one that it receives (Algorithm 1, which Algorithm 3 calls at line 17). LoST compares a stored message with the new one on each key that both have. This rule compares on the keys of the home of the parameter. The two differ when a message has more keys than the home: two messages of two rounds that each have a value of a parameter of the task are compared here, and not there.

Note: a collision is a second value. Two messages that each produce a parameter, with equal values, are not a collision, and an engine accepts the second. A verifier shows that a safe protocol has no second production (section 8.3).

Note: for a record that has only the messages of the sender, no transaction has the outcome `conflict`: a row with a value for an output makes the output known, and OUT-8 refuses the transaction before this rule. Basis: proved: a proof by hand, by the proof reader, 2026-12-01 (`theory/peer_records_proofs.md`, section 2). No machine checked the proof. run: `experiments/peer_records/draft_checks.py`: in the walks of 20 protocols, no transaction for an agent's own record has the outcome `conflict`. For a record of several agents the note is false (`ThirdProducer` with two producers in one record).

Note: a collision does not contain the two values.

**OUT-11** goes, with the reason `already minted`, the note with the table of outcomes for a minted entry key, and the notes about a round that is chosen.

**OUT-12.** For each external parameter of a sent message that is not a key: if the value in the sent message is not equal to the value in the seed, the outcome MUST have a reason with that parameter and the word `another seed`. [ours]

Note: OUT-12 applies to a sent message (RCV-5). It does not apply to a transaction: the candidate of a transaction has the value of the seed.

## 9.5 The next record

**ENG-2.** If the outcome is `accepted`, the function MUST return the record with one more slot at the end of `slots`. The slot MUST have the members `message`, `keys`, `in` and `out` of the outcome. The members `protocol` and `seed` MUST NOT change, and no other slot MUST change. [ours]

Note: the outcome can be one that the first function returned for a transaction, or one that the function of section 9.9 returned for a sent message.

The note "the member `in` of an accepted outcome is not in the slot" goes.

## 9.6 The message templates of a role

**TPL-3.** The list MUST have one message template for each message *m* and each choice *K* for which all the statements that follow are true, and no other template. [LoST III-E, Algorithm 3; ours]

1. The sender of *m* is the role.
2. *K* has one value for each key that is an input of *m*. Each value is a value that a row that the role has seen has for that key.
3. For each input of *m* that is not a key, the role has seen a value at *K*.
4. Let the candidate have *K*, the values of statement 3, and, for each entry key that *m* mints and that the record has a value for, that value. For this candidate, no parameter of *m* gives a reason (OUT-8).

Note: a record has one value for each entry key (REC-11). When *m* mints an entry key that the record has a value for, a transaction with another value is of another enactment (OUT-7). Thus statement 4 tests the one value that an engine can accept.

Note: a message template does not have that value. The sender supplies it, as it supplies each minted key.

Note: for the record of one agent, each transaction that an engine accepts has exactly one message template: the template has the message and the input keys of the transaction, and its `in` is the `in` of the outcome. Basis: proved: a proof by hand, by the proof reader, 2026-12-01 (`theory/peer_records_proofs.md`, section 8). No machine checked the proof. run: `experiments/peer_records/draft_checks.py`, at each accepted send of the walks.

Note: a message template can have no transaction that an engine accepts. The same section gives the exact test. Example (`PartialPick`): a message mints two keys, the type of the first has one value, and the sender has already sent that value in another message.

## 9.7 Whether a record is done

`DON-1` and its terms stay as they are. These notes are new.

Note: the answer is about the record that is given. For a record that has each message of the enactment, the answer is the answer for the enactment.

Note: a record of one agent can lack a message that the agent did not send or receive. Then the answer for that record can be `false` when the enactment is complete, and it can stay `false`. LoST does not require that an agent knows that an enactment is complete (LoST III-G). A protocol in which an agent must know has a message that tells it.

Note: the answer for a record of one agent can be `true` when another agent has started a part of the enactment that this agent has not seen.

Basis of the three notes: the eleventh answer, section 6 (c) and (d) (`Purchase`, `UnseenRound`). For a list of slots of several agents that is a record, the answer is the answer of LoST's test of completion for their histories, also while messages are on their way.

## 9.8 The order of each list

**ORD-2.** As it is for a transaction. For a sent message: in stage 1, the `missing` problems by name and then the `not expected` problems by name; in stage 4, the problems of the names under `keys`, then those under `in`, then those under `out`, in each the `missing` problems by name and then the `not expected` problems by name; then the `wrong type` problems of the values under `keys` by name, then those under `in` by name, then those under `out` by name. [ours]

**ORD-4.** The slots of a record MUST be in the order in which the record got them: each `accepted` outcome adds one slot at the end (ENG-2). [ours]

Note: two agents can have the same slots in two orders. No rule that accepts or refuses a message reads the order (UNI-1).

## 9.9 Receiving a message

The fifth function of an engine takes a record and a sent message. It returns an outcome. A sent message is a JSON object.

**RCV-1.** A sent message MUST have exactly five members: `protocol`, `message`, `keys`, `in` and `out`. [ours]

**RCV-2.** The member `protocol` MUST be the hash of the protocol. The member `message` MUST be the name of a message of the protocol. [ours]

**RCV-3.** The member `keys` MUST be an object with one member for each key of the message, and no other member. The member `in` MUST be an object with one member for each input of the message that is not a key, and no other member. The member `out` MUST be an object with one member for each output of the message that is not a key, and no other member. [ours]

**RCV-4.** Each value under `keys`, under `in` and under `out` MUST be a value of the type of its parameter (section 6). [ours]

**RCV-5.** The outcome MUST be the first of these that applies: `malformed`, if the sent message breaks one of the rules RCV-1 to RCV-4; `refused`, if OUT-7 or OUT-12 gives one or more reason, with those reasons and no other; `duplicate`, if the record has a slot that is equal to the sent message (REC-14); `conflict` (OUT-10); `accepted`. [LoST III-E, Algorithms 1 and 2]

**RCV-6.** In an `accepted` outcome, `message`, `keys`, `in` and `out` MUST be those of the sent message, with each value in its normal form (section 6). [ours]

The problems of a `malformed` sent message have the form of OUT-4, and they are found in the four stages of OUT-4, with the five members of RCV-1 in stage 1 and with `keys`, `in` and `out` in stage 4.

Example: the sender's engine accepted `Quote`. The sender passes this on.

```json
{"protocol": "sha256:5f0c…", "message": "Quote", "keys": {"id": "R-1"}, "in": {"item": "fig"}, "out": {"price": "5"}}
```

Note: a sent message has the members `message`, `keys`, `in` and `out` of the `accepted` outcome of its sender, and the hash of the protocol.

Note: no rule of this function reads what a role knows. An agent can receive a message at any time (LoST III-D). A message can arrive before the message that produced one of its inputs.

Note: the function does not ask which role receives the message. The caller gives a message to the record of an agent that is its receiver.

Note: a message that arrives a second time has the outcome `duplicate`, and the record does not change (LoST III-F).

Note: the outcome `refused` with `another enactment` says that the message is of an enactment that has another record. The caller gives it to that record.

Note: this document does not say how a message moves from one agent to another, or who sent it (section 2).

## Two properties

Each is a property (section 1.5). It is not a rule.

**UNI-1.** Let two records have the same protocol, equal seeds and the same slots, in two orders. Then each function of an engine returns equal answers for the two, but for the order of the collisions (ORD-3) and the order of the message templates and of their values (ORD-5); and the two next records have the same slots.

**UNI-2.** A second production is two sent messages whose messages both have a parameter as an output: for a non-key, with equal values of each key of its home; for a key, with equal values of the key and of each key that both have. Let no second production be reached. Let each agent keep a record, each with an equal seed; let each agent send only what its engine accepts for its record; and let each sent message be received at any later time, in any order, any number of times, or never. Then no sent message has the outcome `conflict` or the reason `another seed`. And for each set of the records **that have equal values for each entry key**, the list that has each slot of those records, once, is the list of slots of a record that keeps each rule of section 9.1; giving each slot of one of the records to an engine with another, as a sent message, in any order, has the outcome `accepted` or `duplicate` each time.

Basis of `UNI-1`: proved: a proof by hand, by the proof reader, 2026-12-01 (`theory/peer_records_proofs.md`, section 3). No machine checked the proof. run: `experiments/peer_records/draft_checks.py` (`DeliveryOrder`, `CollisionOrder`).

Basis of `UNI-2`: proved: the same answer, sections 5 (a) and 6. No machine checked the proofs. The condition in bold is necessary and sufficient. run: the same script, at each state of the walks of 20 protocols, with two values of each parameter.

Note: `UNI-2` as first written had no condition on the entry keys, and it was false. In `ForkEntry` (section 6 of the answer) no second production is reached, each of four messages is accepted where it is sent and where it is received, and then two agents have two values of one entry key. run: 313 states, none with a second production, 40 in which the list of all the agents breaks `REC-11`.

Note: "no second production is reached" is the property that section 8.3 can name "safe". The verdict `transfer` of the reference verifier is sufficient for it and not equivalent to it: the search can report a conflict for a protocol in which no second production is reached (`PartialPick`, section 5 (c) of the answer; run: 9 states, none with a second production, and the search says unsafe).

Note: with `MSG-9`, two sent messages of two enactments are never a second production, of a non-key or of a key, because each home and each message has each entry key. So "no second production is reached" is a property of each enactment by itself, and the verdict `transfer`, which the search gives for one enactment, is sufficient for it in a run with any number of enactments. proved: by hand, the proof reader (`theory/enactment_key_proofs.md`, sections 4 (c) and 5 (a)). The verdict is still not equivalent to it: `PartialPickW` has `MSG-9`, the search says unsafe, and no second production is reached (section 5 (b); run: her `check.py`, and Claude's `own_checks.py`: 9 states, none with a second production).

## Choices that Claude made in this draft

None was put to Richard as a question. Each can be changed.

1. **The draft is beside the specification**, for the reason at the top.
2. **One form of record, for one agent and for several.** The rule of "what a role has seen" stays, so a record that has the messages of several agents needs no rule of its own. Corrected after the answer: such a record is not the same as a record for each agent. It is those agents with each message between them received at once (note in 9.3).
3. **`conflict` is a second value, compared at the keys of the home.** LoST compares on each key that two messages share. The section as it stands compares at the home, and so does the old `OUT-10`.
4. **A second production with an equal value is not reported.** The old `OUT-10` reported it, on one record of the whole enactment. An agent that has only its own messages cannot see it, and LoST does not report it. A record of several agents could; this draft does not ask it to, so that each record has the same rule.
5. **`OUT-11` goes whole.** A form that reads only what the sender has seen is possible: "a role does not mint an entry key that it has seen a value for". It would keep "one of many rounds is chosen" for a protocol in which one role makes the choice. It is left out because the safety search does not have it; with it, the engine would refuse sends that the search examines.
6. **The slots keep the order in which the record got them.** The other way is one fixed order for the slots, so that two records with the same slots are equal as JSON. It needs an order for the values of keys, and no rule needs it.
7. **A received message with another value for an external parameter is `refused`, with `another seed`.** It is the same case as another value for an external key, which `OUT-7` refuses.
8. **Receiving checks nothing about what a role knows**, as in LoST. Whether the sender could send the message is the sender's engine's answer.
9. **`MSG-9` is a rule of the protocol, and no rule says how a caller finds a record.** Richard decided what the rule says. Claude chose its place (section 5.5, with the rules that a loader checks), its number and its label. An engine stays a function of one record: it refuses a message of another enactment (OUT-7) and does not look for the right record.
10. **No rule of section 9 is changed for `MSG-9`, and the fourth statement of `TPL-3` stays.** Claude asked whether the statement can do without the value of a minted entry key. The twelfth answer, section 6 (a): it can, and each accepted transaction still has exactly one template. But the shorter statement adds templates: a message that begins an enactment, for a record that has a slot. No transaction for such a template is accepted. So the statement as it is keeps those templates out, and Claude keeps it. run: `experiments/enactment_key/own_checks.py`, on 37 protocols: each template that only the shorter statement gives is of that kind, and none has an accepted transaction.

## Decided, 2026-12-01: how one enactment is told from another

**Richard decided way 1.** His words, in order. To "Every message quotes the enactment's id, and the first message fixes it. A caller reads the id from a message and hands the message to the record with that id": "That sounds fine to me." To way 2, in which one record has every enactment of a protocol that an agent takes part in: "Wow, okay, that can't work. That sounds like shipping a database over the wire every time someone adds a row." Claude said that no record goes over the wire and that the cost is to give the whole store to the engine for each decision. Richard: "Right. Same problem though. The bytes have to be shipped from somewhere. So yes, way 1 is the only choice".

Corrected by the twelfth answer: "the first message fixes it" is true of the first message that is sent in an enactment. The record of a receiver can begin with a later message that arrives first, and that message has the whole id too (the note under `MSG-9`).

The rule is `MSG-9`, above. The choice as it was put follows.

A record is one enactment, and it has one value for each entry key (`REC-11`, `OUT-7`). On one record of a whole enactment that was one rule in one place. With a record for each agent, each agent applies it to what it has seen, and two agents can take two values for one entry key with no rule broken (`ForkEntry`). Then each refuses the other's messages as "another enactment", and their records have no union.

Claude's argument, which is not in the answer: where each message has each entry key, the values of the entry keys in a message say which enactment it is of, a caller gives each message to the record with those values, and the records of one enactment agree on the entry keys by construction. `UNI-2` then gives their union. In `ForkEntry` two messages do not have the entry key `k`, so nothing says which enactment they are of.

| | Way 1: a rule of the model | Way 2: LoST as it is |
|---|---|---|
| The rule | Each message has each entry key. A protocol without that is refused. | No `REC-11`, no `OUT-7`, no "another enactment". A record is everything that an agent has of the protocol. |
| The union of records | A record, for the records with equal entry keys (`UNI-2`). | A record, with no condition on entry keys (the answer, section 6: the values of non-keys agree). |
| What an author loses | A protocol in which a message leaves out an entry key. Two shapes: a message that names a round and not the enactment (`MissingAbove`, `PairPartial`; an author adds the entry key as an input), and an enactment with two beginnings that are joined later (`TwoEntries`, `EntryGrid`, `ForkEntry`; an author gives it one beginning). | Nothing. |
| What it costs | One rule and its vector. | "Done" and the templates are for many enactments in one record; the record grows without limit unless a caller splits it; and the verifier's search fixes one value for each entry key, so that it says nothing of two enactments that meet in one record, unless the protocol has the shape of way 1 (the sixth answer, section 5 to 6). |

Run by Claude, 2026-12-01, on the 356 protocols of the tests (the verdicts of 2026-11-30): each of the 246 that are safe with `transfer` has each entry key in each message. Four protocols have a message without an entry key (`MissingAbove`, `TwoEntries`, `EntryGrid`, `PairPartial`), and the four are among the 48 that are safe on one record only. In three more a message mints an entry key and has a key among its inputs; each message of those has each entry key, so way 1 keeps them (`MintedAbove`, safe with `transfer`, and two of the 48). An earlier form of this paragraph said "six protocols do not"; that counted two of those three, and it was wrong. 349 protocols have one entry key, six have two, and one has none.

