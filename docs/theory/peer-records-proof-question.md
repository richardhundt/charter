# A question for the proof reader: records kept by peers

Drafted 2026-12-01 by Claude, and sent to the proof reader by Richard the same day, as it is at commit `04b2256`, and answered that day in `peer_records_proofs.md`: claims 1, 2, 3 and 8 hold; claims 4 and 5 hold in part; claims 6 (a), 6 (b) and 7 fail. The text below is as it was sent. This is self-contained: every rule asked about is written out below. The rules are the text of `docs/section-9-for-peers.md` laid over `docs/specification.md`, sections 5.5 and 9, as the two are in this repository on 2026-12-01. The text is what is asked about. No engine is built for it: the reference engine in `src/flint/engine/` is for section 9 as it stands, with one record of a whole enactment. Nothing here is to be built by the reader, and nothing in the rules or in the model is to be changed to make a proof go through: where a claim fails, say so and give the counterexample.

## What is being considered

Until now this project had one record for one enactment. Whoever keeps that record decides the order of the messages: a sequencer. Richard decided on 2026-12-01 that there is none. Each agent keeps a record of the messages that it sent and the messages that it received, decides what it can send from that record, and receives a message at any later time. That is BSPL under LoST, and it is model L of the first answer.

The earlier answers are about one line (model S) and about one record (sections 8.3 and 9 of the specification). The sixth answer proves that the engine of section 9 and S have the same runs of one task. This question asks the same for the new text and L, and asks for the property that the decision is made for: the records of the agents never disagree, so their union is a record.

"Completes" is not asked here. It has its own question when section 8.3 is written for this model.

## The model: the protocol

A **protocol** has roles, parameters and messages. A parameter is a **key** or a **non-key**, and is **external** or not. A message has a sender and a receiver, which are two different roles, and a list of parameters, each adorned `in`, `out` or `nil`. A message has each parameter at most once.

- An **input** of a message is a parameter that it adorns `in`. An **output** is a parameter that it adorns `out`.
- The **keys of a message** are the keys among its inputs and outputs. Each message has one or more keys. No message adorns a key `nil`.
- A message **mints** a key that is one of its outputs.
- An external parameter is `in` in every message that has it. Each parameter that is not external is an output of one or more messages.
- An **entry key** is an external key, or a key that is an output of a message that has no key among its inputs.
- A **required parameter** is a non-key that is not private and not nilable.

**Key integrity** (`MSG-8`; every protocol has it). For each non-key `p` that is not external: (1) all the messages that have `p` as an output have the same keys, the **home** `H(p)`; (2) each message that has `p` in its list, with any adornment, has `H(p)` among its keys.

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

## Peers

- There is one **agent** for each role. Each agent has one record. Claim 7 asks about one record for several roles.
- At the **start**, each record has the same seed and no slot.
- A **peer state** is the records of the agents and the set of the sent messages.
- **Send.** The agent of the role `s` chooses a transaction of a message whose sender is `s`. If the outcome for its record is `accepted`, its record becomes the next record, and the sent message joins the set. Otherwise nothing changes.
- **Deliver.** Any sent message of the set is given to the agent whose role is the receiver of its message. If the outcome for that agent's record is `accepted`, the record becomes the next record. Otherwise nothing changes. A sent message can be delivered at any time after it is sent, more than once, or never, and in any order with the others.
- A **reached peer state** is one that sends and deliveries give from a start.
- A **second production** in a peer state: two distinct sent messages whose messages both have `p` as an output, where for a non-key `p` they have equal values of each key of `H(p)`, and for a key `p` they have equal values of `p` and of every key that both have. The two values of a non-key `p` can be equal.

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

For each claim: holds, fails, or holds with a correction; the proof or the counterexample; and what it assumes.

1. **The record of an agent.** In each reached peer state, for each agent: (a) the record keeps `REC-11`, `REC-13` and `REC-14`; (b) each slot of the record has the role of the agent as the sender or as the receiver of its message, so what the role has seen is the seed and every slot of the record; (c) the record has exactly one slot for each message that the agent sent, and one at most for each sent message of which it is the receiver.

