# A question for the proof reader: the solver's walk with every message received at once

Drafted 2026-11-30 by Claude, on Richard's word ("Yes, write it"). Richard sent it to the proof reader that day, and it was answered the same day in `one_record_solver_proofs.md`: the six claims hold, each with a correction or a condition. The text below is as it was sent. The answer corrects these things in it. A set of cells stands for a record in some order that the engine accepts, not in every order; and "no rule of the engine reads the order" is too broad, because the order of the collisions and of the message templates in an answer follows the slots (ORD-3, ORD-5). `Integer` is a type of finitely many values, so two of the 13 fixtures have a round key of finite type, and for them the answer rests on claim 5 and not on claim 3. Shape II as worded permits a task message that has one entry key as an input and mints another. And the change that the runs below call "late arrival off" marked a set as seen before it tested the step, which can lose a set (`SeenTrap` of the answer); Claude repeated the runs with the test first, and each result below is the same but one: with late arrival off, 113 tests of the suite fail, not 22. It is self-contained: every rule asked about is written out below. The engine is the engine of the eighth question (`one-line-walk-proof-question.md`), from `docs/specification.md` at commit `2d1e85c`; its text is repeated here word for word. The machine is written out from the documentation of `src/flint/verifier/constraints/machine.py`, `sets.py` and `autonomy.py` at that commit, for the two shapes of this question. Claude did not check the code against this text line by line; the runs at the end compare the code with the engine.

## What is being considered

The eighth answer gives numbers with which a bounded walk decides "completes". Claude then proposed to build that walk with the engine's four functions. Richard, 2026-11-30: a verdict has to come in seconds while an author edits a protocol, and he does not want a simulation again where an author waits ("It feels like a regression, so I want to understand where we're heading and why"). A scratch walk through the engine needs 20.7 seconds for the 50 fixtures; the verifier that this project inherited needs 0.18.

The inherited verifier decides completion for LoST's model, where a message can arrive late. It does so with a **machine**: a walk over sets of sent messages, each of them received. A step of that walk has two cases. A message can be sent and received at once; or the larger set is possible only because some message arrives late. One record has no late arrival, so it has the first case only.

In an experiment, with the second case turned off in memory, the machine gives the answers of the engine walk on every fixture for which it gives an answer, and `RetryCross`, which completes under LoST and not on one record, changes sides. With the numbers of the eighth answer in the place of the machine's own shortcuts, the 13 fixtures that have rounds are decided in 0.27 seconds, with the same answers.

So the plan is to take late arrival out of the machine and to keep nothing else that is not proved for one record. This question asks for the proofs that the plan rests on. Claims 1 to 4 are needed. Claims 5 and 6 are two of the machine's shortcuts; each makes the walk smaller, and neither is used without a proof.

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
- A record is **within `n`** when it has `n` or fewer different values for each key that is not an entry key.
- **The test `T(a, b)`**, for `a ≤ b`: each reached record within `a` reaches a done record that is within `b`.
- **`D`**: the number of pairs (`p`, `X`) such that some message has a key that is not an entry key, has `p` as an input, and has the role `X` as its receiver, where `p` is not external and is an entry key, or is a non-key whose home has only entry keys.

The eighth answer (`one_line_walk_proofs.md`) proves, by hand: values can be renamed, one first record is enough, one value for each non-key is enough, and a minted key needs the values that the record has and one new value (its sections 1 to 4). For one key of infinite type below the entry keys and no round mint: a stuck record exists within `1 + D`, and a record within `a` that is not stuck reaches a done record within `max(1, a) + D` when the protocol has one entry key, or when each message that mints the lower key has every entry key (its section 5–6). A key of finite type must be walked with all its values (its section 8).

## The two shapes

The claims are about protocols of one of these two shapes.

- **Shape I, one level.** Each message has each key of the protocol. No message has a key as an input and another key as an output.
- **Shape II, a task and its rounds.** The keys are the entry keys and one more key `r`, which is not an entry key. Each message has each entry key. No message that has `r` mints an entry key (so there is no round mint).

In shape II a **task message** is a message without `r`, and a **round message** is a message with `r`.

## The machine

Fix a protocol of shape I or II, one first record, and one value for each entry key and for each non-key. Fix a whole number `L`, the count of **rounds** `1 … L` (in shape I there is none). Round `v` has its own value of `r`.

