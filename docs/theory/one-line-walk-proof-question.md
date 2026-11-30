# A question for the proof reader: completion decided by a bounded walk

Drafted 2026-11-30 by Claude, on Richard's word ("Yes, write it"). Richard sent it to the proof reader that day, and it was answered the same day in `one_line_walk_proofs.md`. The text below is as it was sent. The answer corrects four things in it. Claim 3 (a) needs the external keys of the seed beside the shape (`ReadShape`). The candidate numbers of claim 9 are wrong in the two directions: `T(2, 3)` refutes `SealTask`, which completes, and `T(1, 1)` proves `GuardedBridge`, which does not. A larger first number needs a second number that is worked out again, so "each `a ≥ A(P)` and `b ≥ B(P)`" in claim 7 is too strong. And no pair of numbers can be computed for every key shape: the answer gives numbers for some shapes and shows that none exist for two infinite keys that one message has together. It is self-contained: every rule asked about is written out below. The rules are the text of `docs/specification.md`, sections 5.5, 6.3, 8.3 and 9.1 to 9.7, as it is in this repository at commit `342d923`. The model is the model of the seventh question (`mint-once-proof-question.md`) with its engine E', which is now the only engine. Two things changed in the text since then, and neither changes an outcome for a reached record: a record has one value for each entry key (REC-11, a rule for records), and DON-1 is written for one task. Both are written out below.

## What is being considered

"Completes" is defined with every first record and every transaction, so with every value of every type (section 8.3). The reference verifier writes `proved` only when three conditions on the declarations carry a result from LoST's model (the first answer, section 2; the sixth answer, section 7). In every other case it writes `not established`. It never writes `refuted`. Of 60 protocols that Claude ran on 2026-11-30, it writes `not established` for 23, and among them is each protocol with a round mint (the seventh answer, section 4).

Richard agreed on 2026-11-25 that the verifier is to get a walk of one line: with the engine, start at a first record, try each transaction, follow each accepted one, and say `proved` when each record that is met reaches a done record, or `refuted` with a record that reaches none. A walk tries finitely many values. The tests have such a walk with two values for each key; it is a run and no proof.

The question is which bounded walk is exact. The runs below show three things. One value for each key is not enough, also for a protocol with no round mint (`TwoTeachers`). No fixed number is enough for every protocol (`ThreePicks`, and `TwoTeachers` with more teachers). One number is not enough either: a walk that may use no more values than the records that it judges calls a record stuck that is not (`TwoLessons`). So the test below has two numbers, and the claims ask for the two numbers as functions of the declarations.

An earlier proof has this form for another model. It is in the notes of the Flint platform (`liveness_and_search_proofs.md`; it is not in this repository, and nothing below needs it). Its model is L: each role has its own history, and messages arrive late. Its protocols have one task key and one round key. With a count `D` of pairs (parameter, role), it proves: a bad state exists within `1 + D` rounds; a completion needs at most `D` rounds more than the state has; so "live" is the same as "each state with at most `1 + D` rounds reaches done inside `1 + 2D` rounds". It assumes that the protocol is safe. It has no rule like OUT-7 or OUT-11, and its proof for a finite key type is a separate case. The claims below ask for the same for the engine of section 9, on one line, for every key shape that the model permits.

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

## The words of this question

- A reached record is **stuck** when no done record is reached from it. A protocol completes exactly when it has no stuck record.
- The **values that a record has for a key**: the value in the seed, when the key is external, and the values in `keys` of the slots. A record has at most one value for an entry key.
- A record is **within `n`**, for a whole number `n`, when it has `n` or fewer different values for each key that is not an entry key. Each record on the way to a record within `n` is within `n`: a next record has each value that the record before it has.
- **The test `T(a, b)`**, for `a ≤ b`: each reached record within `a` reaches a done record that is within `b`.
- A value is **new** for a record and a key when the record does not have it for that key.

