# The record as cells

**Form C is a canonical representation of a valid slot record up to arrival order, provided the identity of each slot includes its message name.** The protocol hash, seed and set of pairs **(message name, complete row)** determine exactly one C record. Claim 3, with “row” defined as a map of parameter names to values, is false. No tree condition, safety verdict, or reachability hypothesis is needed for the representation theorem.

| Claim | Finding |
|---|---|
| 1. Message and keys identify a slot | Holds within one valid record. |
| 2. Conversion in both directions | Holds as a bijection on named slot occurrences, with arbitrary slot permutation on the S side. Bare rows retain their multiplicities and can occur twice. |
| 3. One record for one set of messages | Fails for bare rows. Holds for equality of named-row sets, with equal seeds and the same protocol. The draft's UNI-1 also needs equality in both directions. |
| 4. A unique next record | Holds under ENG-2, which fixes the protocol and seed. The proof uses the corrected claim 3. |
| 5. Engine decisions | Holds for outcomes, reasons, collision witnesses, done and the set of templates. Arrival order can affect the order of returned collisions and of templates for a given schema. |

**Suggested UNI-1 sentence.** “Let two valid records have the same protocol and equal seeds. They are equal if and only if their sets of pairs consisting of a slot's message name and its complete row are equal.”

“Equal records” here means equal JSON values, hence equal canonical JSON under the stipulated normal forms. Arbitrary serialization whitespace or JSON object member order has no significance. A value's storage address includes its parameter name. Two parameters or home bindings can legitimately store equal JSON values.

## 1. Message and keys identify a slot

Let A be the set of entry key names and K(m) the set of keys carried by schema m. Write D(m) = K(m) ∖ A and D(p) = H(p) ∖ A for a nonexternal nonkey p. By MSG-7 its home is defined, by MSG-9 each producer includes A, and by MSG-8 every carrier of p contains H(p). In particular, if m carries p, D(p) is a subset of D(m). This is set containment on **names**, with no parent relation between keys.

Suppose two slots of the same schema m have equal values for every key of m. Their external nonkey fields agree with the same seed. For any carried nonexternal nonkey p, their key maps agree on H(p), which is contained in K(m). S-13 makes the two p values equal. A field adorned nil is absent in both. The fixed schema determines which remaining fields are inputs and which are outputs. Thus the slots have equal name, keys, in and out; S-14 forbids two such occurrences. The identification is local to one valid record. Neither S-11 nor a tree condition is needed for this lemma; MSG-8 alone would not give it without value consistency and duplicate exclusion.

## 2. The two conversions

### (a) From S to C

Fix a valid S record R. Each nonempty R has one value for every entry key: every slot carries them all by MSG-9 and S-11 makes them agree, including with the seed for external keys. Hold this common tuple fixed. For any message occurrence with full key map k, its message address is the projection of k onto D(m). A carried nonexternal nonkey p has its value address at the projection of k onto D(p).

Insert each name at its message address and each such p under its name at its value address. Two writes to the same p at the same address agree: restoring the fixed entry coordinates yields the same full H(p), so S-13 applies. Two insertions of the same message name at the same address would have the same full message keys and violate claim 1. It is legitimate for several **different** names to occupy a cell or to refer to one stored p.

* **C-15 to C-19.** Copy the protocol and seed. Store the nonexternal entries only when there is a slot. Make a cell with the three required fields exactly when inserting a name or value. Projection gives exactly the key names required by C-17 for a message and C-18 for a value. Each created cell has content.
* **C-20 and C-21.** Every named slot has all of its carried nonexternal nonkeys at their prescribed addresses because its own S slot supplied them. Conversely, every value put in a cell was put there for at least one source slot whose schema carries it as an input or output. That slot agrees on the **coordinates of the value cell**. It may have additional coordinates in its message cell.
* **C-22.** There is one cell per distinct key map and at most one copy of each name in that cell. Sort the cells by key count then canonical key-map text in the specified order; sort message names by the fixed name order. The given canonical-JSON premise distinguishes unequal normalized addresses even when they have the same number of keys.

