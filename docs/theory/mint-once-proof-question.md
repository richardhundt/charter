# A question for the proof reader: a record mints an entry key once

Drafted 2026-11-30 by Claude. Richard sent it to the proof reader that day, and it was answered the same day in `mint_once_proofs.md`: claims 1 to 3 hold, claim 4 shows that completion changes in the two directions, and claim 5 holds for a round key with an infinite domain and fails as written for a finite one. The text below is as it was sent. The answer corrects one thing in it: in the example `ChosenRound`, the record after the five messages has five bindings, not four; the one left out is `{id, r=2}`, of the second `Round`. It is self-contained: every rule asked about is written out below. The rules are the text of `docs/specification.md`, sections 5.5, 8.3, 8.4 and 9.1 to 9.7, as it is in this repository on 2026-11-30. The model is the model of the sixth question (`safe-and-completes-proof-question.md`) with one more step in the outcome, marked **New**. The step is built in the reference engine on top of commit `edcc0f3`. When this was drafted it was in the working tree and not committed; the engine of the sixth answer is the engine at `edcc0f3`.

## What is being considered

The sixth answer (`safe_and_completes_proofs.md`, section 8) showed that the engine accepted a transaction that no message template offers: a message that mints an entry key which the record already has, with the same value. `HeldEntryStamp` is the example.

Richard decided on 2026-11-30 that the engine refuses that transaction ("Yes, build it"). The rule is OUT-11: a record mints an entry key once. It is the last step before `accepted`, so every other outcome stays as it was. The reason for the choice: the other way to close the gap was a rule of the model that refuses the protocol, and that rule takes away something that a protocol can say only in this way. A message of a round can give the enactment its one value of an entry key, so that one of many rounds is chosen (`ChosenRound` below).

The specification now says three things that rest on arguments and on bounded runs, and it leaves one thing open. The claims below ask for the proofs, against the text of section 9 and nothing else.

## The model: the protocol

A **protocol** has roles, parameters and messages. A parameter is a **key** or a **non-key**, and is **external** or not. A message has a sender and a receiver, which are two different roles, and a list of parameters, each adorned `in`, `out` or `nil`. A message has each parameter at most once.

- An **input** of a message is a parameter that it adorns `in`. An **output** is a parameter that it adorns `out`.
- The **keys of a message** are the keys among its inputs and outputs. Each message has one or more keys. No message adorns a key `nil`.
- A message **mints** a key that is one of its outputs.
- An external parameter is `in` in every message that has it. Each parameter that is not external is an output of one or more messages.
- An **entry key** is an external key, or a key that is an output of a message that has no key among its inputs.
- A **round mint** (a word of this question only) is a message that mints an entry key and that has a key which is not an entry key.
- A **required parameter** is a non-key that is not private and not nilable. (Private and nilable are marks on a parameter. No other rule reads them.)

**Key integrity.** For each non-key `p` that is not external: (1) all the messages that have `p` as an output have the same keys, the **home** `H(p)`; (2) each message that has `p` in its list, with any adornment, has `H(p)` among its keys.

Each protocol has key integrity. It is a rule of the model (`MSG-8`): a protocol without it is not made.

## The model: the engine (section 9), with the new step

**A record** has a **seed** and a list of **slots**. The seed has one value for each external parameter. A slot is one accepted message: the name of the message; `keys`, with a value for each key of the message (a minted key is here); and `out`, with a value for each output of the message that is not a key. A slot has no value for an input that is not a key. The slots are in the order in which the messages were accepted.

Values are JSON values of the declared types, each in one normal form. Equality of two values is defined, and it is an equivalence. Nothing below depends on more than that.

**The value of a parameter at keys.** For a non-key `p` and a set `K` of values of keys. If `p` is external: the value of `p` in the seed. Otherwise, if `K` has a value for each key of `H(p)`: the value of `p` in `out` of a slot whose `keys` are equal to `K` on each key of `H(p)`. In every other case `p` has no value at `K`. (The text says "a slot". The sixth answer proves that a reached record has at most one, for the engine without the new step. Claim 1 (d) asks for the same with it.)