The walk that the verifier is to get decides `T(a, b)`: it makes the reached records within `b`, and it asks of each one that is within `a` whether it reaches a done record among them. Claims 1 to 4 say that this is a finite walk. Claims 5 to 7 say which `a` and `b` make it exact.

## The claims

For each claim: holds, fails, or holds with a correction; the proof or the counterexample; and what it assumes. Say for each claim whether it needs that the protocol is safe.

1. **Renaming.** For each parameter `p`, let `f_p` be a one-to-one map of the values of the type of `p` onto themselves. Write `f(R)` for a record `R` with each value of each parameter `p` replaced by `f_p` of it (in the seed, in `keys` and in `out`), and `f(x)` for a transaction in the same way. Then: (a) the outcome of `f(x)` for `f(R)` is the outcome of `x` for `R`, with its values replaced in the same way; (b) the next record of `f(R)` and that outcome is `f` of the next record; (c) the message templates of a role for `f(R)` are `f` of its templates for `R`; (d) DON-1 gives the same answer for `f(R)` and `R`. So `f(R)` is reached exactly when `R` is, and stuck exactly when `R` is. The argument to check: each rule reads a value only to ask whether it is of its type and whether it is equal to another value of the same parameter.

2. **One first record.** If each record that is reached from one first record reaches a done record, the protocol completes. (By claim 1: two seeds differ by a renaming. The sixth answer, section 7, says this for seeds.) Say whether a type with one value, or two external parameters of one type, needs a special case.

3. **The values of non-keys decide nothing.** Call the **shape** of a record its list of slots with `out` taken away: the message and the `keys` of each slot. (a) For a reached record `R` and a transaction `x` that is not `malformed`: whether the outcome is `accepted` is decided by the shape of `R`, the message of `x`, and the values that `x` has for keys. It does not depend on a value of a non-key, in `R`, in the seed or in `x`. (b) The answer of DON-1 is decided by the shape. (c) So the shapes of the reached records, and which of them are stuck, are the same when each transaction of the walk has one fixed value for each non-key. The argument to check: an input that is not a key has its value from the one slot at its home, so two rows that are equal on the keys of the home are equal on the input.

4. **The values of a minted key.** For a reached record `R`, a message `m` that mints a key `k`, and two transactions of `m` that differ only in the value for `k`, where each of the two values is new for `R` and `k`: the two outcomes are the same, and when they are `accepted`, the two next records differ by a renaming that changes no value of `R` (claim 1). So a walk needs, for each key that a transaction mints, each value that the record has for that key and one new value, when the type has one. With claims 2 and 3, and the fact that each accepted transaction is made from a message template: for each `b`, the reached records within `b` are finitely many up to renaming, and `T(a, b)` is decided by a finite walk. Say whether a walk can leave out a value that the record already has for a minted key that is not an entry key (a value of a key used a second time, under other values of the other keys of the message), and on which key shapes.

5. **A small stuck record.** There is a number `A(P)`, computed from the declarations of the protocol `P`, with this property: if `P` has a stuck record, `P` has a stuck record within `A(P)`. Give such a number and prove it, for each key of infinite type. If no such number exists for every protocol, say for which protocols it exists, and give a protocol for which it does not. The runs give lower limits: `A` is 2 or more for `HeldEntryStamp` and for `TwoTeachers`, which has no round mint; it is 3 or more for `ThreePicks`; and with one more teacher or one more pick the same construction needs one more.

6. **A repair inside a limit.** There is a number `B(P)`, computed from the declarations, `B(P) ≥ A(P)`, with this property: each reached record within `A(P)` that is not stuck reaches a done record within `B(P)`. Give such a number and prove it. `TwoLessons` shows that `B(P) > A(P)` is needed: with `B = A` a record that has used its values is called stuck, and it is not.

