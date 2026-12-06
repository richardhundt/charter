# A record mints an entry key once

Formal proofs and counterexamples for rule OUT-11, answering [mint-once-proof-question.md](mint-once-proof-question.md). **E** is the engine without OUT-11; **E′** adds OUT-11 immediately after OUT-10. All other rules, including the template and completion rules, are identical. Finite executable checks and their scope appear at the end.

| Question | Verdict |
|---|---|
| 1. Safety | Holds. E′ preserves safety and SAF-1. The implication is strict. `ExclusiveMint` is safe only in E′. |
| 2. Templates | Holds for normalized input keys. Every accepted transaction has exactly one matching template with the same reads. Conflicts can still be invisible to templates. |
| 3. Protocols without a round mint | Holds. The entire reachable outcome relation is identical. With a round mint, the two proposed observations are necessary but insufficient to identify OUT-11. |
| 4. Completion | Accepted fills and unrestricted transactions have identical reachability in E′. The old L transfers survive on their old hypotheses for protocols without a round mint. With one, even the stronger receipt restriction fails. A short carrier of the chosen entry value gives a declaration-level sufficient condition covering `ChosenRound`. |
| 5. Choosing one round | `ChosenRound` admits at most one pick and completes after the displayed close. The claimed impossibility without a round mint needs a qualification. It holds for an attainable pick over an infinite round domain, or for choosing immediately between two individually acceptable fills. The literal finite-domain claim fails. |

## Assumptions and terminology

All records start at a legal seed and grow only by appending an accepted slot (ENG-2). Each role sees the seed and every slot it sent or received. Keys have no `nil` adornment. External names are input-only. Values have declared types and are compared at their normalized values for the same parameter name. MSG-8 gives each produced nonkey a home, exactly the key set of **each** producer, and requires every carrier of that nonkey to carry its home. A nonkey read in a slot is reconstructed at that home. A read can be witnessed by a relay.

An entry key is external or is minted by some schema with no input keys. A *round mint* is any schema minting an entry key while carrying a nonentry key. A record holds a key if its seed or a slot contains that name. These are statements about declarations and occurrences. A schema can make a key an entry key without ever being sent.

A double means two distinct productions of the same nonkey at the same home binding, or two actual mints of the same key agreeing on **all** shared key coordinates, including the minted one. Safety quantifies over proposed transactions at reached records. Completion means every reached record has a finite accepted extension to DON-1, including the extension of length zero. A task needs a single row with the whole entry tuple. Its whole bindings may subsequently be formed by compatible unions of its row bindings. Each begun binding must extend to a whole one and each required nonkey must be bound in each whole binding.

S is the earlier synchronized model with concrete instance values, no repeated identical send and a common legal seed (C1–C3). L has separate sends and arbitrarily ordered subsequent receipts. Both retain their original guards and collision definitions. Neither has OUT-11.

## 1. Safety and the exact change in outcome

**(a)–(c) Hold.** At a common record let `held` be the set of held key names, and let `M` be the entry key names the proposed schema mints. The complete difference between the engines is this single case:

> If E returns `accepted` and `held ∩ M` is nonempty, E′ returns `refused` with one `already minted` reason per member of the intersection. Otherwise the two outcomes are identical.

The form check, OUT-7, OUT-5, OUT-8 and OUT-10 precede the new test and inspect identical data in identical order. This proves the statement even when several keys are minted together. Induction on the number of E′ appends now embeds each reached E′ record, with its seed, slot order and reconstructed rows, into E. In particular the two engines report exactly the same conflicts at that record. Quantifying over the smaller set of records gives E-safe implies E′-safe. Mutual visibility of every pair of producers of each output (condition V) gives E-safety by SAF-1, hence E′-safety. Safety here does not restrict the caller to offered templates.

