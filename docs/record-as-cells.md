# The record as cells: a draft

**Status:** draft of 2026-12-01, by Claude, on Richard's word of that day ("Yes, draft it", to "Write the draft of the record as cells, in sorted order?"). **Built the same day** (Richard: "Yes, build it", after the proof reader's answer): the rules below moved into `specification.md`, and the engine, its vectors, the examples, the driver and the reference verifier follow them. The specification is now the place to read and to change a rule. What stays only here: the measurements, what is given up, the choices that Claude made, and what was run on the draft. Richard has not reviewed the text.

**Where it is.** This file is beside `specification.md`. It gives each rule of section 9 that changes, in full. A rule that it does not name stays as it is in `specification.md`.

**What it is for.** Point 4 of the main thrust (`founding.md`): "The record holds what the rules need, and then it is made compact." The record of section 9.1 has each value of a message in the slot of that message. A value that five messages have is in the record five times. In this draft the record has each value once.

**What it rests on.** The proof reader answered the question on 2026-12-01: `theory/compact_record_proofs.md`. The two forms say the same, the next record exists and is one, and no decision of an engine changes: proofs by hand, by the proof reader, and no machine checked them. One statement of this draft was false and is corrected in place (`UNI-1`, below). A reading of this draft was run on 2,779 records that the reference engine made (`experiments/compact_record/draft_checks.py`), and the proof reader ran her own check on records in cells that no engine made (`experiments/compact_record/proof_reader/`).

**Corrected after the answer, 2026-12-01.** (1) `UNI-1` said that two records with the same rows are equal. A row does not say which message it is of: two messages can have the same row (`NameOnly`). And the sentence asked only that the rows of the one are rows of the other. It now speaks of the message and the row, in both directions. (2) The reading in the experiment compared the values of keys with the equality of the host language, which has `true` equal to `1` (`JsonRound`). The rules of this draft were right; `REC-20` now names the equality of section 6, and a note says why. No rule changed.

**What was read.** The LoST paper, section III-C and the start of III-E, in the platform's transcription (`docs/theory/lost_paper.md` of the platform checkout), not in the PDF.

## The form in five sentences

1. A record has the seed, the values of the entry keys, and a list of cells.
2. A cell is for one set of values of the keys that are not entry keys.
3. A cell has the values that live at those keys, each under the name of its parameter, and the names of the messages that the agent sent or received at those keys.
4. A value is in the record once, in the cell of the keys of its home.
5. The cells and the names are in one fixed order, so two records with the same messages are equal.

## Example

A protocol with the entry key `id` and the key `round`, which the message `Offer` mints. The home of `item` and of `deal` is `id`. The home of `price` and of `answer` is `id` and `round`.

```
buyer  -> seller.Open   { out id; out item; }
seller -> buyer.Offer   { in id; in item; out round; out price; }
buyer  -> seller.Answer { in id; in round; in item; in price; out answer; }
buyer  -> seller.Close  { in id; in item; out deal; }
```

The record of the buyer after two rounds, as section 9.1 has it now:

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

The same record in this draft:

```json
{"protocol": "sha256:0cf8…",
 "seed": {},
 "entry": {"id": "h-17"},
 "cells": [
  {"keys": {},               "values": {"deal": "none", "item": "lamp"},              "messages": ["Close", "Open"]},
  {"keys": {"round": "r-0"}, "values": {"answer": "too high", "price": "140.00"},    "messages": ["Answer", "Offer"]},
  {"keys": {"round": "r-1"}, "values": {"answer": "too high", "price": "139.00"},    "messages": ["Answer", "Offer"]}]}
```

A protocol that has entry keys only has one cell: the values, and the names of the messages.

## Measured

Bytes of the canonical JSON of the record. Each record was made with the reference engine.

| Record | Messages | Now | In cells |
|---|---|---|---|
| Returns desk, rejected | 2 | 563 | 435 (77%) |
| Returns desk, refunded | 6 | 988 | 522 (52%) |
| Returns desk, escalated | 7 | 1,313 | 668 (50%) |
| A negotiation, 10 rounds | 22 | 5,230 | 1,429 (27%) |
| A negotiation, 100 rounds | 202 | 48,484 | 11,311 (23%) |

