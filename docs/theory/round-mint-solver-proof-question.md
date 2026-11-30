# A question for the proof reader: the solver's machine when a round mints an entry key

Drafted 2026-11-30 by Claude, on Richard's word ("Yes, write it"). Richard sent it to the proof reader that day, and it was answered the same day in `round_mint_solver_proofs.md`: claims 1 to 3 hold, claim 4 holds with smaller numbers than were asked for, and for claim 5 the inherited check is wrong on this class in the two directions and three other checks are given. The text below is as it was sent. The answer adds one condition to claim 1: the value of an external entry key in a cell is the value of the seed (`RoundOnly` with another value for `id` is refused by OUT-7). And it notes that the `ChosenRound` example cannot show statement 4 of "done" by itself, because the required `result` is missing there too; `GuardedBridge` shows it. It is self-contained: every rule asked about is written out below. The engine is the engine of the eighth and the ninth question, from `docs/specification.md` at commit `7a09aee`; its text is repeated here word for word. The machine is the machine of the ninth question, repeated with two sentences changed as the ninth answer says, and with two additions that are marked **New**.

## What is being considered

Since 2026-11-30 the reference verifier decides "completes" on one record (`src/flint/verifier/completion.py`, commit `7a09aee`). It walks sets of cells of the solver's machine with immediate steps, as the ninth answer proves it, for two shapes: one level of keys, and a task with its rounds in which each message has each entry key and no message of a round mints an entry key.

A protocol in which a message of a round mints an entry key has neither shape, and gets `not established`. That is the shape that lets a protocol say "one of many rounds is chosen" (`ChosenRound`, `Quotes`), and Richard kept it for that (the seventh question). The eighth answer proves the numbers of rounds for it, against the engine: a stuck record exists within `1 + S`, and a record within `a` that is not stuck reaches a done record within `a + S`, for one key of infinite type below the entry keys, round mints permitted.

What is not proved is the machine for it. The ninth answer's proof that a step of the machine is a transaction that the engine accepts uses that each message has each entry key and that no message of a round mints an entry key. This question asks for the same result on the wider class, with one more mask, and for "done" as a test on a set. In a trial with those two additions, the machine agrees with the engine at each set of eleven protocols of the class that have a name here, and of the 13 charter fixtures of the class.

## The model: the protocol

A **protocol** has roles, parameters and messages. A parameter is a **key** or a **non-key**, and is **external** or not. Each parameter has a type. A message has a sender and a receiver, which are two different roles, and a list of parameters, each adorned `in`, `out` or `nil`. A message has each parameter at most once.

- An **input** of a message is a parameter that it adorns `in`. An **output** is a parameter that it adorns `out`.
- The **keys of a message** are the keys among its inputs and outputs. Each message has one or more keys. No message adorns a key `nil`.
- A message **mints** a key that is one of its outputs.
- An external parameter is `in` in every message that has it. Each parameter that is not external is an output of one or more messages.
- An **entry key** is an external key, or a key that is an output of a message that has no key among its inputs.
- A **round mint** (a word of the seventh question and of this one) is a message that mints an entry key and that has a key which is not an entry key.
- A **required parameter** is a non-key that is not private and not nilable. (Private and nilable are marks on a parameter. No other rule reads them.)

**Key integrity** (`MSG-8`). For each non-key `p` that is not external: (1) all the messages that have `p` as an output have the same keys, the **home** `H(p)`; (2) each message that has `p` in its list, with any adornment, has `H(p)` among its keys. Each protocol has key integrity: a protocol without it is not made.

Key integrity is about non-keys. No rule says under which keys a key is minted. A key can be minted by two messages that have different keys (a round mint and the opening message beside it are an example). A message can have a key without the keys of the message that minted it.

**Types.** Each type has one or more values. A type has finitely many values or infinitely many: an enumeration has the values that it declares, `Boolean` has two, `String` has infinitely many. Values are JSON values, each in one normal form. `null` is a value of an optional type, and it is a value like each other value: a parameter whose value is `null` has a value. Equality of two values is defined, and it is an equivalence. No rule compares a value of one parameter with a value of another parameter.