**(d) Holds with the original scope of the conflict theorem.** A duplicate slot with the same message and complete keys either repeats the identical outputs (OUT-5) or shares a produced nonkey and would collide (OUT-10). Two producers at one nonkey home have identical key sets by MSG-8 and collide. Two mints agreeing on their shared keys collide by the mint clause of OUT-10. In all three cases an even earlier return also precludes appending. OUT-7 fixes the first value of each entry key. Each nonkey input of an accepted slot had an agreeing witness at OUT-8, so its lookup, including a present null, had a source at acceptance. ENG-2 preserves the seed and the source, and producer uniqueness prevents replacement. Thus no reached record contains a double and no reconstructed row changes.

After form, entry consistency, duplicate and local guard checks have passed, the proposed extension contains a double **if and only if** the outcome is conflict. All old pairs are double-free, and OUT-10 checks precisely the pairs involving the proposed slot. Earlier outcomes can preempt this test. A double-free proposal that passes the first four tests can now still receive OUT-11. In particular, the old converse from S to accepted records requires an additional condition for E′: throughout the entry-consistent, double-free S run, no step may mint an already-held entry name. With that condition the old reconstruction of each concrete input from its unique source applies at each step and all seven outcome branches give the required append. Every E′ run satisfies the condition.

**First-occurrence lemma.** The earliest slot carrying a nonexternal key must mint it. If it had read the key, OUT-8 would have required a sender-visible earlier row carrying an agreeing value of that key. Neither the seed nor an earlier slot could supply that witness. This proof covers round mints. Thus every held nonexternal entry name has an actual first mint, even when the row from which its present value is read is a relay. In E′ its mint is unique by OUT-11. E only guarantees that later mints agree on the entry value and do not collide on all shared coordinates.

**(e) Yes, strictly.** In `ExclusiveMint`, initially all roles see external `t=T`. Its full charter is in the appendix. E accepts `Left(T,0,K), Right(T,1,K), X(T,K,P)`. The mints disagree on `r`, so the second is locally enabled and does not collide with the first. The receivers of the two mints are respectively `b,c`. Now `Y(T,K,P)` from `c` conflicts with X on `p`.

In E′ at most one of Root, Left and Right can mint `k`. The sole mint can teach at most one of `b,c` the key. Neither can teach the other through X or Y, whose receiver is `a`. The unselected role has no first occasion to learn it. Thus the two producers of `p` cannot both act. Every remaining potential collision is on a key whose rival producers have the same sender. The earlier compatible slot would make that output locally known before OUT-10: shared keys agree, and shared reads agree at their MSG-8 homes. This excludes every conflict. The two engines still agree on every common record. It is the prefix containing *both* mints that E′ removes. [Charters and check](../../experiments/mint_once_safety.py)

## 2. One template per accepted transaction

**Holds.** Fix an accepted transaction of schema `m`, and write K for its normalized input keys and B for its complete keys, including mints. The record and the acceptance are valid in E by §1. TPL-3 is unchanged. Here is the part of the previous template proof that matters.

1. OUT-8 passed. An agreeing sender row carrying any minted key would make that output known. Hence every agreeing sender row omits every minted key. Each input key has an agreeing witness, so its value occurs among the choices allowed in K.
2. Each nonexternal nonkey read has an agreeing witness carrying its entire home by MSG-8. The home lies in B and the witness carries no minted coordinate. The home therefore lies in K. Lookup with K gives the same value as lookup with B. An external read uses the seed in both.
3. Erasing supplied nonkey outputs from the candidate affects no agreement test. Erasing minted keys loses no formerly agreeing row by step 1. Conversely a row agreeing with the symbolic candidate cannot carry a missing minted coordinate, since agreement requires a candidate value for each such shared key. Restoring the coordinates preserves its agreement. The symbolic and concrete guards thus have the same witnesses.
4. TPL-3's remaining restriction excludes a mint of a held entry key. Every E′ acceptance passed exactly that check. For the specified sender and schema, TPL-3 lists the distinct input tuples once each. The tuple K occurs once, with exactly the nonkey reads of the outcome.