2. **No conflict when an agent sends.** In a reached peer state, a transaction of the role `s` that passes steps 1 to 4 for the record of the agent of `s` does not have the outcome `conflict`. The argument to check: a slot that collides on an output `p` of `m` has a row with a value for `p` and with the candidate's values of `H(p)`, which are all the keys of `m`; each non-key input of `m` that the row has is equal to the candidate's by `REC-13`; so the row agrees, `s` knows `p`, and step 4 refuses. A slot cannot collide on an input, because the candidate's value of an input is a value of a row of the same record at the same home. Say whether the argument needs more than `REC-13` and key integrity.

3. **Only the set of slots is read** (`UNI-1` of the draft). Let two records have equal seeds and the same slots in two orders, and let both keep the rules of a record. Then: each transaction and each sent message has the same outcome for the two, with the collisions of a `conflict` in two orders at most; the two lists of message templates of each role have the same templates, in two orders at most; `DON-1` gives the same answer; and step 2 of the two outcomes ("the first slot that has the key") reads the same value.

4. **The engine and L have the same runs.** (a) For each reached peer state, the rows of each agent's slots, in order, with the seed as the initial knowledge of every role, are the histories of a state that L reaches by the same sends and deliveries; each `accepted` send is an enabled candidate, and no insertion of L is refused. (b) Let a run of L of one enactment under C3 have no second production. Then each of its sends is an `accepted` transaction for the sender's record, each of its insertions at a receiver is an `accepted` or a `duplicate` sent message, and the peer states are the histories. In particular the values of the inputs that L lets the sender supply are the values that the engine reads from the sender's rows. (c) Say exactly where the two differ on a run that has a second production. Two places are known: L's insertion compares on each key that two instances share, and the engine compares at the home (candidate `TwoCarriers`); and the engine refuses a transaction whose entry key differs from the record's, where L has a second tuple. Say whether there is a third.

5. **Safety.** (a) If no reached peer state has a second production, then no delivery in any reached peer state has the outcome `conflict`, and none has the reason `another seed`. (b) The converse fails: a protocol can have a reached second production and no delivery with the outcome `conflict` in any reached peer state (candidate `SplitReceivers`, and a parameter whose type has one value). Confirm or refute; and say for which protocols the converse holds. (c) A protocol is safe in L exactly when no reached peer state has a second production. Say whether the search's second kind of conflict, which is about a candidate that is enabled and not about one that is sent, is the same thing as a reached second production of a key, for all values. So "safe" of section 8.3 can be written as "no reached peer state has a second production", and the verdict `transfer` is a verdict about it.

6. **The union** (`UNI-2` of the draft). Let no reached peer state have a second production. In each reached peer state: (a) for each set of agents, the list that has the seed and each slot of their records, once, in any order, keeps `REC-11`, `REC-13` and `REC-14`; (b) giving each slot of one agent's record to the engine with another agent's record, as a sent message, in any order, has the outcome `accepted` or `duplicate` each time, and ends with that list for the two; (c) for the list of all the agents, when each sent message was delivered, say whether `DON-1` is `true` exactly when `is_done` of `history.py` is true for the histories; (d) say exactly how the answer of `DON-1` for one agent's record relates to the answer for the list of all the agents. Neither implies the other is the expectation (candidates `Purchase` and `UnseenRound`).

7. **One record for several roles.** Let a set `G` of roles share one record: a send by a role of `G` is decided for the shared record, and a sent message whose receiver is in `G` is delivered to it. Let no reached peer state have a second production. Then each transaction of a role of `G` has the same outcome for the shared record as for a record of that role alone, each role of `G` has the same message templates, and the shared record is at each moment the list of claim 6 (a) for `G`. Say where this fails when there is a second production (candidates `ThirdProducer` and `EitherOpens`), and whether `G` being every role gives exactly the runs of S in which a message is delivered when it is sent.