- One more round of the negotiation is about 480 bytes now and about 110 bytes in cells.
- Over all the 2,779 records of the run below, the cells are 78% of the bytes. Most of those records are of walks: a few messages each, with short values.
- After a general compressor the two forms are closer: for 300 rounds, 2,692 bytes against 1,375; for the refunded run, 372 against 344 (measured once, with a script that is not kept). The gain is in the record that an engine reads at each call, more than in the record on a disk.
- A smaller form is possible: numbers in place of the names of members and messages. This draft does not take it. Nobody could read the record, and a compressor does that work for a caller that wants it.

## What changes, rule by rule

| Rule | Now | In this draft |
|---|---|---|
| `REC-1` | three members: `protocol`, `seed`, `slots` | four members: `protocol`, `seed`, `entry`, `cells` |
| `REC-2`, `REC-3`, `REC-9` | | stay |
| `REC-4` | `slots` is a list of slots | `cells` is a list of cells |
| `REC-5` to `REC-8`, `REC-12` | the members of a slot | go; a slot is not an object of the record |
| `REC-11` | one value for each entry key | goes: the form has one place for the value |
| `REC-13` | one value for a parameter under the keys of its home | goes: the form has one place for the value |
| `REC-14` | no two equal slots | goes into `REC-22`: a name is in a cell once |
| `REC-15` to `REC-22` | | new: the entry keys, the cell, and the order |
| `REC-10` | refuses for `REC-1` to `REC-8`, `REC-11` to `REC-14` | refuses for `REC-1` to `REC-4`, `REC-15` to `REC-22` |
| section 9.3 | the row of a slot is the members of the slot | the row of a slot is read from the cells |
| `OUT-5`, `OUT-7`, `OUT-9`, `RCV-5` | name the members of a slot | name the row of a slot; the content stays |
| `ENG-2` | one more slot at the end | the record with one more slot |
| `ORD-3`, `ORD-5` | the order of the slots is the order of arrival | the text stays; the order of the slots is the order of the cells |
| `ORD-4` | the slots are in the order of arrival | goes: `REC-22` gives the order |
| `UNI-1` | two orders of the slots give equal answers, but for two lists | two records with the same messages, each with the same row, are equal |
| `UNI-2` | "the list that has each slot" | "the record that has each slot"; the content stays |
| section 10.4 | a vector has a record | the same, in the new form |
| Appendix A | | one row changes: the state of an enactment |

No rule that accepts or refuses a message changes what it decides.

## 9.1 The record

A record is what one caller has of one enactment. A record is a JSON object.

**REC-1.** A record MUST have exactly four members: `protocol`, `seed`, `entry` and `cells`. [ours]

`REC-2` and `REC-3` stay.

**REC-15.** The member `entry` MUST be an object. If `cells` has no item, `entry` MUST have no member. Otherwise `entry` MUST have one member for each entry key of the protocol that is not external, under the name of the key, and no other member. [ours]

**REC-4.** The member `cells` MUST be a list. Each item of the list MUST be a cell. [ours]

A cell has what the record has at one set of values of the keys that are not entry keys. A cell is a JSON object. Four terms:

| Term | Definition |
|---|---|
| cell keys of a message | The keys of the message that are not entry keys. |
| cell keys of a parameter | For a non-key that is not external: the keys of its home that are not entry keys. |
| slot | A name under `messages` of a cell, with that cell. The message of the slot is the message of that name. |
| keys of a slot | A value for each key of the message of the slot: the value in the seed, for an external key; the value under `entry`, for another entry key; the value under `keys` of the cell, for each other key. |

**REC-16.** A cell MUST have exactly three members: `keys`, `values` and `messages`. `keys` and `values` MUST be objects. `messages` MUST be a list. [ours]

**REC-17.** Each item of `messages` MUST be the name of a message of the protocol. The names under `keys` of the cell MUST be the cell keys of that message: each of them, and no other name. [ours]

**REC-18.** Each name under `values` MUST be the name of a parameter of the protocol that is not a key and is not external. The names under `keys` of the cell MUST be the cell keys of that parameter: each of them, and no other name. [ours]

**REC-19.** A cell MUST have one or more item in `messages`, or one or more member under `values`. [ours]