No step requires an E-only append. Normalization matters, for example when two DateTime strings denote the same key. The theorem is about accepted edges. In `RivalRoot`, after `X(K)`, `Y(K)` conflicts despite the absence of a Y template. `Y(J)` instead fails OUT-7. Templates with no accepted filling are also still possible. [Priority checks](../../experiments/mint_once_record_checks.py)

## 3. Exactly when the new refusal occurs

**Without a round mint, the claim holds.** Suppose a proposal reached OUT-11 with a held entry key `k` among its outputs. It is nonexternal. Its earliest carrier was a mint by §1. With no round mint, that earlier mint and the proposal carry only entry keys. OUT-7 ensures agreement on all shared coordinates. They therefore collide on `k`, contrary to having passed OUT-10. All outcomes coincide at common reached records. Starting from each common seed, induction in **both** directions gives identical reachable records, edges and outcomes. Results of [safe_and_completes_proofs.md](safe_and_completes_proofs.md) consequently transfer with their original qualifications, restricted to this class of protocols.

**With a round mint, the two observations in the question are necessary.** For an OUT-11 reason on `k`, the first mint and the proposal must disagree on a *shared nonentry* coordinate. On their shared entries they agree by OUT-7, and otherwise OUT-10 would have already detected the earlier mint. Moreover no agreeing row seen by the sender carries `k`, including any row that merely relayed it, since OUT-8 passed. In particular, a proposal actually refused by OUT-11 is itself a round mint.

**The exact test also needs the other outputs and guards.** The transaction is well-formed, entry-consistent and novel. Its sender has an agreeing witness for every input and none for any output or `nil`. For **every** proposed output there is no prior producer sharing that output and matching on all shared keys. Finally at least one minted entry name is held. These conditions are jointly necessary and sufficient by outcome order. At an E′ prefix the prior mint of each held entry name is unique. At an E-only prefix any test for collision must account for every prior mint.

`EarlierCollision` shows why the two observations alone fail even after OUT-8 has passed. Send `Other(T,1), Left(T,0,K)`; propose `Right(T,1,K)`. Its first `k` mint differs on `r`, and the sender of Right has no agreeing row carrying `k`. Nevertheless Other is an earlier compatible producer of the *other* proposed output, `r`. Both engines return conflict on `r`. [Charter and run](../../experiments/mint_once_safety.py)

In `ChosenRound`, take two opened rounds, then `Pick(I,2,P)`. A proposal `Pick(I,1,P)` now reaches OUT-11. The earlier pick disagrees on `r`. After `Close(I,P,R)` the same proposal reaches OUT-8 because its sender has seen Close's `{id,pick}` row. Replaying the original pick at `r=2` is instead a duplicate. A different entry value fails OUT-7 and a round never learned can fail its input guard. No second pick is accepted by OUT-11 and its predecessors. No pick conflicts because V holds throughout this protocol. [Both sides of Close](../../experiments/mint_once_completion.py)

**One wording correction to §9.** The note following OUT-11 says OUT-11 refuses the same message in each other round. What holds without qualification is that no such message can be **accepted** again. The note’s outcome table also lists only knowing the minted key under OUT-8. After the displayed Pick, before Close, propose the same `P` at a fresh, unopened round 3. The transaction is well-formed, consistent, distinct, locally lacks an agreeing `pick` witness and has no collision. Its sole reason is nevertheless `unknown r` at OUT-8. For an exhaustive table the OUT-8 row must cover **any** local guard failure, with all its reasons; malformed inputs belong to the preceding form check. The normative OUT-2 ordering already gives the right outcome. [Directed check](../../experiments/mint_once_record_checks.py)

## 4. Completion

**(a) Holds.** From every legal seed the unrestricted and template-fill policies in E′ have exactly the same accepted edges. Every accepted transaction is represented by §2, and choosing its output values in that template reproduces its accepted slot. Conversely every accepted fill passes the ordinary decision procedure. Induct on a path in either direction. DON-1 reads the same record on both paths. This proves equality of the two “from every reached record” properties, even if some template fillings are refused. It makes no assumption about fairness or which of the offered messages a runtime will send.

