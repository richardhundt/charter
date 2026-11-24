# A question for the proof reader: safety on one line, proved without going through L

Drafted 2026-11-24 and answered the same day in `one_line_safety_proofs.md`. This is self-contained. The reader can open the Flint platform repository and run Python; paths are relative to its root (Spall has no engine of its own yet, and the code asked about is the code it will borrow). Nothing here is built, and nothing in the engine or in the model below is to be changed to make a proof go through: where a claim fails, the counterexample is the answer.

## What is being considered

The earlier answer (`docs/theory/forked_line_proofs.md`, section 1) proved that every run on one line is a run of the role-history model, for a protocol the verifier calls safe. So safety proved for histories carries over to one line. That route is conservative. On one line a message is known to its receiver the moment it is sent, so some protocols that are unsafe with histories look safe on one line: two roles may each be able to bind the same parameter, and whichever sends first is seen by the other at once.

The question is whether that can be proved from the protocol's text, what exactly the condition is, and whether it can be combined with the verifier that exists. It rests on an argument today, not on a proof.

## The definitions the code has (model L)

One pure module: `packages/flint-wire/src/flint/wire/history.py`. Where this text and the code differ, the code is what is asked about; say where they differ.

- An **instance** (`Instance`) is a message name and a value for every `in` and `out` parameter the message carries; a `nil` parameter carries none. A role's **history** (`History`) is the instances it sent or received, with its initial knowledge counted as one more carried set of values (`_carried`). Initial knowledge names `@external` parameters only.
- **Agrees** (`_agrees(protocol, carried, t)`), for a carried set `c` and a candidate `t` of message `m`: for every parameter `p` of `m`, skip `p` when `c` does not carry it or `p` is `nil` in `m`; skip `p` when it is a non-key `out` of `m`; fail when `t` has no value for `p` (a key `t` mints); fail when `c[p] != t[p]`.
- **Known** (`known_for`): `p` is known for `t` when some carried `c` in the sender's history has a value of `p` and agrees with `t`.
- **Enabled** (`blockers`, `is_enabled`): every `in` known, no `out` known, no `nil` known.
- **Insert** (`insert`, LoST Algorithm 1): an instance the history already holds changes nothing. Otherwise, for each message name the history holds instances of, and for the row of initial knowledge, take the parameters those rows carry that the new instance also carries, and the keys among them. The insertion is refused when some row has the new instance's values of those keys and no row has its values of all those parameters.
- **Key integrity** (`check_key_integrity` in `packages/flint-wire/src/flint/wire/integrity.py`): every message that binds a non-key parameter `out` has the same keys, the parameter's **home**; every message that mentions the parameter carries its home among its keys. Nothing of the kind is required of a key that two messages mint.
- A **run of L** is a history for each role, built by sends that were enabled against the sender's history at that moment and by receipts in any order, each message received only after it was sent.
- **Safe**, as the specification states it (`docs/agent-protocol-language-spec-v0.4-draft.md`, R-17A-1, R-17A-2, R-17A-8): no run binds one parameter twice in one enactment, counting every role's history and counting a second production whatever value it carries; two messages of one sender never do, because the sender knows what it sent; two messages of different senders that mint the same key compete like any two that bind one parameter `out`.

## Model S: one line

The state is a finite sequence of instances, the **line**. A role's **view** of a line is the instances in it that the role sent or is the receiver of, as a history, with the role's initial knowledge.

A **step**: a role sends a candidate `t` that is enabled (`is_enabled`) against its view of the line; `t` is appended. There is no other rule.

Four conventions were needed by the earlier answer or are natural here. They are **not** part of S as written. Each claim below is asked under C1, C2 and C3; say for each claim which of them it uses, and whether C4 is needed or follows.

- **C1, concrete.** A candidate offered to a step has a value for every `in` and `out` parameter of its message, the keys it mints included.
- **C2, duplicates.** An instance already on the line is not appended again.
- **C3, one grounding.** Every role's initial knowledge is a part of one binding of the `@external` parameters.
- **C4, insertion.** A step also requires that `insert` succeeds on the sender's view and on the receiver's view.

Not assumed: that a line holds one binding of the entry keys. Literal S lets a second message that takes no key open another task on the same line. Say whether any claim needs that excluded.

## New definitions