Now decode an occurrence. Its entry keys come from the common tuple, its other keys from the message address, its external reads from the seed, and its remaining carried nonkeys from the cells to which its source slot wrote. Every value is the original value. Decoding takes only inputs and outputs of **this schema**; it cannot import a field that the schema omits or adorns nil. This gives a bijection from S slots to C occurrences preserving both name and complete row. If two differently named occurrences have equal bare row maps, there are still two occurrences, one of each name.

### (b) From any valid C to S and back

Fix a valid C record Q, including a caller-written record that no run could produce. C-19 and C-21 imply that **there are cells if and only if there is at least one named slot**. Indeed, a cell with no names must have some stored p, and that p must have a witnessing slot somewhere in Q. The converse follows from the definition of a slot. This handles the distinction between an empty record and one whose first cell contains only values.

For each name occurrence n in a cell c, restore the external entries from the seed, the other entries from C-15, and all remaining schema keys from c by C-17. For every carried nonexternal nonkey, C-20 supplies an exact-address cell and value. C-22 gives at most one cell at that address and a JSON object has at most one member with that parameter name. External reads come from the seed. Split the resulting fields into keys, in and out according to n. These are total, well-typed S slots under the standing type and normalization premise. Take the same hash and seed as Q and list these slots in any order.

* **S-11** follows because there is one header source for each entry.
* **S-13** follows because two occurrences with equal home keys for p project to the same D(p) address, from which both read the same p. External nonkeys always read the seed.
* **S-14** follows because equal named S slots would have equal message keys, yielding the same D(m) address. C-22 permits only one cell there and only one occurrence of that name in it.

Re-encode this S record. Each decoded name goes back to its original address by C-17. Every value written there came from the seed or a C-20 lookup; only the nonexternal lookup values are written into cells, at precisely the addresses from which they were read. So no new name, cell value or address is introduced. To prove none is lost, take any original value c.values[p]. C-18 identifies the domain of c.keys as D(p). C-21 supplies a slot carrying p whose full keys agree on every coordinate of c.keys. Its D(p) projection is therefore **exactly c.keys**, even if its own cell carries additional coordinates. Decoding that slot read this very value, so encoding it writes it back. C-19 now accounts for every cell. C-15 together with “cells iff slots” accounts for the complete entry object, including the empty case. C-22 fixes both list orders. The result is Q itself.

In particular, discarding S order is the only loss when the name is retained. The value in a cell may be supported solely by a **read** in this record; neither the representation nor its inverse requires a local producer.

## 3. Why bare rows do not determine the record

[NameOnly](cases.charter) is the smallest kind of counterexample. There is one external key and these are the two schemas:

```text
a -> b.A { in t; }
b -> a.B { in t; }
```

With seed `{"t":"T"}`, both records have `entry={}` and one cell with `keys={}`, `values={}`. Its names are `["A"]` in the first record and `["B"]` in the second. Both are valid and can arise after a genuine send (or first receipt). Their sole data row is `{"t":"T"}` in both. They even have the same **multiset** of data rows. Submit A(T): the first record answers duplicate; the second accepts. A third valid record containing both names has that same bare row twice.

Thus a phrase such as “each row once” in claim 2 counts occurrences via their names. The row alone cannot be turned back into a four-member S slot without knowing its schema. In the actual construction each name is present.

For the corrected UNI-1, two records with matching headers and equal named-row sets decode to the same S slots up to order. Claim 2(b) re-encodes each exactly, and 2(a)'s construction is independent of the order of insertion. Hence the C records are equal. The converse follows by decoding equal C records. The sentence in the full draft also quantifies only from one record to the other. Even with names retained, the empty record's slots are contained in the record with just A(T), with matching headers. Containment in one direction does not give equality. [Draft UNI-1](/Users/richard/Code/spall/docs/record-as-cells.md:219)