**REC-20.** For each slot of the record, and for each input and each output of its message that is not a key and is not external, the record MUST have a value for the parameter at the keys of the slot. The record has a value for a parameter at keys *K* when it has a cell whose `keys` has, for each cell key of the parameter, a value that is equal to the value of *K* (section 6), and no other member, and that cell has the parameter under `values`. [LoST III-C]

**REC-21.** For each cell and each parameter under its `values`, the record MUST have a slot that has the value. A slot has the value when its message has the parameter as an input or as an output, and the keys of the slot have, for each name under `keys` of the cell, an equal value (section 6). [ours]

**REC-22.** Each cell MUST come before the next cell of the list, in this order: a cell with fewer members under `keys` comes first; two cells with the same number are in the order of the canonical JSON of their `keys` (RFC 8785), the two texts compared as section 7.3 compares names. Each item of `messages` MUST come before the next item, in the order of names (section 7.3). [ours]

`REC-9` stays, for each value in the seed, under `entry` and in a cell.

**REC-10.** If a record breaks one of the rules REC-1 to REC-4, or one of the rules REC-15 to REC-22, an engine MUST refuse the record. For such a record, an engine MUST NOT return an outcome, a record or a list of message templates. [ours]

Note: each message has each entry key (MSG-9). Thus the keys of a message are the entry keys and its cell keys, and the home of a parameter has each entry key.

Note: `REC-22` asks that each item comes before the next. Thus no two cells have equal `keys`, and no name is twice in a cell.

Note: two cells are at the same place when their `keys` are equal by section 6. That is when the canonical JSON of the two is the same text, which is what `REC-22` compares. An engine does not use the equality of its host language for this. Example: for a key of the type `JSON`, the values `true` and `1` are two values, and their cells are two cells; in some languages the two are equal. Basis: found by the proof reader, 2026-12-01, in the reading of the experiment (`JsonRound` of `theory/compact_record_proofs.md`).

Note: the cell with no key is first. It has the values whose home is the entry keys alone.

Note: a cell can have values and no message. Example: the seller of the example above received `Answer` of the round `r-0`, and nothing else. Its record has `item` in the cell with no key, and that cell has no message.

```json
{"protocol": "sha256:0cf8…",
 "seed": {},
 "entry": {"id": "h-17"},
 "cells": [
  {"keys": {},               "values": {"item": "lamp"},                             "messages": []},
  {"keys": {"round": "r-0"}, "values": {"answer": "too high", "price": "140.00"},    "messages": ["Answer"]}]}
```

Note: a record does not have a value twice, so it cannot have two values for a parameter under the keys of its home, and it cannot have two values for an entry key. A caller cannot write such a record in this form. `REC-11` and `REC-13` were rules for that, and they go.

Note: a record does not have the value of an external parameter in a cell. The seed has it.

Note: `REC-20` and `REC-21` say that the values and the messages of a record fit: each message has its values, and each value is in a message. No engine makes a record that breaks one of them (ENG-2). A caller can make one, for example when it takes a name out of a cell by hand.

Note: the order of the cells and of the names is not the order in which the record got its messages. A record does not say that order.

Note: the order of `REC-22` compares texts. It is not the order of numbers: for a key of a number type, the cell of 10 comes before the cell of 9.

The notes of section 9.1 on a changed record, on a record before the first message, on which agent keeps a record, and on the sender and the time stay. "A record with an empty list of slots" becomes "a record with no cell".

## 9.3 What a role knows

One row of the table changes, and one gets a second sentence.

| Term | Definition | Source |
|---|---|---|
| row of a slot | The keys of the slot. And for each input and each output of the message of the slot that is not a key: the value in the seed, when the parameter is external; otherwise the value that the record has for the parameter at the keys of the slot (REC-20). | LoST III-C |
| rows of the record | The row of the seed, and then the row of each slot. The slots are in the order of their cells, and the slots of one cell are in the order of its `messages`. | ours |

"What a role has seen", "value that a role has seen", "candidate", "agrees" and "knows" stay as they are. Each is said with rows.

Note: the row of a slot has the members that `keys`, `in` and `out` of the slot had in section 9.1 as it was.

