# A question for the proof reader: what does a step need in the clear?

Drafted 2026-11-25 by Claude and answered the same day in `sealed_values_proofs.md`: the claim holds on reached lines, with corrections to claims 3, 4 and 6, a qualification on the token's equality, and one defect found in the engine, since fixed. The numbers under "What was run" are as they were when the question was asked. This is self-contained: every rule asked about is written out below. The rules are those of Spall's engine, `src/spall/engine.py` at commit `fdc099a`; if the reader can open that file, the code is what is asked about, and a place where this text differs from it should be named. Nothing here is to be built by the reader, and nothing in the rules or the model is to be changed to make a proof go through: where a claim fails, say so and give the counterexample.

## What is being considered

A line's state holds every value in the clear, so whoever runs the engine reads the whole line. The design under discussion would seal values: a value would be readable only by the roles the protocol says know it, and the engine would run for one role on a state in which the rest are sealed. A second use is erasure: a value sealed for everybody, for good.

Both rest on one argument, made by reading the engine and not proved: **for a step by one role, the rules read the keys across the line, whether a value exists, and the values that role already knows. They never need a value the role cannot read.** It was run on every fixture (see "What was run"); it is not proved.

## The model

A **protocol** has roles, parameters and messages. A parameter is a **key** or a **non-key**, and is **external** (given from outside before the line starts) or not. A message has a sender, a receiver and parameters, each adorned `in`, `out` or `nil`. No key is adorned `nil`. A message **carries** its `in` and `out` parameters. It **reads** its `in` parameters, **mints** its `out` keys and **produces** its `out` non-keys.

**Key integrity**, assumed throughout. Every message that produces a non-key `p` has the same keys, the **home** `H(p)`; every message that mentions `p` (`in`, `out` or `nil`) carries `H(p)` among its keys. For a non-key no message produces, its **place** is the keys common to every message that mentions it.

The **entry keys** are the external keys, and the keys minted by a message that reads no key.

**The state** `σ` is two things.

- The **seed**: one value for each external parameter.
- The **slots**, one for each accepted message: the message's name, a value for each key it carries, and a value for each non-key it produces. A slot does not hold the values the message read.

Every claim is about a state reached by the rules below from an empty one, for a protocol with key integrity, on which no second production has occurred (as in the fourth answer, `slot_rebuild_proofs.md`: no two slots have the same message and the same keys, and each non-key is produced at most once at each binding of its home). Say for each claim whether it needs that last condition.

**Lookup.** For a non-key `p` and values `κ` for some keys: if `p` is external, `V(p, κ)` is the seed's value. Otherwise, if `κ` lacks a key of `H(p)`, there is none. Otherwise it is the value of `p` in the slot that produced `p` and has the same values as `κ` for the keys of `H(p)`, if there is one.

**The row of a slot**: its keys, the non-keys it produced, and for each non-key `p` its message reads, `V(p, the slot's keys)`.

**The view of a role `R`**: the seed, and the rows of the slots whose message `R` sends or receives.

**A transaction** of a message `m`: a value for each key `m` reads, and a value for each parameter `m` mints or produces. Its **candidate** `t` is those values, with `V(p, t's keys)` for each non-key `p` that `m` reads and for which the lookup gives a value.

**Agrees.** A row or seed `c` agrees with a candidate `t` of `m` when, for every parameter `p` of `m`: skip `p` if `c` has no value for it or `p` is `nil` in `m`; skip `p` if it is a non-key `m` produces; otherwise `t` has a value for `p` and it equals `c`'s.

**Known.** `p` is known for `t` when some `c` in the sender's view has a value for `p` and agrees with `t`.

**Reasons.** For each parameter of `m`, in order: an `in` that is not known ("unknown"), an `out` that is known ("already known"), a `nil` that is known ("must be unknown").

**decide(σ, x)** for a transaction `x` of `m`, the first that applies:

