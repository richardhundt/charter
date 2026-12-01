# A question for the proof reader: completion for peers

Drafted 2026-12-01 by Claude, sent to the proof reader by Richard the same day as it is at commit `afc2d70`, and answered that day in `peer_completion_proofs.md`: claim 1 holds; claim 2 holds when the enactment value has the seed's value for each external key, and fails as it was written, with the two chosen freely (`SeedMismatch`); claim 3 holds, with "determined" read for the set of slots and not for their order; claim 4 holds, with `CrossStuck` confirmed and a condition on the declarations that is sufficient for the two senses to agree. The text below is as it was sent. This is self-contained: every rule asked about is written out below. The model is the model of the eleventh and the twelfth question, written out again word for word: the protocol with rule W, the engine as the draft of section 9 has it, and model L. What is new is the definition of "completes" for agents that each keep a record, from the draft `docs/section-8-for-peers.md`. No engine is built for the text. Nothing here is to be built by the reader, and nothing in the rules or in the model is to be changed to make a proof go through: where a claim fails, say so and give the counterexample.

## What is being considered

Section 8.3 of the specification says what the words "safe" and "completes" of a verdict mean. As it stands it is about one record of a whole enactment. The draft writes the two for peers:

- **safe**: no reached peer state has a second production. The eleventh and the twelfth answer are about this, and it is not asked again.
- **completes**: from each reached peer state, a peer state is reached in which the sent messages make a done record.

The draft says three things about "completes" that rest on an argument of Claude's: that whether an enactment is done is a fact about the sent messages alone; that "completes" is liveness with the histories of LoST, so that a verdict of a search with those histories is a verdict about it; and how it differs from "completes" on one record. This question asks for them. It does not ask for a procedure that decides "completes".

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

## Peers, for one enactment

- One **seed** and one **enactment value** (one value for each entry key) are fixed. With rule W, each transaction and each sent message has a value for each entry key. Below, each has the fixed enactment value. The twelfth answer (sections 3 and 4) shows that two enactments do not meet, so one is enough.
- There is one **agent** for each role. Each agent has one record. At the **start**, each record has the seed and no slot.
- A **peer state** is the records of the agents and the set of the sent messages.
- **Send.** The agent of the role `s` chooses a transaction of a message whose sender is `s`. If the outcome for its record is `accepted`, its record becomes the next record, and the sent message joins the set. Otherwise nothing changes.
- **Deliver.** Any sent message of the set is given to the agent whose role is the receiver of its message. If the outcome for that agent's record is `accepted`, the record becomes the next record. Otherwise nothing changes. A sent message can be delivered at any time after it is sent, more than once, or never, and in any order with the others.
- A peer state `B` is **reached from** `A` when sends and deliveries give `B` from `A`, in zero or more steps. A **reached peer state** is one that is reached from the start.
- A **second production** in a peer state: two distinct sent messages whose messages both have `p` as an output, where for a non-key `p` they have equal values of each key of `H(p)`, and for a key `p` they have equal values of `p` and of every key that both have.
- A protocol is **safe** when no reached peer state has a second production, for each seed and each enactment value.
- **The record of the enactment**, for a peer state: the record that has the seed and, as its slots, each sent message of the set, once, in any order.
- A peer state is **done** when `DON-1` (written out above) gives `true` for its record of the enactment.
- A safe protocol **completes** when, for each seed and each enactment value, from each reached peer state a done peer state is reached.
- A peer state is **settled** when each sent message of the set is a slot of the record of the agent of its receiver.
- **One record** (section 8.3 of the specification as it stands; model S of the earlier answers, with every message received at once). A **step at once** from a settled peer state: a send, and then the delivery of that sent message, when both are accepted. The **one-record states** are the settled peer states that steps at once give from the start. A protocol **completes on one record** when from each one-record state a done state is reached by steps at once.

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

- **Done in L** (`is_done` of `history.py`, for the whole vector of histories). The rows are each instance of each history and the row of the initial knowledge. A **task** is a value for each entry key that one row has whole. For a task: a row is **of the task** when it has one or more entry keys and has the task's value for each entry key that it has; what is **begun** is, for each row of the task, its values for the keys of the protocol that it has; the **joins** are the smallest set that has each begun binding and the union of each two of its members that are equal on each key that both have; the **enactments** of the task are the joins that have a value for each key of the protocol. An enactment is **complete** when, for each required parameter, some row has a value for the parameter and has the enactment's value for each key of the parameter's home that the row has. The vector is done when it has one or more task, and for each task: it has one or more enactment, each enactment is complete, and each begun binding is extended by an enactment (the enactment has each of its values).
- **Live in L**: from each state that a run of L of one enactment reaches, a state is reached whose vector of histories is done. No fairness is assumed: a path must exist.

