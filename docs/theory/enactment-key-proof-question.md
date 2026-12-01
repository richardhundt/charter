# A question for the proof reader: one enactment, by its entry keys

Drafted 2026-12-01 by Claude, and sent to the proof reader by Richard the same day, as it was in the working tree (it is not in a commit before the answer), and answered that day in `enactment_key_proofs.md`: claims 1 and 4 hold; claim 2 holds with a correction to (b); claim 3 holds for the outcomes of messages that have the seed's external keys, and fails for the templates as they were put; claim 5 (a) holds and 5 (b) fails; claim 6 is answered with qualifications. The text below is as it was sent. This is self-contained: every rule asked about is written out below. The model is the model of the eleventh question (`peer-records-proof-question.md`), written out again word for word, with one new rule of the protocol (rule W) and with a record for each enactment in place of one record for each agent. The rules are the text of `docs/section-9-for-peers.md` laid over `docs/specification.md`, sections 5.5 and 9, as the two are in this repository on 2026-12-01. No engine is built for the text. Nothing here is to be built by the reader, and nothing in the rules or in the model is to be changed to make a proof go through: where a claim fails, say so and give the counterexample.

## What is being considered

The eleventh answer (`peer_records_proofs.md`, section 6) shows that the union of the records of the agents is a record exactly when the records agree on each entry key, and that the rules do not give that: in `ForkEntry` two agents take two values of one entry key, no second production is reached, and each agent then refuses the other's messages.

Richard decided on 2026-12-01 how one enactment is told from another. Each message has each entry key (rule W below; `MSG-9` of the draft). The values of the entry keys in a message say which enactment the message is of, and a caller gives the message to the record that has those values. An agent has one record for each enactment that it takes part in, and no record has two enactments.

That this is enough is an argument of Claude's on top of section 6 of the eleventh answer. This question asks for it: that each message is of exactly one enactment, that two enactments never meet, that the records of one enactment have a union, that the verdict of the search is a verdict about it, and which rules of the draft never apply once the rule is there.

"Completes" is not asked here.

## The model: the protocol

A **protocol** has roles, parameters and messages. A parameter is a **key** or a **non-key**, and is **external** or not. A message has a sender and a receiver, which are two different roles, and a list of parameters, each adorned `in`, `out` or `nil`. A message has each parameter at most once.

- An **input** of a message is a parameter that it adorns `in`. An **output** is a parameter that it adorns `out`.
- The **keys of a message** are the keys among its inputs and outputs. Each message has one or more keys. No message adorns a key `nil`.
- A message **mints** a key that is one of its outputs.
- An external parameter is `in` in every message that has it. Each parameter that is not external is an output of one or more messages.
- An **entry key** is an external key, or a key that is an output of a message that has no key among its inputs.
- A **required parameter** is a non-key that is not private and not nilable.

**Key integrity** (`MSG-8`; every protocol has it). For each non-key `p` that is not external: (1) all the messages that have `p` as an output have the same keys, the **home** `H(p)`; (2) each message that has `p` in its list, with any adornment, has `H(p)` among its keys.

**Rule W** (`MSG-9` of the draft; new). Each message has each entry key of the protocol among its parameters, as an input or as an output.

A protocol below has rule W unless the text says that it does not. BSPL asks for less: a message has one key of the declaration or more (BSPL L₃).

## The model: the engine, as the draft has it

Values are JSON values of the declared types, each in one normal form. Equality of two values is defined, and it is an equivalence. Nothing below depends on more than that.

**A record** has a **seed** and a list of **slots**. The seed has one value for each external parameter. A slot is one message: its name; `keys`, with a value for each key of the message (a minted key is here); `in`, with a value for each input that is not a key; and `out`, with a value for each output that is not a key. The slots are in the order in which the record got them.

**The row of a slot**: each member of its `keys`, of its `in` and of its `out`. **The row of the seed**: the members of the seed; a protocol with no external parameter has none.

**The rules of a record.** An engine refuses a record that breaks one.

- `REC-11`: for each entry key, the values that the record has for it (in the seed, and in `keys` of each slot that has the key) are equal.
- `REC-13`: for a non-key `p` that is not external, two rows that each have a value for `p` and that have equal values for each key of `H(p)` have equal values for `p`. For an external non-key, each row that has it has the value of the seed.
- `REC-14`: no two slots have the same message and equal `keys`, `in` and `out`.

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

There is no step for a minted entry key: `OUT-11` of the seventh question is gone.

**A sent message** has the message name, `keys`, `in` and `out` of an `accepted` outcome.

