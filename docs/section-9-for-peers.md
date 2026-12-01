# Section 9 for the peer model: a draft

**Status:** draft of 2026-12-01, by Claude, on Richard's word of that day ("Yes, record the peer model as decided and start with section 9"). Richard has not reviewed the text.

**Where it is.** This file is beside `specification.md` and not in it. The reference engine and its vectors are for section 9 as it stands, for one record of a whole enactment. When the engine follows this draft, the text moves into the specification.

**What it rests on.** The properties `UNI-1` and `UNI-2` at the end are argued. Nobody has proved them. They are in the eleventh proof question, `theory/peer-records-proof-question.md`, which is not sent.

**What was read.** The LoST paper, sections III-A to III-G, in the platform's transcription (`docs/theory/lost_paper.md` of the platform checkout), not in the PDF. And `src/flint/verifier/history.py`, which has LoST's rules for the history of one role and which the safety search uses.

This file gives each rule of section 9 that changes, in full. A rule that it does not name stays as it is in `specification.md`.

## The model in five sentences

1. Each agent that takes part in an enactment keeps a record of it: the seed, the messages that it sent and the messages that it received.
2. An agent sends a message when the engine accepts the transaction for the agent's own record. The accepted outcome is the message that the agent passes on.
3. The receiver gives that message to the engine with its own record. The message can arrive late, after a later message, or more than once.
4. No place has the whole enactment, and no rule needs an order between two agents.
5. A caller can keep the messages of two or more agents in one record. The rules are the same, because each rule that asks what a role knows reads only the messages that the role sent or received.

## What changes, rule by rule

| Rule | | In one line |
|---|---|---|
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

Note: in LoST each agent keeps its own history of the messages that it sent or received (LoST III-A). A record of one agent is that history. When a record has the messages of several agents, what a role has seen is the part of the record that an agent with that role would have.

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

Note: for a record that has only the messages of the sender, no transaction has the outcome `conflict`: a row with a value for an output makes the output known, and OUT-8 refuses the transaction before this rule. Basis: argued (claim 2 of the eleventh proof question).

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

## 9.7 Whether a record is done

`DON-1` and its terms stay as they are. These notes are new.

Note: the answer is about the record that is given. For a record that has each message of the enactment, the answer is the answer for the enactment.

Note: a record of one agent can lack a message that the agent did not send or receive. Then the answer for that record can be `false` when the enactment is complete, and it can stay `false`. LoST does not require that an agent knows that an enactment is complete (LoST III-G). A protocol in which an agent must know has a message that tells it.

Note: the answer for a record of one agent can be `true` when another agent has started a part of the enactment that this agent has not seen.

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

**UNI-2.** Let a protocol be safe (section 8.3, as it will be written for this model). Let each agent keep a record, each with an equal seed; let each agent send only what its engine accepts for its record; and let each sent message be received at any later time, in any order, any number of times, or never. Then no sent message has the outcome `conflict` or the reason `another seed`. And for each two of the records, the list that has each slot of the two, once, is the list of slots of a record that keeps each rule of section 9.1.

Basis of the two: argued. The eleventh proof question asks for the proofs.

## Choices that Claude made in this draft

None was put to Richard as a question. Each can be changed.

1. **The draft is beside the specification**, for the reason at the top.
2. **One form of record, for one agent and for several.** The rule of "what a role has seen" stays, so a record that has the messages of several agents needs no rule of its own.
3. **`conflict` is a second value, compared at the keys of the home.** LoST compares on each key that two messages share. The section as it stands compares at the home, and so does the old `OUT-10`.
4. **A second production with an equal value is not reported.** The old `OUT-10` reported it, on one record of the whole enactment. An agent that has only its own messages cannot see it, and LoST does not report it. A record of several agents could; this draft does not ask it to, so that each record has the same rule.
5. **`OUT-11` goes whole.** A form that reads only what the sender has seen is possible: "a role does not mint an entry key that it has seen a value for". It would keep "one of many rounds is chosen" for a protocol in which one role makes the choice. It is left out because the safety search does not have it; with it, the engine would refuse sends that the search examines.
6. **The slots keep the order in which the record got them.** The other way is one fixed order for the slots, so that two records with the same slots are equal as JSON. It needs an order for the values of keys, and no rule needs it.
7. **A received message with another value for an external parameter is `refused`, with `another seed`.** It is the same case as another value for an external key, which `OUT-7` refuses.
8. **Receiving checks nothing about what a role knows**, as in LoST. Whether the sender could send the message is the sender's engine's answer.