- A **cell** is a task message, or a round message at one round. A cell stands for one transaction: its message, the value of each entry key, the value of its round for `r`, and the fixed value for each output that is not a key. (A cell is the word of this question for what the code calls a slot of the machine. A slot of a record is another thing.)
- A set `C` of cells stands for a record: the first record with one slot for each cell of `C`. The order of the slots is not part of it (no rule of the engine reads it).
- A message **carries** a parameter that it adorns `in` or `out`.
- A role **observes** a cell when it is the sender or the receiver of the message of the cell.
- An observation of a cell `c` **counts for** a cell `d` when the two are at the task, or one of them is at the task, or the two are at the same round; and the message of `c` carries no key that the message of `d` mints.
- A **teacher** of an input `p` of `d`, for `p` not external: an observation by the sender of `d`, of a cell whose message carries `p`, that counts for `d`.
- A **forbidden observation** for `d`: an observation by the sender of `d`, of a cell other than `d` whose message carries a parameter that the message of `d` adorns `out` or `nil`, that counts for `d`.
- `d` is **excluded** by a cell at the same place (the task, or the same round) whose message mints a key that the message of `d` mints.
- `d` is **impossible** when one of its inputs that is not external has no teacher among all the cells.
- A **choice** from `C`: a cell `d` that is not in `C`, is not impossible, is excluded by no cell of `C`, and has for each input that is not external a teacher among the cells of `C`.
- A choice is **immediate** when no cell of `C` gives a forbidden observation for `d`.
- **A step**: from `C` to `C` with one immediate choice more. A set is **reached** when steps lead to it from the empty set. (The inherited machine also follows a choice that is not immediate when the events of the larger set have an order in which each receipt comes after its send and before the sends that it would forbid. That is late arrival, and it is what the plan takes out.)
- `C` is **done** when DON-1 is `true` for its record.
- Two sets that differ by a permutation of the rounds are taken as one.
- `C` is **within `n`** when `n` or fewer rounds have a cell in `C`.

## The claims

For each claim: holds, fails, or holds with a correction; the proof or the counterexample; and what it assumes. "Safe" is safe as section 8.3 defines it, on one record. Say for each claim whether it needs that the protocol is safe, and whether safety on one record is enough when the protocol is not safe in model L.

1. **The machine reaches what the engine reaches.** For a protocol of shape I or II that is safe, and each `L`: (a) a set `C` with `L` or fewer rounds is reached exactly when its record is a reached record; (b) for a reached `C`, a cell `d` is an immediate choice from `C` exactly when the engine accepts the transaction of `d` for the record of `C`; (c) so the reached records, with one seed, one value for each entry key and each non-key, and up to the names of the values of `r`, are the records of the reached sets. The argument to check, rule by rule: a teacher is a row that the sender has seen, that has the input and agrees with the candidate; a forbidden observation is such a row for an `out` or a `nil`; "counts for" is agreement on the keys that both have, and an observation that carries a key that `d` mints does not agree because the minted value is new; an excluded cell is the collision of two mints (OUT-10), or a second opening of the enactment (OUT-7, OUT-11, or `already known`). Say what the machine does not have and the engine has: the collision of two producers of a non-key (OUT-10), which is where safety enters; a minted key that takes a value that the record already has; and a first record whose seed makes a message impossible.

2. **Shape I is decided by its sets.** For a safe protocol of shape I: the reached sets are finitely many, and the protocol completes exactly when each reached set that has no immediate choice is done, the empty set included. Also say whether a done set stays done: if `C` is done, each set reached from `C` is done. (The inherited machine uses that to stop at a done set. It also leaves the empty set out of its judgement, because under LoST an enactment that has not begun fails nothing. `NothingToSend` below shows that this matters for section 8.3.)

3. **Shape II is decided at the numbers of the eighth answer.** For a safe protocol of shape II in which `r` has a type of infinitely many values: the protocol completes exactly when each reached set within `1 + D` reaches a done set within `max(1, c) + D`, where `c` is the count of rounds of the set. This is the eighth answer's result for one key, read on the machine by claim 1. Confirm that shape II is inside the case for which the eighth answer proves `max(1, a) + D`, and that the second number can be taken for each set from its own count of rounds.

4. **A round key of finite type.** For a safe protocol of shape II in which the type of `r` has `n` values: the protocol completes exactly when each reached set of the machine with `L = n` reaches a done set of that machine. (The eighth answer, section 8: all values, and no smaller number.) Say whether the smaller number of claim 3 can be used for the second half, the search, when `n` is larger than it.