7. **The exact test.** With the numbers of claims 5 and 6: `P` completes exactly when `T(A(P), B(P))` is true. And when it is false, each reached record within `A(P)` that reaches no done record within `B(P)` is stuck, so the walk has a record to show with `refuted`. (The first half is claim 5; the second is claim 6.) Say whether the same holds for each `a ≥ A(P)` and `b ≥ B(P)`, so that a verifier can use numbers that are larger than needed.

8. **A key of finite type.** For a key whose type has `m` values, a record has at most `m` values for it, and there can be no new value. Say what the walk does for such a key: whether "within `min(m, n)`" for that key keeps claims 5 to 7, or whether a stuck record can need all `m` values when `m` is larger than `A(P)` (a record that has used each value of the type, so that no new round can repair it). The earlier proof for model L found that its number for a bad state does not hold unchanged for a finite key type.

9. **The candidate numbers.** Let `D(P)` be the number of pairs (`p`, `X`) such that some message has a key that is not an entry key, has `p` as an input, and has the role `X` as its receiver, where `p` is not external and is an entry key, or is a non-key whose home has only entry keys. The candidate, taken from the earlier proof for model L: `A(P) = 1 + D(P)` and `B(P) = 1 + 2·D(P)`. Say whether the candidate holds (a) for a protocol with entry keys and one other key, with no round mint; (b) for the same with a round mint; (c) for a chain of keys or for sibling keys, and then whether the number counts all the values of a key in the record or the values under one value of the keys above it; (d) for an arbitrary key shape. The candidate is not contradicted by the runs: `D` is 1 for `HeldEntryStamp`, 2 for `TwoTeachers` and `TwoLessons`, and 5 for `ThreePicks` (counted by hand and by a scratch script). A smaller number that is proved is better.

## Candidate counterexamples

All roles are `Agent`. Each protocol has key integrity. The reference verifier shows each one safe, and mutual visibility is among the checks that it names for each.

**`TwoTeachers`**: no round mint, and a stuck record needs two rounds. One round can teach the role `c` one of `p1` and `p2`: `Tell1` and `Tell2` each forbid the mark of the other. `c` can produce `q` while it does not know one of the two.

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

With the seed `id = I`: after `P1`, `P2`, `Round(I,1)`, `Round(I,2)`, `Tell1(I,1)` and `Tell2(I,2)`, the role `c` knows `p1` and `p2`. `T1` and `T2` are refused with `must be unknown`, and no later message changes that. The record is stuck. A record with one round is not: `c` knows at most one of the two. With a third teacher and `T3`, the same needs three rounds.

**`TwoLessons`**: the same with one message `T` that needs the two lessons. The reference verifier writes `proved` for it.

```
protocol TwoLessons {
  roles { a: Agent; b: Agent; c: Agent; d: Agent; }
  bindings { id: String @key @external; r: String @key; p1: String; p2: String;
             t1: String @nilable; t2: String @nilable; q: String; }
  messages {
    a -> b.P1    { in id; out p1; }
    a -> b.P2    { in id; out p2; }
    a -> b.Round { in id; out r; }
    a -> c.Tell1 { in id; in r; in p1; nil t2; out t1; }
    a -> c.Tell2 { in id; in r; in p2; nil t1; out t2; }
    c -> d.T     { in id; in p1; in p2; out q; }
  }
}
```

A done record needs two rounds. A record whose rounds all have `Tell1` reaches a done record only with one more round. So `T(1, 1)` and `T(2, 2)` are false, `T(1, 2)` and `T(2, 3)` are true, and the protocol completes if no record is stuck.

**`HeldEntryStamp`** (the sixth and the seventh answer): a round mint, and a stuck record needs two rounds.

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

After `Seed(T)`, `Start(T,0)`, `Start(T,1)`, `Stamp(T,0,K)` the record is stuck (the seventh answer, section 4 (c)). The runs below also use it with `String` for each of the three types.