**(b) Holds on the old hypotheses.** Without a round mint the graphs are identical by §3. DON-1 agrees pointwise with the synchronized histories' task and compatible-join tests. The S equivalence quantifies over entry-consistent, double-free prefixes and extensions for the same seed. The earlier L transfers assume L-safety and a completing continuation confined to the appropriate entry values, or a proved projection that supplies such a continuation. Unrestricted assistance from a different task cannot in general be projected away when schemas carry only some entry coordinates. OUT-11 introduces no further hypothesis on this class.

**(c) The no-forbidden-receipt condition fails with a round mint.** In `HeldEntryStamp` every schema is sent by `a` to `b`. A sender receives nothing, and the only receiver sends nothing. The stronger receipt condition therefore holds. Both entry domains are singletons, so task confinement holds too.

In L, the sole sender remembers each of its sends independently of their delivery. If Both opened, its short `{t,k}` row joins with every started round. Start a round if none exists. Otherwise send Seed if needed, start a round if needed, and stamp each unstamped round with the sole value K. An earlier stamp in a different round disagrees on `r`; it neither blocks the new stamp nor double-produces `k` under L's shared-key rule. A stamp requires a preceding Start in this branch. The sole sender cannot double-produce at a compatible tuple because it sees its earlier send. All values are keys, and these consistent carries insert at the receiver in any order. Deliver the pending instances if necessary. In each case every begun binding extends to a whole one. This proves L-safety and semantic L-liveness from **every** prefix. The same repair proves E-completion.

E′ accepts `Seed(T), Start(T,0), Start(T,1), Stamp(T,0,K)`. The first round is whole, but the second cannot join its `r=1` to any row carrying `k`. Another Stamp cannot mint `k` and Both cannot supply a short row after Seed. No continuation can repair the record. The closed L graph and both E graphs are reported below.

The first earlier condition (all keys are entries) excludes a round mint by definition. The third also has no instance here: on the stated one-root chain or unbridged sibling shapes, every below-root mint extends its declared parent, while the root is supplied or minted at opening. More generally a round mint of entry `k` must have a key input, since otherwise **every** key it carries would be an entry. The nonexternal entry `k` also has a declaring minter with *no* key input. These two different sets of mint parents for `k` violate the earlier rooted-shape premise. The third implication is vacuous on this class. Dropping its shape premise and retaining only the `nil` receipt restriction is refuted by the very same example.

**Completion can also change in the opposite direction.** In `SaveOneFinisher`, `t=T` is seeded; `g,p` are required, both homed at `{t}`. E accepts `Start(0), Start(1), Source(G), Left(0,K), Right(1,K), Link(T,K)` with the common `t` implicit. Left and Right teach `g` to `b` and `c` respectively. The sole producers of `p` are FinB and FinC, both guarded by `nil g`. The two agreeing witnesses for `g` persist, so no extension is done.

In E′ at most one of Left and Right ever sends. They are the only ways to teach `g` to a finisher, so when `p` is missing at least one finisher can produce it. From any prefix supply `g` by Source if absent, open a round by Start if none exists, supply `k` by Root if absent, and use Link if its slot is absent. Each of these repair steps has just its displayed guards, and its sender sees the needed keys. Link carries exactly `{t,k}` and extends every started round. If `p` was absent let an untaught finisher supply it. Now every required value is bound in every whole binding. Thus this protocol completes in E′. Taken with `HeldEntryStamp`, completion is monotone in neither direction. [Charter and directed runs](../../experiments/mint_once_reverse_completion.py) · [Both complete finite graphs](../../experiments/mint_once_record_checks.py)

