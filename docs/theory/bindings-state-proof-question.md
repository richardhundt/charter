# A question for the proof reader: is the state of one line its bindings?

Drafted 2026-11-24 and answered the same day in `one_line_bindings_proofs.md`. The answer refutes claim 4's test for a key and corrects claim 3. This is self-contained. The reader can open the Flint platform repository and run Python; paths are relative to its root. Nothing here is built, and nothing in the engine or in the model below is to be changed to make a proof go through: where a claim fails, the counterexample is the answer.

## What is being considered

On one line the engine is handed the whole sequence of instances and decides each step against the sender's view of it. The wish is for something lighter: that what is known is exactly the bindings, each kept once, with a note of who knows each and which key tuples each role has seen. Under the rules as the code has them that is false: a value homed at the task and carried by a row of round 1 is not known for a candidate of round 2, because the row and the candidate disagree on the round key. So knowledge is "the value, as it arrived under these keys".

The proposal is a stricter key rule under which a value is only ever carried under its own home, so that case cannot arise. The questions are whether the bindings then give the same answers as the rows, what else has to be kept, and what follows for lines that fork.

## The definitions the code has

One pure module: `packages/flint-wire/src/flint/wire/history.py`. Where this text and the code differ, the code is what is asked about; say where they differ.

- An **instance** is a message name and a value for every `in` and `out` parameter the message carries; a `nil` parameter carries none. A role's **history** is the instances it sent or received, with its initial knowledge counted as one more carried set of values.
- **Agrees** (`_agrees(protocol, carried, t)`), for a carried set `c` and a candidate `t` of message `m`: for every parameter `p` of `m`, skip `p` when `c` does not carry it or `p` is `nil` in `m`; skip `p` when it is a non-key `out` of `m`; fail when `t` has no value for `p`; fail when `c[p] != t[p]`.
- **Known** (`known_for`): `p` is known for `t` when some carried `c` in the sender's history has a value of `p` and agrees with `t`.
- **Enabled** (`blockers`, `is_enabled`): every `in` known, no `out` known, no `nil` known.
- **Insert** (`insert`, LoST Algorithm 1), **complete** and **done** (`is_complete`, `is_done`, `_tasks`, `enactments`, `unextended`): as in the module.
- **Key integrity** (`check_key_integrity`, record 0013): every message that binds a non-key parameter `out` has the same keys, the parameter's **home**; every message that mentions the parameter carries its home among its keys. A message with more keys may mention a parameter whose home is fewer. For a parameter no message binds (`@external`), `_home` gives the keys common to every message that carries it.

Write `K(m)` for the keys message `m` carries and `κ(t)` for the values instance `t` has for them, its **key tuple**. Two key tuples are **compatible** when they have the same value for every key both bind.

## The model

**One line (S).** The state is a finite sequence of instances. A role's view is the instances in it that the role sent or is the receiver of, with the seed. A step: a role sends a candidate enabled against its view; it is appended. Conventions, all in force for every claim unless a claim says otherwise; say which each claim uses:

- **C1.** A candidate has a value for every `in` and `out` parameter of its message.
- **C2.** An instance already on the line is not appended again.
- **C3.** There is one seed: one binding of the `@external` parameters, held by every role (Flint's record 0041).
- **C5.** A line holds one binding of the entry keys.
- A **double production** is two distinct instances whose messages both adorn a parameter `out`, with, for a non-key, the same value of every key, and for a key, the same value of that key and of every key both carry. A line is **double-free** when it holds none.

**The strict key rule (SK), on a protocol's text.** For every message `m` and every non-key parameter `p` that `m` mentions (`in`, `out` or `nil`), the home of `p` is exactly `K(m)`. Keys are exempt. SK implies key integrity.

Two readings of SK for an `@external` non-key parameter are asked about: **SK-all** applies the rule to it with `_home`; **SK-ext** exempts it, since the seed is held by every role. SK-ext is the rule that was decided (2026-11-24). SK-all is kept here so the answer can say whether any claim needs it.

**The bindings state B of a line.** Computed from the line as a set:

- `Bind`: for every non-key `p` an instance `t` on the line carries, the entry `(p, κ(t)) ↦ t[p]`; and the seed's bindings.
- `Knows(p, κ)`: the roles that sent or received an instance carrying `p` at `κ`. Every role knows every seed binding.
- `Tuples(ρ)`: the key tuples of the instances role `ρ` sent or received, and the seed's keys.

**The rule on B**, for a candidate `t` of message `m` sent by `s`:

- a key `k` that `m` takes `in` is known when some tuple in `Tuples(s)` binds `k` to `t[k]` and is compatible with `κ(t)`;
- a key `k` that `m` mints is known under the same test;
- a non-key `p` is known when `s ∈ Knows(p, κ(t))`, and, when `p` is `in`, `Bind(p, κ(t)) = t[p]`; a seed binding is known when its value is `t[p]`;
- `t` is **enabled on B** when every `in` is known, no `out` is known and no `nil` is known.

## The claims

Take a protocol that passes SK. Say for each claim whether it needs SK-all or holds under SK-ext, whether it needs a safe verdict or only a double-free line, and whether it depends on the shape of the keys.

**1. B is well defined.** On a double-free line under SK, `Bind` is a function: no `(p, κ)` gets two values, across all roles. Expected from Lemma 1 of `docs/theory/one_line_safety_proofs.md`.

**2. B gives the same yes or no.** On a double-free line, for every role and every candidate under C1, `t` is enabled on B exactly when `is_enabled` holds against the role's view. Expected from sections 1 and 2 of `docs/theory/history_lookups_proofs.md` (Lookup II, facts by carrying key, equal as a Boolean when each non-key input has one value among compatible rows), with SK making the carrying key the home. Confirm or correct, and say exactly where the lists of blockers differ (`Seeded` in that note is one case).

**3. B is a fold.** `B(line + t)` is computed from `B(line)` and `t` alone: bind each `out`; add sender and receiver to `Knows` of every non-key `t` carries; add `κ(t)` to `Tuples` of both. So the engine needs B and never the line.

**4. A second production is visible in B.** `t` makes a double production with something on the line exactly when, for some non-key `out` `p` of `t`, `(p, κ(t))` is in `Bind`, or, for some key `t` mints, some tuple in the union of all roles' `Tuples` binds that key to `t`'s value and is compatible with `κ(t)`. If so, an engine that refuses such a step keeps every line double-free with no verdict, and claims 1 to 3 hold for every protocol that passes SK. Compare with `insert` at the two ends, which accepts a second production of an equal value (`ThirdProducer`, `OneWay` in the one-line answer). Say on which key shapes the test for a key is exact (`TwoParents`, `SeenFirst`).

**5. Complete and done are functions of B.** `is_complete` for an enactment and `is_done` for the task are determined by `Bind` and the union of `Tuples`, rows that carry only keys included.

**6. What B forgets.** B does not determine whether an identical instance is already on the line: a message with no `out` leaves B unchanged when its receiver already knew everything (`Echo`). And B cannot tell a repeat of an instance with outputs from a rival message producing the same parameters with equal values (`Bid` and `Ask` in `EitherOpens`). State the least addition to B under which "this instance is already on the line" is decidable; the candidate is the set of occupied slots `(message, κ)`. Say whether, with that set, `Knows` and `Tuples` become redundant.

**7. A step is local.** Under SK the rule on B, the fold and the test of claim 4 read only `Bind` and `Knows` at `κ(t)` and the key tuples compatible with `κ(t)`. State exactly which tuples a step at `κ` can depend on, on a chain of keys and on two sibling kinds: ancestors, its own, descendants, the other kind.

**8. Forking under SK.** The cheap check of `docs/theory/forked_line_proofs.md` (`uncertified` in `experiments/key_shapes/fork_line_certificate.py`) passes for every protocol that passes SK: a `nil` and every row that carries its parameter have the same key set, so a message that does not mint reads the very line the row was written to, and a message that mints is excused by its fresh key. If so, by the first-divergence theorem every run of F replays immediately in L and every union succeeds, for a safe protocol on the rooted shapes. Confirm or refute. The counterexamples of that note (`StopAbove`, `LearnedBelow`, `Acknowledged`, `ForkCycle`, `SiblingGuard`, `ForkConflict`) each break SK; say whether a counterexample exists under SK that uses keys alone.

**9. Values the engine never compares.** If a candidate carries values for its keys and its `out` parameters only, and its `in` values are read from `Bind`, then the rule on B compares no non-key value. Say which comparisons of non-key values remain anywhere: in the fold, in claim 4, in claim 6.

## Candidates

Written by hand; not compiled and not run. Correct the syntax where needed and say so.

`KeyOnly`: rows that carry only keys. `b` knows `r` from `Round` alone. Tests `Tuples` and claim 5.

```
protocol KeyOnly {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; r: String @key; v: String; }
  messages {
    a -> b.Open  { out id; }
    a -> b.Round { in id; out r; }
    b -> a.Say   { in id; in r; out v; }
  }
}
```

`DeepWitness`: `c` sees only the row at `(id, r, s)`. May `c` send `Note` at `(id, r)`? The rows say yes: the deeper row is compatible and carries `id` and `r`. Tests the test for a key `in` and claim 7.

```
protocol DeepWitness {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; r: String @key; s: String @key; n: String; }
  messages {
    a -> b.Open  { out id; }
    a -> b.Round { in id; out r; }
    b -> c.Sub   { in id; in r; out s; }
    c -> a.Note  { in id; in r; out n; }
  }
}
```

`OtherRound`: `c` sees only `Tell` of round `r1`. A candidate `Mint` of a new round takes `in id`; the row of `r1` is not compatible with it once the new round has its value, so `id` is not known for it. Tests that B gives the same refusal.

```
protocol OtherRound {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; r: String @key; w: String; }
  messages {
    a -> b.Open  { out id; }
    a -> b.Round { in id; out r; }
    b -> c.Tell  { in id; in r; out w; }
    c -> a.Mint  { in id; out r; }
  }
}
```

`ExternalInRound`: breaks SK-all, passes SK-ext. `spec` is `@external` and is read at the task and in a round. Expected: every role knows `spec` from the seed for every candidate, so B needs no entry under a round.

```
protocol ExternalInRound {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; spec: String @external; r: String @key; code: String; ok: String; }
  messages {
    a -> b.Brief  { in id; in spec; }
    a -> b.Submit { in id; in spec; out r; out code; }
    b -> a.Review { in id; in r; in code; out ok; }
  }
}
```

Also to try: `Seeded` (a wrong `in` value; blockers differ, the Boolean does not); two sibling kinds, with a key `in` witnessed by a row of the other kind (`SiblingKeys` in `tests/wire/vectors/history.json`); a mint with a co-output (`CoOutput`); `TwoParents` and `SeenFirst` for claim 4; `Echo` for claim 6.

## Where I expect it to be hard

- Claim 2 for keys: a key `in` can be witnessed by a row of a different key set, and each key of a candidate by a different row.
- Claim 4 for a key minted under two sets of keys or with another key.
- Claim 6: whether anything short of one entry per instance on the line decides a repeat.
- Claim 8: the first-divergence theorem has its own hypotheses (rooted shape, guarded or seeded root, safe verdict); say which remain needed under SK.

## What a useful answer looks like

- For each claim: "holds", with the hypotheses and a proof whose steps name the rule or the function used; or "does not hold", with the smallest protocol as charter text, the line, the candidate, and what the rows and B each answer; or "holds under this condition"; or "open".
- An experiment is welcome: B as a throwaway fold beside the line, compared with `is_enabled`, `is_done` and the double test at every step of an exhaustive walk at one or two values per key.
- **Bound every script**: a time limit inside the script and a small cap on states. Do not call `flint.wire.verify.verify` or `report` on anything but a protocol of a few messages.
- Say what was run and what was only argued.

## What rests on the answer

- If claims 1 to 5 hold, the specification can define the state as B and the engine never holds a line.
- Claim 4 decides whether the engine can keep its own line free of second productions, whatever was verified.
- Claim 6 decides what must be added for a repeated send to be reported as a repeat.
- Claims 7 and 8 decide whether the state can be split by key tuple, so that a step is handed only the part it reads.
- Claim 9 decides whether values can be opaque to the engine.