## The claims

For each claim: holds, fails, or holds with a correction; the proof or the counterexample; and what it assumes. Rule W is a premise of each claim.

1. **Done is a fact about the sent messages.** Let the protocol be safe. In each reached peer state: (a) the record of the enactment keeps `REC-11`, `REC-13` and `REC-14` (this is `UNI-2`; the eleventh answer, section 6, and the twelfth, section 4; say whether anything is left to prove for the list of all the sent messages, of which some were never delivered); (b) the answer of `DON-1` for it is "done in L" for the histories that have, for each agent, the rows of the slots of its record, with the seed as the initial knowledge (the eleventh answer, section 6 (c), has this for a valid union); (c) a delivery does not change whether a peer state is done; (d) a send can change it in the two directions: from not done to done, and from done to not done. Give the example for the second direction, or say that there is none.

2. **"Completes" is liveness in L.** Let the protocol be safe in L. (a) Each reached peer state, with a delivery that changes nothing left out, is a state that L reaches by the same sends and the same deliveries, with the same histories; and each state that L reaches in one enactment is a reached peer state in that sense. The eleventh answer, section 4, has the two directions for runs with no second production. (b) So the protocol completes exactly when it is live in L. (c) Say what the equivalence needs of L: one value for each entry key (the twelfth answer, section 5 (a), has a renaming for safety; say whether the same renaming is right for "from each state a done state is reached", also for a key of a type with few values); and that a sent message can be delivered again here and is consumed in L. (d) Say whether (b) holds for each safe protocol, also one for which the search of L reports a conflict (`PartialPickW` of the twelfth answer), when "live in L" is read on the concrete runs of L and not on the search.

3. **Settled states.** Let the protocol be safe. (a) From each reached peer state, the deliveries of each sent message that its receiver does not have are all accepted, in any order, and they give the settled peer state that has the same sent messages; that state is determined by the set of the sent messages. (b) So the protocol completes exactly when, from the settled state of each reached peer state, a done state is reached. (c) The path from a settled state to a done state cannot always be made of steps at once. The candidate is `RetryCross` (the first answer, `forked_line_proofs.md`, section 2): confirm that it is safe and completes here, and that it has a settled peer state from which each path to a done state has two messages that cross. Say whether the one-record states are exactly the settled states whose sent messages can be put in an order in which each is accepted with the ones before it delivered.

4. **One record and peers.** Let the protocol be safe in L. (a) A protocol can complete here and not complete on one record (`RetryCross`). (b) A protocol can complete on one record and not complete here. The candidate is `CrossStuck`, below: confirm or refute it. If it stands, say for which protocols "completes on one record" gives "completes" here; the first answer, section 2, has a text check ("for each message `m` and each schema `n` received by the sender of `m`, `n` carries none of the parameters forbidden by `m`") that is sufficient for each L send sequence to be a one-line run; say whether that check, or another on the declarations, is sufficient for the two senses of "completes" to agree. (c) The first answer, section 2, says that with finitely many concrete emissions for a task, live in L gives completion on one record. Say whether that stands for the definitions here, and whether `CrossStuck` shows that the reverse fails also in the finite case.

5. **What each claim needs.** For each of claims 1 to 4: whether it needs key integrity, one seed, rule W, the premise "safe", and the stronger premise "safe in L".

## Candidate counterexamples

Each is a charter in `experiments/peer_completion/examples.charter` or in the file named, and compiles.

- **`CrossStuck`** (claims 3 and 4 (b)). `x` and `y` are nilable, and `g` is required. Each of `a` and `b` can take the first step, and each step forbids the other.

```text
a -> b.Open { out id; }
a -> b.A    { in id; nil y; out x; }
b -> a.B    { in id; nil x; out y; }
a -> b.G    { in id; in x; nil y; out g; }
a -> b.G2   { in id; in y; nil x; out g; }
```

  On one record: after `Open`, one of `A` and `B`; the other is then refused, because its sender has the first at once. After `A`, `a` sends `G`; after `B`, `a` sends `G2`. Each run ends done. Here: `a` sends `A` and `b` sends `B` before either is delivered. When `B` is delivered to `a`, `a` knows `x` and `y`; `G` is refused (`y` must be unknown) and `G2` is refused (`x` must be unknown), in each later state. `g` has no value, so no later state is done. `G` and `G2` both produce `g`; they have one sender, and after one of them `a` knows `g`. The expectation: safe in L, completes on one record, does not complete here.