**(d) A sufficient check on the declarations.** Here is one family that includes `ChosenRound` and allows additional schemas. Write `i,k` for two nonexternal entry keys and `r` for one nonentry key. These are exactly the three keys. Every schema carries `i`; every schema has the same two endpoint roles, in either direction. The declarations contain the following repair schemas with exactly the shown parameter lists. Their outputs have inhabited types.

| Available schema | Purpose |
|---|---|
| `Open(out i)` | Establish the first entry coordinate. |
| `Round(in i,out r)` | Establish one round when there is none. |
| `Pick(in i,in r,out k)` | Establish the second entry coordinate from an existing round. |
| A no-key-input schema minting `k`, for example `Whole(out i,out k)` | Make `k` an entry key by declaration. The repair need never send this schema. |
| For each required nonexternal `p`, `Finish_p(in i,in k,out p)` | Supply `p` at home `{i,k}` and carry just those two keys. |
| If there are no required nonexternal parameters, `Echo(in i,in k)` | Supply the same short row. |

Other schemas may have guards and outputs provided the protocol still satisfies MSG-8 and these hypotheses, including the entry classification. Required external values are supplied by the seed.

From any reached record, open `i` if absent. If there is no round, create one. If `k` is absent, pick any existing round. Each needed input of these repairs has an agreeing witness because every slot carries the same `i` and both endpoints have seen it. For the pick, the selected round row itself witnesses the inputs and there is no `k` to disagree. In each step the sole output is globally absent, so there is no known output, earlier colliding producer, occupied slot or held entry mint. If a required nonexternal `p` is missing, send its finish. A row carrying `k` also carries `i`, witnesses both inputs and is visible to the sender. An already present `p` has an actual producer at exactly `{i,k}` by MSG-8 and grounding. Thus the repairs either find or create a short `{i,k}` row. When the list of such parameters is empty, send Echo; a duplicate means its short row already exists.

There is now one witnessed task and at least one round. Every row with a round joins the short row to give a whole binding with that round. Every row without a round extends by any compatible round, since both entry values are fixed. All required values are external or bound at `{i,k}`, common to every whole binding. These are exactly DON-1's three tests. At most `3 + max(1, number of required nonexternal parameters)` appends suffice, independently of the number of rounds already present. This is a sufficient test directly for E′, without any L or safety premise. The example `ChosenRound` uses Close as its single finish.

`LaterMint` shows why enabling a short row alone need not repair a required value. Begin at `u=U`, send `Round(U,1), Round(U,2), Make(U,1,T,P)`. The other Make cannot mint `t` again. Before Z, round 2 is unextended. After `Z(T,Z)`, its short `{t}` binding agrees with the task and joins round 2 to a whole binding, but `p` is homed at `{u,r,t}`, and its only producer is Make. Root cannot act at any stage: every witness for its input `z` carries the same `t` and, if it agrees, already makes Root's output known. More rounds cannot supply `p` at round 2. [Replay](../../experiments/mint_once_completion.py)

## 5. What it means to choose a round

**Uniqueness and done in ChosenRound hold.** Each Pick mints the entry name `pick`; the first such append makes every later successful pick impossible. Whole can also supply that name. Thus the property is *at most* one pick, and the Whole branch can close with zero picks. Every Close carries the same complete key tuple `{id,pick}` by entry consistency. The unique-slot invariant of §1 allows at most one accepted Close. An exact repeat is duplicate. Changing only its result gives a known-output refusal.

The example in the question omits one begun binding. After its five sends the accepted rows give **five** distinct bindings, in order (suppressing the fixed `id=I` and `pick=P` values in the names):

| Slot | Keys carried |
|---|---|
| Open | `{id}` |
| Round 1 | `{id,r=1}` |
| Round 2 | `{id,r=2}` |
| Pick 2 | `{id,r=2,pick}` |
| Close | `{id,pick}` |