## 9.4 The outcome

**OUT-5.** If the record has a slot of the same message whose row has, for each key of the message and for each output that is not a key, a value that is equal to the value of the transaction, the outcome MUST be `duplicate`. Equality is the equality of section 6, after each value is put in its normal form. [LoST III-E, Algorithm 1, lines 5 to 6]

**OUT-7.** The second sentence becomes: "The value that the record has for a key is the value in the seed, or else the value under `entry`." The rest stays.

**OUT-9.** The last sentence becomes: "`message` is the message of the slot that has the other value, and `keys` is the keys of that slot." The rest stays.

`OUT-10` stays. A collision is with a slot, and each slot whose row has the other value gives one collision, as now.

## 9.5 The next record

`ENG-1` stays.

**ENG-2.** If the outcome is `accepted`, the function MUST return the record that keeps the rules of section 9.1 and that has the slots of the record and one more: the slot of the message of the outcome, with the row that has the members of `keys`, `in` and `out` of the outcome. The members `protocol` and `seed` MUST NOT change. [ours]

Note: there is one such record (UNI-1).

Note: the function reads the protocol: it needs the entry keys and the home of each parameter. In section 9.5 as it was, the function did not read the protocol.

Note: a value of the outcome that the record already has is not written again. It is equal to the value of the record, because the outcome is `accepted` and not `conflict` (OUT-10).

## 9.8 The order of each list

`ORD-3` and `ORD-5` keep their text. "The order of their slots in the record" and "the order in which the rows that the role has seen have them" are now the order of section 9.3: by cell, and in a cell by name.

`ORD-4` goes. `REC-22` gives the order of a record.

## 9.9 Receiving a message

**RCV-5.** The third case becomes: "`duplicate`, if the record has a slot of the message whose row has, for each key, each input and each output of the message, a value that is equal to the value of the sent message". The rest stays.

A sent message keeps its form (`RCV-1`): it has each value of its message. Only the record changes.

## 9.10 Two properties

**UNI-1.** Let two records keep each rule of section 9.1, and let them have the same protocol and equal seeds. The two records are equal if, and only if, the one has a slot of a message with a row exactly when the other has a slot of that message with an equal row.

Note: thus the record of an agent does not depend on the order in which the agent got its messages, and each function of an engine gives the same answer, with each list in the same order.

Note: the message of a slot is part of the statement. Two messages can have the same row. Example: the messages `A` and `B` each have the key `t` and no other parameter. A record with `A` alone and a record with `B` alone have one slot each, with equal rows, and they are two records: a transaction of `A` is a `duplicate` for the first, and the second accepts it.

**UNI-2.** The last sentence becomes: "And for each set of the records that have equal values for each entry key, there is a record that keeps each rule of section 9.1 and whose slots are the slots of those records; giving each slot of one of the records to an engine with another, as a sent message, in any order, has the outcome `accepted` or `duplicate` each time." The rest stays.

Basis of `UNI-1`: proved: a proof by hand, by the proof reader, 2026-12-01 (`theory/compact_record_proofs.md`, sections 2 and 3), with the sentence as it is here. The sentence of the first draft, about rows without their messages, is refuted there (`NameOnly`). No machine checked the proof. run: `experiments/compact_record/draft_checks.py`: for each of 2,779 records, the accepted messages in three orders give equal records; and `NameOnly`.

## Appendix A

In A.3, the row "The state of an enactment" gets one more sentence in the column for this document, and its reason one more:

- "A record has each value once, under its parameter and the keys of its home, and the names of the messages that the agent sent or received."
- LoST keeps a relation for each message schema, with a tuple for each message, and does not keep the relation of the protocol (LoST III-C). The record of this draft has, of the relation of the protocol, the part that the agent has seen, and which messages brought it.

The marks of `REC-13` [LoST III-A] and `REC-14` [LoST III-E, Algorithm 1, lines 5 to 6] go with the two rules. Their content stays in `OUT-10` and in `OUT-5` and `RCV-5`.

## What is given up