5. **A shortcut: one round is enough when rounds cannot change what the task can send.** The check is made on the machine with one round. Each cell has two events, its send, which the sender observes, and its receipt, which the receiver observes. For each task cell `d` whose message mints no key and that is not impossible, with the sender `X`, and each parameter `p` of that message that is not external and that some round message has as an input with `X` as its receiver:
   - *blocked* events: each observation by `X` of a task cell whose message carries `p`; and each forbidden observation for `d`, all of them when `p` is an input of `d`, and only those of task cells when `d` adorns `p` `out` or `nil`.
   - *reached* events: start with none. Take the cells other than `d` that are not impossible. Add the events of a cell that are not blocked when each of its inputs that is not external has a teacher among the events added so far. Repeat until nothing is added. (No `out` and no `nil` is read: this is an overestimate of what can happen.)
   - the check **cannot tell** for (`d`, `p`) when the reached events have the receipt by `X` of a round cell whose message has `p` as an input, and each input of `d` that is not external has a teacher among the reached events: at any cell when `p` is an input of `d`, at a task cell when it is not.

   The check **certifies** the protocol when it can tell for each such pair. The claim: for a safe protocol of shape II that the check certifies, with `r` of infinite type, the protocol completes exactly when `T(1, 1)` is true: each reached set within 1 reaches a done set within 1. The check was proved for model L, where a receipt can come late; say whether it is still right when each receipt is at its send, and whether a simpler check is enough there. `PingPong` below has `D` = 2 and is certified.

6. **A shortcut: pairs that can be left out of `D`.** A pair (`p`, `X`) is left out in the first of three ways that applies. (i) `p` is external. (ii) `X` sends each message that mints `r`, and `p` is an input of each of them. (iii) `p` is an input of each message that mints `r`, and `X` sends each message that has `p` as an output. The claim: claims 3 and 4 hold with the smaller count. (The reason given for model L: `X` knows `p` before the first round exists, so no round is the first to teach it.)

## Candidate counterexamples

All roles are `Agent`. Each protocol has key integrity.

**`EitherOpens`**: shape I. It is safe on one record, by mutual visibility. It is not safe in model L: the two roles can each open before they see the other. The inherited verifier asks about completion only when a protocol is safe in L, so it has no answer here. On one record it completes on the runs: the machine with late arrival off reaches 7 sets and none fails, and the engine walk with two values for each key has 13 records, each of which reaches a done record.

```
protocol EitherOpens {
  roles { buyer: Agent; seller: Agent; }
  bindings { id: String @key; price: String; deal: String; }
  messages {
    buyer  -> seller.Bid  { out id; out price; }
    seller -> buyer.Ask   { out id; out price; }
    buyer  -> seller.Take { in id; in price; out deal; }
    seller -> buyer.Sell  { in id; in price; out deal; }
  }
}
```

**`BothNeeded`** (the sixth answer): shape I, and not safe. The machine has no collision of two producers, so it reaches the set with `X` and `Y`, which is done. The engine gives `conflict` for the second of the two, and no record is done. This is why claim 1 is for safe protocols.

```
protocol BothNeeded {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key @external; p: String; u: String; v: String; }
  messages {
    a -> b.X { in id; out p; out u; }
    c -> b.Y { in id; out p; out v; }
  }
}
```

**`NothingToSend`**: shape I, safe. No message can ever be sent, and the first record is not done. So the first record is stuck, and the protocol does not complete as section 8.3 defines it. The inherited verifier calls it live, and the reference verifier writes `proved` for it today.

```
protocol NothingToSend {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; x: String; y: String; }
  messages {
    a -> b.A { in id; in x; out y; }
    b -> a.B { in id; in y; out x; }
  }
}
```

**`RetryCross`** (the first answer): shape II, safe, `D` = 3. It completes in model L and not on one record: each reached record is stuck. With late arrival off the machine says so.

```
protocol RetryCross {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { t: String @key; r: String @key; p: String @nilable; q: String @nilable; g: String; }
  messages {
    a -> b.Open   { out t; }
    a -> b.Start  { in t; out r; }
    a -> b.E      { in t; in r; out p; nil q; }
    b -> a.F      { in t; in r; out q; nil p; }
    a -> c.Win    { in t; in r; in p; in q; }
    c -> a.Finish { in t; out g; }
  }
}
```

**`TwoTeachers`** (the eighth question): shape II, `D` = 2, a stuck record with two rounds and none with one. The check of claim 5 cannot tell for it. **`TwoLessons`** is the same with one message `T { in id; in p1; in p2; out q; }` in the place of `T1` and `T2`; it completes, and its done records need two rounds.

```
protocol TwoTeachers {
  roles { a: Agent; b: Agent; c: Agent; d: Agent; }
  bindings { id: String @key @external; r: String @key; p1: String; p2: String;
             t1: String @nilable; t2: String @nilable; q: String; }
  messages {
    a -> b.P1    { in id; out p1; }
    a -> b.P2    { in id; out p2; }
    a -> b.Round { in id; out r; }
    a -> c.Tell1 { in id; in r; in p1; nil t2; out t1; }
    a -> c.Tell2 { in id; in r; in p2; nil t1; out t2; }
    c -> d.T1    { in id; nil p1; out q; }
    c -> d.T2    { in id; nil p2; out q; }
  }
}
```