- A message **produces** a parameter when it adorns it `out`; this includes a key it mints. The **producers** of a parameter are the messages that produce it.
- Two messages are **mutually visible** when they have the same sender, or the sender of each is the receiver of the other.
- **Condition V**, on a protocol's text: for every parameter, key or not, every two of its producers are mutually visible. So a parameter has producers from at most two roles, and when from two, each of those messages goes from one of the two to the other.
- A **double production** on a line is two distinct instances `u`, `t` whose messages both produce a parameter `p`, where: for a non-key `p`, `u` and `t` have the same value of every key (by key integrity they carry the same keys); for a key `p`, `u` and `t` have the same value of `p` and of every key both carry.
- A protocol is **safe on one line** when no run of S reaches a line with a double production and, at every step of every run of S, `insert` of the new instance succeeds on the sender's view and on the receiver's view.

## The claims

Take a protocol that passes key integrity. No verdict of the verifier is assumed unless a claim says so. Say where key integrity is used and whether it is needed.

**1. Mutual visibility is enough.** If condition V holds, the protocol is safe on one line. The argument to check: by induction, the line has no double production. Let `t` be the next send, by role `s`, and suppose an earlier `u` on the line makes a double production with it on `p`. The message of `u` is a producer of `p`, so by V role `s` sent or received `u`: it is in `s`'s view. `u` carries `p`. `u` agrees with `t`: they have the same keys with the same values, and for a non-key `in` parameter `q` of `t` that `u` also carries, the row that makes `q` known for `t` and the row `u` both carry `q` under the same home values, so they have the same value, the line having no double production before this step and every carried value going back to one production or to the one grounding. So `p` is known for `t`, and `t` is not enabled. The two insertions then succeed because rows that agree on the keys they share agree on every parameter they share.

