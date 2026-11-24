# A question for the proof reader: an enactment as lines that fork on a new key

This is self-contained. The reader can open the repository and run Python. Paths are relative to the repository root. Nothing here is built, and nothing in the engine is to be changed to make a proof go through: where a claim fails, the counterexample is the answer.

## What is being considered

Today a role's knowledge is kept in a store, and what a role may send is decided against its own history (LoST's Algorithms 1 and 3). The idea under study is an engine with no store: the state of an enactment travels with the messages, and a role decides from the copy it is handed.

A role with no store does not remember what it sent. If it is handed the same state twice, or an older one, it can send two messages that LoST would never allow together. One way out is to give an enactment one line of succession, so that there is never a second copy. That removes all concurrency inside an enactment. The conjecture is that concurrency can be given back where a message mints a new key: each key value gets a line of its own, and lines join by union.

Three models are compared. The first is what the code implements. The other two are defined here and exist nowhere in the code.

## The definitions the code has (model L)

One pure module: `packages/flint-wire/src/flint/wire/history.py`. Where this text and the code differ, the code is what is asked about; say where they differ.

- A role's **history** (`History`) is the instances it sent or received, with its initial knowledge counted as one more carried set of values (`_carried`). An **instance** (`Instance`) is a message name and a value for every `in` and `out` parameter the message carries; a `nil` parameter carries none.
- **Agrees** (`_agrees(protocol, carried, t)`), for a carried set `c` and a candidate `t` of message `m`: for every parameter `p` of `m`, skip `p` when `c` does not carry it or `p` is `nil` in `m`; skip `p` when it is a non-key `out` of `m`; fail when `t` has no value for `p` (a key `t` mints); fail when `c[p] != t[p]`.
- **Known** (`known_for`): `p` is known for `t` when some carried `c` in the sender's history has a value of `p` and agrees with `t`. It quantifies over the history as a set; the order of instances plays no part.
- **Enabled** (`blockers`, `is_enabled`): every `in` known, no `out` known, no `nil` known.
- **Insert** (`insert`, Algorithm 1): a received or sent instance is added unless it is inconsistent with what the history holds.
- **Key integrity** (`check_key_integrity` in `packages/flint-wire/src/flint/wire/integrity.py`, refused when a protocol is applied): every message that binds a non-key parameter `out` has the same keys, the parameter's **home**; every message that mentions the parameter carries its home among its keys. A message with more keys may mention a parameter whose home is fewer.
- A **run of L** is a history for each role, built by sends that were enabled against the sender's history at that moment and by receipts in any order, each message received only after it was sent.

Write `K(m)` for the key parameters message `m` carries, and `κ(t)` for the values instance `t` has for them: its **key tuple**. Call a message a **mint** when it carries a key `out`.

## Model S: one line

The state of an enactment is a finite sequence of instances, the **line**. A role's **view** of a line is the instances in it that the role sent or is the receiver of, as a history (with the role's initial knowledge).

A **step**: a role sends a candidate `t` that is enabled (`is_enabled`) against its view of the line; `t` is appended. There is no other rule. A message is therefore known to its receiver from the moment it is sent.

## Model F: lines that fork on a new key

The state is a set of lines, one for each key tuple that has been opened; write `L_κ` for the line of key tuple `κ`. A key tuple `κ'` is a **child** of `κ` when it extends `κ` by the value of one more key.

1. **Open.** A mint whose `in` keys are empty opens the first line: `L_κ(t) = [t]`.
2. **Step.** A role sends a candidate `t` that is not a mint, enabled against its view of `L_κ(t)`. `t` is appended to `L_κ(t)` and to no other line.
3. **Fork.** A role sends a mint `t` whose `in` keys have the values `κ`, enabled against its view of `L_κ`, with a value for the minted key that no child of `κ` has. `t` is appended to `L_κ`, and the child line is opened as a copy: `L_κ(t) = L_κ` as it is after the append.
4. **Down.** At any time a child line may take what its parent has: `L_κ' := L_κ' ∪ L_κ`.
5. **Join.** At any time a parent line may take what a child has: `L_κ := L_κ ∪ L_κ'`.

`∪` is the union of the instances (a line is used only through `known_for`, which reads it as a set). A union **fails** when, for some role, inserting the instances of its view one by one (`insert`) is refused.

Two steps on different lines may be taken in either order, or at once: neither reads the other. That is the concurrency the model is meant to allow.

A **run of F** is a sequence of these five moves. Its **result** is the union of all its lines.

## The claims

Take a protocol that passes key integrity and that the verifier calls safe. Say where either hypothesis is used and whether it is needed.

**1. Model S is inside model L.** Every run of S is a run of L: with each role's history taken as its view of the line, every send was enabled in L's sense and every `insert` succeeds. If it holds, safety proved for L holds for S.

**2. Model S can complete less.** There are protocols with a run of L that binds every parameter and no such run of S. Candidate; it compiles and passes key integrity, and the run below is argued, not run:

```
protocol Crossing {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; p: String; q: String; }
  messages {
    a -> b.Open { out id; }
    a -> b.E    { in id; out p; nil q; }
    b -> a.F    { in id; out q; nil p; }
  }
}
```

