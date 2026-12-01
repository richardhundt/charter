# A question for the proof reader: the record as cells

Drafted 2026-12-01 by Claude, for the draft `../record-as-cells.md`. Richard sent it to the proof reader that day, and it was answered that day in `compact_record_proofs.md`: claims 1, 2, 4 and 5 hold; claim 3 fails as it is written below, for rows without the names of their messages (`NameOnly`), and holds for pairs of a message name and a row, with equality asked in both directions; each of the nine candidates keeps the representation; none of the rules C-15 to C-22 follows from the other seven. The answer also found a defect in the reading of the experiment (`JsonRound`). The text below is the question with the claims as they were sent. One part is not as it was sent: the section "The model: what the engine reads" had the rules in short when the question went out, and Claude put them in full afterwards (Richard: "Sorry, I saw you amendment too late!"). The proof reader read the rules in the working checkout: her proofs cite the specification and the draft by line.

## What is being considered

An engine is a pure function of a record. A record is what one agent has of one enactment: the seed, and the messages that the agent sent or received. Today the record is a list of slots, one for each message, and a slot has each value of its message. A value that five messages have is in the record five times.

The draft writes the record in another form. A value is in the record once, under its parameter and the keys of its home. The messages are names. The draft says that the two forms say the same thing, that the new form has one record for one set of messages, and that no decision of the engine changes. Each of the three rests on an argument of Claude's. This question asks for them.

It does not ask whether the rules of the engine are right. They were asked in the eleventh, the twelfth and the thirteenth question, and they do not change. They are given in full below, so that this question can be read alone.

## The model: the protocol

A **protocol** has roles, parameters and messages. A parameter is a **key** or a **non-key**, and is **external** or not. A message has a name, a sender and a receiver, which are two different roles, and a list of parameters, each adorned `in`, `out` or `nil`. A message has each parameter at most once. Two messages have two names.

- An **input** of a message is a parameter that it adorns `in`. An **output** is a parameter that it adorns `out`.
- The **keys of a message** are the keys among its inputs and outputs. Each message has one or more keys. No message adorns a key `nil`.
- An external parameter is `in` in every message that has it. Each parameter that is not external is an output of one or more messages (`MSG-7`).
- An **entry key** is an external key, or a key that is an output of a message that has no key among its inputs.
- A **required parameter** is a non-key that is not private and not nilable.

**Key integrity** (`MSG-8`; every protocol has it). For each non-key `p` that is not external: (1) all the messages that have `p` as an output have the same keys, the **home** `H(p)`; (2) each message that has `p` in its list, with any adornment, has `H(p)` among its keys.

**Each message has each entry key** (`MSG-9`; every protocol has it). Each message has each entry key of the protocol among its parameters, as an input or as an output.

No other condition is put on the keys. They do not have to form a tree: a message can have two keys of which neither is minted under the other, and a key can be an output of two messages that have different keys.

**Values.** Each parameter has a type. Two values of a type are equal or not (section 6 of the specification). A record has each value in its normal form. Take as given, and do not prove: two values in their normal form are equal exactly when their canonical JSON (RFC 8785) is the same text.

## The model: the record as it is (form S)

A record of form S is an object with three members.

- `protocol`: the hash of the protocol.
- `seed`: one value for each external parameter, and no other member.
- `slots`: a list of slots.

A **slot** has four members. `message` is the name of a message. `keys` has one value for each key of the message. `in` has one value for each input of the message that is not a key. `out` has one value for each output of the message that is not a key. None has another member.

The **row of a slot** is the members of `keys`, `in` and `out` together: a value for each parameter of the message that is not adorned `nil`.

A record of form S is **valid** when it keeps these three rules.

- **S-11.** For each entry key, the values that the record has for it are equal: the value in the seed, when the key is external, and the value in `keys` of each slot.
- **S-13.** For a non-key `p` that is not external: if two rows each have a value for `p`, and have equal values for each key of `H(p)`, the two values of `p` are equal. For an external non-key `p`: each row that has a value for `p` has the value of the seed.
- **S-14.** No two slots are equal. Two slots are equal when they have the same message and equal values under `keys`, `in` and `out`.

The order of the slots is the order in which the record got them.

## The model: the record in cells (form C)

Two terms. The **cell keys of a message** are its keys that are not entry keys. The **cell keys of a non-key `p`** that is not external are the keys of `H(p)` that are not entry keys.

