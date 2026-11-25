# A question for the proof reader: is the line rebuilt from its slots, under key integrity alone?

Drafted 2026-11-24 by Claude and answered on 2026-11-25 in `slot_rebuild_proofs.md`: all eight claims hold to the extent stated there, with three qualifications (equality of values, order of arrival, what carries over to forks). This is self-contained. The reader can open the Flint platform repository and run Python; paths are relative to its root. The functions named below have the same bodies in Flint at `0e5660f7` and in Spall's copy (`src/spall/history.py`, `src/spall/integrity.py`); that was compared on the day of drafting. Nothing here is to be built by the reader, and nothing in the rules or in the model below is to be changed to make a proof go through: where a claim fails, say so and give the counterexample.

## What is being considered

The third answer (`one_line_bindings_proofs.md`) showed, under a strict key rule, that the seed, one value for each non-key parameter at its home, and the occupied slots are enough state for everything asked of one line. The strict rule refuses a message in a round that reads, or tests with `nil`, a value homed at the task (`StopAbove`), and it was taken so that the bindings alone would be the state.

The state decided since holds the slots as well. The argument now put forward is that with the slots the strict rule is not needed: under ordinary key integrity the state is the whole line as a set of rows, each value stored once, and every rule of one line can be evaluated on it. On that argument the strict rule was relaxed to key integrity. The argument is not proved. It was run on every one-line run of three protocols at small palettes (Spall's `experiments/slot_rebuild_checks.py`: 3,010 lines of `StopAbove`, `LearnedBelow` and `Refund`, each rebuilt exactly, with the same enablement of every candidate).

## The definitions the code has

One pure module: `packages/flint-wire/src/flint/wire/history.py`. Where this text and the code differ, the code is what is asked about; say where they differ.

- An **instance** is a message name and a value for every `in` and `out` parameter the message carries; a `nil` parameter carries none. A role's **history** is the instances it sent or received, with its initial knowledge counted as one more carried set of values.
- **Agrees** (`_agrees(protocol, carried, t)`), for a carried set `c` and a candidate `t` of message `m`: for every parameter `p` of `m`, skip `p` when `c` does not carry it or `p` is `nil` in `m`; skip `p` when it is a non-key `out` of `m`; fail when `t` has no value for `p`; fail when `c[p] != t[p]`.
- **Known** (`known_for`): `p` is known for `t` when some carried `c` in the sender's history has a value of `p` and agrees with `t`.
- **Enabled** (`blockers`, `is_enabled`): every `in` known, no `out` known, no `nil` known.
- **Insert** (`insert`, LoST Algorithm 1), **complete** and **done** (`is_complete`, `is_done`, `_tasks`, `enactments`, `unextended`): as in the module.
- **Key integrity** (`check_key_integrity`, record 0013): every message that binds a non-key parameter `out` has the same keys, the parameter's **home**; every message that mentions the parameter (`in`, `out` or `nil`) carries its home among its keys. A message with more keys may mention a parameter whose home is fewer. `_home` gives the home; for a parameter no message binds (`@external`) it gives the keys common to every message that carries it.
- The **strict key rule**, which is *not* assumed here: a message mentions only non-key parameters whose home is exactly its own keys.

Write `K(m)` for the keys message `m` carries and `κ(t)` for the values instance `t` has for them, its **key tuple**. Write `H(p)` for the home of a non-key parameter `p`, and `κ(t)|H(p)` for the values `t` has for the keys of `H(p)`.

## The model

**One line (S).** The state is a finite sequence of instances. A role's view is the instances in it that the role sent or is the receiver of, with the seed. A step: a role sends a candidate enabled against its view; it is appended. Conventions, in force for every claim unless a claim says otherwise; say which each claim uses:

- **C1.** A candidate has a value for every `in` and `out` parameter of its message.
- **C2.** An instance already on the line is not appended again.
- **C3.** There is one seed: one binding of the `@external` parameters, held by every role (Flint's record 0041). An `@external` parameter is `in` wherever it occurs.
- **C5.** A line holds one binding of the entry keys (one enactment). Say for each claim whether it needs this.

A **second production** is as in the second answer: two distinct instances that both produce a non-key at the same binding of its home, or that both mint a key and agree on every key both carry. Every claim is about a line reached in S on which no second production has occurred, for a protocol with key integrity.

**The state.** For a line `L`, `σ(L)` is three things:

- the **seed**;
- the **values**: for each non-key parameter `p` that is not `@external` and each binding `h` of `H(p)` at which some instance on `L` produces `p`, the value produced, `V(p, h)`; a value that is `null` (a `T?` type) is present and is not the same as no value;
- the **slots**: the set of pairs `(m, κ(t))` for the instances `t` of message `m` on `L`.

## The claims

1. **One row for each slot.** No two distinct instances on `L` have the same message and the same key tuple.
2. **The rebuild.** For every instance `t` of message `m` on `L` and every non-key parameter `p` that `m` carries (`in` or `out`): if `p` is `@external`, `t[p]` is the seed's value; otherwise `V(p, κ(t)|H(p))` exists and equals `t[p]`. So `L`, as a set of instances, is determined by `σ(L)`: each slot gives back its instance by these lookups.
3. **The rules on the rebuilt set.** Each of the following is a function of the set of instances of `L` and the seed, not of their order, and therefore of `σ(L)`:
   - `is_enabled` and `blockers` for any role's view and any candidate;
   - `insert` at the sender and at the receiver, for a candidate, as to whether it succeeds;
   - `is_complete` and `is_done`;
   - whether a candidate is already on the line (C2): its slot is occupied and its values are the rebuilt ones.
4. **A second production is told from the state.** For a candidate `t` enabled against `L`: `t` makes a second production of a non-key `p` exactly when `V(p, κ(t)|H(p))` exists; and of a key exactly when some slot of a message that mints that key agrees with `κ(t)` on every key both carry. Say whether the second half holds on every key shape under key integrity, as the third answer found it under the strict rule when the tuples of the actual mints are kept.
5. **The step on the state.** For `t` enabled against `L` with no second production, `σ(L·t)` is `σ(L)` with the slot of `t` added and `V(p, κ(t)|H(p)) = t[p]` added for each non-key `p` that `t` produces. Nothing else of `L` is needed.
6. **A transaction without its inputs.** Let a transaction be a message name, a value for each key the message carries and a value for each non-key it produces, with no value for a non-key `in`. Then there is at most one way to complete it to a candidate that is enabled against `L`: each non-key `in` takes the seed's value or `V(p, κ|H(p))`. If one of those lookups has no value, no completion is enabled.
7. **Where the slots are needed.** Under key integrity without the strict rule, whether a role knows `p` for a candidate is not a function of the values and of which roles have seen which bindings: it depends on the candidate's key tuple. Confirm with the least example, and confirm that with the slots nothing further is needed for claims 3 to 6.
8. **What of the third answer carries over.** Say which of its results hold as stated under key integrity alone, with `σ` as the state, and which need the strict rule. In particular its claim that a step reads only its own key tuple and compatible ones.

## Candidate counterexamples

Each is a place where a claim might fail. Run it or rule it out.

- **`StopAbove`** (below). `Round` and `Counter` carry `id` and `r`; `Round` reads `ask`, homed at `id`; `Counter` tests `nil stop`, homed at `id`. Two rounds on one line: a row of round 1 that carries `ask` does not agree with a candidate of round 2 on `r`. Does anything about `ask` or `stop` then fail to be rebuilt, or to be evaluated, from `σ`?
- **Two rows in one slot.** A message `M { in id; in p; }` sent twice with two values of `p`. Claim 1 says the second is never enabled. Check it where `p` is homed at fewer keys than `M` carries, and where `p` is `@external`.
- **`LostHome`** (the second answer): `Use` reads `q` without carrying its home key `r`. Key integrity fails, and two `Use` rows share a slot with different `q`. This is the control: the claims are expected to need key integrity, and to fail here.
- **A message with no non-key** (`Echo { in id; }`) and a message all of whose non-keys are `nil`. The slot is all there is; is anything lost?
- **A `null` value.** A parameter of type `T?` produced as `null`, then read. Known, agreement and the rebuild with a value that is present and `null`.
- **Equality of values.** `_agrees` compares with `!=`. If two spellings of one value can both be on a line (a `Decimal` as `"1.0"` and `"1.00"`, a `DateTime` with two offsets), the rebuilt `in` value is the produced spelling. Say what the rules assume of values for claim 2 to hold, and whether normalising at the step is needed.
- **Irregular key shapes** (`Project` and `SameBindings` of the third answer): a relayed key tuple against a minted one. Claim 4's test for a key reads the slots of minting messages only.
- **`insert` at the receiver.** Algorithm 1 tests a candidate against the rows of the receiver's relations, the seed among them. Does its outcome depend on anything of the line but the set of instances?
- **Completion.** `_tasks`, `enactments` and `unextended` on a chain of keys and on two sibling kinds: functions of the set?

```text
protocol StopAbove {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; r: String @key; ask: String; bid: String; counter: String; stop: String; }
  messages {
    a -> b.Open { out id; out ask; }
    b -> a.Round { in id; out r; in ask; out bid; }
    a -> b.Counter { in id; in r; in bid; out counter; nil stop; }
    a -> b.Stop { in id; out stop; }
  }
}
```

## Where it is expected to be hard

- Claim 2 for an `in` parameter: the third answer's Lemma on origin and value (its first claim, and Lemma 1 of the second answer) gives one value at a home. What is new is that the reading message may carry more keys than the home; the trace back from the `in` has to stay at the same binding of the home through rows of other rounds.
- Claim 3 for `insert`: whether Algorithm 1 as coded reads the rows as a set.
- Claim 4 for a key on irregular shapes.
- Claim 6: uniqueness of the completion when the same parameter could be taught by rows at several key tuples that all agree with the candidate.

## What to send back

For each claim: holds, fails, or holds with a correction, with the proof or the counterexample, and the conventions it uses. For each counterexample: a charter and the run, in a bounded script. Say what was run and what was only argued.