**`ThreePicks`**: a stuck record needs three rounds. Each of `k1`, `k2`, `k3` is an entry key that a message of a round mints. A round that holds two of the three picks can mint `k4`, and `Close` needs `k4`. The messages `H1` to `H4` make the four keys entry keys; when one of `H1` to `H3` opened the enactment, `JH1` to `JH3` give `k4`.

```
protocol ThreePicks {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; r: String @key; k1: String @key; k2: String @key; k3: String @key; k4: String @key;
             x1: String @nilable; x2: String @nilable; x3: String @nilable;
             h1: String @nilable; h2: String @nilable; h3: String @nilable; fin: String; }
  messages {
    a -> b.Open  { out id; }
    a -> b.H1    { out id; out k1; out h1; }
    a -> b.H2    { out id; out k2; out h2; }
    a -> b.H3    { out id; out k3; out h3; }
    a -> b.H4    { out id; out k4; }
    a -> b.Round { in id; out r; }
    b -> a.P1    { in id; in r; out k1; out x1; }
    b -> a.P2    { in id; in r; out k2; out x2; }
    b -> a.P3    { in id; in r; out k3; out x3; }
    a -> b.J12   { in id; in r; in k1; in k2; in x1; in x2; out k4; }
    a -> b.J13   { in id; in r; in k1; in k3; in x1; in x3; out k4; }
    a -> b.J23   { in id; in r; in k2; in k3; in x2; in x3; out k4; }
    a -> b.JH1   { in id; in k1; in h1; out k4; }
    a -> b.JH2   { in id; in k2; in h2; out k4; }
    a -> b.JH3   { in id; in k3; in h3; out k4; }
    a -> b.Close { in id; in k1; in k2; in k3; in k4; out fin; }
  }
}
```

After `Open(T)`, `Round(T,A)`, `Round(T,B)`, `Round(T,C)`, `P1(T,A)`, `P2(T,B)` and `P3(T,C)`: no round holds two picks, the engine offers `Round` and nothing else, and the record is stuck. With two values for `r`, two of the three picks are in one round.

**`QuotesItemAtOpening`**: a stuck record within 1, and with no round at all. After `Direct`, no engine accepts `Ask`, and no other message produces the required `item` (the second note of OUT-11 in the specification).

```
protocol QuotesItemAtOpening {
  roles { buyer: Agent; seller: Agent; }
  bindings { rfq: String @key; quote: String @key; order: String @key;
             item: String; price: String; paid: String; shipped: String; }
  messages {
    buyer  -> seller.Ask    { out rfq; out item; }
    buyer  -> seller.Direct { out rfq; out order; }
    seller -> buyer.Quote   { in rfq; in item; out quote; out price; }
    buyer  -> seller.Accept { in rfq; in quote; in price; out order; }
    buyer  -> seller.Pay    { in rfq; in order; out paid; }
    seller -> buyer.Ship    { in rfq; in order; in paid; out shipped; }
  }
}
```

**`RetryCross`** (the first answer): each reached record is stuck, the first record also. It is safe, and it completes in model L.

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

## Where it is expected to be hard

- **Claim 5, what a role knows.** A message of a round can teach its receiver a parameter of the task: the row of its slot has the parameter, and that row agrees with a candidate of a message of the task. A message of the task can need that (`in`) or forbid it (`nil`). So rounds change what the task can do, and `TwoTeachers` needs one round for each thing taught. The earlier proof for L counts these pairs. Here the lookups are in one record, each role sees a message at once, and a role keeps what it has seen.
- **Claim 5, taking a round away.** The natural proof takes rounds out of a stuck record until few are left. The record that is left must be reached, and it must still be stuck. A `nil` enables by absence: with a round taken away, a message can become acceptable that repairs the record.
- **Claims 5 and 6, a round mint.** OUT-11 lets one round mint each entry key. Then the rounds are not alike: they differ in which entry keys they minted (`ThreePicks`). And step 6 is not in the earlier proof at all.
- **Claim 6, several repairs at once.** A record can have two rounds that can each be made complete, and not the two together: the repair of one can spoil the other. The earlier proof for L has such an example and proves its claim with one continuation for the whole record, not one for each round.
- **Claim 6 and DON-1.** Statement 3 of DON-1 is about each binding that a message started, and the joined bindings are a closure. On a key shape that is not a chain, a row with some of the keys can join rows of two rounds.
- **Claims 4 and 9, key shapes.** The model does not make the keys a tree. A value of a key can be used a second time under other values of the other keys, and a message can have a key without the keys under which it was minted. A count "of rounds under one parent" has no meaning there.
- **Claim 8.** With a finite type a record can use each value, and then "one more round" is not there.