## The model: the engine (section 9)

**A record** has a **seed** and a list of **slots**. The seed has one value for each external parameter. A slot is one accepted message: the name of the message; `keys`, with a value for each key of the message (a minted key is here); and `out`, with a value for each output of the message that is not a key. A slot has no value for an input that is not a key. The slots are in the order in which the messages were accepted.

**A record has one value for each entry key** (REC-11): the values that the seed and `keys` of the slots have for an entry key are equal. Each reached record keeps this, by step 2 of the outcome. An engine refuses a record that breaks it; the claims are about reached records only.

**The value of a parameter at keys.** For a non-key `p` and a set `K` of values of keys. If `p` is external: the value of `p` in the seed. Otherwise, if `K` has a value for each key of `H(p)`: the value of `p` in `out` of a slot whose `keys` are equal to `K` on each key of `H(p)`. In every other case `p` has no value at `K`. (A reached record has at most one such slot: the sixth answer, section 1, and the seventh answer, section 1 (d).)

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
6. `refused`, already minted (OUT-11): `m` mints an entry key, and the record has a value for that key (the seed, or `keys` of a slot, has a member with the name of the key). One reason for each such key.
7. `accepted`, with `keys` (each key of `m`), `in` (the value of each input that is not a key) and `out` (each output that is not a key).

**The next record** (ENG-2) of a record and an `accepted` outcome: the record with one more slot at the end, which has the message, the `keys` and the `out` of the outcome.

**The message templates of a role** `r` for a record (TPL-3): one template for each message `m` and each choice `K` for which all of these are true. (1) The sender of `m` is `r`. (2) `m` mints no entry key that the record has a value for. (3) `K` has one value for each key that is an input of `m`, and each value is a value that a row that `r` has seen has for that key. (4) Each input of `m` that is not a key has a value at `K`. (5) For the candidate that has `K` and the values of (4), and no value for an output, no parameter of `m` gives a reason. The template has `m`, `K`, the values of (4), and the names of the outputs of `m`. (Each accepted transaction is made from exactly one template of its sender: the seventh answer, section 2.)

**Done** (DON-1), as the text is now. These terms are about one record.

- The record **has a task** when one row of the record has a value for each entry key.
- A **binding**: the values that one row of the record has for the keys of the protocol, for a row that has a value for one or more entry keys.
- The **joined bindings**: the smallest set that has each binding, and that has the union of each two of its members that are equal on each key that both have.
- A **whole binding**: a joined binding that has a value for each key of the protocol.
- A required parameter is **bound** in a whole binding when it is external, or when a row of the record has a value for it and has, for each key of the home of the parameter, the value of the whole binding.

The answer is `true` when the record has a task and: (1) the record has one or more whole binding; (2) each required parameter is bound in each whole binding; (3) for each binding, a whole binding has an equal value for each key of the binding. In every other case the answer is `false`. (This is the text of the seventh question with "for each task" taken out: a reached record has one value for each entry key, so it has at most one task.)

## The definitions of section 8.3

- A **first record** has no slot. Its seed has a value of the right type for each external parameter.
- A record `B` is **reached from** a record `A` when `B` is `A`, or `B` is a next record of a record that is reached from `A`. A **reached record** is reached from a first record.
- A protocol is **safe** when no transaction has the outcome `conflict` for a reached record.
- A protocol **completes** when, from each reached record, a record is reached for which the answer of DON-1 is `true`.

## The words of the eighth question

- A reached record is **stuck** when no done record is reached from it. A protocol completes exactly when it has no stuck record.
- **`S`**: the number of messages that have the key `r` of the class below.

## The class

A protocol is **of the class** when exactly one of its keys is not an entry key. Call that key `r`. Each other key is an entry key.

Nothing else is asked of it. A message can have some of the entry keys and not the others. A message that has `r` can mint an entry key (a round mint). A message can have `r` and no entry key. The two shapes of the ninth question with rounds are in the class.

A **task message** is a message without `r`, and a **round message** is a message with `r`.

## The machine