**The row of a slot**: each member of its `keys`; each member of its `out`; and, for each input of its message that is not a key, the value of that parameter at the `keys` of the slot. **The row of the seed**: the members of the seed; a protocol with no external parameter has none.

**What a role has seen**: the row of the seed, and the row of each slot whose message has the role as its sender or as its receiver.

**A transaction** of a message `m`: `keys`, with a value for each key that is an input of `m`; and `out`, with a value for each output of `m`, minted keys included. It has no value for an input that is not a key.

**The candidate** of a transaction: the value of each key of `m` (from `keys`, and from `out` for a minted key); the value of each output; and, for each input `p` that is not a key, the value of `p` at the keys of the candidate, when it has one.

**Agrees.** A row agrees with a candidate of `m` when this is true for each parameter of `m` that the row has a value for, leaving out each parameter that `m` adorns `nil` and each output of `m` that is not a key: the candidate has a value for the parameter, and the two values are equal.

**Knows.** A role knows a parameter for a candidate when one of the rows that the role has seen has a value for the parameter and agrees with the candidate.

**The outcome** of a transaction `x` of `m` for a record `R` is the first of these that applies.

1. `malformed`: `x` has not the form above, or a value is not of the type of its parameter. This reads only `x`.
2. `refused`, another enactment (OUT-7): for an entry key of `m`, the record has a value (in the seed, or else in `keys` of the first slot that has the key), and that value is not equal to the value in `x`.
3. `duplicate` (OUT-5): the record has a slot with the same message, with `keys` equal to the keys of `x`, and with `out` equal to the outputs of `x` that are not keys.
4. `refused`, with reasons (OUT-8), when one or more parameter of `m` gives a reason. The rows are those that the sender of `m` has seen. An `in` that the sender does not know for the candidate gives `unknown`. An `out` that the sender knows for the candidate gives `already known`. A `nil` that the sender knows for the candidate gives `must be unknown`.
5. `conflict` (OUT-10): there is a slot whose `keys` are equal to the keys of the candidate on each key that both have, and either `out` of the slot has an output of `m` that is not a key, or the message of the slot mints a key that `m` mints.
6. **New.** `refused`, already minted (OUT-11): `m` mints an entry key, and the record has a value for that key (the seed, or `keys` of a slot, has a member with the name of the key). One reason for each such key.
7. `accepted`, with `keys` (each key of `m`), `in` (the value of each input that is not a key) and `out` (each output that is not a key).

Call the engine with steps 1 to 5 and 7 **E**. It is the engine of the sixth question and of its answer. Call the engine with all seven steps **E'**. The message templates, the next record and done are the same in E and E'.

**The next record** (ENG-2) of a record and an `accepted` outcome: the record with one more slot at the end, which has the message, the `keys` and the `out` of the outcome.

**The message templates of a role** `r` for a record (TPL-3): one template for each message `m` and each choice `K` for which all of these are true. (1) The sender of `m` is `r`. (2) `m` mints no entry key that the record has a value for. (3) `K` has one value for each key that is an input of `m`, and each value is a value that a row that `r` has seen has for that key. (4) Each input of `m` that is not a key has a value at `K`. (5) For the candidate that has `K` and the values of (4), and no value for an output, no parameter of `m` gives a reason. The template has `m`, `K`, the values of (4), and the names of the outputs of `m`.

**Done** (DON-1). These terms are about one record.

- A **task**: a set of values, one for each entry key, that one row of the record has. Two rows with equal values for the entry keys give one task.
- A **row of a task**: a row that has a value for one or more entry keys, and that has the value of the task for each entry key that it has.
- A **binding of a task**: the values that one row of the task has for the keys of the protocol.
- The **joined bindings of a task**: the smallest set that has each binding of the task, and that has the union of each two of its members that are equal on each key that both have.
- A **whole binding**: a joined binding that has a value for each key of the protocol.
- A required parameter is **bound** in a whole binding when it is external, or when a row of the record has a value for it and has, for each key of the home of the parameter, the value of the whole binding.