8. **The templates.** For a reached peer state, a role `r` and a transaction `x` of a message `m` whose sender is `r`: if the outcome for the record of `r`'s agent is `accepted`, the message templates of `r` have exactly one template with the message `m` and with `keys` equal to the `keys` of `x`, and its `in` is the `in` of the outcome. The sixth answer (section 8) proves this exactly when no minted key of `x` is an entry key that the record has; statement (4) of `TPL-3` is new and is meant to cover that case (candidate `HeldEntryStamp`). Then say exactly when a template has no transaction with the outcome `accepted`.

9. **What each claim needs.** For each of claims 1 to 8: whether it needs key integrity, equal seeds, and the premise of no second production.

## Candidate counterexamples

Each is a place where a claim might fail. Run it or rule it out. None was run against the new text, because no engine has it; "What was run" says what was run with the search and with `history.py`.

- **`Order`** (two roles can each produce `outcome`; each sends to the other). Each agent sends; each delivery is a `conflict` when the two values differ, and `accepted` when they are equal. Claims 5 and 6. The search calls it unsafe in L (run, 2026-12-01).

  ```text
  protocol Order {
    roles { buyer: Agent; seller: Agent; }
    bindings { id: String @key; item: String; outcome: String; }
    messages {
      buyer  -> seller.Place  { out id; out item; }
      buyer  -> seller.Cancel { in id; in item; out outcome; }
      seller -> buyer.Ship    { in id; in item; out outcome; }
    }
  }
  ```

- **`SplitReceivers`**: `a -> b.X { in id; out p; }`, `c -> d.Y { in id; out p; }`, with `id` an external key. A second production that no agent ever holds two values of. Claim 5 (b).
- **`ThirdProducer`**: `a -> b.X { in id; out p; }`, `c -> b.Y { in id; out p; }`, with `id` an external key. With separate records both sends are accepted and `b` gets a `conflict` at the second delivery when the values differ. With `a` and `c` in one record, `Y` with another value is a `conflict` at the send, and with an equal value it is accepted. Claims 5 and 7.
- **`TwoCarriers`**: `a -> c.X { in id; out p; }`, `b -> e.Y { in id; out p; }`, `a -> d.Ca { in id; in p; out r; }`, `b -> d.Cb { in id; in p; out r; }`, with `id` an external key and `r` a key. `d` receives `Ca(id, p = 1, r = A)` and `Cb(id, p = 2, r = B)`. The engine compares `p` at its home `{id}` and gives `conflict`. L's insertion compares on `id` and `r`, finds no row equal on both, and inserts. Claim 4 (c).
- **A value learned by relay**: `a -> b.M { out id; out x; }`, `b -> c.N { in id; in x; out y; }`, `c -> b.O { in id; in x; out z; }`. `c` never has `M`. Its only row with `x` is the row of `N`, where `x` is under `in`. Claims 1 and 4 (b).
- **A message that arrives before the message that produced its input** (LoST III-D, Figure 4): `b -> s.Order { out id; out price; }`, `b -> bank.Pay { in id; in price; out ref; }`, `bank -> s.Funds { in id; in price; in ref; }`. `Funds` is delivered to `s` before `Order`. Claims 4 and 6 (b).
- **`EitherOpens`** (two roles can each mint the entry key `id`). `buyer` sends `Bid` with `id = I`; `seller`, who has not received it, sends `Ask` with `id = J`, or with `id = I`. Each delivery: another enactment, or accepted. Claims 4 (c), 5 (c) and 7.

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