**The outcome of a sent message** `t` of `m` for a record `R` (`RCV-5`) is the first of these that applies. It reads no role.

1. `malformed`: `t` has not the form of a slot of `m`, or a value is not of the type of its parameter.
2. `refused`: another enactment, as in step 2 above, for each entry key among the keys of `t`; or another seed (`OUT-12`), when `t` has a value for an external non-key that is not equal to the value in the seed.
3. `duplicate`: the record has a slot equal to `t`.
4. `conflict`: one or more slot of the record collides with `t`.
5. `accepted`, with the members of `t`.

**The next record** (`ENG-2`) of a record and an `accepted` outcome, of a transaction or of a sent message: the record with one more slot at the end, which has the message, the `keys`, the `in` and the `out` of the outcome.

**The message templates of a role** `r` for a record (`TPL-3`): one template for each message `m` and each choice `K` for which all of these are true. (1) The sender of `m` is `r`. (2) `K` has one value for each key that is an input of `m`, and each value is a value that a row that `r` has seen has for that key. (3) For each input of `m` that is not a key, `r` has seen a value at `K`. (4) For the candidate that has `K`, the values of (3), no value for a non-key output, and, for each entry key that `m` mints and that the record has a value for, that value: no parameter of `m` gives a reason. The template has `m`, `K`, the values of (3), and the names of the outputs of `m`.

**Done** (`DON-1`), about one record. A record has a **task** when one row has a value for each entry key. A **binding**: the values that one row has for the keys of the protocol, for a row that has a value for one or more entry keys. The **joined bindings**: the smallest set that has each binding, and that has the union of each two of its members that are equal on each key that both have. A **whole binding**: a joined binding that has a value for each key of the protocol. A required parameter is **bound** in a whole binding when it is external, or when a row of the record has a value for it and has, for each key of its home, the value of the whole binding. The answer is `true` when the record has a task and: (1) it has one or more whole binding; (2) each required parameter is bound in each whole binding; (3) for each binding, a whole binding has an equal value for each key of the binding. In every other case it is `false`.

## Peers, with a record for each enactment

- An **enactment value** is one value for each entry key of the protocol. With rule W, each transaction, each sent message and each slot has a value for each entry key (its `keys`, and for a transaction its `keys` and the minted keys in its `out`): the enactment value **of** the message.
- There is one **agent** for each role. One **seed** is fixed, the same for every record of every agent.
- Each agent has a **store**: for each enactment value, one record at most. A record of the store has the seed. The record **at** `E` is the record that the store has for `E`, or, when it has none, the record with the seed and no slot.
- A **peer state** is the stores of the agents and the set of the sent messages. At the start each store has no record and the set is empty.
- **Send.** The agent of the role `s` chooses a transaction `x` of a message whose sender is `s`. Let `E` be the enactment value of `x`. If the outcome of `x` for the agent's record at `E` is `accepted`, the store has the next record for `E`, and the sent message joins the set. Otherwise nothing changes.
- **Deliver.** Any sent message `t` of the set is given to the agent whose role is the receiver of its message. Let `E` be the enactment value of `t`. If the outcome of `t` for that agent's record at `E` is `accepted`, the store has the next record for `E`. Otherwise nothing changes. A sent message can be delivered at any time after it is sent, more than once, or never, and in any order with the others.
- A **reached peer state** is one that sends and deliveries give from the start.
- A **second production** in a peer state, as in the eleventh question: two distinct sent messages whose messages both have `p` as an output, where for a non-key `p` they have equal values of each key of `H(p)`, and for a key `p` they have equal values of `p` and of every key that both have.
- **The whole store** of an agent: the list that has each slot of each record of its store, once. **The engine without enactments**: the outcome of a transaction and of a sent message with step 2 left out ("another enactment"), the reason `another seed` kept; and the message templates with statement (4) reading "the whole store" where it reads "the record". This is LoST as it is: everything that an agent has of the protocol in one list, with no `REC-11`.

The model of the eleventh question is this model with one difference: there each agent had one record, and step 2 refused a message of another enactment value than the record's.

## Model L, as the safety search has it

From `src/flint/verifier/history.py` and `src/flint/verifier/search.py` in this repository; the first is the `history.py` of the earlier questions.