## 4. Existence and uniqueness after acceptance

Fix Q and its **unchanged protocol and seed**, as ENG-2 explicitly requires. Decode to S by claim 2(b). Let the accepted slot be (m,ρ).

1. The accepted envelope is well formed and its output is normalized. For an occupied Q, OUT-7 makes every incoming entry agree with the existing header. For an empty Q the seed still constrains every external key. One first slot gives every nonexternal entry at once by MSG-9, including when that slot is received.
2. External nonkey inputs of a transaction are reconstructed from the old seed. A received slot has passed the other-seed check. For a nonexternal nonkey p in ρ there can be no older slot carrying a different p at that home: it would be a collision under OUT-10/RCV-5. This reasoning uses all stored slots, including those outside the sender's view.
3. An equal old slot would have triggered the transaction or receipt duplicate check before acceptance. Thus appending the new slot preserves S-14. Together with the preceding two steps this gives a valid S successor.

Encode that valid S successor. Its occurrence set is the old **named** occurrences plus (m,ρ), so existence follows. Uniqueness follows from corrected UNI-1 with the headers fixed. A direct argument against a hidden conflicting value is also instructive. If an old value under p occupied the intended address, C-21 produces an actual old slot carrying it. Equal projected coordinates and the common entry recover equal full homes. A different value would have triggered a collision. An equal value may be reused even when it was previously visible only to another role. Similarly, a new slot cannot require inserting the same name twice at one address: the valid S successor would contradict claim 1. “Preserve a slot” means preserve its name, keys and decoded row. Its containing cell may acquire another name or value.

The unchanged-seed sentence matters. In [NextSeed](cases.charter), t is an external key, q an external nonkey. A reads just t and Uses reads t and q. Starting with t=T,q=X, accept A(T). If only the named slot set were prescribed, headers t=T,q=X and t=T,q=Y would both support exactly that A(T). Only the former meets ENG-2. [Draft ENG-2](/Users/richard/Code/spall/docs/record-as-cells.md:197)

## 5. Engine decisions and their order

Use the occurrence bijection of §2(a) on a valid R and cells(R). Form checking a submitted envelope is independent of the representation. The same seed and held entries give the same other-enactment and other-seed results, including when there are no slots. Schema name and reconstructed fields give the same send and receipt duplicate tests. The name determines the endpoint roles, so each role sees exactly the same named observations plus the same seed. A home lookup is single-valued by S-13. Each positive or negative knowledge test therefore has the same witnesses, including for a nil guard, and the candidate gets exactly the same inferred input values. Conflict reads *all* slots and yields the same pair (named slot, conflicting parameter) for each clash, including multiple witnesses at one home. Outcome priority is unchanged, so outcome, reasons and accepted payload agree.

DON-1 sees the same key projections, joins, required-value witnesses and extension witnesses. The template rule sees the same message schemas, possible input-key values, inferred reads, held minted entries and guard results. It therefore offers the same set of complete templates. A value-only cell is storage; it supplies no extra seed row, message observation or collision witness.

Two order-sensitive observations remain. ORD-3 enumerates collisions by slot, then by parameter. ORD-5 enumerates the key choices for each schema by first observation, which can reorder **whole templates for that schema**. For example, observe Start(t,2) then Start(t,1) in JsonRound. The Report templates appear in round order 2,1 under arrival order and 1,2 under cell order. Schema order and the order of fields within each supply list remain fixed. The resulting S and C successor objects have different representations; §4 gives the equality after encoding. [ORD-3 and ORD-5](/Users/richard/Code/spall/docs/specification.md:1231)

## Candidate records