The answer is `true` when the record has one or more task and, for each task: (1) the task has one or more whole binding; (2) each required parameter is bound in each whole binding of the task; (3) for each binding of the task, a whole binding of the task has an equal value for each key of the binding. In every other case the answer is `false`.

## The definitions of sections 8.3 and 8.4

- A **first record** has no slot. Its seed has a value of the right type for each external parameter.
- A record `B` is **reached from** a record `A` when `B` is `A`, or `B` is a next record of a record that is reached from `A`. A **reached record** is reached from a first record.
- A protocol is **safe** when no transaction has the outcome `conflict` for a reached record.
- A protocol **completes** when, from each reached record, a record is reached for which the answer of DON-1 is `true`.
- Two messages are **mutually visible** when they have the same sender, or the sender of each is the receiver of the other.
- **Condition V**: for each parameter, key or not, each two messages that have it as an output are mutually visible.
- "Reached", "safe" and "completes" are said **in E** or **in E'**, for the engine that gives the outcomes.

## Model S, of the earlier answers

As in the second question (`one-line-safety-proof-question.md`), from `src/flint/verifier/history.py` in this repository, which is the borrowed `history.py`.

- An **instance** is a message name and a value for each `in` and `out` parameter of the message.
- The **line** is a finite sequence of instances. A role's **view** is the instances of the line that it sent or is the receiver of, with its initial knowledge, which is one set of values of external parameters.
- **Agrees**, **known** and **enabled** are `_agrees`, `known_for` and `is_enabled`: every `in` known, no `out` known, no `nil` known, for the view of the sender.
- A **step**: a role sends a candidate that is enabled against its view; the candidate is appended.
- The conventions: C1, a candidate has a value for every `in` and `out` parameter; C2, an instance that is on the line is not appended again; C3, every role has the same initial knowledge, a value for each external parameter.
- A **second production**: two distinct instances whose messages both have `p` as an output, where for a non-key `p` they have the same value of every key, and for a key `p` they have the same value of `p` and of every key both have.
- **Done** is `is_done` with no task given: there is one or more task, and for each task there is a whole enactment, each whole enactment is complete, and each key binding that is begun is extended by a whole one.

One difference is known and intended. S lets a line hold instances with different values of an entry key. The engine does not (step 2 of the outcome). Call a run of S **of one task** when no two of its instances have different values for an entry key.

**Model L**, of the first question (`fork-on-a-new-key-proof-question.md`): each role has its own history, which is the instances that it sent or received, with its initial knowledge. A **run of L** is a history for each role, built by sends that were enabled against the history of the sender at that moment, and by receipts in any order, each message received only after it was sent. "Safe in L" and "live in L" are as in the first answer (`forked_line_proofs.md`). Neither S nor L has the new step.

## The claims

For each claim: holds, fails, or holds with a correction; the proof or the counterexample; and what it assumes.

1. **Safety carries over.** (a) Each record that is reached in E' is reached in E. (b) For a record that is reached in E', a transaction has the outcome `conflict` in E' exactly when it has the outcome `conflict` in E. (c) So a protocol that is safe in E is safe in E', and SAF-1 (condition V gives safety) holds in E'. (d) Claims 1, 2 and 3 of the sixth question (a reached record has no second production; a row does not change; a conflict is a second production and nothing else) hold in E'. (e) Say whether a protocol can be safe in E' and not safe in E.