**2. Combining with the verifier that tries pairs.** `packages/flint-wire/src/flint/wire/constraints/safety.py` decides safety of L by asking, for each ordered pair of producers of one parameter with different senders, whether some run of L ends in the second's send with the first sent earlier and no earlier conflict. Call a pair **exposed** when its two messages are not mutually visible. Claim: if no exposed pair has such a run of L, the protocol is safe on one line. The argument to check: take a run of S and its first double production. The line before it has none, so that prefix, with every message delivered at once, is a run of L with no conflict (section 1 of the earlier answer, in the weakened form that asks only that the two insertions succeed). The pair is not of one sender (the sender's own row blocks it) and is not mutually visible (claim 1's step), so it is exposed, and the run is the forbidden one.

**3. What the verifier must do differently.** Say whether the pair question in `constraints/safety.py` (the pairs, the filter of possible events, the search for a support, the replay whose first conflict is the answer, and the series of limits for a chain of keys and for two kinds) still answers claim 2's hypothesis exactly when the mutually visible pairs are left out of the list, on a protocol where those pairs do conflict in L. If not, say what has to change and which of the proofs behind it (`docs/theory/verifying_by_constraints_proofs.md`, `docs/theory/key_shapes_proofs.md`, `docs/theory/how_many_siblings_are_enough.md`) assumed that every pair is tried. The same question for the search in `packages/flint-wire/src/flint/wire/search.py`.

**4. V is sufficient, not necessary.** There are protocols that fail V and are safe on one line, `TokenChoice` below among them (safe in L, so safe on one line by the earlier answer). Confirm or correct. Then: is there a condition on the text that is exact for safety on one line, at least when every key has finitely many values? A condition a checker can decide is worth more than a characterisation.

**5. What each kind of safety asks of whoever keeps the line.** (a) For a protocol safe in L: if copies of a line are handed out and joined in any way such that each role's sends are in one sequence and each send is decided against a view that holds all of that role's earlier sends, the result has no double production. I believe this is the definition of a run of L and nothing more; confirm or correct. (b) For a protocol that is safe on one line only by V, that is not so: two roles, each sending once against a copy of the same line, produce twice (`EitherOpens`, both opening from the empty line). So safety by V needs one order of the sends of *both* roles. Confirm or correct, and say whether anything weaker than one order of the whole line suffices for V (for instance one order per pair of roles).

**6. Completion.** A protocol accepted by claim 1 or 2 and unsafe in L has no liveness verdict to carry over. Say what `flint.wire.search.verdicts` reports for liveness on such a protocol and whether it means anything. Then, calling a protocol **live on one line** when every line a run of S reaches extends by finitely many steps to one whose views make every task done (`is_done`): (a) when only finitely many distinct instances are possible per task, an exhaustive walk of the runs of S decides it; say if anything makes that false. (b) With a key of unlimited values, is there a number of values, computable from the text, at which the walk decides it, and do the limits proved for L carry over? An answer of "open" to (b) is expected and acceptable; do not spend the answer on it.

## Candidates

Written by hand; not compiled and not run. Correct the syntax where needed and say so.

`EitherOpens`: V holds; unsafe in L (both open with one `id`; `Take` and `Sell` cross). Expected: safe on one line. With C1 dropped it is not: after `Bid(id=I, price=10)`, a candidate `Ask` that omits `id` is enabled, since `Bid` does not agree with it.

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

`BuyerOrSellerOffer` in `tests/bspl/protocols/canonical.charter`: `price` is produced by the buyer's `RfqWithBid` and the seller's `QuoteGenerated`. V holds. Report the verifier's verdict under L.

`ThirdProducer`: V fails; the two producers share a receiver and that is not enough. Expected: unsafe on one line (`X`, then `Y`).

```
protocol ThirdProducer {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key @external; p: String; }
  messages {
    a -> b.X { in id; out p; }
    c -> b.Y { in id; out p; }
  }
}
```

`OneWay`: as `ThirdProducer` with `b -> c.Y`. `b` sees `X`, but `a` does not see `Y`. Expected: unsafe on one line (`Y`, then `X`). Visibility must run both ways.

`SplitSeed`: V holds; the seeds differ (`a` holds `v=1`, `b` holds `v=2`). After `X(id=I, v=1, p=P)`, the candidate `Y(id=I, v=2, p=Q)` is enabled in literal S, since `X` does not agree with it on `v`. Expected: a double production unless C3 or C4 holds; say which is needed.

```
protocol SplitSeed {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; v: String @external; p: String; }
  messages {
    a -> b.X { in id; in v; out p; }
    b -> a.Y { in id; in v; out p; }
  }
}
```

`TokenChoice`: V fails (`X` and `Y` produce `p`; `c` neither sends nor receives `X`). `a` sends at most one of `Give` and `X`, its own send being the witness against the other, and `Y` needs `tok`. Expected: safe in L.

```
protocol TokenChoice {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; tok: String @nilable; p: String; }
  messages {
    a -> b.Open { out id; }
    a -> c.Give { in id; out tok; nil p; }
    a -> b.X    { in id; out p; nil tok; }
    c -> b.Y    { in id; in tok; out p; }
  }
}
```

`MixedPairs`: for claims 2 and 3. `Pa` and `Pb` are mutually visible and conflict in L. `Qa` and `Qb` are exposed, and in L both can be sent only after both `Pa` and `Pb` were, that is, after an earlier conflict. Expected: no run of L has `Qa`, `Qb` as its first conflict; safe on one line; a verifier that reports the first conflict of a replay stops at `Pa`, `Pb` and must not take that for the answer about `Qa`, `Qb`.

```
protocol MixedPairs {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; p: String; pa: String @nilable; pb: String @nilable; q: String; }
  messages {
    a -> b.Open { out id; }
    a -> b.Pa   { in id; out p; out pa; }
    b -> a.Pb   { in id; out p; out pb; }
    a -> c.Qa   { in id; in pa; out q; }
    b -> c.Qb   { in id; in pb; out q; }
  }
}
```

Also to try against claim 1: a key minted under two sets of keys and a message that mints two keys at once (`TwoParents` and `SeenFirst`, in `tests/wire/vectors/safety.json`), each with its producers made mutually visible; and a parameter produced by a mint together with a message that takes that key `in`.

## Where I expect it to be hard

- Claim 1's step "`u` agrees with `t`" for a non-key `in` parameter both carry, and for a key the two messages carry under different sets of keys. Key integrity says nothing about a key that two messages mint.
- Claim 1 without C3: whether C4 alone restores it, or whether the order of insertions at a receiver whose seed differs can still let a second production through.
- Claim 3. The filter and the limits were proved for a verifier that tries every pair; leaving pairs out changes which runs count as having "no earlier conflict".
- Claim 6(b).

## What a useful answer looks like

- For each claim: "holds", with the hypotheses and a proof whose steps name the rule or the function used; or "does not hold", with the smallest protocol as charter text, the steps of the run, and what `is_enabled` and `insert` answer at the step that differs; or "holds under this condition"; or "open".
- An experiment is welcome: model S as a throwaway function over `History`, `is_enabled` and `insert`, walked exhaustively on the candidates at one or two values per key.
- **Bound every script**: a time limit inside the script and a small cap on states. Do not call `flint.wire.verify.verify` or `report` on anything but a protocol of a few messages. `flint.wire.search` with a small `max_states` is safe.
- Say what was run and what was only argued.

## What rests on the answer

- If claim 1 holds, a protocol in which either of two roles may bind a parameter, each telling the other, can be accepted on one line by a check of its text, with no search.
- If claims 2 and 3 hold, that check can be combined with the existing verifier, so a protocol needs V only for the pairs the verifier cannot clear.
- Claim 5 decides what the specification must say the caller owes: for a protocol safe in L, one sequence per role; for a protocol safe only by V, one order across roles.
- Claim 6 decides whether such a protocol can also be certified to complete, or only to be safe.