A record of form C is an object with four members.

- `protocol` and `seed`: as in form S.
- `entry`: an object.
- `cells`: a list of cells.

A **cell** has three members: `keys`, an object; `values`, an object; `messages`, a list of names.

A **slot** of a record of form C is a name under `messages` of a cell, with that cell. The **keys of the slot** have a value for each key of the message of that name: the value in the seed, for an external key; the value under `entry`, for another entry key; the value under `keys` of the cell, for each other key. The record **has a value for `p` at keys `K`** when it has a cell whose `keys` has, for each cell key of `p`, the value of `K`, and no other member, and that cell has `p` under `values`. The **row of the slot** is the keys of the slot and, for each input and each output of the message that is not a key: the value in the seed, when the parameter is external; otherwise the value that the record has for the parameter at the keys of the slot.

A record of form C is **valid** when it keeps these eight rules.

- **C-15.** If `cells` is empty, `entry` has no member. Otherwise `entry` has one value for each entry key that is not external, and no other member.
- **C-16.** Each cell has exactly the three members.
- **C-17.** Each item of `messages` of a cell is the name of a message, and the names under `keys` of the cell are exactly the cell keys of that message.
- **C-18.** Each name under `values` of a cell is a non-key that is not external, and the names under `keys` of the cell are exactly the cell keys of that parameter.
- **C-19.** Each cell has one or more item in `messages`, or one or more member under `values`.
- **C-20.** For each slot, and each input and each output of its message that is not a key and is not external, the record has a value for the parameter at the keys of the slot.
- **C-21.** For each cell and each `p` under its `values`, there is a slot whose message has `p` as an input or as an output, and whose keys have an equal value for each name under `keys` of the cell.
- **C-22.** Each cell comes before the next cell: a cell with fewer members under `keys` comes first, and two cells with the same number are in the order of the canonical JSON of their `keys`. Each item of `messages` comes before the next, in a fixed order of names. "Before" is strict: no two cells have equal `keys`, and no name is twice in a cell.

**From form S to form C.** For a valid record `R` of form S, `cells(R)` is the record of form C that is made in this way. `protocol` and `seed` are those of `R`. `entry` has, for each entry key that is not external, the value that `R` has for it, when `R` has a slot; it is empty when `R` has none. For each slot of `R`: the name of its message is under `messages` of the cell whose `keys` are the values of the cell keys of the message; and for each member of `in` and `out` that is not external, the value is under `values` of the cell whose `keys` are the values, in the slot, of the cell keys of the parameter. A cell is made when a name or a value is put in it. The cells and the names are put in the order of C-22.

## The model: what the engine reads

Each rule below is said with **rows**. It is given here for form S, as the thirteenth question gave it. For form C the same text is read with the slots and the rows of form C; the three places where the text names a member of a slot of form S are given after it.

**The row of the seed**: the members of the seed; a protocol with no external parameter has none.

**What a role has seen**: the row of the seed, and the row of each slot whose message has the role as its sender or as its receiver.

**The value that a role has seen for a parameter at keys.** For a non-key `p`, a role and a set `K` of values of keys. If `p` is external: the value in the seed. Otherwise, if `K` has a value for each key of `H(p)`: the value of `p` in a row that the role has seen, when that row has a value for `p` and has the value of `K` for each key of `H(p)`. In every other case the role has seen no value.

**A transaction** of a message `m`: `keys`, with a value for each key that is an input of `m`; and `out`, with a value for each output of `m`, minted keys included. It has no value for an input that is not a key.

**The candidate** of a transaction: the value of each key of `m`; the value of each output; and, for each input `p` that is not a key, the value that the sender of `m` has seen for `p` at the keys of the candidate, when it has seen one.

**Agrees.** A row agrees with a candidate of `m` when this is true for each parameter of `m` that the row has a value for, leaving out each parameter that `m` adorns `nil` and each output of `m` that is not a key: the candidate has a value for the parameter, and the two values are equal.

**Knows.** A role knows a parameter for a candidate when one of the rows that the role has seen has a value for the parameter and agrees with the candidate.

**Collides.** A slot collides with a message (the candidate of a transaction, or a sent message) on a parameter `p` when: `p` is a non-key that is not external; the message has a value for `p`, as an input or as an output; the row of the slot has a value for `p`; the row and the message have equal values for each key of `H(p)`; and the two values of `p` are not equal.

