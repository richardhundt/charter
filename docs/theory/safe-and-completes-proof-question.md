# A question for the proof reader: are "safe" and "completes" of the specification what the proofs are about?

Drafted 2026-11-29 by Claude, sent to the proof reader that day as it was at commit `9fc5280`, and answered the same day in `safe_and_completes_proofs.md`: claims 1 to 4 hold, claims 5 to 7 hold with conditions, and claim 8 fails. The text below is as it was sent. Later the same day key integrity became a rule of the model (`MSG-8`): every protocol has it, the definition of "safe" no longer names it, and the engine no longer refuses a protocol. No claim changes: each claim assumes key integrity. This is self-contained: every rule asked about is written out below. The rules are the text of `docs/specification.md`, sections 5.5, 8.3, 8.4 and 9.1 to 9.7, as it is in this repository on 2026-11-29. The text is what is asked about. The reference engine is `src/flint/engine/`; where the code differs from the text below, or the text below differs from the specification, name the place. Nothing here is to be built by the reader, and nothing in the rules or in the model is to be changed to make a proof go through: where a claim fails, say so and give the counterexample.

## What is being considered

The first four answers are about model S: one sequence of message instances, where each sender decides with the instances that it sent or received. They were written against the Python rules of `history.py` at commits of the platform, before this repository had an engine.

The specification now defines two words with the functions of its own engine (section 8.3):

- a protocol is **safe** when the engine returns the outcome `conflict` for no record that it reaches;
- a protocol **completes** when, from each record that the engine reaches, it can reach a record that is done.

It states one property, SAF-1: key integrity and mutual visibility give safety. The basis that it gives is "proved" for model S (the second answer, section 1) and "run" for the engine. That the two are the same thing rests on an argument and on bounded runs. The claims below ask for the proof, against the text of section 9 and nothing else.

## The model: the protocol

A **protocol** has roles, parameters and messages. A parameter is a **key** or a **non-key**, and is **external** or not. A message has a sender and a receiver, which are two different roles, and a list of parameters, each adorned `in`, `out` or `nil`. A message has each parameter at most once.

- An **input** of a message is a parameter that it adorns `in`. An **output** is a parameter that it adorns `out`.
- The **keys of a message** are the keys among its inputs and outputs. Each message has one or more keys. No message adorns a key `nil`.
- A message **mints** a key that is one of its outputs.
- An external parameter is `in` in every message that has it. Each parameter that is not external is an output of one or more messages.
- An **entry key** is an external key, or a key that is an output of a message that has no key among its inputs.
- A **required parameter** is a non-key that is not private and not nilable. (Private and nilable are marks on a parameter. No other rule reads them.)

**Key integrity.** For each non-key `p` that is not external: (1) all the messages that have `p` as an output have the same keys, the **home** `H(p)`; (2) each message that has `p` in its list, with any adornment, has `H(p)` among its keys.

Key integrity is assumed for every claim. Claim 9 asks where it is needed.

## The model: the engine (section 9)

**A record** has a **seed** and a list of **slots**. The seed has one value for each external parameter. A slot is one accepted message: the name of the message; `keys`, with a value for each key of the message (a minted key is here); and `out`, with a value for each output of the message that is not a key. A slot has no value for an input that is not a key. The slots are in the order in which the messages were accepted.

Values are JSON values of the declared types, each in one normal form. Equality of two values is defined, and it is an equivalence. Nothing below depends on more than that.

**The value of a parameter at keys.** For a non-key `p` and a set `K` of values of keys. If `p` is external: the value of `p` in the seed. Otherwise, if `K` has a value for each key of `H(p)`: the value of `p` in `out` of a slot whose `keys` are equal to `K` on each key of `H(p)`. In every other case `p` has no value at `K`. (The text says "a slot". Claim 1 asks whether there is at most one.)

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
6. `accepted`, with `keys` (each key of `m`), `in` (the value of each input that is not a key) and `out` (each output that is not a key).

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
- A protocol is **safe** when it has key integrity and no transaction has the outcome `conflict` for a reached record.
- A protocol **completes** when, from each reached record, a record is reached for which the answer of DON-1 is `true`.
- Two messages are **mutually visible** when they have the same sender, or the sender of each is the receiver of the other.
- **Condition V**: for each parameter, key or not, each two messages that have it as an output are mutually visible.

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

## The claims

For each claim: holds, fails, or holds with a correction; the proof or the counterexample; and what it assumes.

1. **A reached record has no second production.** On a reached record: (a) no two slots have the same message and equal `keys`; (b) for each non-key `p` that is not external and each choice of values for `H(p)`, at most one slot has `p` in `out` with those values, so "the value of a parameter at keys" is one value or none; (c) no two slots whose messages mint the same key are equal on each key that both have.

2. **A row does not change.** Let a slot be made by an `accepted` outcome for a record `R`. In every record reached from the next record, the row of that slot has, for each input that is not a key, the value that `in` of that outcome has. So what a role has seen only grows, and each row that it has seen is a row as it was when its message was accepted.