- An **instance** is a message name and a value for each `in` and `out` parameter of the message.
- Each role has a **history**: the instances that it sent or received, and its initial knowledge, which is one row of values of the external parameters, the same for every role (C3).
- **Agrees**, **known** and **enabled** are `_agrees`, `known_for` and `is_enabled`: every `in` known, no `out` known, no `nil` known, against the rows of the sender's history. The sender supplies the value of each `in`; an `in` is known only when a row has that value and agrees.
- **Insert** (`insert`; LoST III-E, Algorithm 1, as its line 11 is written). A history is read as one relation for each message name, and one for the initial knowledge. For each relation: let `U` be the parameters that its rows and the instance both have, and `K` the keys in `U`. The insertion is refused as inconsistent when some row of the relation equals the instance on `K` and no row of the relation equals it on `U`. An instance that the history already has changes nothing.
- A **step**: a role sends a candidate that is enabled against its history, and the instance is inserted in its history and is in flight; or an instance in flight is inserted in the history of its receiver, at any later time.
- The **search's conflict**, first kind: a send that has a non-key `p` as an output, when an instance that some role holds, or the initial knowledge, has a value for `p` under the same values of `H(p)`. "The test is the second binding, not a difference of values."
- The **search's conflict**, second kind, for a key: an enabled candidate of a role that mints a key `k`, and an instance that some role holds, sent by another role, of a message that mints `k`. Let the coincidence be the candidate with, for every key that it mints and that the instance has, the value of the instance. It is a conflict when the instance has the candidate's values for the input keys that both have, and the coincidence is enabled for the sender.
- **One enactment.** The search gives one value to each key that an entry message mints. Entry messages that mint the same key are alternatives, each its own start.
- A protocol is **safe in L** when no run of L of one enactment reaches a conflict of either kind. This is what the reference verifier writes as `transfer`, when its search finishes.

## The claims

For each claim: holds, fails, or holds with a correction; the proof or the counterexample; and what it assumes. Rule W is a premise of each claim.

1. **Each message is of one enactment.** (a) A record that keeps `REC-11` and has one or more slots has exactly one enactment value, and each of its slots has that value. (b) In each reached peer state, each slot of the record that a store has for `E` has the enactment value `E`. (c) In a run of this model, step 2 gives `another enactment` only for a message whose value for an external key is not the value of the seed. So for one seed and messages that have the seed's values, the reason `another enactment` is reached only when a caller gives a message to the wrong record.

2. **Two kinds of message.** In each reached peer state, the message of each `accepted` transaction either has each entry key as an input, or has no key among its inputs and mints each entry key. A message that has a key among its inputs and mints an entry key is never accepted. The argument to check, in two steps. First: if the protocol has an external key, each message has it as an input (rule W), so no message is without a key among its inputs, the entry keys are exactly the external keys, and no message mints one. Second: let the protocol have no external key, and let `m` have the key `j` as an input and mint the entry key `e`. `j` is not external, so the sender knows `j` only by the row of a slot that has a value for `j` and agrees with the candidate. That row has a value for `e` (rule W), and it agrees only when that value is the candidate's; then the same row makes `e` known, and step 4 gives `already known`. If no row agrees, step 4 gives `unknown` for `j`. Say whether this needs more than rule W and the definitions. Then: (a) in a protocol with an external key the entry keys are exactly the external keys; (b) in a protocol with no external key, the first slot of each record has no key among its inputs, and it gives the record its whole enactment value at once.

3. **Two enactments do not meet.** In each reached peer state, for each agent, each transaction `x` of its role and each sent message `t` of which it is the receiver: the outcome for the record at the enactment value of the message is the outcome of the engine without enactments for the whole store, with the same word, the same reasons, the same collisions, and for `accepted` the same `in`. And the message templates of the role for the whole store are the templates for the record with no slot together with the templates for each record of the store, less the templates that are in two of those lists. So the runs of this model are the runs of LoST as it is, with everything that an agent has in one list, and rule W with a record for each enactment neither adds a run nor loses one. The argument to check: with rule W the home of each non-key has each entry key, a row of another enactment has another value for an entry key that the candidate has, and so such a row does not agree, gives no value that the role has seen at the keys, is not a duplicate and does not collide.

4. **The union.** Let no reached peer state have a second production. Then in each reached peer state, for each enactment value `E` and each set of agents: (a) the list that has the seed and each slot of their records at `E`, once, in any order, keeps `REC-11`, `REC-13` and `REC-14`; (b) giving each slot of one agent's record at `E` to the engine with another agent's record at `E`, as a sent message, in any order, has the outcome `accepted` or `duplicate` each time, and ends with that list for the two. Section 6 of the eleventh answer proves (a) and (b) for records that agree on each entry key; say whether it carries over as it is, with claim 1 giving the agreement. (c) Say whether the premise can be weaker: no second production among the sent messages of one enactment value, for each value. With rule W two sent messages of two enactment values are never a second production of a non-key, since each home has each entry key; say whether that is so for a key also.