| Candidate | Result |
|---|---|
| ThirdReader | A receiver holding only Read(T,R,P) has a value-only cell at {} holding p=P and a name-only cell at {r:R} holding Read. Read is itself C-21's support for p. Decoding gives that receiver the p it actually received, with no fabricated opening message. |
| Siblings | Pair(T,R,S,P) has its name at {r:R,s:S} and can be the sole witness for p=P at {r:R}. C-21 compares every coordinate of the **value cell**; the extra s at the message cell is permitted. |
| TwoParents | Top(T,R) and Deep(T,S,R) can both mint r=R. Their names are at {r:R} and {r:R,s:S}. The typed coordinate r has no separate nonkey home that could force these two slots to coalesce. For example, delay Top's delivery to b until after b receives Other(T,S) and sends Deep. Safety was not assumed. |
| NilBeside | At the same address, Make carries p=P; Skip, which adorns p nil, carries no p. The decoded Skip row contains only t. A role incident only to Skip cannot use the common cell's p to send After, which requires p. Done likewise counts only carried fields of actual rows; in this fixture p is nilable. |
| SameValueTwice | In the shared record with Left(T,P), Right's different sender sees no p. Right(T,P) is accepted, yielding one stored p=P and both names. From the same prefix Right(T,Q), Q≠P, gives a collision with Left. There are two productions in the equal-valued case; validity of the representation does not require production safety. |
| KeysOnly | Trace(T) contributes its name and no value. C-19 permits a name-only cell and encoding retains it. |
| OutsideValue | Mark(T,X) reads external ext=X from the seed. It stores a name, not a second ext value. S-13 enforces the same external input in form S. |
| BeforeTheFirst | With no slots there are no cells and entry is empty, both with a seeded t and with a minted entry. A seeded t remains available in the seed. A first accepted receipt initializes the minted entries exactly as a first send does. |
| MintedEntryLate | Every schema carries both entries x and y. A first receipt of Later(X,Y) can precede receipt of Open(X,Y); it sets **both** entries immediately. No later slot can supply an entry previously missing from a nonempty valid record. |

The [candidate charters](cases.charter) instantiate all nine situations; BeforeTheFirst uses the empty states of KeysOnly and MintedEntryLate. As a control outside reachable histories, NeitherFirst has M requiring x to produce y, and N requiring y to produce x. Its start has no send, yet a caller-written record holding just M with its required values is structurally valid. It round-trips by §2.

## Independence of C-15 through C-22

As validation rules on JSON, **none of the eight follows from the other seven**. C-16 repeats a standing assumption if the domain of discourse is restricted in advance to cells having exactly the three specified, correctly shaped fields. That is redundancy with the definition of the input domain; the other seven do not exclude an extra object member. Type and normal-form requirements are also standing assumptions (REC-9 in the full draft). The eight clauses alone are not a type checker.

Here are individual countermodels. They all use the same [CellRules charter](rule-witness.charter), the proper protocol hash and external seed {t:T}. X and Y carry t only. Root carries t and produces p; Leaf carries t and p and mints r. Thus D(p) is empty. Write a cell as **(keys, values, names)**. Unless specified, entry is {} and the table lists every cell.

| Omitted rule | Record satisfying all seven others | What that rule uniquely excludes |
|---|---|---|
| C-15 | No cells; entry={r:R}. | An extraneous header value even in an empty record. |
| C-16 | ({},{},[X]) with an additional object member `extra: 0`. | Unrecognized cell structure; the content predicates all pass. |
| C-17 | ({r:R},{},[X]). | The name of a keys-only message stored at an address containing an extra coordinate. |
| C-18 | ({},{p:P},[]), then ({r:R},{p:P},[Leaf]). | The second p is a surplus copy under the wrong key set. Leaf finds the first p for C-20 and witnesses the coordinates of both copies for C-21. |
| C-19 | ({},{},[]). | A cell with neither names nor values. |
| C-20 | ({},{},[Root]). | The named slot's required output p is absent; there is no stored value for C-21 to object to. |
| C-21 | ({},{p:P},[X]). | The stored value lies at its proper home but has no carrying slot to support it. |
| C-22 | ({},{},[X,X]). | Two occurrences of the same name at one address. Even with unique names, permuting a list with two different names would lose canonicity. |

