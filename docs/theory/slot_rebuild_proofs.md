# Rebuilding a one-line history from its slots under ordinary key integrity

Proof-reader's answer, 2026-11-25. **Record 0013 suffices to reconstruct the set of instances up to the equality used by Flint's Python history rules.** A slot says what message occurred and at which full key tuple. The stored home value says what payload it carried. The reconstructed slot retains the full carrying tuple when it acts as a witness. This last distinction permits a task-level value to be read or tested `nil` in a round without treating evidence from one round as evidence in another. The result concerns one line with no second production so far. It gives neither the chronology nor an unrestricted wire archive.

| Claim | Finding |
|---|---|
| 1. One row per slot | **Holds** for `Instance` equality. C2 additionally gives one occurrence. |
| 2. Rebuild | **Holds** for history equality on all key shapes. Recovering the exact transmitted JSON representation needs an additional convention. |
| 3. Rules | **Holds** for the stated Booleans, the entire blocker list, membership, and sets of bindings. First-observation order and the first offending relation can differ. |
| 4. Second production | **Holds** for enabled candidates. Use the slots of actual minters and compare all shared keys. |
| 5. Update | **Holds for a legal append.** Under C2, an enabled exact repeat with no outputs is still suppressed. |
| 6. Omitted inputs | **Holds up to history equality.** Lookup gives the only possible input values. The sender guard still decides whether they work. |
| 7. Who has seen a binding | **Insufficient**, even with each role's set of observed key tuples. The occupied schemas supply the missing association. |
| 8. Transfer from the strict rule | **The slot representation transfers.** The earlier same-tuple nonkey guard and automatic fork certificate do not. Compatible-slot locality for single sends survives. |

## Setting and equality

Fix a validated protocol and its schema endpoints. For a message `m`, `K(m)` contains its carried key names. For a produced nonkey `p`, `H(p)` is the common key set of its producers. Every schema mentioning it, even as `nil`, carries every member of `H(p)` by record 0013. `H(p)` may be strictly smaller than the reading schema's key set. For an external nonkey the rebuild uses the common seed directly. For a nonexternal with neither a producer nor a seed, the origin proof below implies there can be no reachable carried occurrence. `_home` uses the intersection of mentioning schemas' keys when it finds no producer; this fallback cannot manufacture a value. [Integrity check](../../packages/flint-wire/src/flint/wire/integrity.py) · [History functions](../../packages/flint-wire/src/flint/wire/history.py) · [Draft R-11.2–5, R-13.2 and R-14.3](../agent-protocol-language-spec-v0.4-draft.md)

