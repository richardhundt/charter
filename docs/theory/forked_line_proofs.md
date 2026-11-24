# Can an enactment travel on lines that fork at a mint?

Proof-reader's answer, checked against the Python rules at `e778dc68`. L is the role-history model. S delivers on append to a single line. F maintains one line per opened key tuple, copies a parent when it forks, and can propagate rows in either direction later. S and F are experimental definitions. The theorems below are hand proofs.

| Claim | Finding |
|---|---|
| 1. S inside L | Holds for typed, concrete instances with duplicate submissions counted as stutters. Replay by sending and immediately delivering. |
| 2. S can complete less | Holds. `Crossing` separates existential completion. `RetryCross` has an actual L verdict of **safe, live**, yet neither S nor F has a complete result. |
| 3. Unions always succeed | Refuted by `ForkConflict`, a safe, live protocol with one possible child. Both directions of union fail. |
| 4. F inside L | Refuted for immediate observations, for ordered sends with optional delivery delay, and for unordered results. The three tests give different answers. |
| 5. F contains S results | Holds on one correctly initialized rooted tree with named fresh keys. Literal F has no startup move for an external root. |
| 6. Fresh child identifiers suffice | They prevent reuse. They do not publish the other facts the mint taught its endpoints. Two different fresh values of the same kind do not by themselves require a serial order between the send guards. |
| 7. Chains and siblings | The principal counterexamples already work at depth one below the root. Siblings add observations from the other kind through their common keys. |

## Conventions and observations

Instances have all their carried values, including the actual proposed values of minted keys. A symbolic candidate with an output omitted can pass `is_enabled` without being an insertable instance. A row belongs only to its sender and receiver. Each role has its own initial knowledge from the same fixed grounding throughout the comparison. `known_for` requires a row carrying the queried parameter that passes `_agrees` for this candidate. Union can therefore add witnesses for inputs **and** for forbidden knowledge. `insert` additionally checks each stored message relation and treats exact duplicates idempotently. [History rules](../../packages/flint-wire/src/flint/wire/history.py) · [LoST §§III-A, III-C, III-E](lost_paper.md)

Three observations of a run matter:

1. **Immediate replay.** After each emission the endpoints have both observed it. The candidate's L sender history contains *all* prior incident rows, across lines.
2. **Ordered sends.** Keep the emission order but let L choose receipt times. An earlier send by this role cannot be hidden from it. An earlier send **to** this role can still be in flight.
3. **Result.** Keep exactly the set of emitted instances. L may choose both orders. It may deliver the remaining flight at the end on a safe protocol.

F's separate copies of a role's view do not purport to be literally equal to one L history. Down and Join are bookkeeping, not new protocol messages. When a line is treated as a set, a second submission of the same concrete instance is a stutter. If counting physical events, literal S and F permit repetitions that L does not forward. The safe one-message `Echo(in id)`, with `id` external, stays enabled after the first send. [Spec R-10.7-1 and R-10.7-2](../agent-protocol-language-spec-v0.4-draft.md) · [Executed boundary cases](../../experiments/key_shapes/line_serial_checks.py)

For the positive tree results, fix one task. Its root is opened by a **guarded** entry mint or initialized from the supplied entry key. Every other mint extends its parent by one named key; a fresh child is fresh for that parent **and that key name**. A nonmint takes the keys of its node. A chain carries prefixes; a two-kind sibling protocol carries the root alone or the root with one kind. These are the tree shapes in the question. Rule 1 as written omits the initial send guard. For example, in `BlockedOpen`, `Open(out id,in p)` and `Make(in id,out p)` cannot start in L. Literal F can open with an invented `p`. Sections 3 and 4 give counterexamples with a valid first send, independently of this omission. [Charter and check](../../experiments/key_shapes/line_serial_checks.py)

## 1. One line has an immediate L replay

Induct over appends. Previously issued rows are in exactly the two endpoint histories. Consequently the next sender's view is its actual L history and the same concrete send passes `is_enabled`. On a protocol proved safe an enabled emission is insertable at its sender and its receiver (R-17A-7). Insert at the sender, then deliver and insert at the receiver before the next send. This restores the invariant and the flight is empty. Duplicates have the convention given above.