**`PingPong`**: shape II, `D` = 2: `Ping` teaches `session` to `ponger`, and `Pong` teaches it to `pinger`. The count with pairs left out is 1: `pinger` sends each message that mints `n`, and `session` is an input of it. The check of claim 5 certifies it.

```
protocol PingPong {
  roles { pinger: Agent; ponger: Agent; }
  bindings { session: String @key; n: String @key; reply: String; }
  messages {
    pinger -> ponger.Start { out session; }
    pinger -> ponger.Ping  { in session; out n; }
    ponger -> pinger.Pong  { in session; in n; out reply; }
  }
}
```

**`FiniteLessons`** (the eighth answer) is `TwoLessons` with five values for `r`: it does not complete, the record with five used rounds is stuck, and `T(3, 5)` is true for it. It is the candidate against a small first number in claim 4.

## Where it is expected to be hard

- **Claim 1, "counts for" against "agrees".** The engine compares a row with a candidate on each parameter that the row has. The machine compares places. A row of the task has no value for `r`; a row of a round has the entry keys. Check each of `in`, `out` and `nil`, for a task cell and for a round cell, and the rule that an observation which carries a key that the cell mints counts for nothing.
- **Claim 1, the first record.** With external parameters a message can have an input that no cell teaches and that the seed has. The machine reads "external" from the declarations. Check an external non-key, and a `nil` on a parameter that only the seed could give.
- **Claim 1, safety.** The machine never refuses a cell for a collision of two producers of a non-key. For a safe protocol no reached record has one; check that the machine then never takes a step that the engine refuses, and name each place where "safe" is used.
- **Claim 2, the empty set.** Section 8.3 counts the first record. The inherited judgement does not.
- **Claim 5.** The check was made for late arrival: "a receipt of `p` at `X` in a round can come before any observation of `p` at `X` in the task". On one record the receipt is at the send. The check may still be right, may be too careful, or may miss a case in which a send that LoST permits is not there to help.
- **Claim 6.** Way (iii) says "bound before any round can start". On one record a round message can be the first to show `p` to its sender's partner at once.

## What was run

By Claude, 2026-11-30, in scratch scripts that are not in the repository. Each run is bounded; none is a proof. Each charter of this question compiles, and each fact that is said of one was run. "Late arrival off" is a change in memory to the walk of the inherited machine: it follows immediate choices only, and its second walk takes each receipt at once.

- **The inherited verifier with late arrival off**, on the 50 fixtures and examples of `tests/verdict/test_section_8_safety.py`: 0.04 seconds; it gives an answer for 44 and the scratch walk through the engine gives the same answer for each: 38 complete, 6 do not. `RetryCross` is the one whose answer changes from model L. It gives no answer for 6: four are not safe in L (`EitherOpens` among them), and two have a round mint, which is outside the two shapes.
- **The machine at the numbers of claim 3**, `T(1 + D, 1 + 2·D)` with the full `D`, late arrival off, without the check of claim 5 and without any other shortcut, on the 13 fixtures of shape II: 0.27 seconds in all; the largest is 1,689 sets and 163 milliseconds; the same answer as the engine walk for each of the 13 (12 complete, `RetryCross` does not). The engine walk needs 20.7 seconds for the same.
- **By name:** `TwoTeachers` `T(3, 5)` false; `TwoLessons` `T(3, 5)` true and `T(2, 2)` false; `FiniteLessons` with all five values false, and `T(3, 5)` true; `EitherOpens` with late arrival off: no failing set among 7. `BothNeeded`: the machine has no failing set among 4, and the engine walk has 3 records, 2 outcomes `conflict` and no done record.
- **The check of claim 5** certifies 11 of the 13 fixtures of shape II, with a full `D` from 0 to 2; it cannot tell for `KeyKnowledge` and `RetryCross`. For each of the 11, `T(1 + D, 1 + 2·D)` gives the answer that one round gives.
- **`NothingToSend`:** the engine walk has one record, which is not done; the reference verifier writes `proved`; the inherited verifier says live, with late arrival on and off.
- **The whole test suite with late arrival off:** 22 of 5,248 tests fail, all in four files of tests for completion in model L.

## What to send back

For each claim: the verdict, the proof or the counterexample, and what it assumes. Each counterexample as a charter and a sequence of transactions, so that it can be run. For claims 5 and 6: if the shortcut fails as written, say whether a corrected form holds, as a rule that a program can compute from the declarations.

Do not change the model to make a proof go through. If a claim needs another rule of the engine, another definition of done, or a narrower shape than the two above, say so as a finding and leave the claim unproved for the other protocols.