- **`CrossMended`** (claim 4 (b)). `CrossStuck` with one more message, `a -> b.G3 { in id; in x; in y; out g; }`. The expectation: it completes in the two senses.

- **`RetryCross`** (claims 3 (c) and 4 (a); `experiments/one_line_walk/RetryCross.charter`; the first answer, section 2). `p` and `q` are nilable, and `g` is required.

```text
a -> b.Open   { out t; }
a -> b.Start  { in t; out r; }
a -> b.E      { in t; in r; out p; nil q; }
b -> a.F      { in t; in r; out q; nil p; }
a -> c.Win    { in t; in r; in p; in q; }
c -> a.Finish { in t; out g; }
```

- **A send that makes a done state not done** (claim 1 (d); `UnseenRound` of the eleventh answer, in `experiments/peer_records/cases.charter`). After a round is whole, the start of a second round begins a binding that no whole binding extends.

- **A message that is never delivered** (claim 1 (c)). `Purchase` of the LoST paper, Listing 1 (`cases.charter`): after `rfq`, `quote`, `accept`, `ship` and `deliver` are sent, the peer state is done by the definition here, whichever of them were delivered. The candidate against (c): a parameter that is bound only for a role that has not received it. The definition asks nothing of a role.

- **A protocol with no opening** (`NoEntryKey` of the twelfth question). No message is ever sent, the start is the only reached peer state, and it is not done. The expectation: it does not complete, in each sense.

- **A key of a round with one value** (claim 2 (c); `FiniteRound` of the twelfth answer). One round is possible.

## Where it is expected to be hard

- **Claim 2 (c) and (d).** The earlier answers carry safety from one representative enactment to each enactment. "From each state a done state is reached" has a quantifier over paths; the renaming must be right for it. And for a protocol that is safe and not safe in L, the search of L stops at its conflict; the claim is about the runs.
- **Claim 3 (a).** `UNI-2` gives "accepted or duplicate" for a slot of one record given to another record. Here the sent messages are given to the receiver in any order, with others never delivered before.
- **Claim 4 (b)**, the part after the candidate: which declarations make the two senses agree.

## What was run

By Claude, 2026-12-01, with `experiments/peer_completion/walk.py`. It uses `experiments/peer_records/draft_rules.py`, a reading of the draft's rules of section 9 that checks no form; it is not the engine. "Done" in the walk is `is_done` of `history.py` for the histories of the agents. Bounds: 240 seconds, and 12,000 states for one walk. `walk.txt` is what it printed.

The protocols: 77 distinct ones from the charters of the experiments and of `tests/wire/protocols/`; 59 have rule W. For each of the 59: every peer state of one enactment, with one value of each entry key and of each non-key, and two values of each other key. 58 walks close, and one stops at the bound. Two values of a key of a round can give out, so a state can be stuck in the walk only because no third value exists; the output says for which protocols that can be so.

| | Result |
|---|---|
| A second production in some state | 9 protocols. The search of L says unsafe for each. |
| No second production, and the search of L says unsafe | `PartialPickW`. |
| The search of L stops at its bound | 6 protocols. No second production in the walk. |
| Shown safe by the search of L | 43 protocols. In the walk: 24 complete, 18 have a state from which no done state is reached, 1 did not close. |
| `CrossStuck` | 31 peer states, no second production, the search of L says safe. Two states reach no done state; the one with the fewest sent messages has `Open`, `A` and `B`. From each one-record state a done state is reached by steps at once, and the reference verifier writes `proved` for completion on one record. |
| `CrossMended` | 35 peer states. Each reaches a done state. |
| `RetryCross` | 835 peer states with two rounds. 13 settled states reach a done state only by a path on which two messages cross. With two values of `r` the walk has states that are stuck when the two rounds are used; that is the bound of the walk. The reference verifier writes `refuted` for completion on one record. |
| Of the 43, the answer for peers and the answer by steps at once differ | For one: `CrossStuck`. |

Not run: claim 1 (a) to (c) as statements (the walk computes "done" from the histories, so (b) is assumed by it); claim 2, for which L's own steps were not run beside the peer steps; claim 3 (a) as a check at each state.

## What to send back

For each claim: the finding, the proof or the counterexample, and what it assumes. A counterexample as a charter that compiles, with the run that shows it. Say which statements were checked with a program and which are proofs by hand. If a claim holds only with a correction, give the corrected statement in full.