5. **The verdict.** (a) If the protocol is safe in L (one enactment, as the search has it; the verdict `transfer`), then no reached peer state of this model has a second production. The eleventh answer, section 5 (a), has this for one record for each agent; say whether it carries over, for each number of enactment values in one run, for an entry key whose type has few values or one, and when two roles mint the same enactment value in two entry messages. (b) The eleventh answer, section 5 (c), shows that the search can report a conflict for a protocol in which no second production is reached (`PartialPick`). `PartialPick` does not have rule W. Say whether, with rule W, the protocol is safe in L exactly when no reached peer state has a second production, or give a protocol with rule W for which the search reports a conflict and no second production is reached.

6. **What no longer applies.** (a) Statement (4) of `TPL-3` gives a minted entry key the value that the record has. The eleventh answer, section 8, needs it for `HeldEntryStamp`, which does not have rule W. With rule W, for the record of one agent: say whether the statement can read "for the candidate that has `K` and the values of (3)" with nothing about entry keys, and still each `accepted` transaction has exactly one template; and say which templates then have no `accepted` transaction for that record. The expectation: a template of an entry message, for a record that has a slot; each transaction for it is of another enactment or is refused with `already known`. (b) Section 7 of the eleventh answer gives two reasons why one record for several roles is not those roles with a record each: a message between two of the roles is known when it is sent (`EarlyKnowledge`), and the test of step 2 reads the whole record (`OnlyOpen`). Say whether, with rule W and a record for each enactment, the first reason is the only one left. (c) Say which of the counterexamples of the eleventh answer need a protocol without rule W. The run below finds that `ForkEntry`, `PartialPick`, `HeldEntryStamp` and `Again` do not have it.

7. **What each claim needs.** For each of claims 1 to 6: whether it needs key integrity, one seed, and the premise of no second production.

## Candidate counterexamples

Each is given as the messages of a protocol. Unless the text says otherwise, each parameter is a string of any value and no parameter is external. Each that Claude wrote is a charter in `experiments/peer_records/way1_candidates.charter`, under the name given, and compiles.

- **A round mints the entry key** (claim 2; `PingPongChain` of the tests, with shorter names). `id` is an entry key by `Start`. `Ping` has a key among its inputs and mints `id`. Each message has `id`. The expectation is that `Ping` is never accepted.

```text
a -> b.Start { out id; }
b -> a.Pong  { in id; out r; }
a -> b.Ping  { in r; out id; }
```

- **A key input that the seed gives** (claim 2; `SeedKey`). `t` is an external key and `k` is a key. `Make` mints `k` and has the input `t`. Then `k` is not an entry key: each message has `t` as an input, by rule W, and none is without a key among its inputs. The candidate is a protocol in which a message has a key among its inputs, known from the seed alone, and mints an entry key; the argument says there is none.

```text
a -> b.Make { in t; out k; }
b -> a.Use  { in t; in k; out v; }
```

- **Two roles begin** (claims 4 and 5; `EitherOpens` of the eleventh answer). The buyer and the seller each have an entry message that mints `id`. With two values of `id` there are two enactments, and nothing is shared. With one value, `Bid` and `Ask` are a second production of the key `id` and of `price`, and the two agents have records at one enactment value. The expectation is that the search says unsafe, and that claim 4 says nothing about the protocol. run: with two values, the walk reaches states with a second production, and no check of a record fails.

```text
buyer -> seller.Bid  { out id; out price; }
seller -> buyer.Ask  { out id; out price; }
buyer -> seller.Take { in id; in price; out deal; }
seller -> buyer.Sell { in id; in price; out deal; }
```

- **One role, two entry messages** (claims 1 and 2; `TwoStarts`). The role `a` can begin with `Fast` or with `Slow`. For one value of `id`, its own record refuses the second with `already known`. For two values there are two enactments.

```text
a -> b.Fast { out id; out p; }
a -> b.Slow { out id; out q; }
b -> a.Done { in id; in p; out r; }
```

- **Two entry keys** (claims 1 and 2; `TwoEntryKeys`). One message mints the two. A message that mints one of them and has the other as an input (`Half`) is the candidate against claim 2 (b); the argument says that it is never accepted.

```text
a -> b.Open { out x; out y; }
b -> a.Half { in x; out y; out v; }
b -> a.Note { in x; in y; out w; }
```

- **A value with one name in two enactments** (claim 3; `SameRoundName`). The round key `r` has the same value `R` in the enactments `I` and `J`: `Start(I, R)` and `Start(J, R)`. `Close` has `id` and `r` as inputs. The expectation is that `Close(J, R)` reads nothing of `Start(I, R)`, in the whole store also, because each row has `id`.