Pick does not replace its earlier Round row. The two whole bindings are exactly `{id,r=1,pick}` and `{id,r=2,pick}`. The former comes from Round 1 joined with Close. The latter is already present as Pick 2. Every one of the five begun bindings extends to one of these two. The source of `result` is Close, at home `{id,pick}`, matching both. Hence DON-1 is true; later rounds also join Close. Before Close, round 1 is unextended and `result` is missing. [Actual rows and whole bindings](../../experiments/mint_once_record_checks.py)

**The literal converse fails, even when either of two already-open rounds can win.** In `TwoCandidates`, `id` is the only entry. The round key `r` admits exactly 0 and 1. Its Round produces the round's `quote`. Open two rounds, with distinct quotes. From this *same prefix*, either of the following sequences is legal:

| Next sends | What Pick reads |
|---|---|
| `Veto(1), Ready, Pick(0)` | Round 0's low quote and task-level `go` |
| `Veto(0), Ready, Pick(1)` | Round 1's high quote and task-level `go` |

Proof of the universal at-most-one statement: Pick needs `go` from Ready. Its sender `b` can first learn `id` only by receiving a Veto. The sender of Pick is also the sender of that Veto and permanently sees its vetoed round. The Veto agrees with Pick on that round's keys and immutable quote. It omits `go`; Pick's `nil veto` guard therefore blocks that round permanently. With two legal values, at most one remains, and the message/key tuple can occur only once there. Neither pick was immediately acceptable at the common two-round prefix. This distinction permits two potential winners without a round mint. [Full charter, both traces and closed finite graph](../../experiments/mint_once_selection.py)

**Immediate choice has a stronger impossibility theorem, for any domain size.** Suppose two concrete fills of the same schema reading `r` are both acceptable at the same reached record and differ on `r`. Suppose the schema does not mint an entry key. Accept the first. For the other, all prior witnesses persist and its reads are stable: any nonkey newly produced by the first has `r` in its home. The new row disagrees on `r`, so cannot teach or block a guard or collide. The two slots have different keys and the append introduced no new entry value (it could only have read an entry already held). Hence the second fill is still acceptable. Interchange the two to get the other order. This proves that, even with a finite domain, the act of sending this schema cannot itself consume a choice between two immediately acceptable round values. In `ChosenRound` both pick fills are acceptable just before the first pick and sending it consumes that choice.

**Fresh-round copying theorem.** Consider any protocol with no round mint, any finite accepted prefix containing a successful round-reading message with `r=v`, and any other legal normalized value `w` that does not occur for this *named nonentry key* anywhere in the prefix. There is a reached record containing that message in both rounds. This includes protocols with other keys, more roles, `nil` tests, or preparatory task-level exchanges.

Process the original transactions in order. Immediately after each one carrying `r=v`, issue its copy with just the value of `r` changed to `w`. Leave supplied values of every other name unchanged. The induction invariant is that the original slots are retained, every processed `v` slot has its `w` copy, and their reconstructed rows differ only in that coordinate. To prove the next step:

1. For a nonexternal nonkey whose home contains `r`, every carrier includes `r`. A source at the old round has a copy at the new home binding with the same output. Absence at that address is also preserved, since originally there was no occurrence at `w` and only prescribed copies introduce it. For a nonkey whose home omits `r`, its producer's keys are exactly its home, so an `r`-carrying copy can only relay it. Its source is unchanged. External values are fixed. Thus the read columns of a row and its copy agree even if their original witness was a relay.
2. For an original transaction at `v`, every added `w` row disagrees on the shared key `r`. For its copy at `w`, the earlier `w` copies play exactly the roles of the earlier `v` slots, at the same endpoints; the just-appended original at `v` disagrees. Rows omitting `r` serve both sides unchanged, and rows with a third round value disagree with both. This preserves every positive and negative guard, novelty and every compatible-producer test, even for co-minted keys.
3. For a transaction carrying some third value of `r`, neither side of a pair agrees with it. For one omitting `r`, each added row gives exactly the comparison and collision answers its original already gave, since the only changed coordinate is absent from the candidate schema. A copied slot cannot be an exact duplicate of such a transaction: their schemas have different key sets. The existence tests therefore have the old answers.
4. Type checks pass by choice of `w`. Entry consistency is unchanged, since `r` is nonentry. No copied schema can mint an entry key by hypothesis. At an original step the names and values of all already-held entries are the original ones: copying a carry of an entry introduces no new name. No OUT-11 check is newly triggered.