**The outcome of a transaction** `x` of `m` for a record `R` is the first of these that applies.

1. `malformed`: `x` has not the form above, or a value is not of the type of its parameter. This reads only `x`.
2. `refused`, another enactment (`OUT-7`): for an entry key of `m`, the record has a value (in the seed, or else in `keys` of the first slot that has the key), and that value is not equal to the value in `x`.
3. `duplicate` (`OUT-5`): the record has a slot with the same message, with `keys` equal to the keys of `x`, and with `out` equal to the outputs of `x` that are not keys.
4. `refused`, with reasons (`OUT-8`), when one or more parameter of `m` gives a reason. The rows are those that the sender of `m` has seen. An `in` that the sender does not know for the candidate gives `unknown`. An `out` that the sender knows for the candidate gives `already known`. A `nil` that the sender knows for the candidate gives `must be unknown`.
5. `conflict` (`OUT-10`): one or more slot of the record collides with the candidate.
6. `accepted`, with `keys` (each key of `m`), `in` (the value of each input that is not a key, as the sender has seen it) and `out` (each output that is not a key).

**A sent message** has the message name, `keys`, `in` and `out` of an `accepted` outcome.

**The outcome of a sent message** `t` of `m` for a record `R` (`RCV-5`) is the first of these that applies. It reads no role.

1. `malformed`: `t` has not the form of a slot of `m`, or a value is not of the type of its parameter.
2. `refused`: another enactment, as in step 2 above, for each entry key among the keys of `t`; or another seed (`OUT-12`), when `t` has a value for an external non-key that is not equal to the value in the seed.
3. `duplicate`: the record has a slot equal to `t`.
4. `conflict`: one or more slot of the record collides with `t`.
5. `accepted`, with the members of `t`.

**The next record** of a record and an `accepted` outcome, of a transaction or of a sent message. In form S: the record with one more slot at the end, which has the message, the `keys`, the `in` and the `out` of the outcome.

**The message templates of a role** `r` for a record (`TPL-3`): one template for each message `m` and each choice `K` for which all of these are true. (1) The sender of `m` is `r`. (2) `K` has one value for each key that is an input of `m`, and each value is a value that a row that `r` has seen has for that key. (3) For each input of `m` that is not a key, `r` has seen a value at `K`. (4) For the candidate that has `K`, the values of (3), no value for a non-key output, and, for each entry key that `m` mints and that the record has a value for, that value: no parameter of `m` gives a reason. The template has `m`, `K`, the values of (3), and the names of the outputs of `m`.

**Done** (`DON-1`), about one record. A record has a **task** when one row has a value for each entry key. A **binding**: the values that one row has for the keys of the protocol, for a row that has a value for one or more entry keys. The **joined bindings**: the smallest set that has each binding, and that has the union of each two of its members that are equal on each key that both have. A **whole binding**: a joined binding that has a value for each key of the protocol. A required parameter is **bound** in a whole binding when it is external, or when a row of the record has a value for it and has, for each key of its home, the value of the whole binding. The answer is `true` when the record has a task and: (1) it has one or more whole binding; (2) each required parameter is bound in each whole binding; (3) for each binding, a whole binding has an equal value for each key of the binding. In every other case it is `false`.

**For form C**, three places change their words, and nothing else.

- Another enactment: the value that the record has for an entry key is the value in the seed, or else the value under `entry`.
- Duplicate: the record has a slot of the same message whose row has an equal value, for a transaction for each key and each output of `x`, and for a sent message for each key, input and output of `t`.
- The next record: the valid record of form C whose slots are those of the record and one more, the slot of the message of the outcome with the row that has the `keys`, the `in` and the `out` of the outcome.

**Where an order is read.** The order of the rows is read in two places only, each to put a list of an answer in an order: the slots that a `conflict` names, and the values that the message templates offer for a key. In form S the order of the rows is the order of the slots. In form C it is the order of the cells, and in one cell the order of `messages`.

## The claims