1. **malformed**: `x` is not of the form above, or a supplied value is not of its parameter's declared type. This reads only `x`.
2. **refused, another enactment**: for an entry key `m` carries, the line already holds a different value of it (in the seed, or in a slot's keys).
3. **duplicate**: some slot has `m`'s name, the same keys as `x` gives, and the same produced non-keys.
4. **refused**, with the reasons, when there are any.
5. **conflict**: some slot agrees with `t` on every key both carry and either produced a non-key `m` produces, or its message mints a key `m` mints.
6. **accepted**, with the completed message: every key `m` carries, the values it read (the lookups), and the non-keys it produced. The new state has one more slot.

**enabled(σ, R)**: for each message `m` that `R` sends, unless `m` mints an entry key the line already has; and for each choice, among the values in `R`'s view, of a value for each key `m` reads: when every non-key `m` reads has a lookup at those keys, and the candidate made of those keys and those values alone, with no value for what `m` mints or produces, has no reason, a **template**: `m`, those keys, the values read, and the names to supply.

**done(σ)**: computed from the rows of every slot and the seed, reading for each row which parameters it has a value for, and the values of its keys. There is at least one binding of the entry keys on the line; under each, the bindings of keys begun on the line join to at least one binding of every key; under each such whole binding every required parameter (not a key, not private, not nilable) has a value in some row that agrees with it on the keys of the parameter's place; and every binding begun is extended by a whole one. No non-key value is compared.

## Sealing

Let `⊥` be a token equal to itself and to no value of any type.

`R` **knows** the value of a non-key `p` at a binding `h` of `H(p)` when `p` is external, or some row in `R`'s view has a value for `p` and has `h` for the keys of `H(p)`.

A **sealing** of `σ` replaces some non-key values, in slots or in the seed, by `⊥`. Keys, message names and the set of slots are never changed.

- `σ|R`, **sealed for `R`**: every non-key value `R` does not know is replaced.
- `σ|∅`, **sealed for all**: every non-key value is replaced, the seed's included.
- A sealing **spares `R`** when it replaces no value `R` knows.

## The claims

1. **A role's view survives its own sealing.** The view of `R` computed from any sealing that spares `R` is the view computed from `σ`. In particular the lookup of a value `R` knows is the same, including when the slot that produced it is one `R` neither sent nor received (the value reached `R` because a later message read it).
2. **A role's step.** For any sealing `σ'` that spares `R`, and any transaction `x` of a message `R` sends: `decide(σ', x) = decide(σ, x)`, the outcome with its reasons, collisions or completed message. Also `enabled(σ', R) = enabled(σ, R)` and `done(σ') = done(σ)`. No `⊥` appears in any of them.
3. **The step keeps the sealing.** If `decide(σ, x)` is accepted, giving `τ`, then the same step from `σ|R` gives `τ|R`.
4. **Sealed for all.** `decide(σ|∅, x)` and `decide(σ, x)` are the same, with these exceptions and no other: (a) where one is accepted so is the other, and the completed messages differ only in the values read, which are `⊥`; (b) where `decide(σ, x)` is duplicate and `m` produces a non-key, `decide(σ|∅, x)` is what `decide(σ, x′)` is for an `x′` that differs from `x` only in the value of one non-key it produces: refused, its reasons including "already known" for what `m` mints and produces, with whatever other reasons hold by then (a `nil` of `m` that has since become known gives "must be unknown" as well); where `m` produces no non-key it is still duplicate. Templates differ only in the values read. `done` is the same. So no rule reads a non-key value, but for the test of an exact repeat and the reporting of what a message read.
5. **What cannot be sealed.** Give the least example in which replacing one key value by `⊥` changes an outcome, and say whether any key comparison in the rules is redundant.
6. **The sender can always reveal.** When `R`'s message `m` to `Q` is accepted, what `Q` newly knows is exactly the non-key values `m` carries, at the binding of the message's keys. Each of them is a value `R` knew before the step or supplied in it. So whoever can read on `R`'s behalf can open to `Q` everything `Q` comes to know, and nothing else of the line becomes readable to `Q` by this step.
7. **Two parties.** Split the roles into two sets `A` and `B`. Let `σ|A` replace every value no role in `A` knows. Then every step by a role in `A` is decided on `σ|A` as on `σ` (claim 2 for a sealing that spares it), and by claim 6 the party holding `A` can perform every reveal a message from `A` to `B` requires.
8. **Erasure.** Let `E` be a set of non-key values, and let `σ∖E` replace them by `⊥` for everybody, those who knew them included. Characterise exactly the transactions `x` for which `decide(σ∖E, x)` differs from `decide(σ, x)`, and the templates that differ. The expectation: only those of a message that reads a value in `E`, which differ only in carrying `⊥` for it, and exact repeats of a message that produced a value in `E`. Confirm or correct. Say whether erasure can ever turn a refused transaction into an accepted one, or make a second production possible.
9. **Which of this needs the line to be free of second productions**, and which holds under key integrity alone.

## Candidate counterexamples

Each is a place where a claim might fail. Run it or rule it out.

- **The same value at two homes.** Two rounds whose `code` happens to be equal. A row of round 1 carries `code`; a candidate of round 2 reads `code`. In `σ` the two values are equal; under a sealing one may be `⊥`. Agreement compares them. The argument is that the two already disagree on a key of `H(code)`, which both carry by key integrity, so the comparison of the value never decides. Check it where the candidate mints part of the home, where `p` is external, and where `p` is a non-key no message produces.
- **A value learned by relay.** `a -> b.M { out id; out x; }`, `b -> c.N { in id; in x; out y; }`, `c -> b.O { in id; in x; out z; }`. `c` knows `x` through `N`, and the slot that holds `x` is `M`'s, which `c` never saw. Claim 1.
- **A message that produces only keys** (`Ping { in sessionId; out n; }` with `n` a key). Its exact repeat is told by keys alone. Claim 4(b).
- **`nil` on a value that exists and the sender does not know.** The message is enabled in `σ`. Under any sealing?
- **A protocol that is not safe** (`ThirdProducer`: `a -> b.X { in id; out p; }`, `c -> b.Y { in id; out p; }`). The conflict in step 5 reads only which parameters a slot produced. Claim 2 and claim 4.
- **A present `null`** (a `T?` parameter produced as `null`) against `⊥` and against no value.
- **`StopAbove`** (of the fourth question): a message in a round reads a value homed at the task. Its row in another round carries the same value at the same home.
- **Normal forms.** The engine normalises supplied values and compares stored ones as they are. `⊥` is of no type. Does any rule assume a stored value is of its declared type?
- **Erasing what a `nil` tests.** `m` has `nil p`; `p` was produced and later erased. Is `m` enabled?

## Where it is expected to be hard

- Claim 2: that no comparison of a non-key value ever decides agreement. The route is that two rows carrying one non-key both carry its home, so they agree on the value whenever they agree on the home's keys (the fourth answer's rebuild), and otherwise already disagree on a key.
- Claim 4(b): that a repeat that cannot be recognised is treated exactly as a changed re-sending, with no other difference.
- Claim 8: an exact characterisation, and that presence alone carries safety.
- Claim 3 for the receiver: stating what `τ|Q` is, since `Q`'s knowledge grows in the step.

## What was run

`experiments/sealed_value_checks.py` (Claude's, 2026-11-25), bounded at 40 lines for each protocol and 45 seconds in all, finished within both. Every charter fixture with key integrity, and the returns desk example: 46 protocols, 751 lines, 1,169 templates, 5,744 transactions (1,754 accepted, 2,569 duplicate, 1,405 refused, 16 conflict). At every line and for every role, the engine was asked the same questions of `σ`, of `σ|R` and of `σ|∅`.

- Sealed for the role: every answer identical, and no `⊥` in any template or outcome (claims 1 and 2, on these lines).
- Sealed for all: every answer the same but for the values read; of the 2,569 exact repeats, 1,933 were refused and 636, of messages that produce only keys, were still duplicate (claim 4, on these lines; each of the 1,933 was refused exactly as the same message with one produced value changed is refused in the clear).

Not run: claims 3, 5, 6, 7 and 8. The script's notion of what a role knows is computed from the protocol and the slots, not taken from the engine.

## What to send back

For each claim: holds, fails, or holds with a correction, with the proof or the counterexample, and what it assumes. For each counterexample: a charter and the run, in a bounded script. Say what was run and what was only argued.