3. **A conflict is a second production, and nothing else.** For a reached record `R` and a transaction `x` that passes steps 1 to 4 of the outcome: the outcome is `conflict` exactly when the next record, made as if `x` were accepted, would have a second production in the sense of claim 1 (b) or (c). Say what step 5 finds for a protocol without key integrity, where two messages that have the same output have different keys.

4. **SAF-1.** If a protocol has key integrity and condition V, it is safe. The argument to check. Let `x` be a transaction of `m`, by the role `s`, for a reached record, that passes steps 1 to 4, and let a slot `u` collide with it in step 5 on a parameter `p`. The message of `u` has `p` as an output, as `m` has. By V, `s` is the sender or the receiver of the message of `u`, so `s` has seen the row of `u`. That row has a value for `p`. It agrees with the candidate: the keys that both have are equal, by step 5; for an input `q` of `m` that is not a key and that the row has, the row's value and the candidate's value are both the value of `q` at keys that are equal on `H(q)`, which is one value by claim 1 (b) and claim 2, or both are the seed's value; a parameter that `m` adorns `nil`, and an output of `m` that is not a key, are left out; a key that `m` mints and that the row has is among the keys that both have. So `s` knows `p` for the candidate, `p` is an output of `m`, and step 4 gives `already known`: `x` does not pass step 4. Check the case where `p` is a key, and the case where the row of `u` has a key that `m` mints and that the message of `u` does not mint.

5. **The engine and S have the same runs of one task.** (a) For a reached record, the rows of its slots, in order, are a run of S of one task under C1, C2 and C3, with the seed as the initial knowledge of every role. (b) Each run of S of one task under C1, C2 and C3 is the rows of the slots of a reached record: each of its steps is an `accepted` outcome of the transaction that has the keys and the outputs of the instance. In particular the values of the inputs that S lets the sender supply are the values that the engine reads from the record. (c) Say whether a run of S of one task can be enabled only because an instance of another task is on the line; that is, whether leaving out the other tasks of a run of S gives a run of S.

6. **Safety carries over.** With claims 3 and 5: a protocol with key integrity that has no second production on any run of S is safe in the sense of section 8.3. So each of these gives it: the protocol is safe in L (the first answer, section 1); no exposed pair has a first conflict in L (the second answer, section 2). Say whether the converse holds: whether a protocol that is safe in the sense of section 8.3 can have a second production on a run of S that holds two tasks.

7. **Done and completes.** (a) For a reached record, the answer of DON-1 is `true` exactly when `is_done` is true for the views of the line of its rows. (b) With claims 5 and 7 (a), "completes" of section 8.3 is: every run of S of one task extends, by steps of the same task, to a line that is done. (c) The first answer (section 2) proves completion on one line under each of three conditions, for a protocol that is safe and live in L: the protocol has no key below its entry keys; no role receives a message that has a parameter which one of its own messages adorns `out` or `nil`; the same for `nil` alone, on a chain of keys or two sibling kinds under one root. Say whether each of the three gives "completes" in the sense of section 8.3, and whether the restriction to one task changes any of them.

8. **The templates are enough.** For a reached record `R`, a role `r` and a transaction `x` of a message `m` whose sender is `r`: if the outcome is `accepted` or `conflict`, then the message templates of `r` for `R` have exactly one template with the message `m` and with `keys` equal to the `keys` of `x`, and its `in` is the `in` of the accepted outcome. So an agent that sends only transactions made from its templates can make every accepted step, and "completes" is not weaker for such agents. The argument to check: the candidate of a template has no value for an output, so a row that has a key which `m` mints never agrees with it; but a row that has such a key and agrees with the candidate of `x` makes that key known, and `x` is refused in step 4; so each row that agrees with the candidate of `x` has no key that `m` mints, and agrees with the candidate of the template as well. Then say exactly when a template has no transaction with the outcome `accepted`.

9. **What each claim needs.** For each of claims 1 to 8: whether it needs key integrity, and whether it needs the record to be reached. A record that is written by hand can have two slots that are a second production.

## Candidate counterexamples

Each is a place where a claim might fail. Run it or rule it out. The first five are in `tests/verdict/test_section_8_safety.py` and were run.

- **`EitherOpens`** (V holds; two roles can each mint the entry key `id`, and each can close). After `Bid` with `id = I`: `Ask` with `id = I` and `Ask` with `id = J`. Claim 4 for a key, and step 2 against step 4.

  ```text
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

- **`ThirdProducer`** (V fails): `a -> b.X { in id; out p; }`, `c -> b.Y { in id; out p; }`, with `id` an external key. `Y` after `X` is a conflict, with an equal value of `p` also. Claim 3.
- **`ThirdMinter`** (V fails for a key): `a -> b.X { in id; out r; out p; }`, `c -> b.Y { in id; out r; out q; }`, with `r` a key. `Y` with the value of `r` that `X` minted is a conflict; with another value it is accepted. Claims 1 (c) and 3.
- **`TokenChoice`** (V fails; expected safe): `a -> b.Open { out id; }`, `a -> c.Give { in id; out tok; nil p; }`, `a -> b.X { in id; out p; nil tok; }`, `c -> b.Y { in id; in tok; out p; }`. Claim 6: safe in L, so safe here.
- **`RetryCross`** (V holds; safe; expected not to complete): `E` and `F` of one round each adorn the other's output `nil`, and `Win` reads both. Claim 7.

  ```text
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