```text
a -> b.Open  { out id; }
a -> b.Start { in id; out r; out p; }
b -> a.Close { in id; in r; in p; out q; }
```

- **A `nil`** (claim 3; `NilCase`). `Cancel` has `q` adorned `nil`. In the whole store a row of another enactment has a value for `q`. The expectation is that it does not agree with the candidate, because it has another value for `id`.

```text
a -> b.Open   { out id; out p; }
b -> a.Answer { in id; in p; out q; }
a -> b.Cancel { in id; nil q; out c; }
```

- **An external non-key** (claims 2 (a), 3 and 4; `ExternalLimit`). `limit` is external and not a key. A charter with an external parameter has an external key (the charter's rule `PAR-7`), here `t`, so the entry key is `t` and the seed gives the enactment value. Each record has the seed's value of `limit`. Two agents whose seeds differ are outside the model (`SplitSeed` of the eleventh answer; the reason `another seed`).

```text
a -> b.Open   { in t; in limit; out p; }
b -> a.Answer { in t; in limit; in p; out q; }
```

- **A protocol with no entry key** (`NoEntryKey`). Each message has a key among its inputs and no key is external. No message is ever accepted, and rule W asks nothing. One of the 356 protocols of the tests is like this.

- **An entry key with one value** (claim 5 (a); `OneValueId`). The type of `id` has one value. There is one enactment value, and each agent has one record.

## Where it is expected to be hard

- **Claim 5.** The search gives one value to each key that an entry message mints, and it tests a candidate that is enabled, not one that is sent. This model has a record for each value. That one value stands for each value needs an argument about renaming, and it must be right for a key of a type with few values and for two roles that mint one value.
- **Claim 3, the templates.** Statement (4) of `TPL-3` reads "the record has a value" for an entry key. The whole store has many values. The claim is written for the outcomes first; the part on the templates may need a correction.
- **Claim 6 (a).** The eleventh answer gives an exact criterion for a template with no accepted filling. The question is which part of it is left with rule W.
- **Claim 2 for a key of a type with one value**, where two messages of two rounds cannot have two values.

## What was run

By Claude, 2026-12-01, with `experiments/peer_records/way1_checks.py`. It uses `draft_rules.py`, a reading of the draft's rules that checks no form; it is not the engine. Bounds: 240 seconds, and for each walk 3,000 states and 150,000 transactions tried. `way1_checks.txt` is what it printed.

The protocols: the 20 of the eleventh answer (`cases.charter`), the 8 candidates above that have a charter (`way1_candidates.charter`), and the 9 of `tests/wire/protocols/`. 37 in all. Four do not have rule W, all of the eleventh answer: `ForkEntry`, `PartialPick`, `HeldEntryStamp` and `Again`.

For each of the other 33: every state of the model above that is reached with two values of each parameter that is not external, and one value of each external parameter, in any order of deliveries. 24 walks closed, and 9 stopped at a bound.

| Checked at each step | Claim | Result |
|---|---|---|
| The record at the enactment value of the message never gives `another enactment`, and a delivery is never `refused`. | 1 (c) | No failure. |
| No `accepted` message has a key among its inputs and mints an entry key. | 2 | No failure. `Ping` of `PingPongChain` and `Half` of `TwoEntryKeys` are never accepted. |
| The outcome for the record at the enactment value is the outcome of the engine without enactments for the whole store: the word, the reasons, the collisions. | 3, the outcomes | No failure, in runs with two enactments (19 of the walks) and with four (`TwoEntryKeys`). |
| Each record of each store keeps `REC-11` and `REC-13`. | 1 | No failure. |
| For each enactment value: the list of the slots of all the agents keeps `REC-11`; and keeps `REC-13` when the sent messages of that value have no second production. | 4 (a), with the premise of 4 (c) | No failure. |

Not run: the message templates of claim 3 and of claim 6 (a); claim 4 (b); claim 5, for which the search was not called; and claim 6 (b).

Also run, 2026-12-01, on the 356 distinct protocols of the tests with the verdicts of 2026-11-30 (a scratch script that reads the declarations only): four do not have rule W (`MissingAbove`, `PairPartial`, `TwoEntries`, `EntryGrid`), and each of the four is safe on one record and not safe in L, or the search did not finish for it. Each of the 246 protocols that are safe in L has rule W.

## What to send back

For each claim: the finding, the proof or the counterexample, and what it assumes. A counterexample as a charter that compiles, with the run that shows it. Say which statements were checked with a program and which are proofs by hand. If a claim holds only with a correction, give the corrected statement in full.