The safety premise can be weakened to success of these two insertions at every step; checking them in S itself suffices on an arbitrary protocol. Key integrity is part of the premises behind the verifier's guarantee. Equality of the two sender views needs no condition on the keys. [Spec R-13.3-1, R-13.4-3 and R-17A-7](../agent-protocol-language-spec-v0.4-draft.md)

## 2. Crossing, completion and a decidable serialization condition

In `Crossing`, deliver `Open(I)`, send `E(I,P)` and `F(I,Q)` before delivering either, then deliver both. Both `nil` tests passed at their respective sends. In S, `E` first discloses `p` to the sender of `F`, while `F` first discloses `q` to the sender of `E`. No S result contains both. The L verdict is safe. Its liveness verdict is *not live* since an early delivery can also spoil the one chance. At one concrete binding the exhaustive walks gave 13 L states, four done, and four S states, none done. If the entry key is supplied to both roles, the same construction needs only the two crossing schemas. [Charter and exhaustive walks](../../experiments/key_shapes/line_serial_checks.py)

Here is a stronger separation with an unbounded round key:

```text
protocol RetryCross {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { t: String @key; r: String @key;
             p: String @nilable; q: String @nilable; g: String; }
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

From any finite L prefix, open the task if needed. Use a fresh round, deliver its start, send both `E` and `F` before delivering either, deliver to `a`, and send and deliver `Win` to `c`. Now `Finish` can produce `g` if necessary. Every existing round is complete since `p,q` are nilable and `g` is task-level. All producers are single-sender. The actual verdicts were **safe** and **live**. In both S and F, `E` and `F` at the same round use the same line; whichever goes first blocks the other. Rows from different rounds disagree on `r`, so `Win` never has both inputs and `c` never learns `t`. No complete result exists. [Verdicts and replay repairing an already spoiled round](../../experiments/key_shapes/line_serial_checks.py)

**A sufficient text check for serialization.** For each message `m` and each schema `n` **received by the sender of** `m`, check that `n` carries none of the parameters forbidden by `m` (`out` or `nil`). Carrying excludes `nil` on `n`. On a safe protocol this test suffices for every L send sequence to be replayed in S in its original order. Induct, delivering each send immediately. The sender has its actual prior L rows and possibly additional, prematurely delivered rows. Inputs still have their witnesses; the check excludes every additional negative witness. Both insertions succeed by safety. This argument also works from any synchronized S prefix, so it lifts completing continuations there.

On the rooted safe shapes above it suffices in that text check to consider **`nil`**. An additional witness to a non-key output would carry the value at the candidate's home by record 0013. Trace that value through inputs to its earlier producing send. The original new L production would already have been a safety conflict. For a key output, a prior occurrence at this parent traces to a prior mint. The same sender remembers its mint in a coherent history, and a different sender reusing it would violate R-17A-8. Neither possibility occurs on the original safe run. These checks are sufficient. A schema pair can fail the text check even when causal order or other guards make the hypothesized early observation impossible.

**A separate finite-case liveness result.** If only finitely many distinct concrete emissions are possible per task, extend any reachable S prefix by new sends until maximal. Its immediate L replay then has no flight and no new enabled send. L-liveness forces it to be done. Thus L-live implies S-live in this case even without the text check. Finitely many true key bindings suffice on a safe task with one value per home. A round cutoff used by a verifier does not make the actual supply of keys finite. `RetryCross` illustrates the distinction.

## 3. A union can fail on an L-safe protocol

```text
protocol ForkConflict {
  roles { c: Agent; e: Agent; a: Agent; b: Agent; }
  bindings { t: String @key; r: "one" @key; p: String @nilable; q: String; z: String; }
  messages {
    c -> e.Open  { out t; out q; out z; }
    c -> a.Round { in t; out r; }
    c -> a.Teach { in t; in r; in q; }
    a -> b.A     { in t; out p; nil q; }
    a -> b.B     { in t; in r; in q; nil p; }
    b -> a.C     { in t; in p; in q; out z; }
    c -> b.TellZ { in t; in r; in z; }
  }
}
```

In L, `a` cannot send both `A` and `B`, in either order, because its own first send permanently witnesses the other's forbidden parameter. Role `b` can get `p` only from `A` and `q` only from `B` before its first `C`. Thus `C` cannot produce a second `z`. The verifier returns **safe, live**.

In F open with `q=Q,z=Z0` and fork the single child. On the child send `Teach`, then `B`. On the root send `A(p=P)`, then Join the child into the root successfully. On the child now send `TellZ(z=Z0)`. On the root send `C(z=Z1)`: `b` can see `A,B` but its root view has no `z`. Each individual step even passes sender and receiver insertion on its own line. A subsequent Join fails at `b` against `C`; a Down fails there against `TellZ`. Those rows share `t` and disagree on `z`. There is one row in each offending relation, so the failure does not depend on the insertion order chosen for a union.

Both productions of `z` were on the **same root line**. Its first producer sent to `e`, not to `b`; seeing a line is role-specific. The branch let `b` acquire prerequisites that cannot coexist in L. Record 0013 correctly locates the productions. It does not establish that an arbitrary F prefix is L-viable or that each role sees every earlier root production. [Executed send, blocker and two refusal checks](../../experiments/key_shapes/fork_union_witness.py)

Outside coherent prefixes one must specify an insertion order, or quantify over orders, to make Algorithm 1 an operation on sets: it tests each stored relation as a whole. The example above fails under either interpretation. The positive theorems use only coherent unions, where every order works. [Relation-level insertion and an order-sensitive example](history_lookups_proofs.md)

## 4. Which forked runs replay?

### Ordered sends and unordered results

| Witness (all verified safe) | Immediate observations | Same send order, freely timed L deliveries | Same result in some L order |
|---|---|---|---|
| `StopAbove`: fork, `Stop`, then stale `Counter` | fails | fails, since `a` sent `Stop` itself | yes, send `Counter` first |
| `LearnedBelow`: `Tell` on child then `Guess` on root | fails | **succeeds**, leave `Tell` in flight at `b` through `Guess` | yes |
| `Acknowledged`: same with a child `Ack(in p)` by `b` before `Guess` | fails | fails, since `b`'s own `Ack` witnesses `p` | yes |
| `SiblingGuard`: `b` sends `Ack(in p)` on one kind, then `Guess(nil p)` on the other | fails | fails | yes |
| `ForkCycle` | fails | fails | **fails** |

Indeed, the original `LearnedBelow` separates the first two observations at the protocol level. To replay any of its F send orders, deliver `Open` and `Set` to `c` as needed and deliver each `Round` to `b` promptly. Keep every `Tell` in flight until after `b`'s only `Guess`, or until the end. An F-enabled `Guess` must have an earlier `Round`: even a `Tell` that supplied its `id` required a round. The promptly delivered `Round` supplies that key without `p`. No other send of `b` needs a `Tell`. The other roles' sends have their inputs and their new outputs. Thus a checker for immediate replay can reject a protocol all of whose ordered send traces replay with delivery delay.

For `ForkCycle` the relevant rows all have one `id`:

```text
protocol ForkCycle {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key; r: String @key; p: String; g: String; }
  messages {
    a -> c.Open { out id; out p; }
    a -> b.Round { in id; out r; }
    a -> b.Tell { in id; in r; in p; }
    b -> a.X { in id; in r; in p; nil g; }
    b -> a.Guess { in id; out g; nil p; }
  }
}
```

Open, fork, send `Tell` on the child, `Guess` on the root, and `X` on the child. In L, `Guess` before `X` leaves `b`'s own `g` as a blocker. `X` before `Guess` leaves its own `p` as a blocker. This exhausts the orders independently of delivery. [All charters, moves and exhaustive target-set checks](../../experiments/key_shapes/fork_order_checks.py)

### The first divergence theorem for immediate replay

Assume the rooted conventions, key integrity, consistent external supply, and a safe L verdict. Call `U` all previously emitted instances and `B` the line read for the next send. Take role views of either set before evaluating a guard.

1. **Causal closure of a line.** When a row is first appended, its line contains every ordinary witness used by that event. A fork copies the entire prefix. A successful propagation copies the entire source. Thus any line containing that row contains all the rows in the line it read, recursively. For each particular instance its propagation occupies a connected set of nodes containing its original node, since copying is along tree edges and nothing is deleted.
2. **A line can be replayed on its own before the first failure.** Suppose the full preceding F send word has a successful immediate L replay. Keep only the events of `B`, in their original emission order. At each retained send, all its original F input witnesses survive by causal closure. Its prior local rows in this replay are a subset of those in the successful full replay, so it gains no forbidden witness. All inserts succeed: the earlier safe history has one value per home and record 0013 makes rows agreeing on shared keys agree on each shared non-key's home. Consistent external rows also pass. Restricting or reordering this coherent set cannot create an insertion refusal.
3. **An output cannot cause the first failure.** A fresh minted key has no earlier matching carrier under its parent; every carrier includes the ancestors. Suppose instead that a non-key `out p` has a hidden agreeing global witness. Its value traces to an earlier production at exactly this concrete home, by input provenance and record 0013. A founding mint writes its co-output into the new node, and every other producer at this tuple appends there. So a normal step's decision line contains the earlier production. For a mint co-output there could be no earlier production, since the home includes the new key. Replay just the normal step's decision line by item 2. At its end the candidate is enabled against exactly its F sender view, with the earlier production present somewhere in the vector. A distinct second production would contradict L safety. If it is the identical instance, the original sender's own agreeing row blocks that output on this line.
4. **Criterion.** At a prefix still in immediate L replay, an F-enabled concrete send fails that replay **iff** a `nil` guard has an agreeing carrier incident to the sender in `U` that its view of `B` lacks. Inputs survive on a superset. Item 3 deals with outputs; any fully enabled remaining send and its delivery pass insertion by safety. Before the first failing send, every union succeeds by the same coherence argument as in item 2. Induction makes absence of this reachable condition necessary and sufficient for all F runs to replay immediately. In particular **no `nil` guards suffices** on these shapes.

The word **first** matters. In `ForkConflict` the stale `A` already diverged. Later, adding just `TellZ` to the root sender's history changes the answer for `C` to exactly `UnexpectedOutput(z)`. Thus `out` really can distinguish the two views on a reachable F run. For a first hidden `nil` witness the home lies at or above the candidate's keys. If it is exactly the node of an ordinary step, a hidden compatible relay must have come from below, since every carrier includes that home. For a shorter home the relay can also come from a sibling kind whose extra key the candidate does not compare. The role, row, candidate agreement and propagation history determine the answer.

### Checking the condition from protocol text

**Exact decision for immediate replay, including unlimited keys.** On either rooted shape a checker can decide whether the first divergence is reachable. Label each opened node with the schemas whose rows its line holds at compatible origins. Keep distinct bits for a compatible ancestor or self, existence below, and, for a child in a two-kind tree, existence on the other kind. Also keep per-origin emissions and their subtree summaries for the cumulative L view. On a still-safe prefix, every shared input has a unique value at its home; schema presence then decides the enabled assignment and the negative tests. The connectedness of a row's copies makes the bits update exactly: a parent cannot send a row from a child's own subtree back into that child for the first time. An append, fork, Down or Join therefore changes labels on a bounded path. A local send with a cumulative blocker is the target. Label-preserving subtree embedding at fixed height gives a well-quasi-order; the target and each backward step have effectively enumerable finite bases. Backward reachability terminates. The condition on the text is that the initialized tree lies outside this computed bad set. This is a decidability result, without a practical complexity bound. [Construction, exactness and termination proof](forked_line_coverability.md)

**Cheap sufficient check, per sending role.** For each `nil p` of a candidate schema `m`, inspect each schema `n` incident to that sender and carrying `p`. A nonmint reads and writes its own tuple. A fork reads its taken tuple and writes both the taken and extended tuples. If the read tuple's key names are one of `n`'s write tuples, any agreeing prior instance has written directly to that very node. It is visible there. One may also discard a carrier that necessarily contains the candidate's fresh minted key under that same parent. Check the initial Open against the seed. If every pair passes, the first divergence theorem rules out failure. A failing static pair identifies where to look, not an actual run. The test can be used per role provided other roles enforce their guards. [Implemented text check and finite-palette walks](../../experiments/key_shapes/fork_line_certificate.py)

**Exact test when only the send order is observable.** For a word of distinct concrete instances numbered 1 through `n`, do the following using the schema's adornments and the row-agreement predicate. For each row `c` sent at position `j` to role `b`, let `d(c)` be the maximum of `j` and every index of a send by `b` for which `c` would witness an `out` or `nil` blocker. Deliver `c` just **after** `d(c)`. Seeds are present at the start, and own sends are present at all later sends. Test the actual guards at those positions.

Necessity: if an L schedule had delivered `c` before one of these blocking sends, the row would still be present and the send would fail. Hence every possible receipt is at least as late as this rule requires. The indicated schedule supplies all incoming witnesses that could have arrived by each send without blocking another send, so it misses no possible positive witness. It creates no negative incoming witness at a guarded send. A mandatory seed or own-send blocker rules out all schedules. Sufficiency: these receipt cuts construct the replay; safety gives successful inserts by induction. This decides an individual word without searching delivery interleavings. For a result set, test for **some permutation** passing the test. [Independent comparison with exhaustive delivery schedules](../../experiments/key_shapes/fork_order_checks.py)

An exact protocol-text condition for ordered-send inclusion is absence of a finite fork witness failing that test: select typed schema instances and append positions, intersperse the allowed line propagations, check the finite line predicates, and apply the cuts above. This is a forbidden-pattern condition involving only the protocol and finite data; it does not quantify over L executions. With `n` sends there are at most `n` new lines plus the initial line; each productive propagation adds a row membership, so at most `n(n+1)` productive propagations need be considered. For finite key domains one need only test words through one plus the sum over schemas of the numbers of their concrete key tuples. Before a first failure the prefix already has a safe L replay, hence at most one distinct instance per schema and full tuple. At each such finite length only finitely many equality patterns per parameter matter, respecting actual types and fixed seed values. The paper's guards have no arithmetic tests. This gives a terminating exact decision for finite key domains. For unbounded keys the ordered-send condition still has a finite witness to any failure; no terminating decision for that weaker observation is established here.

### The least restriction depends on the observation

For immediate replay, on the normalized safe forest, retain the original local positive tests. At each send check the candidate's `nil` guards against all incident earlier rows of **that sender** having candidate-compatible keys and values. The first divergence theorem proves sufficiency and also minimality in the sense of admitted steps after a legal prefix: it rejects precisely the proposed F steps that fail immediate L replay. On general shapes one may instead perform every negative guard against that cumulative sender view, with guarded Open and duplicate handling. The local positives still suffice. This is a statement about which evidence must be available, not a proof that it can be recovered from a single uncoordinated message.

Reading the home line also is insufficient. `Acknowledged` needs no `nil` on the child, so the parent holding `Guess` can still lack `b`'s own earlier `Ack(in p)`. Even the variant that reads **and appends the candidate** on both lines can produce an impossible result. In `HomeCycle`, the candidate published to the parent carries `x`, which a prior child `Ack(in p,out x)` established, but omits `p`. The subsequent parent `Guess(nil p)` succeeds. No L ordering admits the resulting set. [Dual-line check and charter](../../experiments/key_shapes/fork_order_checks.py)

A role-local index or coordination between the lines that can supply a matching witness can implement the restriction. The absence check and the observations invalidating it must be ordered relative to one another. Unrelated roles, keys, or guard predicates need no common lock on this account. For the weaker send-order target, treating every incoming row as delivered immediately rejects some legitimate prefixes (`LearnedBelow`). The maximally permissive prefix restriction there is to admit exactly the extensions satisfying the receipt-cut test. It lets the replay choose suitable receipt times. An online implementation that commits to particular receipts has to respect those commitments.

All these results assume that an append consumes the current version of its line and that reserving a child value is atomic with the fork. If two callers can reuse one old copy, even the one-line induction fails. The abstract line rules assume this ordering; a message carrying a copy does not establish it by itself.

## 5. Distributing one S run over a tree

Literal F cannot start `SeedOnly`, with an external `id` and only `Send(in id,out v)`. S can. A fixed external root needs an initialized line. Independent root bindings require separate trees. If sibling kinds use the same literal value, their **named** coordinates remain distinct; a single pool of unnamed values would spuriously suppress an S fork.

On a correctly initialized strict tree, replay S by induction. Between sends, Join in postorder so that the root contains the full set, then Down in preorder so every open node has that set. Every intermediate union succeeds because these are subsets of the same coherent safe L history by section 1 and record 0013. The next role sees the S view. A nonmint has its line: its taken keys in a viable S send were previously supplied or minted on this shape. A mint opens the fresh child under its parent. New distinct concrete S mints in a safe tree obey that freshness by the own-send and rival-mint argument in section 2. Repeat. If several roots, multi-key mints, bridges or cyclic mint dependencies are intended, line initialization and routing for them require separate rules.

This proves existence of a matching F result. Equality or inclusion of results from the initial state alone does not lift liveness from every prefix. For an F protocol satisfying immediate replay, an arbitrary F prefix can itself be saturated to its full coherent union. If every such synchronized state has an S completing continuation, the construction above follows it in F. `RetryCross` shows why the L verdict alone cannot supply that premise in general.

## 6–7. What the mint publishes and which shapes it covers

Two forks of the same parent minting **different values of the same named key** cannot directly block one another's send guard with their mint rows. An earlier row carries the minted key with a different concrete value; for a symbolic mint, the candidate omits the key. In both cases `_agrees` filters it out. Distinct child creation still needs the stipulated uniqueness. The mint also teaches all its carried inputs and outputs to its two endpoints. A parent step, or a fork of a different sibling kind, can agree with that row.

In `MissingMint`, after `Open(t)` and `Set(t,p)`, `a` sends `R(in t,in p,out r)` to `b`. On the child `b` sends `Ack(in t,in r,in p)`. Now `b` attempts a sibling mint `S(in t,nil p,out s)`. Both new identifiers are fresh. Appending `R` to the parent blocks `S` there. Recording `R` only on the child permits `S` on the stale parent; in L, `b`'s own preceding `Ack` precludes it in that send order. A parent `Guess(in t,nil p,out g)` gives the same issue with only one kind of child. Thus freshness alone cannot replace publication. Appending everything to one parent is one implementation; the necessary ordering is between observations and the guards they affect. [Runnable mint control](../../experiments/key_shapes/fork_union_witness.py)

L uses sender-local guard evidence, never a parent-line append. The search chooses a representative unused value under the parent among accumulated instances, respects finite domain exhaustion, and separately probes whether a different sender could mint an **already used** value under R-17A-8. The constraints likewise distinguish the fresh-child slot from a concrete coincidence with an occupied slot; the latter can be a safety conflict even at exhaustion. A fork engine with an allocator preventing reuse has already excluded that execution. It cannot use the allocator as evidence that the original L protocol was safe. [Search value selection and conflict probes](../../packages/flint-wire/src/flint/wire/search.py) · [Constraint slots](../../packages/flint-wire/src/flint/wire/constraints/machine.py) · [First-conflict pairs](../../packages/flint-wire/src/flint/wire/constraints/safety.py) · [Record 0018](../decisions/0018-two-roles-that-mint-one-key-compete.md)

On one flat initialized line F reduces to S. The one-child counterexample embeds in longer chains or in a two-kind protocol by leaving the other branch unused. Different values of the **same** round key disagree on that key. Two **different** sibling key names do not constrain each other; a task fact relayed on one can affect a guard on the other. The proofs use agreement on the keys actually shared. The L round bounds are bounds for L's own state representation and do not establish cutoffs for F's selectively propagated copies. A key adorned `nil` is refused by the validated Python model and by R-9.5-1. [Chain and sibling hypotheses](key_shapes_proofs.md) · [Sibling bounds](how_many_siblings_are_enough.md) · [Model validation](../../packages/flint-wire/src/flint/wire/models.py)

## Reproduction

```sh
_venv/bin/python -B experiments/key_shapes/line_serial_checks.py
_venv/bin/python -B experiments/key_shapes/fork_union_witness.py
_venv/bin/python -B experiments/key_shapes/fork_order_checks.py
_venv/bin/python -B experiments/key_shapes/fork_line_certificate.py
```

Each script has an internal alarm of at most 50 seconds and a cap of at most 2,500 states per search. All directed witnesses were compiled and checked against Python, including the failed unions in a second, two-kind version of `ForkConflict`. `RetryCross`'s five liveness searches finished at reported state counts 2, 2, 124, 487 and 1,192. For five safe protocols the receipt-cut test agreed with exhaustive delivery search on all 1,704 permutations of the selected concrete events, 17 realizable and 1,687 unrealizable. The additional six-event `HomeCycle` result exhausted all 59 reachable scheduling states without a realization. The line-certificate walk compared local propagation of schema-presence bits with actual copied rows, and checked the first eager blockers on ten protocols at one and two values per child kind, one root and one representative per non-key. Eighteen of twenty walks finished. `DoneStuck` and `SiblingGuard` reached the 1,000-state cap at two values; each already exhibited its predicted `nil` failure. Five history-vector fixtures passed the cheap text certificate. The unbounded backward algorithm is a proof, not a timing or an implementation.