Fix a protocol of the class, one first record, and one value for each entry key and for each non-key. Fix a whole number `L`, the count of **rounds** `1 … L`. Round `v` has its own value of `r`.

- A **cell** is a task message, or a round message at one round. A cell stands for one transaction: its message, the value of each entry key, the value of its round for `r`, and the fixed value for each output that is not a key. (A cell is the word of this question for what the code calls a slot of the machine. A slot of a record is another thing.)
- A set `C` of cells stands for a record: the first record with one slot for each cell of `C`. The order of the slots is not part of it: no rule that accepts or refuses a transaction reads it, and a set is reached when some order of its cells is accepted.
- A message **carries** a parameter that it adorns `in` or `out`.
- A role **observes** a cell when it is the sender or the receiver of the message of the cell.
- An observation of a cell `c` **counts for** a cell `d` when the two are at the task, or one of them is at the task, or the two are at the same round; and the message of `c` carries no key that the message of `d` mints.
- A **teacher** of an input `p` of `d`, for `p` not external: an observation by the sender of `d`, of a cell whose message carries `p`, that counts for `d`.
- A **forbidden observation** for `d`: an observation by the sender of `d`, of a cell other than `d` whose message carries a parameter that the message of `d` adorns `out` or `nil`, that counts for `d`.
- `d` is **excluded** by a cell at the same place (the task, or the same round) whose message mints a key that the message of `d` mints.
- `d` is **impossible** when one of its inputs that is not external has no teacher among all the cells.
- A **choice** from `C`: a cell `d` that is not in `C`, is not impossible, is excluded by no cell of `C`, and has for each input that is not external a teacher among the cells of `C`.
- A choice is **immediate** when no cell of `C` gives a forbidden observation for `d`.
- **A step**: from `C` to `C` with one immediate choice more. A set is **reached** when steps lead to it from the empty set. (The machine that this project inherited also follows a choice that is not immediate, for a message that arrives late. The reference verifier's decision of completion does not.)
- `C` is **done** when DON-1 is `true` for its record.
- Two sets that differ by a permutation of the rounds are taken as one.
- `C` is **within `n`** when `n` or fewer rounds have a cell in `C`.

**New: two more tests of a step.** A step from `C` adds an immediate choice `d` only when these are also true.

- **Rival producers** (the ninth answer, section 1): no cell of `C` at the place of `d` has a message that produces a non-key which the message of `d` produces.
- **An entry key is minted once**: no cell of `C`, at any place, has a message that mints an entry key which the message of `d` mints. (The machine's own exclusion is for cells at the same place. A second `Pick` in another round is at another place.)

**New: done as a test on a set.** Write `E` for the entry keys. A cell **carries** the keys that its message has as an input or as an output. `C` is done when all of these are true.

1. A cell of `C` carries each key of `E`, or each key of `E` is external.
2. One round or more has a cell in `C`.
3. For each required parameter that is not external and whose producers are task messages: a cell of `C` produces it.
4. For each round `v` that has a cell in `C`: take the external keys, the keys that the task cells of `C` carry, and the keys that the cells of `C` at `v` carry when they carry one or more key of `E`. These are all the keys of the protocol.
5. For each such round `v`, and each required parameter that is not external and whose producers are round messages: a cell of `C` at `v` produces it.

## The claims

For each claim: holds, fails, or holds with a correction; the proof or the counterexample; and what it assumes. No claim assumes that the protocol is safe; say if one needs it.

1. **A step is a transaction that the engine accepts.** For a protocol of the class and each count of rounds: a set is reached by steps (immediate choices that pass the two new tests) exactly when some order of its cells is a sequence of transactions that the engine accepts, one after the other, from the first record; and for a reached set `C`, a cell `d` gives a step exactly when the engine accepts the transaction of `d` for the record of `C`. The cases to check, beyond those of the ninth answer: a message that has some entry keys and not all; an entry key that a round message mints, proposed again in another round, at the same round, and by a task message; an entry key that the record has, proposed by an opening message; a round message that has `r` and no entry key; a task message that has an entry key as an input and mints another. Say whether the machine's rule "an observation that carries a key which the cell mints counts for nothing" is still right when the key is an entry key that a round mints.

2. **Done.** For a reached set `C` of a protocol of the class, the five statements above are true exactly when DON-1 is `true` for the record of `C`. The eighth answer (its section on one key) gives DON-1 as: one row has each entry key; one round or more is occupied; and for each occupied round, the rows of the task and of that round that have an entry key cover each key together, with each required value bound there. Check that the five statements say that, in particular statement 4 for a round that did not mint the entry key (`ChosenRound` below), and a round whose cells carry no entry key.

3. **The decision.** For a protocol of the class in which `r` has a type of infinitely many values: the protocol completes exactly when each reached set with `c` rounds, for `c` up to `1 + S`, leads by steps to a done set that has `c + S` rounds or fewer. For a type of `n` values: exactly when each reached set of the machine with `n` rounds leads to a done set. (The eighth answer, sections 5–6 and 8, read on the machine by claims 1 and 2.) Say whether a walk needs anything more than the ninth answer names: a step tested before its target is recorded, the empty set judged, and a run in an order of steps.

4. **Smaller numbers where they are proved.** The eighth answer proves `1 + D` and `c + D + 1` for a protocol of the class with no round mint, and `max(1, c) + D` when each message that mints `r` has each entry key. Say whether a verifier may use, for each protocol, the smallest pair that is proved for it; and whether a number smaller than `1 + S` and `c + S` holds for a protocol with a round mint (`ThreePicks` has `S` = 7 and a stuck record with three rounds).

5. **One round.** The ninth answer proves that the solver's check certifies "one round decides" for a task with its rounds in which no round message mints an entry key. Say whether the check, or a corrected one, certifies it for a protocol of the class: with messages that have some of the entry keys, and with a round mint. (A round that mints an entry key changes what the task can send, so the check has to find it.)

## Candidate counterexamples

All roles are `Agent`. Each protocol has key integrity and is of the class.

**`ChosenRound`** (the seventh question): `Pick` is a round mint of the entry key `pick`.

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

After `Open(I)`, `Round(I,1)`, `Round(I,2)`, `Pick(I,2,P)`: the engine refuses `Pick(I,1,P)` and `Whole`, and the record is not done, because the rows of round 1 and of the task do not have `pick` together. After `Close(I,P)` it is done: the row of `Close` is a row of the task with `pick`. This is the case of statement 4.

**`Quotes`** and **`QuotesItemAtOpening`** (the specification's second note of OUT-11): one quote of many is accepted. The second has a stuck record after `Direct`.

```
protocol Quotes {
  roles { buyer: Agent; seller: Agent; }
  bindings { rfq: String @key; quote: String @key; order: String @key;
             item: String; price: String; paid: String; shipped: String; }
  messages {
    buyer  -> seller.Ask      { out rfq; }
    buyer  -> seller.Direct   { out rfq; out order; }
    buyer  -> seller.Describe { in rfq; out item; }
    seller -> buyer.Quote     { in rfq; in item; out quote; out price; }
    buyer  -> seller.Accept   { in rfq; in quote; in price; out order; }
    buyer  -> seller.Pay      { in rfq; in order; out paid; }
    seller -> buyer.Ship      { in rfq; in order; in paid; out shipped; }
  }
}
```

`QuotesItemAtOpening` is the same with `Ask { out rfq; out item; }` and without `Describe`.

**`GuardedBridge`** (the eighth answer): a stuck record with two rounds, after `Start(0)`, `Stamp(0,K)`, `Start(1)`.

```
protocol GuardedBridge {
  roles { a: Agent; b: Agent; }
  bindings { t: "I" @external @key; r: String @key; k: "K" @key; h: "H" @nilable; }
  messages {
    a -> b.H      { out k; out h; }
    a -> b.Start  { in t; out r; }
    a -> b.Stamp  { in t; in r; out k; }
    a -> b.Bridge { in t; in k; in h; }
  }
}
```

**`SealTask`** (the eighth answer): no round mint; `Open` has the entry key `u` and not `t`. It completes, and its repair needs four rounds from a record with two.

```
protocol SealTask {
  roles { a: Agent; b: Agent; c: Agent; x: Agent; }
  bindings { t: String @external @key; u: String @key; r: String @key; mark: String @nilable; }
  messages {
    a -> c.Open       { out u; }
    b -> a.TeachRound { in t; out r; out mark; }
    b -> c.Dead       { in t; out r; out mark; }
    b -> c.Blank      { in t; out r; }
    a -> x.Tell       { in u; in r; }
    x -> b.Relay      { in u; }
    b -> x.Seal       { in t; in u; in r; nil mark; }
  }
}
```

**`RoundOnly`**: `Tag` has `r` and no entry key. Its row is not a binding of DON-1, and it still produces the required `q` of its round.

```
protocol RoundOnly {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; r: String @key; q: String; w: String; }
  messages {
    a -> b.Start { in id; out r; }
    a -> b.Tag   { in r; out q; }
    b -> a.Seen  { in id; in r; in q; out w; }
  }
}
```

The charters of `HeldEntryStamp` and `LaterMint` are in the seventh question, and the charter of `ThreePicks` is in the eighth.

## Where it is expected to be hard

- **Claim 1, the rule about a minted key.** The ninth answer's proof handles a held key by an exclusion at the same place. A round mint is at a round, the opening message that mints the same key is at the task, and a second round is a third place. The new test is for all places; check that it is exact and not too strong: for example a message that mints two entry keys of which the record has one.
- **Claim 1, some of the entry keys.** The ninth answer uses that each message has each entry key, so that two cells are comparable exactly by their places. Here a row can lack an entry key that a candidate has. Agreement is on the keys that both have, and the record has one value for each entry key, so the place may still be the whole test; check it.
- **Claim 2.** Statement 4 uses a union of rows. DON-1 takes the smallest set that is closed under unions of two members that are equal on the keys that both have. The rows of two rounds differ on `r`, and each other pair is equal on what it shares; check that the union over the task and one round is in that set.
- **Claim 3.** The projection of the eighth answer keeps the round in which each message first appears. With a round mint, the round that minted the entry key is one of them.
- **Claim 5.** The check was made for LoST and proved for one record without a round mint.

## What was run

By Claude, 2026-11-30, in scratch scripts that are not in the repository; bounded, so no proof. The trial cells are the cells of `src/flint/verifier/completion.py` with the two new tests of a step and the new test of done.

- **Against the engine, at each set that the engine reaches with two rounds:** the steps of the trial cells are the transactions that the engine accepts, and no other, and the two agree on done, for `ChosenRound` (21 sets), `Quotes` (33), `QuotesItemAtOpening` (20), `HeldEntryStamp` (13), `GuardedBridge` (16), `LaterMint` (12), `SealTask` (52), `ThreePicks` (297), `RoundOnly` (16), `TwoTeachers` (114), `MoreWork` (18), and for each of the 13 charter fixtures that have one key below the entry keys.
- **The decision of claim 3 with the trial cells:**

| Protocol | `S` | Result | Sets |
|---|---|---|---|
| `ChosenRound` | 2 | completes | 29 |
| `Quotes` | 2 | completes | 44 |
| `QuotesItemAtOpening` | 2 | does not complete | 25 |
| `GuardedBridge` | 2 | does not complete | 23 |
| `LaterMint` | 2 | does not complete | 16 |
| `HeldEntryStamp`, every one of its 2 values | 2 | does not complete | 9 |
| `SealTask` | 5 | completes | 4,732 |
| `ThreePicks` | 7 | does not complete | 1,353 |
| `RoundOnly` | 3 | completes | 120 |

  The largest took 113 milliseconds. Each result is what the eighth answer and the bounded walks through the engine say of the protocol.

## What to send back

For each claim: the verdict, the proof or the counterexample, and what it assumes. Each counterexample as a charter and a sequence of transactions, so that it can be run. For claims 4 and 5: a rule that a program can compute from the declarations, with the protocols for which it is proved.

Do not change the model to make a proof go through. If a claim needs another rule of the engine, another definition of done, or a narrower class, say so as a finding and leave the claim unproved for the other protocols.
