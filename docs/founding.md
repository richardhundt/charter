# Founding note

Written 2026-11-24 from one long design conversation between Richard and Claude, held in a session of the Flint platform repository. It is the starting point for work here, so that nobody needs that transcript. Where a line says "Richard", it is his decision or his words. Where it says "argued", nobody has proved it. Corrected the same day against the proofs and Flint's code: sixteen corrections of scope, condition and citation, none of them a change of verdict.

## In one paragraph

Flint's value is concentrated in its protocol language, its proofs and its verifier, which are about a tenth of its code. Spall takes that part and makes it a separate thing: a constrained version of the language that can be published as a standard, a verifier for it, and an engine that is a pure function over one JSON document, so it runs with no data store. Everything about durability, ordering, transport and side effects is the caller's.

## What Richard decided

| Decision | His words |
|---|---|
| The state is one document and the engine is pure on it | "The entire state of an enactment is representable in a single serializable JSON structure … `enabled(state, role) -> messages` is pure on that serializable representation … run this engine without any sort of data store at all." |
| Order insensitivity is given up | "if we give up on message order insensitivity, what's the most useful semantics we can have?" |
| Exclusive choice by a shared `out` is enforced | "Okay, so we can tighten the verifier. That becomes a constraint we enforce." |
| The subset is worth having | "I think we'd still have a useful subset of the language that can model a lot of practical workflows." |
| Truth is the caller's | "I don't think it's the engine's concern to worry about what's true in the real world … if the engine doesn't control the order or the store, then any guarantees about truth are moved to the caller." |
| A separate project, one language, no mode | "a paper and specification of the constrained version of the language, so not have both versions co-exist with a 'mode', but a shareable standard that can be implemented easily, with a pure transducer engine as a library … a separate project, artifact, claims and goal." |
| The artifacts | "a language specification, a verifier for that language, any proofs we needed to add beyond BSPL and for where we diverged, and the runtime". Test vectors and the paper were added in the conversation and not objected to. |
| No hook mechanism; optional adapters | On `step` returning its signals as data: "True. I guess one might ship some adapters as optionals (transaction signing, Kafka source/sink). So this is even cleaner." |
| Borrowed code is copied | "We'd be borrowing code, no imports or dependencies, so this really wants a top-level project." |
| Name and place | "Spall, in ~/Code/spall." |

## Direction, later on 2026-11-24: the state is the bindings

Richard's words in the parent conversation, in order, passed on at his request. They are direction, not yet a rule of the language.

1. On passing whole lines around: "I don't think I want a whole copy of all the rows in every transaction... the model we were after was lighter than an accumulator of the entire history passed around on each transition".
2. The requirement: "What matters to me is that there is no requirement that the user of the engine keeps state outside of a sequence of objects which are handed to it. Whether those are `Transaction` objects or `Transaction+State` that's fine. What I don't want is for `State` to be assumed to be recorded elsewhere and somehow be needed for correctness, otherwise I might as well go back to having a database in the engine."
3. On a cached or recomputed state: "So either the state will need to be cached, in which case you don't want it in memory, but rather on disk (i.e you're back to a database), or it needs to be re-computed from a scan each time (trading space for time), in which case you're also back to a database."
4. What he hoped for: "I was hoping that the bindings are a complete representation of what is known. Is there no 'information driven protocol language' which satisfies that constraint?"
5. The goal, and what he will give up for it: "Our goal is to have the most expressive language possible under the constraint that we can prove safety, if not liveness in all cases, and not have any additional state - bindings and a bit of additional information like which roles know which keys is fine. Setting task level values in side a round is the sort of thing one can dispense with and still have a practical and useful protocol language."
6. On hiding: "The beauty of this is that everything can be put in a capsule if you have a crypto extension, and handed a role, just those bindings can be unwrapped at each request to expose to the outside system. So you get a mechanism for building limited disclosure".

**The strict key rule**, decided by Richard the same day: a message mentions (`in`, `out` or `nil`) only non-key parameters whose home is exactly the message's own keys. Keys are exempt. `@external` parameters are exempt: every role holds them from the seed. His words, to the question "Confirm the strict key rule, with `@external` parameters exempt?": "Yes, externals exempt".