- **`HeldEntryStamp`** (the sixth answer, section 8). All four messages are from `a` to `b`, and every parameter is a key: `Seed { out t; }`, `Both { out t; out k; }`, `Start { in t; out r; }`, `Stamp { in t; in r; out k; }`. After `Seed(T)`, `Start(T, 0)`, `Start(T, 1)`, `Stamp(T, 0, K)`: `Stamp(T, 1, K)` is accepted, and with `OUT-11` gone nothing refuses it. Does statement (4) of `TPL-3` give it a template, and no template for `Both`? Claim 8.
- **`SplitSeed`**: two agents start with two values of an external non-key `x`, and one sends a message that has `x` as an input. The premise of equal seeds is broken; the delivery is `refused` with `another seed`. Claim 9.
- **`Purchase`** (LoST, Listing 1). When `Shipper` sends `deliver`, the enactment is complete and `S` has no row with `outcome`. Claim 6 (d).
- **`UnseenRound`**: `a -> b.Open { out t; out g; }`, `a -> b.StartB { in t; out r; }`, `b -> a.EndB { in t; in r; out v; }`, `a -> c.StartC { in t; out r; }`, `c -> a.EndC { in t; in r; out v; }`, with `g` and `v` required. After `Open`, `StartB` and `EndB` of one round, `b`'s record is done. When `a` has also sent `StartC` of a second round, the list of all the agents is not done. Claim 6 (d). (After `Open` alone, `b`'s record is not done: no binding has a value for `r`.)
- **A message with no output**, delivered twice, and sent twice. Claims 1 (c) and 3.
- **Two orders of delivery.** `b` receives `M1` then `M2`, and a second agent of the same state receives `M2` then `M1`. The templates of a role list the values of a key in the order of the rows. Claim 3.

## Where it is expected to be hard

- Claim 4 (b). L takes the value of each input from the sender. The engine reads it from the sender's rows at the home. The sixth answer follows an input backwards on one line; here the witness must be in the sender's own record, and it can be a row where the parameter is under `in`.
- Claim 4 (c) and claim 5 (c). The search's conflict of the second kind is a statement about what a role could send. A second production is a statement about what was sent. And the search fixes one value for each entry key.
- Claim 6 (a) for a key: two slots of two agents that mint the same key with the same value, in a protocol where one role mints it in two rounds.
- Claim 7 for an entry key. A role of `G` that has not seen the value of an entry key which another role of `G` has: step 2 reads the shared record, and what the role has seen does not have the value.
- Claim 8. The candidate of statement (4) has a value for a minted key, which the candidate of a template never had before.

## What was run

Nothing was run against the text asked about. Run on 2026-12-01 with the safety search of this repository (`safety_under_lost`): `Order` is unsafe; a two-phase commit with a coordinator and two participants is safe; the same with a participant that produces the decision itself is unsafe (budgets 3,000 and 20,000). Of 356 distinct protocols of the tests, in verdicts written on 2026-11-30 at a budget of 3,000: 294 are shown safe on one record; 246 of those have `transfer`; of the other 48, the search calls 38 unsafe in L and does not finish on 10.

Run the same day, on the candidates above, each written as a charter and compiled (a scratch script; budget 20,000):

| Candidate | The search, in L | What else was run |
|---|---|---|
| `SplitReceivers`, `ThirdProducer`, `TwoCarriers`, `EitherOpens` | unsafe | `TwoCarriers`: `insert` of `history.py` puts `Cb(I, p = 2, r = B)` in the history of `d` after `Ca(I, p = 1, r = A)`, with no refusal. |
| The relay, the message that arrives first, `UnseenRound`, `Purchase` | safe | `UnseenRound`: `DON-1`, with the reference engine, whose rule for it does not change: `true` for `b`'s three slots, `false` for the list with `StartC` also, `false` for `Open` alone. |
| `HeldEntryStamp` | not finished at this budget | `is_enabled` of `history.py`, after the four sends: `Stamp(T, 1, K)` is enabled, and `Both(T, K)` is not. |

`tests/engine/test_engine.py` holds the reference engine, which is the old one, to the rules of `history.py` on one line.

## What to send back

For each claim: holds, fails, or holds with a correction, with the proof or the counterexample, and what it assumes. For each counterexample: a charter and the run. A bounded script can use `history.py` and the compiler of this repository; it cannot use an engine for the new text, because there is none. Say what was run and what was only argued.