This proves the induction through the whole prefix, including the two successful copies of the selected message. In particular, with an infinite round domain every finite successful prefix leaves a fresh value. No protocol without a round mint can implement a reachable, uniformly once-only send **indexed by that key**. A finite-domain implementation of the weak property must already have used every legal round value in every successful prefix. The impossibility needs an attainable pick, since a permanently disabled schema trivially has at most one send. The proof uses the specified equality and type rules, with no constraints comparing distinct names. The `MoreCandidates` run copies a successful round in the String version of the finite counterexample. [Fresh-value run](../../experiments/mint_once_selection.py)

## What was checked

The checks compare engine E (without OUT-11) and engine E′ (with OUT-11). The scripts load the reference engines. The L check uses the borrowed history's `is_enabled`, `insert` and `is_done`. Scripts ran serially with internal alarms (10–25 seconds) and state or trace caps. Each graph below closed on its full declared domains unless the row explicitly says directed.

| Check | Result |
|---|---|
| `ExclusiveMint` | E had 8 conflict queries among 217 legal transactions at 31 ordered records. E′ had 0 among 77 at 11. |
| `HeldEntryStamp`, engines | In E, 25/25 unrestricted ordered records can reach done, and 11/19 template-reached records can reach done through templates. In E′ the two graphs coincide and 11/19 can reach done. |
| `HeldEntryStamp`, L | 117 reachable pairs of sent/delivered sets, 98 send edges and 210 receipt edges. Of these states 64 were done and all 117 could reach done. All enabled sends were checked for compatible double productions and all deliveries for successful insertion. |
| `SaveOneFinisher` | In E, 140/144 reachable slot sets can reach done. In E′, 120/120 can reach done. |
| `TwoCandidates` | 58 reachable slot sets and zero with two picks. Each of the two already-open rounds won in one continuation of the same prefix. |
| Directed controls | EarlierCollision and RivalRoot priority in both engines. Both opening branches of ChosenRound, exact repeats, the change in refusal after Close, the five row bindings and two whole bindings, LaterMint before and after Z, and two successful picks after a fresh round was copied in MoreCandidates. |
| Repository tests on E′ | 310 passed in the three suites `tests/verdict/test_section_8_safety.py`, `tests/engine/test_section_9_reading.py`, and `tests/engine/test_engine.py`. |

The finite engine walks marked “slot sets” merge orderings with identical slots. In these reached records entry values are consistent and nonkey sources unique. The views, enabled bits, collision existence, joined bindings and accepted extensions consequently depend only on the set of slots. The ordering of a collision report need not be preserved by this quotient. The L set walk uses a single sender and key-only instances, for which guards, successful insertion, compatible doubles and done have the indicated set semantics. No set quotient is used for the ordered-record totals.

The generally quantified theorems, the unbounded String result, and the declaration-level completion criterion are proved by the arguments above. The scripts do not rerun the 281-protocol comparison. Its equal conflict totals on that sample are consistent with strict safety inclusion elsewhere. These completion statements concern the semantics of §8.3 and do not depend on the reference verifier issuing a positive certificate.

### Reproducing the checks

Put the desired engine's `src` on `PYTHONPATH` and run the experiment scripts with `python -B`. For each engine run `experiments/mint_once_safety.py E`, `experiments/mint_once_record_checks.py E`, and `experiments/mint_once_reverse_completion.py E`, substituting `Eprime` for `E` with the OUT-11 engine. On E′ also run `experiments/mint_once_completion.py` and `experiments/mint_once_selection.py`. The scripts contain their charters and transaction builders. The appendix collects the same declarations for independent replay.