These witnesses avoid relying on a checker's choice of which failure to report first. The [eight-predicate check](rule_witnesses.py) compiled the charter and evaluated all eight conditions on all eight records; each failed exactly the indicated predicate. [Results](rule-results.txt)

## A separate failure in the Python experiment

The written cell rules use typed equality and canonical key maps. The supplied experimental `Cells.cell_at` uses Python dictionary equality, and `Cells._has` compares component values with Python `==`. Python equates `True` and `1`. Under the stipulated JSON semantics, `true` and `1` are distinct legal values of the JSON type. This produces failures in **both directions**. [Experimental lookup](/Users/richard/Code/spall/experiments/compact_record/draft_checks.py:91) · [Experimental support test](/Users/richard/Code/spall/experiments/compact_record/draft_checks.py:197)

1. **A valid S input is encoded incorrectly.** In JsonRound let t=T and r have type JSON. Send Start(T,true) and Start(T,1). The reference S engine accepts both. C-22 requires two addresses, {r:1} followed by {r:true}, with one Start in each. The experimental encoder groups them in one cell with Start twice, and its own validator reports a C-22 failure. JSON Booleans and numbers can also occur nested inside legal JSON keys; address equality must apply throughout the key map.
2. **An invalid C input is accepted by the experimental validator.** With the same protocol and seed, put only p=P in {r:1}, and only the message name Report in {r:true}. Report carries p at home {t,r}. Its own address has no p (C-20), and no slot supports p at the numeric address (C-21). The experimental validator reports no broken rule and reads P into the Boolean-addressed slot. The two key maps have different canonical texts, so the written decoder cannot do that.

Both cases were executed. Address equality in construction, lookup and C-21 support must implement the **same given value equivalence** as C-22. No change to a cell rule is needed for either example.

## What was run

The original experiment was rerun on its existing fixtures. It reported **2,779 records, 12,711 slots, zero failures** on its three conversion and comparison checks. Its fifteen malformed-record checks also reported their expected rule identifiers. That corpus did not expose JsonRound. [Baseline output](baseline-results.txt)

For the independent check, the reference S engine was from Spall revision `d7231ca95faa70a8893ada39123b45497108fe79`. The reference notes and the supplied experimental `draft_checks.py` were read from the working checkout; a copy of that script is included so the comparison does not depend on a future version of the experiment.

* [check.py](check.py) compiled twelve charters. For eleven it directly enumerated **144 candidate C records**, of which 86 were valid, including twelve nonempty, unreachable NeitherFirst records. For each valid record it read the named rows with an independent, canonical-address decoder, compared the supplied decoder, constructed S in reverse order, and tested re-encoding.
* It compared 642 typed transaction outcomes, 716 typed receipt outcomes, 172 malformed-envelope outcomes, 86 done answers and 236 role-template sets. All content comparisons agreed on these records. Fifty comparisons exhibited a real change in collision order. All 340 accepted successors preserved the header and named slot set and matched the encoding of the S successor. A directed ORD-5 check also exhibited the change in template order.
* Directed checks covered the nine candidate situations, equal bare rows with different message names, uniqueness after holding the seed fixed, and the two JsonRound failures. The new comparison used a 50-second alarm and a 1,500-candidate-record cap. The eight countermodels ran separately with a ten-second alarm and exactly eight inputs. All runs were serial. [Full directed and enumeration output](results.txt)
* There is no independent production C engine in this comparison. The existing engine was asked the same questions on the original S rows and the rows decoded from C. The proofs above cover arbitrary valid C input, all typed values and every key shape; the programs exercised the specified finite instances. No theorem was machine-checked, and no repository files were changed.

To repeat the new checks from this packet using the named checkout and its installed dependencies:

```sh
PYTHONPATH=/path/to/spall/src /path/to/spall/_venv/bin/python -B check.py
PYTHONPATH=/path/to/spall/src /path/to/spall/_venv/bin/python -B rule_witnesses.py
```