- **A value learned by relay.** `a -> b.M { out id; out x; }`, `b -> c.N { in id; in x; out y; }`, `c -> b.O { in id; in x; out z; }`. The slot that holds `x` is `M`'s, which `c` never saw; the row of `N` gives it to `c`. Claims 2 and 5 (b).
- **A message in a round that reads a value of the task** (`StopAbove` of the fourth question). Its row in another round has the same value at the same home. Claim 2.
- **A key minted under two parents.** `Start` mints `r` under `t`. The same value of `r` is minted in two records of different `t`: these are two records. In one record, a message that mints `r` and another key `k` (`{ in t; out r; out k; }`) twice with the same `r` and different `k`. Claims 1 (c) and 3: both slots have `r`, `k` and `t`, and are not equal on `k`.
- **A row that has a key which the candidate mints, and whose message does not mint it.** `Start { in t; out r; }`, `Use { in t; in r; out v; }`, and a second `Start` with the value of `r` that `Use` carries. Claim 4's last sentence and claim 8.
- **A protocol with no external parameter.** A first record has no row of the seed and no task. DON-1 is `false` for it. Claim 7 (a).
- **A message with no output.** It is accepted once; again it is a `duplicate`. In S, C2 does the same. Claim 5.
- **Two tasks on one line of S.** `Open { out id; }` twice with two values, then a message of the first task. Claim 5 (c) and the converse in claim 6.
- **Step 2 reads the first slot that has the key.** An entry key that two messages mint (`EitherOpens`): is "the value that the record has" one value on a reached record? Claim 1.

## Where it is expected to be hard

- Claim 2. A row is not kept; it is worked out again from the record at each call. The argument rests on claim 1 (b), and on the fact that a slot is accepted only when each of its inputs has a value.
- Claim 5 (b). S takes the values of the inputs from the sender; the engine reads them. The fourth answer has "a transaction without its inputs completes in one way"; this claim needs it for the text of section 9.
- Claim 5 (c) and the converse in claim 6. Whether tasks on one line of S are independent for every key shape, or only for the shapes of the second answer, section 2.
- Claim 7 (a). DON-1 is worded with joined bindings; `is_done` with enactments and begun bindings. Whether the two are the same set for every key shape.
- Claim 8. The candidate of a template is not the candidate of any transaction.

## What was run

`tests/verdict/test_section_8_safety.py` (Claude's, 2026-11-29). 54 protocols: the 49 charter fixtures and five examples. Four have no key integrity, and the reference engine is not made for them. For each of the other 50, the walk starts at one first record and tries, for each record, each message template filled in and each message at each choice of the key values that the record has, with two values for each key and one value for each other parameter, to at most 400 records. Every walk is closed: it tried every record that it met. In all: 1,129 records and 9,058 transactions (2,160 accepted, 4,337 duplicate, 2,539 refused, 22 conflict).

- SAF-1: 41 protocols have the condition; 948 records; no conflict.
- Every protocol that the reference verifier shows safe (47): no conflict. The three that it does not show safe and that have key integrity (`KeyKnowledge`, `ThirdProducer`, `ThirdMinter`): a conflict in each.
- Every protocol whose completion the reference verifier proved (37): each walked record reaches a done record. `RetryCross`: no walked record reaches one.
- Claims 1 and 2, on the walked records: no second production; each input of each slot has exactly one value; the inputs of a slot, read from the next record, are the `in` of its outcome, and the inputs of the earlier slots do not change.
- Claim 8, on the walked transactions: each of the 2,182 with the outcome `accepted` or `conflict` has exactly one template with its message and keys, with the `in` of the accepted outcome.

`tests/engine/test_engine.py` holds the reference engine to the rules of `history.py`: the outcome, the templates and `done`, at each line of a walk by those rules. It walks every charter fixture with one value of each entry key, one and then two values of every other key, and one value of each non-key; and four protocols that the proofs turn on with two values of each non-key also. Each walk has a cap on its lines.

Not run: claims 5 (c), 6 and 7 (c) beyond the above; anything with more than one first record for a protocol, or more than two values of a key.

## What to send back

For each claim: holds, fails, or holds with a correction, with the proof or the counterexample, and what it assumes. For each counterexample: a charter and the run, in a bounded script that uses the engine of this repository. Say what was run and what was only argued.