A recorded row has values for all `in` and `out` fields and none for `nil` (C1). S makes a send visible immediately to both endpoints. C2 suppresses an identical instance already recorded. C3 gives every role the same fixed seed; every carried external is `in`. C5 scopes the question to one binding of the entry keys. **None of the eight results needs C5 as a mathematical bound.** They apply unchanged to more than one entry binding with that same seed. Any separate rule admitting only a specified entry binding still applies to appends. A protocol-wide `safe` verdict is unnecessary. Reachability and the double-free prefix give the required invariant. [Draft R-4.4, R-4.8, R-9.10 and R-17A](../agent-protocol-language-spec-v0.4-draft.md) · [Previous origin and insertion lemmas](one_line_safety_proofs.md#1-mutual-visibility-suffices-directly-in-s)

Use immutable snapshots of legal protocol data, with stable equality as used in `_agrees`, `_same` and `Instance` membership. For the Python code this includes structural equality of finite JSON mappings and lists. Sets and maps below are mathematical; an implementation must use keys consistent with that equality, including for composite values. We distinguish equality for history queries from identical encoded bytes in §2. `p in values` denotes field presence even if `values[p] is None`.

## 1–2. One row per slot and the reconstruction theorem

**Origin lemma.** For any carried nonkey `p` of a reachable row `t`, either `p` is external and `t[p]` equals the seed value, or an earlier or current `out p` produced exactly this value under `κ(t)|H(p)`.

**Proof.** If `p` is an output, `t` is its own source. If `p` is an input, `blockers` let the send occur only if `known_for` found a carried row `c` in the sender's prior view that contains `p` and satisfies `_agrees(c,t)`. `_agrees` compares `p` because it is an input. For a produced `p`, both ordinary rows carry all the keys of `H(p)`. They have equal values on these keys because `_agrees` compares every shared key, including a concretely supplied minted key of `t`. Hence `κ(c)|H(p) = κ(t)|H(p)`. If `c` carries `p` as an input, repeat at *its* earlier send. Emission indices strictly decrease. For a nonexternal the seed cannot terminate the chain, so it ends at a production at that same home binding. An external can never be produced; its chain must end at the seed. C3 then fixes its value. The argument preserves the home binding at every hop, even if the two carrying key sets have different extra keys. It never requires all carriers to agree on keys absent from the candidate. ∎

**Claim 2.** Two distinct producers at the same nonkey home would already be a second production, regardless of their values. Thus the source identified by the lemma is the stored entry `V(p,h)`. For each occupied slot `(m,κ)` reconstruct its named row as follows.

| Field of `m` | Rebuilt field |
|---|---|
| Carried key `k` | `κ[k]`, whether minted or taken |
| Carried external nonkey `p` | `seed[p]` |
| Carried nonexternal nonkey `p` | `V(p,κ restricted to H(p))`, for `in` and `out` alike |
| `nil p` or absent field | Omit the field |

Every listed lookup exists for an occupied slot. Every rebuilt field equals the original one by the lemma. Conversely every slot came from an actual row; reconstruction introduces no new occurrence or joined row. This proves equality of the two **sets of instances**. In particular, a key-only row and a row whose only nonkeys are `nil` reconstruct directly from their named slots. A present `null` output stays present in all of its input occurrences. [Rebuild and `CarryOnly` checks](../../experiments/key_shapes/slot_rebuild_walk.py)

**Claim 1.** If two rows have the same slot, they have the same schema, field names and key values. The table gives both the same value at every other carried field. Thus the instances compare equal. C2 gives the stronger statement that the line contains at most one occurrence at that slot. Without C2, an enabled input-only row can be submitted repeatedly with the same data. Claims 1–2 concern concrete recorded rows (C1) with common external supply (C3). Their data invariant needs only one value per relevant produced home. The stronger no-second-production premise in the brief implies this. C2 is unnecessary for set reconstruction.

In particular, after the input-only `M(in id,in r,in p)` has occurred, proposing an unequal input `p` at its occupied slot fails the sender guard. Every possible witness for that input would have to carry the original value at the same projected home. For an external input the same argument ends at the common seed. Proposing the original value can still pass the guard, in which case C2 suppresses the repeat. [Both input-only controls](../../experiments/key_shapes/slot_rebuild_walk.py)

**Boundary of “equals”.** The Python history module does not normalize input spellings inside `_agrees`. Two different strings such as `"1.0"` and `"1.00"` do not witness each other there. If the source is one of them, an unchanged raw string can be passed down a chain, but an unequal raw spelling cannot be supplied as a witnessed input at the same home. The typed ingress defined for Decimal and DateTime normalizes accepted spellings before they enter history. In the checks both Decimal strings became `"1"`; `2026-11-25T10:30:00+01:00` and `2026-11-25T09:30:00Z` became the same UTC timestamp with six fractional digits. The theorem needs consistent equality throughout and introduces no additional normalization step on append or rebuild. [Draft §§6.1, 6.8](../agent-protocol-language-spec-v0.4-draft.md) · [Typed normalization](../../packages/flint-wire/src/flint/wire/schema.py)

The stronger claim of recovering even the canonical JSON of an arbitrary supplied input **fails**. This one-schema charter is enough.

```text
protocol JsonRead {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key @external; p: JSON @external; }
  messages { a -> b.Read { in id; in p; } }
}
```

With seed `{id:"I",p:true}`, two separate one-step runs send `Read("I",true)` and `Read("I",1)`. Both inputs validate for `JSON`. Typed normalization preserves the Boolean and the integer. Python considers them equal, so both sends pass, both inserts succeed, and the common seed, empty `V` and single slot are identical in the two runs. Their canonical JSON encodings differ. The same example works inside a nested JSON object. Thus reconstruction and claim 6 are exact for the predicates in the brief. If the transaction interface always copies its inputs from the seed or `V`, it selects that exact representative for its own future sends. Reconstructing arbitrary past wire representations would require a stronger equality/representation invariant or retaining the original representation. Raw whitespace, field order and envelope bytes are not modeled by `Instance` either. [Runnable charter, `null`, normalization and canonical-byte checks](../../experiments/key_shapes/slot_value_checks.py)

**Why the structural assumption matters.** In `LostHome`, `Mint(in id,out r,out q)` and `Use(in id,in q,out p)` violate 0013 because `Use` lacks the `r` of `q`'s home. From external `id=I`, send `Mint(I,r0,A)`, `Mint(I,r1,B)`, then choose either `Use(I,A,P)` or `Use(I,B,P)`. Each three-step prefix passes both endpoint inserts and has no double. Both prefixes have the same seed, exactly the same produced-value entries, and the same `Use` slot, yet their `Use` rows differ under ordinary string equality. The required projection to `H(q)` is undefined on that slot. The original protocol's *second* `Use` on one line would double `p`. To exhibit two unequal rows at one slot on a single **double-free** line, remove `out p` from `Use` and send both input-only versions. Both sends pass `is_enabled`; `insert` refuses the latter against the earlier `Use`. Literal guard-only S still admits it. The two separate three-step prefixes already separate the states even if successful insertions are required. [Both runnable LostHome controls](../../experiments/key_shapes/slot_rebuild_walk.py)

## 3. Which results are functions of the rebuilt set?

**Holds for all the requested results, including the exact `blockers` list.** Project the rebuilt rows to each role by the fixed sender and receiver of their schemas, and supply the distinguished common seed. This yields the same incident instances and initial knowledge as the original role history, up to ordering.

- **Guard.** For a fixed row and candidate, `_agrees` depends only on present names, adornments and value comparisons. `known_for` is existential over `_carried`. `blockers` makes one such test per guard **in schema declaration order**; the order in which witnesses are found is immaterial. Thus wrong supplied inputs, `nil` guards and minted-key probes give exactly the original ordered reasons, and `is_enabled` gives the same Boolean. There is no longer the blocker-list loss of the earlier bindings-only approximation. For this extensionality the candidate can even be one of the partial candidates accepted by the history API. C1 is used to reconstruct the *recorded* instances.
- **Insertion.** Fix one endpoint view. Candidate shape validation is independent of its contents. `insert` accepts an identical previously held row idempotently. Otherwise it groups ordinary rows by message name and treats the nonempty seed as its own relation. For each relation let `U` be its carried columns shared with the candidate and `J` the keys in `U`. The candidate is refused by that relation iff some row matches it on `J` and no row matches it on `U`. C1 makes every ordinary row of a given schema have the same columns, so using the first row to determine `U` does not introduce an order dependence. Both existential tests and the disjunction of refusals over relations are set predicates. This gives the same success or refusal independently at sender and receiver. Algorithm 1 needs no premise that the tested candidate is enabled. [LoST §III-E, Algorithm 1](lost_paper.md) · [Python `insert`](../../packages/flint-wire/src/flint/wire/history.py)
- **Completion.** `is_complete` ranges over required public nonkeys and tests for a carried value under the enactment's matching home keys, including the seed on the home keys it carries. `_tasks` establishes an entry binding from one actually carried row containing all entry keys. It assigns compatible rows sharing an entry key to that task, deduplicates their begun bindings, and closes those bindings under compatible unions in `_joins`. The resulting set of whole-key enactments and the begun bindings with no whole extension are both order-independent. `is_done` tests a nonempty set of whole enactments, completeness of each, and an extension for every begun binding. Its vector-wide call also requires at least one task. Key-only rows still count. This argument applies to chains, the Cartesian product of unbridged siblings when both kinds are present, and irregular keys. It does not assume that all past rows belong to one task. [Record 0022](../decisions/0022-a-whole-key-is-joined-inside-a-task.md) · [Python history rules](../../packages/flint-wire/src/flint/wire/history.py)
- **Duplicate.** The candidate is already on the line iff its named slot is occupied and it equals the row rebuilt at that slot. The sender has any prior instance of its own schema. Membership uses `Instance` equality, not simply occupancy or equality of key fields. Presence of an arbitrary independently supplied output at an occupied slot may require a payload comparison. C2 specifies the consequence of this predicate, not its truth.

**Order remains observable elsewhere.** `insert` returns a `History` with an ordered tuple. On failure it names the *first* offending relation. In `ReportOrder`, send `P(I,p0)` and `Q(I,q0)` from `a` to `b`, in either order. The same `Both(I,p1,q1)` from `c` is enabled and passes sender insertion. The receiver refuses in both histories, naming `P` in one and `Q` in the other. With both earlier payload values the receiver accepts. Likewise, `RoundOrder` starts `r0,r1` in either order under a supplied task. Its `unextended` list reflects that order before the leaves are sent, and its `enactments` list can reflect it after both leaves are sent. The sets and all completion Booleans agree. The claim does not recover ordered run witnesses, first-observation list order or byte-preserving audit data. [Charters and both orders](../../experiments/key_shapes/slot_order_checks.py)

The set predicates themselves require neither key integrity nor double-freedom when complete rows are actually supplied. Those hypotheses, C1 for recorded rows, and C3 justify running the predicates on **σ** by §2. C5 is unnecessary.

## 4. Exact second-production test, including irregular mints

**Holds.** Let `t` be enabled after the double-free prefix. If `t` has an output, it cannot be an exact repeat. Its own earlier instance would be held by its sender, carry that output and agree with `t` on every tested column. `known_for` would block the output. Thus for the candidates in the question any earlier matching production is a *distinct* instance.

For each nonkey `out p`, `V(p,κ(t)|H(p))` exists iff some earlier instance produced `p` at that home, by the definition of `V`. An externally supplied parameter cannot be an output. The value proposed now, including `null`, does not affect this test. For each minted key `k`, look for an earlier occupied slot `(n,λ)` such that `n` adorns `k` **out** and `λ` agrees with `κ(t)` on every member of `K(n) ∩ K(m)`. The intersection includes `k`. Such a slot gives an earlier instance by §2 and satisfies precisely the definition of doubling `k`. Conversely the earlier instance in any double gives that slot. Compare the shared keys against the **same earlier slot**. Run this test for each minted name if one send mints several.

Keys need no home or tree hypothesis. In `Project`, the earlier `Pair(I,s0,r0)` disagrees with the proposed `Pair(I,s1,r0)` on `s`. The short `Relay(I,r0)` matches but does not mint `r`. The answer is no double. In the second history of `SameBindings`, the short slot instead belongs to `Short(in id,out r)`. The same enabled `Pair` now doubles `r`. The role/key observations agree between the histories; σ distinguishes them by schema. Both endpoint inserts can accept in either case. The result is about the proposed **concrete** send, not a search's alternative choice of minted value. [Both charters and runs](../../experiments/key_shapes/binding_mint_checks.py) · [Slot comparison](../../experiments/key_shapes/slot_rebuild_walk.py)

For an arbitrary possibly disabled candidate, exclude its identical prior occurrence before looking for a *distinct* earlier producer. Dropping “enabled” without this qualification would flag an exact reoffering of a sole output producer. C1 gives the concrete values of joint mints. C2 and C5 are unnecessary for the test. Global safety is unnecessary. Common grounding and 0013 enter through the state invariant and the nonkey home definition, not as additional conditions on mint scopes.

## 5. The state transition

**Holds with the C2 admission condition.** For a novel legal append, keep the seed, add `(m,κ(t))` to the occupied slots and, for each nonkey `out p`, install `t[p]` at `V(p,κ(t)|H(p))`. These are new addresses because the send has no second production; for a producer `H(p)=K(m)`. Every ordinary input's home value is already installed by the origin lemma and each external input comes from the seed. The new slot records *where* these inputs were carried and who thereby observed them, even on an input-only send that creates no value entry. A `nil` contributes no payload or value entry. This is exactly the definition of σ on the extended line.

Both endpoint inserts also succeed for such an append. Apply the home-value invariant through the enabled, non-doubling send. An earlier row that agrees with the new row on their shared keys agrees on their shared nonkeys as well: both carry each produced parameter's home, and external values come from one assignment. That same earlier row satisfies the all-shared-columns test in its relation. The argument applies to the seed separately. No additional insertion-success assumption is needed. [One-line insertion proof](one_line_safety_proofs.md#1-mutual-visibility-suffices-directly-in-s)

An input-only `Echo(I)` remains guard-enabled after its first occurrence and cannot make a second production. C2 nevertheless suppresses its second append. The displayed update would be an identity on σ in that case. If C5 is imposed as a task admission rule, it too must be satisfied; the update itself is independent of the number of entry bindings. Thus equal σ states give identical admissible sends and successor σ states for this double-free semantics, with the same external task policy. This is a representation theorem, not a change to ordinary S's admission rule on unsafe protocols. [Echo control](../../experiments/key_shapes/slot_order_checks.py)

## 6. Completing a transaction whose nonkey inputs were omitted

**Holds for history equality.** Fix the schema, all its concrete keys (minted ones included), and its nonkey outputs. In any enabled completion, each nonkey input `p` must have an agreeing witness at the sender. For an external its value is forced by C3. Otherwise the witness and candidate carry `H(p)` by 0013, `_agrees` compares them there, and the origin lemma forces the value `V(p,κ|H(p))`. This holds separately for each input even if each has a different witness and several different carrying tuples can teach the same input. All agreeing witnesses for a given `p` have the same binding of its home. A missing value-map entry therefore rules out a completion. A present entry whose value is `null` is an ordinary successful lookup.

Fill all inputs using those entries, then run `is_enabled` on the **sender's** rebuilt view. This is both necessary and sufficient for existence. A global lookup can succeed when the sender has no compatible witness, when a key is unknown, or when an `out` or `nil` is already known. Having the forced value proves none of these guards. The verdict “enabled” is also separate from C2 suppression and the second-production test. One can implement a literally single-valued constructor by copying the chosen representatives, while arbitrary raw callers can supply Python-equal representations as in `JsonRead`. This uses C1 for the completed candidate and recorded rows, C3 and the coherent prefix. Neither C2 nor C5 is needed.

## 7. A home binding does not record how a role learned it

**Holds if “seen a binding” means a role has seen that value at that home.** To distinguish this from a role index that *also* records the full schema and carrying tuple, consider the two-schema `Shorter`:

```text
protocol Shorter {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { id: String @key @external; r: String @key; p: String; }
  messages {
    a -> b.Make { in id; out p; }
    b -> c.Tag  { in id; in p; out r; }
  }
}
```

After `Make(I,P)`, `b` can send `Tag(I,P,r0)` before *any* ordinary row at that round exists. Its shorter `Make` row teaches `p`. After `Tag`, `c` has seen `p=P` at home `I`. In `c`'s view, `known_for` for `p` on `Tag(I,P,r0)` is true and on `Tag(I,P,r1)` is false. Here `c` is queried as a role, not as the sender of `Tag`. The difference is solely the tuple of its carrying row. Two schemas are the minimum for the specific phenomenon of a produced fact being carried at a strictly larger key set: there must be both a home producer and a larger carrier. [Runnable short witness](../../experiments/key_shapes/slot_locality_checks.py)

For a **fixed candidate at its actual sender**, the failure is stronger than merely forgetting which round keys were seen. In `RoundCarrier` retain `Make` and `Tag`; add `b→c.Plain(in id,out r)` and `c→a.Use(in id,in r,in p)`. Compare these double-free one-task histories:

| History | Sends after `Make(I,P)` | `c` considering the same new `Use(I,r0,P)` |
|---|---|---|
| Left | `Tag(I,P,r0)`, `Plain(I,r1)` | Enabled; both endpoint inserts succeed |
| Right | `Plain(I,r0)`, `Tag(I,P,r1)` | Only `p` is missing |

The values and home-level role knowledge are equal. Even the **entire set of full key tuples seen by each role** is equal. The `Plain(r0)` row on the right carries the right round without `p`; its `Tag(r1)` row carries `p` in the wrong round. Those rows cannot be spliced into one witness. In the three-schema `RoundMask` variant, `c→b.Plain(in id,out r,nil p)` is itself the candidate. The same interchanged histories yield blockers `[r,p]` versus `[r]` on `Plain(r0)`; the second query is also a repeat. `RoundCarrier` separates the Boolean for an unoccupied slot in both histories. The schema names attached to the two rounds in σ distinguish these cases. [Both charters, histories and blocker lists](../../experiments/key_shapes/slot_locality_checks.py)

`StopAbove` illustrates both directions in the supplied charter. The two `Round` rows at `r0` and `r1` both reconstruct `ask` from `V(ask,{id:I})`; their `bid` values come from their respective full tuples. Those remain different *carrying* tuples. The row at `r0` cannot teach `ask` to `Round(r1)`, but `b` also holds the original `Open(I,ask)` and that row can. After `Stop(I,stop)`, the task-level row witnesses `nil stop`'s blocker for `a`'s `Counter` at either established round. `Counter` itself carries no `stop` field to reconstruct. Thus nothing about `ask`, `stop` or either guard is lost. [StopAbove charter](../../experiments/key_shapes/fork_order_checks.py) · [Two-round walk](../../experiments/key_shapes/slot_rebuild_walk.py)

Claims 3–6 need no additional history metadata beyond the fixed protocol and σ for the stated observations. C1 and C3 and one home value on each reached prefix give this conclusion. The witnesses in this section obey C2 and C5; neither convention recovers the missing association in a home-only state.

## 8. What transfers from the strict-key answer

The old summary B indexed a carried nonkey by the **full tuple of the row that carried it**. The old guard for ordinary nonkeys then looked up exactly the candidate tuple. The new `V` indexes only productions by home, and the new guard has the occupied schemas and carrying tuples. Keeping these meanings distinct gives the following results. [Earlier nine claims](one_line_bindings_proofs.md)

| Earlier claim | Under ordinary key integrity |
|---|---|
| 1. One value at each address | Yes. The origin lemma proves the stronger uniqueness at the projected home. |
| 2. B's Boolean guard | The exact-candidate-tuple test fails, as `Shorter.Tag` shows. Scanning **compatible** role-local carriers for each required name gives Boolean equivalence on a coherent prefix by Lookup II. With σ, testing joint row agreement gives the complete blocker list too, including on wrong supplied inputs. |
| 3. Fold | Yes for σ by §5. Keeping the old literal B would require marking wider carrying addresses for nonexternal **inputs** as well as for externals. A new carry of `p` does not create another home value. |
| 4. Detect a double | Yes with `V` for nonkey outputs and **actual mint slots** for key outputs. The all-carrier-tuple substitute remains inexact in general. |
| 5. Complete and done | Yes, including partial bindings, joins and key-only rows. The whole task can depend on several mutually incompatible round tuples. |
| 6. Repeats and occupancy | Yes. Rebuild with projected homes. The prior lower bound from independent input-only `Echo` slots still applies. σ reconstructs who saw which schema and tuple as well as the row's payload. |
| 7. Locality of a send | Yes for compatible incident slots, the common seed and the projected home values described below. No for the old assertion that every ordinary nonkey witness or lookup is at exactly the candidate tuple. |
| 8. Fork replay and union | The automatic strict-key certificate fails as a general consequence of 0013. A separately passing certificate still has its original sufficient theorem with its rooted-model and safety hypotheses. Key-only protocols remain a special case where the nonkey restriction is vacuous. |
| 9. Opaque nonkey payloads | Yes for a transaction filled from the store, Boolean guards, completion, and doubles on novel sends. Exact repeats of arbitrary submitted data and general `insert` comparisons still use equality. Raw wire fidelity has the additional qualification in §2. |

**Precisely local reads.** For the candidate schema `m` and tuple `κ`, take a slot of a schema `n` incident to the sender. First check whether its tuple `λ` agrees with `κ` on every shared key. If it does not, the row cannot witness *any* guard. If it does, consider every shared nonkey input `q` of `m` that `n` carries. When produced, `H(q) ⊆ K(n) ∩ K(m)` by 0013. Thus `λ|H(q) = κ|H(q)`, and the input comparison may use the single value `V(q,κ|H(q))`. For an external use its seed value. The seed as a potential witness is itself tested on its *actual* columns and shared keys. A compatible ordinary slot passing these comparisons witnesses precisely the names it carries. No unshared payload of that slot need be read. With inputs filled from the store, these common input values already agree, but the role must still hold a compatible carrier for each positively required name. This proves locality for exact blockers, not just for successful sends. [Lookup I and II](history_lookups_proofs.md)

The same bound on reads works for a candidate's `insert` success at an endpoint. Use that endpoint's compatible slots, grouped by schema; an all-shared-columns match necessarily matches the shared keys. Check the seed separately. A second production of a key can involve an earlier **nonincident** producer, so the mint query ranges over *global* compatible mint slots. The nonkey double lookup and the update of each produced nonkey are at the candidate's full tuple, since its producer home is `K(m)`. A duplicate reads its named slot and the home values of its carried fields. All home addresses needed for the candidate are restrictions of `κ`, hence compatible with it. The observer's complete carrying tuple remains necessary when locating evidence for a shorter-home fact. For chains the possible witness slots are matching ancestors, self and descendants. For separate sibling kinds, opposite-kind slots can agree on the task key and relay a task-home payload as well. A different round of the *same* kind with a different value cannot agree on that shared round key. Global task completion and ordered history reporting are different queries.

**Why this does not certify stale forks.** In a rooted `StopAbove` run, send `Open`, fork at `Round(r0)`, then send `Stop` on the root. On the child, `a`'s `Counter(r0)` is enabled. On the cumulative immediately delivered history it is blocked on `stop`. The old cheap certificate returns the offending triple `(Counter,stop,Stop)`. 0013 admits the deeper `nil stop`, whose home is only `id`. Rebuilding each fork's own slots perfectly preserves exactly what each fork has seen, including that divergence. The existing `ForkConflict` run also passes key integrity and is `safe, live` in L, yet its two union directions can be refused. Thus neither immediate replay nor successful union for all rooted protocols follows from relaxing SK. The prior sufficient theorem still applies on its separately certified inputs. [StopAbove fork replay](../../experiments/key_shapes/slot_locality_checks.py) · [ForkConflict charter and failed unions](../../experiments/key_shapes/fork_union_witness.py) · [First-divergence theorem](forked_line_proofs.md#the-first-divergence-theorem-for-immediate-replay)

## Executable checks

I ran the Python history functions in Flint at `0e5660f7`. The supplied `StopAbove` required no syntax correction. The direct reference kept the original sequence of instances. The experimental store retained only the seed, `V`, and the named slots and materialized the latter in reverse slot-sort order. Every visited state compared rebuilt rows, `tasks`, complete and done, enactments and unextended bindings. Each candidate checked exact blockers for every role, insert success at both endpoints, repeat identity, and actual earlier outputs versus the slot-based double test. For each transaction the check also enumerated proposed input completions and compared the enabled ones with the single store-built candidate. States counted below are distinct row sets within each fixed palette. This is an independent check of the claim supported by the 3,010 Spall lines reported in the brief; the counts have different units.

| Protocol | One inner-key value | Two values of each inner key |
|---|---:|---:|
| `StopAbove` | 7 | 19 |
| `LearnedBelow` | 9 | 25 |
| `CarryOnly` (shorter home, external, present null, key-only and only-`nil` nonkeys) | 43 | 659 |
| `ThreeLevels` | 8 | 962 |
| `SiblingKeys` | 5 | 17 |
| `Project` | 3 | 49 |
| `SameBindings` | 7 | 289 |
| `Refund` | 11 | Flat |

All 15 walks finished within their 1,000-state limit and the script's 55-second alarm. Across **2,113 reached-state occurrences** and **6,433 non-doubling edges**, all **43,152 transaction comparisons**, **159,637 role/candidate blocker comparisons** and **93,048 endpoint insertion comparisons** matched. The latter include 17,165 refused probes. The ordinary-payload palettes and the separately varied probe values are specified in the script. The representation/equality examples and the order-sensitive controls were executed separately. The table is finite experimental evidence; the all-shapes and unbounded-line statements are the hand proofs above. Nothing is machine-checked. [Exhaustive walk](../../experiments/key_shapes/slot_rebuild_walk.py) · [Order checks](../../experiments/key_shapes/slot_order_checks.py) · [Equality checks](../../experiments/key_shapes/slot_value_checks.py) · [Carrier and fork checks](../../experiments/key_shapes/slot_locality_checks.py)

```sh
_venv/bin/python -B experiments/key_shapes/slot_rebuild_walk.py
_venv/bin/python -B experiments/key_shapes/slot_order_checks.py
_venv/bin/python -B experiments/key_shapes/slot_value_checks.py
_venv/bin/python -B experiments/key_shapes/slot_locality_checks.py
_venv/bin/python -B experiments/key_shapes/fork_union_witness.py
```

The directed order checks use at most four sends per line and a ten-second alarm. The value checks use at most two stored rows and a 15-second alarm. The locality checks use at most four sends and a 12-second alarm. The existing fork-union control has its own 20-second alarm. These checks add no production behavior.