- It is LoST's own assumption: "the message schemas are in Boyce-Codd Normal Form" (LoST III-C). Flint's record 0013 is the looser reading.
- It gives up reading or testing a task-level value in a round, as well as setting one. `StopAbove` is refused, and open point 9 is answered for now: "rounds until stopped" is given up.
- Counted at Flint `fcd7e51b`, over 47 distinct protocols in its charter files and wire vectors: 13 have more than one key set, and one breaks the rule (`ReaderWithHome`, a test fixture).
- Whether the bindings are then the whole state was asked in [theory/bindings-state-proof-question.md](theory/bindings-state-proof-question.md) and answered the same day: for the yes or no of enablement and for completion, yes; for reporting a repeat and for telling a second mint of a key on any key shape, no. See "The bindings as the state" under "What is proved".
- Decided by Richard the same day: a transaction does not carry `in` values, and the `accepted` signal carries the completed message. His words: "Do not carry in values in the transaction, and have the accepted signal carry the completed message. That keeps the limited-disclosure extension possible and loses nothing an agent or a rules engine needs." Claude's reading: this is about non-key `in` values. The keys a message takes `in` stay in the transaction, since they say which key tuple the message is at.
- Decided by Richard the same day: the form of the state is normative. His word, to the question "Is the form of the state normative?": "Normative". So the vectors take state in and give state out, and two implementations can pass `Transaction+State` between them. What the state holds, decided by Richard the same day after the proof reader's third answer: the seed, one value for each non-key parameter at its home, and the occupied slots (message, key tuple). His words, to the question "Should the normative state be the seed, the values and the occupied slots?": "Yes, with slots". Who knows a binding and which key tuples a role has seen are derived from the slots. The JSON form (field names, the order of each set, how a key tuple is written) is not decided.

## The three models

Exact definitions are in [theory/fork-on-a-new-key-proof-question.md](theory/fork-on-a-new-key-proof-question.md). In short:

| Model | State | A role decides against | Concurrency |
|---|---|---|---|
| **L** (LoST, what Flint's engine implements) | one history per role | its own history: what it sent and received, and its initial knowledge | any; messages may be in flight, reordered, lost, duplicated |
| **S** (one line) | one sequence of messages, and each role's initial knowledge | the messages in the sequence that it sent or is the receiver of, and its initial knowledge | none inside an enactment |
| **F** (lines that fork at a mint) | one sequence per opened key tuple; a mint copies its parent | its view of the line the message is on; for a mint, of the parent's line | across key tuples; lines exchange rows by `Down` and `Join` |

S is synchronous communication: a message is known to its receiver the moment it is on the line. The rest of this paragraph is argued and is in no proof. It is not a synchronous network (no timing assumption). The engine does less than virtual synchrony (no group, no broadcast), but the model assumes one succession per line, and between two writers that is an agreed order, which the caller supplies. The position in the line is a logical clock in Lamport's sense: a total order that extends causal order.

## What is proved

The proof reader's answers are in [theory/forked_line_proofs.md](theory/forked_line_proofs.md) and [theory/forked_line_coverability.md](theory/forked_line_coverability.md). They are hand proofs by one reader and are not mechanically checked.

| Claim | Result |
|---|---|
| Every run of S is a run of L, so a protocol safe in L is safe on one line | **Holds**, for concrete instances (a value for every `in` and `out`), with a repeated send counted once, on a protocol that passes key integrity and is safe in L, or whose two insertions succeed at every step. It needs no condition on the shape of the keys. It rests on Flint's rule R-17A-7 (an enabled message of a safe protocol is insertable at both ends), which is not in this repository's theory folder. |
| S completes wherever L does | **Refuted.** `RetryCross` is safe and live in L and never completes in S or F. Two sufficient conditions are proved, each for a protocol safe and live in L. (a) No message a role receives carries a parameter one of its own sends tests `out` or `nil`; then every send order of L replays on one line. On the rooted shapes `nil` alone suffices. (b) Only finitely many distinct emissions are possible per task. A limit of rounds that a verifier uses does not make them finite, so a round key of unlimited values fails (b). |
| Joining two lines of F never conflicts | **Refuted.** `ForkConflict` is safe and live in L, and both `Down` and `Join` are refused. |
| Every run of F is a run of L | **Refuted**, even as a set of messages (`ForkCycle`). |
| What goes wrong first | A theorem about immediate replay only: L receives each message as it is sent. It assumes a chain of keys or two sibling kinds on one tree whose root is opened by a guarded mint or seeded, key integrity, one grounding, and a safe verdict in L. Then the first step of an F run that fails the replay always has a stale `nil` guard: the sender has sent or received, on another line, a row that carries that parameter and agrees with the message. An `out` is never first. With no `nil` guards, every F run replays immediately and every join succeeds. When L may delay receipts the answer differs: every F run of `LearnedBelow` replays. |
| A text check for F | A cheap sufficient check is proved and implemented as an experiment (`uncertified` in `experiments/fork_line_certificate.py`). It can be used for one sending role if the other roles enforce their guards. The experiment skips a message that takes no key, where the proof says to check the opening message against the seed. An exact decision procedure is proved to terminate, for immediate replay on the two rooted shapes only, and is not implemented. |
| F reaches every result S reaches | **Holds** on one correctly initialised rooted tree with named fresh keys, for a safe protocol: some F run has the same result. It is existence only and does not lift liveness from every prefix. |
| Fresh minted values are enough, without recording the mint on the parent's line | **Refuted.** A mint also teaches its endpoints other facts. |

What Claude checked (2026-11-24): ran all four scripts against Flint's engine, with every reported number matching; read `fork_union_witness.py` line by line against the rules of F; read the main note and followed the sections on one line, the failed union and the first divergence. Not checked: the coverability proof, and the other three scripts line by line.

**Two assumptions carry every result:** an append consumes the current version of its line, and, for F, reserving a child's key value is atomic with the fork. A message that carries a copy of the state establishes neither. In Spall this is the caller's side (principle 3). The results also assume one grounding of the `@external` parameters for all roles, concrete instances, and a repeated send counted once.

### Safety on one line, proved directly (the second answer)

The proof reader's answer to [theory/one-line-safety-proof-question.md](theory/one-line-safety-proof-question.md) is [theory/one_line_safety_proofs.md](theory/one_line_safety_proofs.md), 2026-11-24, written against the Python rules at Flint `fcd7e51b`. Hand proofs by one reader, not mechanically checked.

| Claim | Result |
|---|---|
| Mutual visibility makes a protocol safe on one line, with no verdict of L. (V: every two producers of a parameter have one sender, or each sends to the other.) | **Holds**, for concrete instances, one grounding and key integrity; both insertions follow. With seeds that differ it fails (`SplitSeed`) unless a step also requires both insertions. Without key integrity it fails (`LostHome`). |
| If no pair of producers that fails V has a first conflict in L, the protocol is safe on one line | **Holds.** |
| Leaving the mutually visible pairs out of the verifier's list decides that | **Refuted**, both ways. On `MixedPairs` a query about `Qa`, `Qb` returns `Pa`, `Pb`. On `Coincident` a real conflict in L between a pair that fails V is not found. A weaker use is proved: if every such query finishes with no schedulable support, the protocol is safe on one line. An exact repair is proved and not implemented. |
| V is necessary | **Refuted** (`TokenChoice`). With finitely many key values there is an exact check: walk one line with one representative value for each non-key parameter. |
| Under transfer, safety needs only each role's own sends in order | **Refuted as worded** (`Forget`). Each role's view at a send must hold its earlier sends and what it had received when it made them. Whole-line copies joined by union give that. For safety by V, the decisions of each pair of roles must also be in one order; one order of the whole line is more than is needed. |
| Completion | L gives no liveness verdict for a protocol it calls unsafe. On one line an exhaustive walk decides completion when the instances on the line are finitely many. Finitely many per task is not enough when a line may hold many tasks (`OpenOnly`). A cutoff for keys of unlimited values is open. |

One enactment per state document (open point 4) removes the many-tasks case. That is Claude's reading of the answer, not a statement in it.

What Claude checked (2026-11-24): read the four new scripts before running them, then ran them one at a time at Flint `fcd7e51b` (`flint-wire` unchanged since `e778dc68`); every count and verdict in the answer reproduces. Read `one_line_safety.py` line by line against the rules of S and the definition of a double production. Followed Lemma 1, Lemma 2, the theorem and the insertion argument of section 1, and section 2, against `_agrees`, `known_for`, `blockers`, `insert` and `check_key_integrity`, and found no gap. Not checked: the repair of the pair solver and the claim that the chain and sibling limits survive it (section 3 beyond its two controls), which rest on Flint's constraint proofs; the finite-key decision beyond the protocols walked; the coordination conditions of section 5 beyond `Forget`, `EitherOpens` and `TwoRecipients`.

### The bindings as the state (the third answer)

The proof reader's answer to [theory/bindings-state-proof-question.md](theory/bindings-state-proof-question.md) is [theory/one_line_bindings_proofs.md](theory/one_line_bindings_proofs.md), 2026-11-24, written against the Python rules at Flint `0e5660f7`. Hand proofs by one reader, not mechanically checked. B is the bindings, who knows each, and the key tuples each role has seen. Every result below is under the strict key rule with `@external` parameters exempt, on a line reached with no second production.

| Claim | Result |
|---|---|
| Each binding has one value | **Holds**; key integrity alone is enough. |
| B gives the same yes or no for enablement as the rows | **Holds**, for every role and every concrete candidate, on every key shape. The lists of blockers can differ, even between two lines with the same B (`SeedEcho`). |
| B is a fold of the line | **Holds with a correction**: externals are kept once in the seed, and then only newly produced values are written. |
| A second production is visible in B | **Holds for a non-key parameter. Refuted for a key** on arbitrary key shapes (`Project`, `SameBindings`): a relayed key tuple is not a minted one, and two lines with the same B give opposite answers. Keeping the tuples of the actual mints makes the test exact. On a chain of keys, sibling kinds and flat protocols the tuples seen are enough. |
| Complete and done are functions of B | **Hold.** |
| B tells whether an instance is already on the line | **Refuted** (`Echo`; `Bid` against `Ask`). The occupied slots (message, key tuple) with the values decide it, and no exact form needs less than one bit for each optional slot (`EchoBits`). |
| A step reads only its own key tuple and compatible ones | **Holds.** A key can be witnessed from a descendant or from the other sibling kind. |
| Forks under the rule | **Holds** on the rooted shapes: the fork check passes for every protocol, every send replays immediately and every union succeeds, for a protocol safe in L or safe on one line. A fork can lack a key that the whole line has, so a send may have to wait for a join (`KeyRelay`). |
| Values the engine never compares | **Holds** when `in` values are read from the state: the send decision, completion and the test for a second production compare no non-key value. Deciding that a submitted instance is an exact repeat compares its `out` values. |

A form of the state that is enough for all of these: the seed, one value for each non-key parameter at its home, and the occupied slots. Who knows a binding and which key tuples a role has seen are derived from the slots.

Two claims in the question were Claude's and were wrong as drafted: the test for a second mint of a key (claim 4), and the fold that writes only outputs without keeping externals in the seed (claim 3).

What Claude checked (2026-11-24): read the four new scripts before running them, then ran them one at a time at Flint `0e5660f7` (`flint-wire` unchanged since `e778dc68`); every count in the answer reproduces, including 13 protocols, 438 states and 21,435 probes with no difference in the yes or no, and 582 differing lists. Read `binding_state_walk.py` line by line against the rule on B. Worked `Project` and `SameBindings` by hand against `_agrees`. Followed sections 1 and 2 against the code and found no gap. Not checked beyond reading and the runs: the condition under which carried tuples suffice for keys (section 4), the lower bound for any number of slots (section 6), and the proof that safety on one line is enough for forks (section 8).

## The language

It is BSPL's language as Flint's charter syntax writes it, restricted. What is settled:

- **`nil` keeps BSPL's meaning**: the sender does not know the parameter and adds nothing (BSPL L₅; LoST III-A). It is not redefined as a tombstone.
- **A tombstone is an `out` bound to `null`**, with the parameter declared `T?`. It is a real binding, so it merges, conflicts and is proved safe like any other. It fits "instead of, forever" and does not fit "not yet".
- **Exclusive choice is a shared `out`** (the papers' own idiom: in LoST's Listing 1 accept and reject both bind `response`; in BSPL's Listing 3 they both bind `rID`). Richard: enforced by the verifier.
- **A `nil` whose evidence can sit on another line is what breaks forking.** Two cases. (1) The parameter's home is above the message's line, and the evidence is on the home's line or on a line of a sibling kind ("stop the rounds once decided": `StopAbove`, `SiblingGuard`). (2) The parameter is homed at the message's own line, and the sender learned it on a line below (`LearnedBelow`, `Acknowledged`, `ForkCycle`). A rule that looks only at where the parameter is homed misses (2). Under the strict key rule neither case can be written: in both, some message mentions a parameter under keys that are not its home.
- **The strict key rule** (Richard, 2026-11-24; see "Direction"): a message mentions only non-key parameters homed at exactly its own keys, with keys and `@external` parameters exempt.
- **One syntax** (Richard, 2026-11-24: "One syntax"): a protocol is written in the charter syntax. The YAML form Flint also reads is not carried over. What stays is the protocol as a document: Richard, the same day, to "When the YAML syntax goes, keep the protocol document as JSON?": "Yes, JSON document". A compiled protocol is data that an engine reads, so an engine needs no charter parser, and the model checks a document handed to it directly. The exact shape of that document is a decision for the specification. Richard's direction for it, the same day: "we'll treat the JSON representation as canonical form, like an AST which is not sensitive to white space, comments, and that sort of thing so that it can be hashed according to its meaning, and not surface syntax". The borrowed code already has such a form (`canonical_form` and `content_hash` in `src/spall/identity.py`): the protocol's semantic core as JSON, sorted by name, with comments and layout dropped, hashed with SHA-256. Its form name was Flint's (`verilon.protocol/2`); Richard, the same day: "use `spall.` as the prefix". The rename changes every hash in the vectors and is not yet applied: it waits for the question of role types below, so that the hashes change once. One thing about the form is not decided: it keeps no declaration order, so any order in the engine's output has to be defined on the sorted form. It also carried Flint's role types and participant roles, which are platform notions; both are decided below.
- **Participant roles are kept** (Richard, 2026-11-24: "Keep it on those terms."). `@role(R)` on a parameter says that the value bound there names the participant who takes role `R`; it is Flint's device for BSPL's late-bound roles (BSPL §6.2, future work there). The terms: it is carried in the protocol and is part of its identity; the compiler checks that `R` is a declared role; the rules and the engine never read it (Flint's R-9.8-3: it "does not change enablement, knowledge or completion"); binding a role to a participant is the caller's, who reads the declaration and the value. The class that held such bindings at run time, `RoleBindings`, went with the first cut.
- **Composition is kept** (Richard, 2026-11-24: "keep composition"): `include` and `aliases` stay in the charter syntax. The canonical form is of the flattened protocol, so an engine never sees composition.
- **Role types are open.** Richard asked, the same day, whether the engine can be configured with role types, defaulting to `Agent`, "general enough to not mean 'software'". What the code shows: the rules, the verifier and the engine never read a role's type; only the compiler, the printer and the canonical form do. Flint has four built in (`Agent`, `User`, `Logic`, `Service`) and lets a charter declare others that extend one; the compiler uses that only to lower a declared type to its built-in base, and, under composition, to check that two roles being merged have compatible types. His observation, the same day: "It's somewhat coupled to the platform though, so I'd really only want it to matter for carrying meta-data to external systems which might want to route messages based on type and not role name." The use case, in his words: "You have some stuff going to a human, some to an LLM, some to a rules engine, some to an API and you don't want to maintain role name to handler mappings." What he then arrived at, in discussion:
  - **Decided: a role's type is part of the protocol's identity.** "Okay, it should be part of the protocol identity." The reason he accepted: the author chooses, role by role, whether the kind of handler is part of the agreement. A role declared `Agent` commits to nothing about who plays it, so a person can be swapped for an LLM under the same hash; a role declared `Human` commits to it, so the swap needs a new charter and everyone is told. His words: "`Agent` is general and non-specific, subclassing narrows it and makes it specific."
  - **`Agent` is built in, and is the top type.** "I think the sweet spot is `Agent` is a built-in. That allows *some* annotation already without requiring a `roleType` declaration. It's a top type, basically". It is the only built-in, so `User`, `Logic` and `Service` become declarations a system makes in a shared file; Richard confirmed that reading: "Correct, so that closes the parameterization question for the compiler". The compiler takes no list of role types.
  - **`extends Agent` may be left out.** "Yes, I think `extends Agent` can be left out, so it is implied like in Python3 where `object` is optional in class declarations."
  - **A mistyped type is refused**, because it is neither built in nor declared; that is what he wanted the check for ("If … I introduced a typo `foo: Agnet` I want to notice").
  - **Accepted limit:** the hash proves what was declared, not who is really behind a role. "That's acceptable. There's no way around it anyway, regardless of what the charter claims, some trust is out of band."
  - Not decided: the shape in which the compiled protocol keeps a role's declared type and the declared types with their parents ("it means preserving that information somehow"); and whether a deployment may bind a role to a type below the declared one, which is the caller's side in any case.
  - **A role type's body travels, outside the hash.** The body is the entries a declaration may hold in braces, as in `roleType Senior extends Human { interactive: true; }`. Richard, the same day: "Carry it, outside the hash." So a caller can read it, and changing it does not change the protocol's identity. Not implemented: the compiler still parses the body and keeps it nowhere, and the compiled protocol has no part outside the hash yet. Where such a part lives is to be designed; message instructions (`///` comments) are in the same position.
  - Implemented on 2026-11-24, apart from the body: see [borrowed.md](borrowed.md).
- **Value types** (Richard, 2026-11-24: "I'd like most if not all value types"). The borrowed model has the scalars `String`, `Integer`, `Decimal(p, s)`, `Float`, `Boolean`, `UUID`, `Date`, `DateTime`, `Duration`, `Bytes`, `URI` and `JSON`, and the composites `T?`, lists, records, enumerations and references `Ref<K>`. Which, if any, is dropped is not decided.
- **A reference is a URI** (Richard, 2026-11-24). His words, in order: "I want a reference to be a URI, basically... a pointer to a resource. Something general that the engine just passes through. The type parameter would be informative (like 'Content-Type' or 'Content-Encoding') and it basically says I'm not storing the thing inline, but a pointer to it." Then: "it doesn't have to be a `tag:` URI, and if we already support URI, then this is just a way of saying what it is that is addressed there." Then, of Flint's object `{uri, hash?}`: "flatten that to just the URI. The caller can format and parse the URI to append `#<hash>` if it chooses. It's opaque." And: "`K` should be a name the charter declares."
  - So `Ref<K>` is a string that is a URI, of any scheme. The engine checks that it is a URI and compares it by equality; it never reads `K` and never looks at what the URI addresses. `K` is a kind the charter declares (`kind Reviewer;`), so a mistyped one is noticed.
  - What goes from Flint: the object form and its `hash` member, the rule that a `tag:` URI's path begins with the kind's segment, the rule that only `tag:`, `http:` and `https:` are accepted, and (Claude's reading; he was shown "none built in" and did not object) the five built-in kinds `Document`, `Blob`, `Transaction`, `Protocol` and `Entity`.
  - No bare `Ref` and no `Ref<Any>`: `URI` is the pointer about which nothing is said, `Ref<K>` the pointer with a declared kind, and there is nothing else. That was Claude's opinion when he thought aloud about it, and he agreed ("Agreed"). The reasons: a bare `Ref` would be a second spelling of `URI`; it is the shape role types have, with `URI` in the place of `Agent`; and "hosted locally" cannot be a rule, since the engine never looks at what a URI addresses.
  - Under composition two aliased parameters still need identical types, so a `URI` and a `Ref<Document>` do not merge. Left strict for now; agreed in the same reply.
  - Not implemented: the borrowed code still has the object form.
- **The engine checks the types of values** (Richard, 2026-11-24: "Yes", to "Does the engine check value types?"). So type checking is part of the small engine, and every type kept is something a second implementation has to check. How that sits with values a capsule adapter has encrypted, which the engine cannot read, is not worked out.

Not settled:

- **Whether the key shapes are part of the language definition.** The shapes are a chain of keys, and two sibling kinds under a common key, on one rooted tree. The F results, the `nil`-only form of completion condition (a) and the borrowed verifier cover those shapes. That one line is inside L needs no condition on the keys. It depends on open point 1.

A rough census (`experiments/census.py`) of 39 distinct protocols: those in the Flint repository's charter files, and those in its wire test vectors that compiled alone, which most did not. 23 use no `nil`; all 39 pass the fork check, mostly because they have one key level; 33 also pass the `nil`-only form of completion condition (a). That form was applied alone: the census did not check the shape of the keys or the verdict in L, and did not apply condition (b). The six that do not pass: `Blockers`, `BuyerOrSellerOffer`, `NilPlaced`, `NilWithoutHome`, `RoundNil`, and the second `Refund`. Six is an upper bound on failures. By reading, not run: `BuyerOrSellerOffer`, `NilPlaced` and `RoundNil` complete on one line (the first two have one key level, so (b) covers them if they are live in L; `RoundNil` tests `nil` on a parameter homed at the key the message mints), and `NilWithoutHome` breaks key integrity. The sample is Flint's own tests and examples, and both checks are sufficient only.

## The engine

```text
verify(charter)                 -> protocol + verdicts
step(protocol, state, message)  -> state', signals
enabled(protocol, state, role)  -> messages
```

| Signal | Meaning |
|---|---|
| `accepted` | the message is on the line. The signal carries the completed message: the transaction's keys and `out` values, with its `in` values read from the bindings (Richard, 2026-11-24). |
| `enabled` | what each role may now send, and what stopped being possible |
| `bound` | a parameter got a value under a key |
| `complete` | every required parameter is bound. Not settled which notion this is: Flint has *complete* for one binding of the whole key (R-9.10-1) and *done* for a task (R-9.10-4: every enactment in it complete and every key binding begun in it extended). The liveness results are about *done*. |
| `not_enabled` | the message was not enabled against this state, with its blockers |

| The engine guarantees | The caller owns |
|---|---|
| Deterministic: same inputs, same outputs, in every implementation | that the line fed in is the one that happened, with one succession |
| Total: a message that is not enabled is a signal, never an exception | durability and delivery |
| Consistent on its line: no accepted step conflicts with the state. This rests either on the safe verdict, through Flint's R-17A-7, or on `step` running the insertion check itself; not settled which. Richard, 2026-11-24: "The engine already protects its own line by signalling a conflict"; what that signal covers is open (open point 2). | who sent a message, and that it was not altered |
| The verdicts: what the verifier proved about every line of a certified protocol | every side effect |

There is no `fork` signal and no predecessor check in the core: to a pure function two messages from one state are two calls. A helper that compares two lines (prefix, or diverge at step n) is fine.

One function serves the verifier's search, simulation and what-if, replay of a recorded line, and a runtime.

## Adapters

Optional packages that depend on the core. Each states what it gives the caller and under what assumption.

| Adapter | Gives |
|---|---|
| Transaction signing | who sent a message, and that it was not altered |
| Hash chain | tamper evidence, and comparing two lines |
| Capsules | hiding values from parties that should not read them |
| Kafka source, one partition per enactment | one line of succession, if nothing else writes that partition |
| Kafka sink, or any store | durability of accepted messages and signals |

Keys live only in adapters. Flint has a capsule design that can be read for ideas (its spec appendix B and its records 0008 and 0009); it is not binding here.

## Open, in the order they block work

1. **One line only, or lines that fork, in the first version?** Decided by Richard, 2026-11-24: one line only, with `nil` unrestricted; the fork `nil` rule is not fixed now. His words, on the recommendations as laid out for him: "record points 1, 2 and 4 as decided". One line needs no restriction on `nil` for safety, and its state is one sequence and a seed. Forks would need the `nil` rule and a state that is a tree of lines with `Down` and `Join`. Why the rule is not fixed now: it would refuse protocols that one line runs safely, `StopAbove` among them, which is point 9's "rounds until stopped". Since then the strict key rule (see "Direction") refuses those protocols for its own reason, and under it the fork check passes for every protocol; that is derived from the check's code, and whether forking is then safe is asked as claim 8 of the bindings question. Still open for the day forks are designed: whether a protocol that fails the fork check is refused or simply does not fork. The second changes what the engine does with a mint, which tripwire 3 asks about.
2. **Verify under L and transfer, or verify one line directly?** Decided by Richard, 2026-11-24: verify under L and transfer, for the first version. His words: "record points 1, 2 and 4 as decided". Widening was to wait for the proof reader's answer to [theory/one-line-safety-proof-question.md](theory/one-line-safety-proof-question.md). The answer came the same day (see "Safety on one line, proved directly"); whether to widen on it is not decided. Transfer reuses the borrowed verifier and the proved conditions, and is conservative. Verifying S directly would accept more protocols: on one line, a protocol where either side may open looks safe when each receives the other's message (argued, not proved). It would need its own theory for unbounded keys.
   - What transfer keeps: a protocol that is safe and live in L is one Flint also accepts. A protocol that is safe and not live in L loads here (point 3), and Flint refuses it when it is applied.
   - What each asks of whoever keeps the line, from section 5 of the answer: under transfer, each role's view at a send must hold its earlier sends and what it had received when it made them (its own sends alone are not enough: `Forget`). A protocol safe only by mutual visibility also needs the decisions of each pair of roles in one order.
   - **Conformance is split**, decided with it. His words: "Take the split". The engine (`step`, `enabled`, the vectors) is the part anyone reimplements. The verifier has one reference implementation, and its verdict travels with the protocol's hash. The reason: the borrowed verifier is about 5,300 lines of search and constraints, which is not weekend-sized.
   - Decided by Richard the same day: a protocol that carries no safe verdict for its hash is refused by the reference loader, not by `step`. His words: "I would put that refusal in the reference loader, not in step. The verdict is unsigned, so a caller can always supply one; inside the core it buys little and pulls canonical form and hashing into the part that is meant to be small. The engine already protects its own line by signalling a conflict."
   - Principles 2, 9 and 11 in `PRINCIPLES.md` were reworded for the split, and he confirmed the wording the same day. Principle 2 now asks for outputs equal as JSON values, not byte for byte, so that no canonical form is needed in the engine. It also says a canonical form for hashing is defined once in the specification, outside the engine: Richard's point was that "byte for byte" was there so that two implementations hash to the same values. For that to hold, the specification still has to fix the order of every set in the state, give each value type one representation, and name the one canonical form; that list is Claude's reading.
   - Not settled: what the conflict signal covers. Checking insertion at the two ends misses a second production that carries an equal value (`ThirdProducer` and `OneWay` in the second answer). The engine holds the whole line and could test for a second production directly; that is Claude's observation, not a decision. It matters only for a protocol that was not verified safe, which is the case his argument is about.
3. **Is the completion check a refusal or a verdict?** Decided by Richard, 2026-11-24: a verdict. "Okay, so completion should be a verdict, not a refusal". Safety is unchanged: an unsafe protocol is still refused at load. What led to it: a review loop with an explicit stop (`Submit` tests `nil outcome`; a task-level `Accept` binds `outcome`) is safe in L, not live in L, and fails completion condition (a), so "refuse unless proved" would refuse an ordinary workflow as written. That was run against Flint's verifier in the conversation where he decided; it was not re-run when this was recorded. Principle 11 in `PRINCIPLES.md` was reworded to match, and he confirmed the wording the same day: an unsafe protocol is refused, and completion is a verdict returned as data.
4. **Gaps in the definitions of S and F.** Decided by Richard, 2026-11-24, for one line. His words: "record points 1, 2 and 4 as decided".
   - The state holds one seed: the binding of the `@external` parameters, known to every role. Flint's record 0041 has the same rule, and the verifier assumes it.
   - A repeated identical send is a stutter: the state is unchanged and the step returns a signal of its own, whose name is not chosen (LoST Algorithm 1, lines 5 and 6). A caller whose source delivers at least once then needs no dedupe of its own.
   - One enactment per state document: a line holds one binding of the entry keys.
   - `step` requires a concrete instance: a value for every `in` and `out` parameter. Amended by Richard later the same day (see "Direction"): a transaction carries a value for every key and every `out` parameter, and none for a non-key `in`; the engine reads those from the bindings.
   - Every step has its guard checked, the first included. The specification says so and has a vector for it (`BlockedOpen`).

   The gaps as they were found, by the proof reader unless marked:
   - In both: a repeated identical send needs a rule (literal S lets `Echo(in id)` be sent twice). A candidate with an output missing passes `is_enabled` and is not an insertable instance, so a step needs concrete instances.
   - In F only: rule 1 does not check the first message's guard (S checks every step). F has no start move for an external root; S can start from a seed, and its state then holds each role's seed.
   - In S, found by Claude reading the rules, not by the proof reader: a second message that takes no key can open another task on the same line.
5. **Its relation to BSPL, in the paper's words**, and the name of the language if it differs from the project's.
6. **Prior art.** Multiparty session types, synchronous choreographies and the work on synchronisability also run one step at a time. The believed difference is that Spall stays information-based, with keys and many enactments, and needs no store. Nobody has read that literature for this purpose; no novelty is claimed yet.
7. **The proofs need a second reader or mechanisation** before a paper rests on them.
8. **Hiding values while `step` compares them.** `step` needs to test that two values are equal. A capsule adapter has to make that possible without revealing them. Not designed.
9. **Is "rounds until stopped" needed in practice?** If most real workflows need it, the design changes. Answered for now by the strict key rule (Richard, 2026-11-24): it is given up, since a round cannot test a task-level parameter. The porting step still shows whether that hurts.

## Order of work

1. This repository, its principles and this note. Done.
2. Copy in the theory and the scripts. Done. Since the copy of step 4 the scripts run here, against the borrowed code.
3. Settle open points 1 to 4 with Richard. Done, 2026-11-24.
4. Borrow the engine and cut it down (see below). Start in Python: the borrowed verifier and the proof scripts run there. Borrowed on 2026-11-24 and checked ([borrowed.md](borrowed.md)). Cutting has started: Flint's runtime lookups are gone, and the YAML form is replaced by a reader for the canonical document. The engine on the state of seed, values and slots is not written yet.
5. Write the specification and the test vectors together, each rule with its vector.
6. Port five to ten real workflows as the usefulness test. Candidates: Richard's GitHub maintenance pipeline, the mail application and the returns desk.
7. A second implementation of the engine (not the verifier; see open point 2), from the specification and the vectors alone, as the test of "easy to implement".
8. The paper.

## What to borrow

From the Flint platform checkout at `/Users/richard/Projects/flint-platform`, package `packages/flint-wire/src/flint/wire/` (Rust twin under `crates/flint-wire/src/`). Copy, then cut. That checkout has other sessions working in it: read from it and never write to it.

| Need | Source |
|---|---|
| Charter parser, compiler and printer | `charter/` |
| The protocol model and its validation | `models.py`, `schema.py` |
| Enablement and insertion (Algorithms 1 and 3) | `history.py` |
| Key integrity | `integrity.py` |
| The verifier by search | `search.py`, `verify.py`, `rounds.py`, `runs.py` |
| The verifier by constraints | `constraints/` |
| Identity and hashes | `identity.py`, `refs.py`, `enactment_id.py` |
| Test protocols | `tests/wire/vectors/`, `tests/wire/protocols/`, `tests/conformance/fixtures/*.charter` |
| Theory already proved for L | `docs/theory/` (key shapes, sibling bounds, verifying by constraints). The LoST and BSPL notes there read as the papers' text and are not copied: Richard, 2026-11-24, "leave it out and reference". |
| The language specification to restrict | `docs/agent-protocol-language-spec-v0.4-draft.md` |

Sizes on 2026-11-24: `flint-wire` is about 10,400 lines of Python and 14,000 of Rust.