1. **The order of arrival.** A record no longer says in which order the agent got its messages. No rule that accepts or refuses a message reads that order (the present `UNI-1`, proved by hand by the proof reader, 2026-12-01). Two rules use it to order a list in an answer; they order by cell and by name now. A caller that wants a log keeps the messages that it sent and received.
2. **A message on one line.** To see what `Answer` of the round `r-0` had, a reader needs the protocol: it says which parameters `Answer` has.
3. **A function that only adds to a list.** The function of section 9.5 reads the protocol now. It no longer adds one item at the end of a list.
4. **The shape of LoST's store.** LoST keeps one tuple for each message. Appendix A says so.

## What was run

`experiments/compact_record/draft_checks.py`, with its output in `experiments/compact_record/results.txt`. The script has a reading of the rules of this draft, written from this text and not from the engine.

| Records | How many |
|---|---|
| the records of the engine's vectors that the engine does not refuse | 19 |
| the recorded runs of the returns desk | 3 |
| a negotiation with 2, 10 and 100 rounds, made with the engine | 3 |
| each record of each agent in the walks of `tests/verdict/test_peer_verdict.py`: its 51 protocols, and six protocols of `tests/wire/vectors/rounds.json` whose keys are not a tree | 2,754 |

For each of the 2,779 records:

1. The record, turned into cells, keeps each rule of this draft. The rows of the slots that are read from the cells are the slots of the record.
2. The reference engine says the same for the record and for those slots: whether it is done, and the message templates of each role.
3. The accepted messages, given to the next record of this draft in the order of the record, in the reverse order and in an order drawn at random, make equal records.

And each of the rules `REC-1` and `REC-15` to `REC-22` is broken by a record that the script writes, 15 records in all. For each, the reading names that rule and no other.

Since the answer, the script also runs three of its cases: two rounds at `true` and at `1` are two cells; a message at `true` with its value at `1` breaks `REC-20` and `REC-21`; and two records with equal rows and two messages are two records. The first two failed in the reading as it was sent to the proof reader.

The proof reader's own check (`experiments/compact_record/proof_reader/check.py` and `rule_witnesses.py`, as she sent them, with the reading as it was): 86 valid records in cells that are written directly and not made by an engine, twelve of them records that no run reaches; 642 transactions and 716 received messages, each given to the reference engine for the slots in two orders; 340 next records; and for each of the rules `REC-15` to `REC-22`, a record that breaks that rule and keeps the seven others. Claude ran both scripts, in isolation and again from where they are filed; the output of each is equal to the output that she sent.

Not run: an engine that reads a record in cells. There is none yet. The proof reader's check and the run above ask the reference engine about the slots that are read from the cells.

## Choices that Claude made in this draft

| Choice | Other ways | Why this one |
|---|---|---|
| The entry keys are under `entry`, once | each cell has them; they are among the values of the first cell | a record has one value for each (the present `REC-11`); a key is not a value of a cell |
| An external entry key is in the seed only | also under `entry` | one place for one value |
| A cell is an object with `keys`, `values` and `messages` | cells within cells, by the tree of the keys | the keys of a protocol do not have to be a tree (a message can have two keys of which neither is above the other); a flat list has no such condition |
| The cell with no key is first; then by the canonical JSON of the keys | by the canonical JSON alone | with the canonical JSON alone, the cell with no key is last |
| A cell with no message and no value is refused (`REC-19`) | allowed | two records with the same messages are then equal |
| A value that no message has is refused (`REC-21`) | allowed and not read | the next record would find a value in the place where it writes one; fail loud |
| The word "slot" stays, for a name in a cell | a new word | the rules of sections 9.3 to 9.10 keep their text |
| New identifiers `REC-15` to `REC-22`; `REC-5` to `REC-8` and `REC-11` to `REC-14` are not used again | number the rules again | an identifier that was in use does not get a second meaning |
| The names of members and of messages stay text | numbers | a person can read the record |

## What there is to build, if Richard says so

1. Section 9.1 of the specification, and the sentences of sections 9.3 to 9.10, 10.4 and Appendix A that this draft names.
2. The engine: where a record is read (the rules of section 9.1), and the function of the next record. What the engine decides does not change. The place of a cell is compared with the equality of section 6, in each lookup.
3. The 85 vectors of the engine, the recorded runs of the returns desk, and the tests that write a record by hand.
4. The driver and the reference verifier, where they make a record.