## Appendix. Runnable charters

### ExclusiveMint

```text
protocol ExclusiveMint {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { t: "T" @key @external; k: "K" @key; r: "0" | "1" @key; p: "P"; }
  messages {
    a -> b.Root  { out k; }
    a -> b.Left  { in t; out r; out k; }
    a -> c.Right { in t; out r; out k; }
    b -> a.X     { in t; in k; out p; }
    c -> a.Y     { in t; in k; out p; }
  }
}
```

### EarlierCollision

```text
protocol EarlierCollision {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { t: "T" @key @external; k: "K" @key; r: "0" | "1" @key; }
  messages {
    a -> b.Root  { out k; }
    a -> b.Left  { in t; out r; out k; }
    a -> c.Right { in t; out r; out k; }
    b -> c.Other { in t; out r; }
  }
}
```

### RivalRoot

```text
protocol RivalRoot {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { k: String @key; }
  messages { a -> b.X { out k; } c -> b.Y { out k; } }
}
```

### HeldEntryStamp

```text
protocol HeldEntryStamp {
  roles { a: Agent; b: Agent; }
  bindings { t: "T" @key; k: "K" @key; r: "0" | "1" @key; }
  messages {
    a -> b.Seed  { out t; }
    a -> b.Both  { out t; out k; }
    a -> b.Start { in t; out r; }
    a -> b.Stamp { in t; in r; out k; }
  }
}
```

### ChosenRound

```text
protocol ChosenRound {
  roles { a: Agent; b: Agent; }
  bindings { id: String @key; r: String @key; pick: String @key; result: String; }
  messages {
    a -> b.Open  { out id; }
    a -> b.Whole { out id; out pick; }
    a -> b.Round { in id; out r; }
    b -> a.Pick  { in id; in r; out pick; }
    a -> b.Close { in id; in pick; out result; }
  }
}
```

### LaterMint

```text
protocol LaterMint {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings { u: String @key @external; r: String @key; t: String @key; p: String; z: String @nilable; }
  messages {
    a -> b.Round { in u; out r; } a -> b.Make { in u; in r; out t; out p; }
    a -> b.Root { out t; in z; } b -> c.Z { in t; out z; }
  }
}
```

### SaveOneFinisher

```text
protocol SaveOneFinisher {
  roles { a: Agent; b: Agent; c: Agent; d: Agent; }
  bindings {
    t: "T" @key @external; k: "K" @key; r: "0" | "1" @key;
    g: "G"; p: "P";
  }
  messages {
    a -> d.Root { out k; }
    a -> d.Start { in t; out r; }
    a -> d.Source { in t; out g; }
    a -> b.Left { in t; in r; in g; out k; }
    a -> c.Right { in t; in r; in g; out k; }
    a -> d.Link { in t; in k; }
    b -> c.FinB { in t; nil g; out p; }
    c -> b.FinC { in t; nil g; out p; }
  }
}
```

### TwoCandidates

```text
protocol TwoCandidates {
  roles { a: Agent; b: Agent; c: Agent; }
  bindings {
    id: "I" @key; r: "0" | "1" @key; quote: "low" | "high";
    veto: "V" @nilable; go: "G"; chosen: "P" @nilable;
  }
  messages {
    a -> c.Open  { out id; }
    a -> c.Round { in id; out r; out quote; }
    a -> b.Veto  { in id; in r; in quote; out veto; }
    b -> a.Ready { in id; out go; }
    a -> c.Pick  { in id; in r; in quote; in go; nil veto; out chosen; }
  }
}
```

For the fresh-round replay use the TwoCandidates charter with protocol name MoreCandidates and the single declaration `r: String @key` in place of the two-literal declaration. Send `Open(I), Round(I,0,low), Round(I,1,high), Round(I,2,high), Veto(I,0), Ready(I), Pick(I,1), Pick(I,2)`, supplying V, G and P to their respective output names. Both final sends are accepted.