2. **Each accepted transaction has one template.** For a record that is reached in E', a role `r` and a transaction `x` of a message `m` whose sender is `r`: if the outcome in E' is `accepted`, the message templates of `r` have exactly one template with the message `m` and with `keys` equal to the `keys` of `x`, and its `in` is the `in` of the outcome. The argument to check: section 8 of the sixth answer proves, for E, that an accepted transaction has such a template if and only if `m` mints no entry key that the record has a value for; by 1 (a) the record is reached in E; step 6 refuses each transaction that step 7 of E would accept and whose message mints such a key. Say whether the proof of section 8 uses anything about E that is not true of E'.

3. **Without a round mint nothing changes.** If a protocol has no round mint, step 6 applies to no transaction for a reached record: each transaction that reaches step 6 mints no entry key that the record has a value for. So E and E' give the same outcome for every transaction and every reached record, and every result of the sixth answer holds for E' as it is. (The last paragraph of section 8 of the sixth answer argues this.) Then say exactly when step 6 applies for a reached record of a protocol that has a round mint: the argument to check is that the slot which first has the key differs from the candidate on a key that is not an entry key, and that the sender has seen no row with the key that agrees with the candidate.

4. **Completes.** (a) By claim 2, "completes in E'" is the same as "from each record that is reached with transactions made from message templates, a done record is reached with such transactions". (b) For a protocol with no round mint, claim 7 of the sixth answer holds for E' as it is (by claim 3). (c) For a protocol with a round mint: the first answer (section 2) proves completion on one line under each of three conditions, for a protocol that is safe and live in L. The conditions: the protocol has no key below its entry keys; no role receives a message that has a parameter which one of its own messages adorns `out` or `nil`; the same for `nil` alone, on a chain of keys or two sibling kinds under one root. A protocol with a round mint has a key below its entry keys, so the first condition is not true of it. Say whether the second or the third gives "completes in E'". `HeldEntryStamp` is the candidate counterexample to the second condition: no role receives a message that has a parameter which one of its own messages adorns `out` or `nil` (`b` sends nothing), and in E' it does not complete. Say whether it is live in L, where a sender can stamp each round with the same value. (d) Give a condition on the declarations of a protocol with a round mint under which it completes in E', if there is a useful one. `ChosenRound` completes on the bounded walk; `HeldEntryStamp` and `LaterMint` do not.

5. **What step 6 lets a protocol say.** In `ChosenRound`, show that no reached record has two slots of `Pick`, and that `Close` is accepted at most once. Then say whether a protocol with no round mint can say the same thing: a message that reads the values of one round, such that the engine accepts it in at most one round of an enactment. The argument that it cannot: by key integrity, each output of a message that has the key of a round has that key in its home, or is a key; a key that is not an entry key can have a new value in each round; so only an entry key gives one value for the enactment.

## Candidate counterexamples

All roles are `Agent`. Each has key integrity.

**`HeldEntryStamp`** (the sixth answer). Every message is from `a` to `b`. Condition V holds.

```
protocol HeldEntryStamp {
  roles { a: Agent; b: Agent; }
  bindings { t: "T" @key; k: "K" @key; r: "0" | "1" @key; }
  messages {
    a -> b.Seed  { out t; }
    a -> b.Both  { out t; out k; }
    a -> b.Start { in t; out r; }
    a -> b.Stamp { in t; in r; out k; }
  }
}
```

After `Seed(T)`, `Start(T,0)`, `Start(T,1)`, `Stamp(T,0,K)`: in E, `Stamp(T,1,K)` is accepted and the next record is done. In E' it is refused with `already minted`, no template offers `Stamp`, and round 1 stays without a whole binding.

**`ChosenRound`.** Condition V holds.

```
protocol ChosenRound {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; r: String @key; pick: String @key; result: String; }
  messages {
    a -> b.Open  { out id; }
    a -> b.Whole { out id; out pick; }
    a -> b.Round { in id; out r; }
    b -> a.Pick  { in id; in r; out pick; }
    a -> b.Close { in id; in pick; out result; }
  }
}
```