1. **A slot is named by its message and its keys.** In a valid record of form S, no two slots have the same message and equal values for each key of the message.
2. **The two forms say the same.** (a) For each valid record `R` of form S: `cells(R)` is a valid record of form C, and the rows of its slots are the rows of the slots of `R`, each once. (b) For each valid record `Q` of form C: the seed of `Q` and the list of the rows of its slots, each as a slot of form S, in any order, is a valid record `R` of form S, and `cells(R)` is `Q`.
3. **One record for one set of messages.** Two valid records of form C that have the same protocol, equal seeds and the same rows of slots are equal: the same cells, in the same order, with the same values and the same names.
4. **The next record exists.** Let `Q` be a valid record of form C, and let the engine accept a message for it, as a transaction of a sender or as a received message. Then there is a valid record of form C whose slots are those of `Q` and the slot of the accepted message with its row. By claim 3 there is one. In particular: no value of the accepted row has to be put where `Q` has another value, and `entry` does not change when `Q` has a cell.
5. **No decision changes.** For a valid record `R` of form S and a message: the engine's answer for `R` and its answer for `cells(R)` are the same outcome, with the same reasons; the same set of slots in a conflict; the same answer to done; and the same set of message templates for each role. Only the order of the two lists named above can differ.

## Candidate counterexamples

Each is a place where Claude expects a failure to show, if there is one. Claude argued each and found none; only the shapes that the run below has were run. Please try each, and others.

- **`ThirdReader`.** A role receives one message of a round and nothing else. The message has an input whose home is the entry key alone. In form C the value is in the cell with no key, and that cell has no message. Claims 2 (a) and 3, with C-19 and C-21.
- **`Siblings`.** A message has two keys `r` and `s`, each minted under the entry key by another message, and an input `p` with `H(p)` = the entry key and `r`. The slot is in the cell of `r` and `s`; the value is in the cell of `r`. C-21 asks for equal values "for each name under `keys` of the cell" of the value. Claim 2 (b).
- **`TwoParents`.** A key `r` is an output of one message that has the entry key, and of another that has the entry key and `s`. Two slots mint `r` with one value, in two cells. Claims 1 and 2.
- **`NilBeside`.** A message adorns `p` `nil`, and another message with the same keys has `p` as an output. Both are in one record of several agents. The row of the first has no value for `p`; the cell has one. Claim 5, for knowledge and for done.
- **`SameValueTwice`.** Two messages of two names each have `p` as an output, with the same keys, and a record of several agents has both with equal values (the engine accepts the second: a conflict is a second value). The cell has `p` once, and two slots have it. Claims 2 and 4.
- **`KeysOnly`.** A message with keys and no other parameter. Its slot adds a name to a cell and no value. Claim 3, with C-19.
- **`OutsideValue`.** An external non-key is an input of a message. It is in the seed and in no cell. Claim 2, S-13 second sentence.
- **`BeforeTheFirst`.** A record with no slot, for a protocol whose entry key is external, and for one whose entry key is minted. `entry` is empty in both. Claim 4, for the first message, and for a received message that is the first.
- **`MintedEntryLate`.** A protocol with two entry keys that are not external. Each message has both (`MSG-9`). Claim 4: `entry` gets both with the first message.

## Where it is expected to be hard

- Claim 2 (b). It needs that the rows that are read from `Q` keep S-13, which is not a rule of form C: it has to follow from the one place of a value and from key integrity. And it needs that `cells` of those rows has no cell and no value that `Q` lacks, which is what C-19 and C-21 are for.
- Claim 4, for a send in a record of several agents. The sender does not know an output `p`, and another agent's slot in the same record has `p` at the same keys. The engine accepts when the two values are equal. The next record then has one value and two slots that have it.
- Keys that are not a tree, in each claim. Claim 1 uses only key integrity; please confirm that it does not need a tree.

## What was run

`experiments/compact_record/draft_checks.py`, with a reading of the rules C-15 to C-22 that is written from the draft. On 2,779 valid records of form S that the reference engine made (19 of the engine's vectors, 3 recorded runs of an example, 3 of a negotiation with up to 100 rounds, and 2,754 records of single agents from walks of 57 protocols, of which six have keys that are not a tree: the shapes of `Siblings` and `TwoParents` are among them): claim 2 (a) holds for each; the engine gives the same answer to done and the same set of message templates for `R` and for the rows that are read from `cells(R)`; and the accepted messages in three orders give equal records of form C. Not run: claim 2 (b), for a record of form C that no engine made; claim 5 for a transaction or a received message; a record of several agents, but for the 19 of the vectors.

## What to send back

- For each claim: holds, or fails with a protocol and a record. For a claim that holds, the proof.
- For each candidate: the result.
- Whether one of the rules C-15 to C-22 follows from the others.
- Do not change the model to make a proof go through. If a claim needs a condition that is not here, say which.