In L, `E` and `F` can cross in flight. In S, whichever is sent first is known to the other role at once and blocks it. Confirm or correct. Then: is there a condition on a protocol's text under which every set of instances reachable in L is reachable in S? A condition a checker could decide is worth more than a characterisation that is not decidable.

**3. A union never fails.** In every run of F, every `Down` and every `Join` succeeds. The argument to check: by key integrity a message binds only parameters whose home is exactly its own keys, so a step on `L_κ` binds only parameters homed at `κ`'s keys; two lines with different key tuples never bind the same parameter under the same key values; one line is a sequence, so its own steps saw each other.

**4. Every run of F is a run of L.** This is the main question, and I expect it to be false as stated. In L a role knows its own sends at once, whichever key they are under. In F a role acting on `L_κ'` knows only what that line holds. Knowing more never blocks an `in`. It can block a `nil`. Two candidates; both compile and pass key integrity, and the runs below are argued, not run:

```
protocol StopAbove {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; r: String @key; ask: String; bid: String; counter: String; stop: String; }
  messages {
    a -> b.Open    { out id; out ask; }
    b -> a.Round   { in id; out r; in ask; out bid; }
    a -> b.Counter { in id; in r; in bid; out counter; nil stop; }
    a -> b.Stop    { in id; out stop; }
  }
}
```

`a` sends `Stop` on the line of `id`. The line of `(id, r1)` was forked before that and has not taken `Down`. On it `a` sends `Counter` with `nil stop`: enabled in F, blocked in L, where `a` knows `stop` from its own send.

```
protocol LearnedBelow {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; r: String @key; p: String; note: String; g: String; }
  messages {
    a -> c.Open  { out id; }
    a -> c.Set   { in id; out p; }
    c -> b.Round { in id; out r; }
    c -> b.Tell  { in id; in r; in p; out note; }
    b -> a.Guess { in id; out g; nil p; }
  }
}
```

`b` learns `p` only from `Tell`, on the line of `(id, r1)`. Before any `Join`, `b` sends `Guess` with `nil p` on the line of `id`: enabled in F, blocked in L.

What is asked:

- Confirm or correct both, against the code.
- Are these the only two ways a run of F fails to be a run of L: a `nil` on a parameter whose home is above the line the message is on, and a `nil` on a parameter that the sender can learn on a line below? An `out` cannot do it if the argument of claim 3 is right; say so or break it.
- State the exact condition on a protocol's text under which every run of F is a run of L, and prove it.
- State the least change to the rules of F that makes claim 4 hold for every protocol that passes key integrity and is safe. One candidate: a message with a `nil` parameter is a step on the line of that parameter's home as well as on its own line, so it reads that line's latest state. Say whether that is enough, whether it is more than is needed, and what it costs in concurrency.

**5. Model F is at least model S.** Every set of instances reachable in S is the result of some run of F: take `Down` and `Join` after every step. If it holds, F completes wherever S does.

**6. The mint on the parent's line.** Rule 3 appends the mint to the parent's line, so two forks of one parent are in sequence and each sees the other. Is that needed for claims 3 and 4, or does it suffice that minted values are never repeated? State what the verifier's own model assumes about two mints of one key under one parent (`packages/flint-wire/src/flint/wire/search.py` and `packages/flint-wire/src/flint/wire/constraints/`).

**7. Key shapes.** The claims are meant for every key shape the verifier covers: a chain of keys (`id`, then `r` under it, then `s` under `r`) and sibling keys never carried together (`r` and `s` each under `id`). The proofs for those shapes are in `docs/theory/key_shapes_proofs.md` and `docs/theory/how_many_siblings_are_enough.md`. Say whether any claim holds for one shape and not another. A message that carries a key adorned `nil` is outside what I have thought through; say whether it matters.

## Where I expect it to be hard

- Claim 4, and stating its condition so that a checker can decide it per protocol, or per role of a protocol.
- A role that plays on several lines and learns a value on one that a `nil` on another depends on, at more than one level of keys.
- Whether "run of L" is the right target for claim 4. A weaker target may be the one that matters: the result of a run of F is a set of instances that some run of L also reaches, even if the order of the F run is not an L run. Say which of the two the candidates above break.

## What a useful answer looks like

- For each claim: "holds", with the hypotheses and a proof whose steps name the rule or the function used; or "does not hold", with the smallest protocol as charter text, the moves of the run, and what each model answers at the step that differs; or "holds under this condition"; or "open".
- An experiment is welcome: models S and F as throwaway functions over `History` and `is_enabled`, compared with the module on small protocols. Charter texts at hand: `tests/wire/vectors/history.json` (`SiblingKeys`, `SiblingEnable`, `PingPongRounds`, `NilShared`, `InFlightNil` among them) and `tests/wire/vectors/chains.json`.
- **Bound every script**: a time limit inside the script and a small cap on states. Do not call `flint.wire.verify.verify` or `report` on anything but a protocol of a few messages. `flint.wire.search` with a small `max_states` is safe.
- Say what was run and what was only argued.

## What rests on the answer

- If claims 1 and 3 hold, a protocol proved safe stays safe in S and in F, and lines can be joined without a rule for conflicts.
- Claim 4's condition decides which protocols, or which roles, can be played with no store and with concurrency across key values. Where it fails, those roles keep a store, or the protocol runs as one line.
- Claim 2's condition decides whether completion has to be verified again for S and F, or can be read off the protocol's text.