`Whole` has no key among its inputs, so `pick` is an entry key. `Pick` is a round mint. Take the record after `Open(I)`, `Round(I,1)`, `Round(I,2)`, `Pick(I,2,P)` and `Close(I,P)`. Its rows give four bindings: `{id}`, `{id, r=1}`, `{id, r=2, pick}` and `{id, pick}`. Round 1 has no `Pick`. The union of `{id, r=1}` and `{id, pick}` is a joined binding, and it is whole. The reference engine answers `true` for DON-1 on this record. Check that against the text: the round that was not chosen does not keep the record from being done, and the required parameter `result` is bound in each whole binding.

**`LaterMint`** (the sixth answer).

```
protocol LaterMint {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { u: String @key @external; r: String @key; t: String @key; p: String; z: String @nilable; }
  messages {
    a -> b.Round { in u; out r; }
    a -> b.Make  { in u; in r; out t; out p; }
    a -> b.Root  { out t; in z; }
    b -> c.Z     { in t; out z; }
  }
}
```

**`RivalRoot`** (the sixth answer): `a -> b.X { out k; }` and `c -> b.Y { out k; }`, with `k` a key. After `X(K)`, the transaction `Y(K)` has the outcome `conflict` in E and in E': step 5 comes before step 6. This is why step 6 is the last step. If it came before step 5, `Y(K)` would be refused, and the protocol would be safe although two roles can each mint `k`.

**A round mint that the sender has seen.** In `ChosenRound`, after `Close`, the role `b` has seen a row with `id` and `pick` and without `r`. That row agrees with a candidate of `Pick` in another round, so that `Pick` is refused in step 4 with `already known`, and not in step 6. So in E' a second `Pick` at the same value is refused in step 4 or in step 6, and which one depends on what its sender has seen. Check that on a reached record of `ChosenRound` it is never `accepted` and never `conflict`.

## Where it is expected to be hard

- Claim 1 (e) and claim 4. Fewer records are reached in E'. A record that is reached only in E can be the one that has the conflict, or the one from which a done record is reached. Monotonicity gives 1 (a) to (c) and gives nothing for "completes".
- Claim 3, the exact condition. The value of an entry key can be in a slot that did not mint it (the slot of a message that reads it). The sixth answer traces a held value back to its mint; check that the trace still works when the mint is a round mint.
- Claim 4 (c). L has no step 6. Whether a protocol with a round mint is live in L depends on what L does with a second mint of an entry key at the same value; the first answer does not consider it.
- Claim 5, the converse. It is a statement about every protocol without a round mint, so it needs the exact meaning of "the engine accepts it in at most one round".

## What was run

By Claude, 2026-11-30, with the reference engine; bounded, so no proof.

- Before the rule was built, E' was a variant of the engine in a script. On 281 protocols (the 276 of the repository and five examples) and 222,102 transactions of bounded walks: 16 outcomes differ between E and E', each from `accepted` to `refused`, in three examples that have a round mint (`HeldEntryStamp`, `LaterMint`, and `ChosenRound` with other names); none in a protocol of the repository. The number of `conflict` outcomes is 1,705 in both. In E, 16 accepted transactions have no template; in E', none.
- `tests/verdict/test_section_8_safety.py`: for `ChosenRound`, `HeldEntryStamp` and `LaterMint` the walk is closed, no outcome is `conflict`, the walk meets `already minted`, and each accepted transaction has one template. `ChosenRound` reaches a done record from each walked record, and no walked record has two slots of `Pick`. `HeldEntryStamp` has a walked record from which no done record is reached.
- `tests/engine/test_section_9_reading.py`: the text of OUT-11, written out literally, gives what the engine gives on the rows of the table in the note of OUT-11.
- The reference verifier writes `not established` for `completes` for each of five protocols that have a round mint.

## What to send back

For each claim: the verdict, the proof or the counterexample, and what it assumes. Each counterexample as a charter and a sequence of transactions, so that it can be run.

Do not change the model to make a proof go through. If a claim needs another rule, another order of the steps, or another definition of an entry key, say so as a finding and leave the claim unproved.