## What was run

By Claude, 2026-11-30, with the reference engine and the walk of `tests/verdict/test_section_8_safety.py`, in scratch scripts that are not in the repository. Each walk is bounded and has one seed and one value for each non-key; so it is a run and no proof. A walk "with `n` values" offers `n` values for each key, entry keys also. "Closed" says that the walk tried each transaction of each record that it met.

- **One number.** 60 protocols (the 50 fixtures and examples of that test file, and ten with a round mint), with 1, 2 and 3 values. For the 37 that the reference verifier calls `proved`, each walked record reaches a done record at each number. Of the 23 others: 13 the same; 7 have a walked record that reaches none, at each number; `HeldEntryStamp` and `LaterMint` have one from 2 values on and not with 1; one walk with 3 values did not close inside 3,000 records.
- **Two numbers**, `T(a, b)` inside the walk with `b` values, each walk closed:

| Protocol | `T(1, 1)` | `T(1, 2)` | `T(2, 2)` | `T(2, 3)` |
|---|---|---|---|---|
| `TwoTeachers` | true | true | false: 2 of 114 | false: 6 of 246 |
| `TwoLessons` | false: 12 of 12 | true | false: 4 of 40 | true |
| `HeldEntryStamp` with `String` types | true | true | false: 10 of 41 | false: 63 of 166 |
| `ChosenRound` | true | true | true | true |
| `Quotes` (the specification's second note of OUT-11) | true | true | true | true |
| `QuotesItemAtOpening` | false: 3 of 9 | false: 12 of 43 | false: 12 of 69 | false: 27 of 292 |
| `LaterMint` | true | true | false: 9 of 20 | false: 39 of 61 |
| `RetryCross` | false: 5 of 5 | false: 15 of 15 | false: 33 of 33 | false: 112 of 112 |

  "False: 2 of 114" says that 2 of the 114 walked records within `a` reach no done record inside the walk. The charters of `ChosenRound` and `LaterMint` are in the seventh question. `Quotes` is `QuotesItemAtOpening` with `Ask { out rfq; }` and one more message, `buyer -> seller.Describe { in rfq; out item; }`. For the 50 fixtures and examples, the four tests give the same answer for each protocol: true for 44, false for 6.
- **`ThreePicks`.** With 2 values the walk closes with 5,673 records, and each reaches a done record. From the record with the three picks in three rounds, with 4 values: the walk closes with 16 records, and none is done. The walk from the first record with 3 values was not run: it is too large for the bounds.
- Each charter of this question compiles. The sequences of `TwoTeachers`, `HeldEntryStamp`, `ThreePicks` and `QuotesItemAtOpening` above were made step by step with the engine: each transaction is accepted, and the answer of DON-1 for the last record is `false`. For `TwoTeachers`, `T1` and `T2` are then refused with `must be unknown`, and the engine offers `Round` and nothing else.

## What to send back

For each claim: the verdict, the proof or the counterexample, and what it assumes. Each counterexample as a charter and a sequence of transactions, so that it can be run. For claims 5, 6 and 9: the numbers as a rule that a program can compute from the declarations, with the key shapes for which the rule is proved.

Do not change the model to make a proof go through. If a claim needs another rule, another order of the steps, another definition of done, or a restriction on the key shapes that the model permits, say so as a finding and leave the claim unproved for the other protocols.
