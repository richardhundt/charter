# Agent Interaction Language Specification

**Status:** Version 0.1 draft specification.

## 1. About this document

### 1.1 Purpose

Agent Interaction Language (AIL) is a declarative language for coordinating multi-agent systems.

A multi-agent system consists of autonomous agents—people, programs, language models, or services—that coordinate by exchanging messages. Each agent independently decides which messages to send.

A protocol defines the interaction agreement among agents. A protocol author declares roles and the messages each role may send. For each message, the author declares which parameter values the sender must already know and which values the sender supplies. In an enactment of a protocol, one agent occupies each role.

Protocols are declarative and specify no explicit control flow or step sequence. Message ordering emerges from information dependencies: an agent can send a message only once it knows the parameter values that the message requires.

### 1.2 Document structure

This specification is divided into two parts.

| Part | Subject | Audience |
|---|---|---|
| I | Charter: protocol documents, verdicts, and the pure engine | Implementers of engines, loaders, and verifiers |
| II | Agent Interaction Language (AIL): charter syntax and compiler | Protocol authors and compiler implementers |

Part I defines **Charter**—the canonical JSON protocol document format, verification verdicts, and pure state-transition engine. Part II defines **Agent Interaction Language (AIL)**—the human-authored charter syntax and its compilation into Charter protocol documents.

Authors write protocols as AIL charters. A compiler transforms a charter into one or more Charter protocol documents. A Charter engine operates solely on protocol documents and never parses AIL charters directly.

Part I does not depend on Part II and uses none of its terminology. The charter syntax in Part II may evolve independently without altering protocol documents or engines.

### 1.3 Key words

The key words MUST and MUST NOT in this document are to be interpreted as described in BCP 14 (RFC 2119, RFC 8174) when, and only when, they appear in all capitals, as shown here.

No other BCP 14 key words are used in this specification. Requirements expressed with SHOULD would lack a pass/fail conformance test vector; where optional inputs or forms are permitted, this specification enumerates them explicitly rather than using MAY.

### 1.4 Rules

A rule is a numbered normative requirement on an implementation or document. Each rule has a stable identifier composed of a topic prefix and a number (for example, `ENG-3`). Identifiers remain stable across document revisions and are never reused if a rule is retired.

Each rule terminates with a bracketed provenance tag:

| Tag | Meaning |
|---|---|
| `[BSPL …]` | Derived from the BSPL paper at the cited section, rule, or listing. |
| `[LoST …]` | Derived from the LoST paper at the cited section, algorithm, or line. |
| `[RFC …]` | Derived from the cited RFC section. |
| `[ours]` | Defined by this specification; not present in the cited papers. |
| `[departs: …]` | Intentionally diverges from the cited paper at the indicated location. All departures are documented in Appendix A. |

Appendix A provides full citations for the BSPL and LoST papers and defines the citation notation.

### 1.5 Properties

A property is an invariant that holds for every conforming protocol or record. Properties are descriptive theorems rather than implementation requirements. Each property has an identifier and a basis:

| Basis | Meaning |
|---|---|
| proved | Supported by a proof; the proof reference and verification method are stated with the property. |
| run | No counterexample was found in a bounded experiment; the experiment and its bounds are stated with the property. |
| argued | Supported by an informal argument without a formal proof. |

### 1.6 Conformance vectors

A vector is a JSON object stored in a vector file. Each vector specifies an input, the expected output, and the identifiers of the rules under test. Every normative rule is covered by at least one vector. Section 10 defines the vector schema.

### 1.7 Normative and informative content

All numbered rules, the definitions in sections 4 and 13, and the charter grammar in Appendix B are normative. Notes and examples are informative; every note begins with the prefix "Note:".

This document is a normative reference rather than a rationale. Design rationales reside in the project's theory notes and supporting papers, with the exception of Appendix A, which documents the rationale for each departure from BSPL and LoST.

# Part I. Charter: the protocol document and the engine

## 2. Scope

Part I specifies three components:

- the **protocol document**, a canonical JSON representation of a protocol and its content hash;
- the **verdict**, a structured safety and completion report emitted by a verifier for a protocol;
- the **engine**, a pure set of functions that evaluate transactions and received messages against an enactment record.

The following concerns are outside the scope of this specification and remain the responsibility of the caller:

- message transport and delivery between agents;
- record persistence and storage;
- the order in which transactions or messages are presented to the engine;
- message authentication, sender identity verification, and tamper detection;
- side effects or agent actions taken after the engine accepts a message.

## 3. Conformance

### 3.1 Conformance classes

Three classes of artifacts and implementations can conform to Part I:

| Class | Description |
|---|---|
| Protocol document | A JSON document encoding a single protocol. |
| Engine | An implementation of the pure functions defined in section 9. |
| Loader | An implementation that validates and accepts or refuses a protocol document before an engine executes it. |

**CONF-1.** A protocol document MUST conform to the structure and constraints defined in section 7. [ours]

**CONF-2.** For every engine conformance vector, an engine MUST return a result equal to the expected answer, using the JSON value equality defined in section 6. [ours]

**CONF-3.** An engine MUST NOT read a clock, external store, network, or secret, and MUST NOT retain mutable state between invocations. [ours]

**CONF-4.** A loader MUST refuse any protocol document that lacks a safe verdict—that is, a verdict in the document head whose `safe.shown` member is `true` and whose `protocol` member equals the hash of the document body. [ours]

**CONF-7.** Whenever a loader refuses a protocol document, its response MUST include one or more rule identifiers, and every reported identifier MUST correspond to a rule violated by the document. [ours]

A loader returns a JSON object of the following form:

| Case | Response |
|---|---|
| Document accepted | `{"document": "accepted"}` |
| Document refused | `{"document": "refused", "rules": [...]}` |

The `rules` array contains rule identifiers ordered according to the name ordering defined in section 7.3.

Note: A loader is not required to report every rule violated by a document, and this specification imposes no check ordering. A refusal vector for a loader lists every rule violated by its input; a loader passes if its response reports one or more of those rules and no others.

Note: A document violating CONF-1 violates one or more of rules DOC-1 through DOC-17 in section 7. A loader reports those specific DOC-* identifiers rather than CONF-1, and loader vectors do not list CONF-1.

Note: Loader responses omit human-readable error strings; implementations may render diagnostic prose to users in any form.

### 3.2 Verifiers

This specification defines no conformance class for verifiers. A single reference verifier accompanies the specification. Each verdict records the name of the verifier that produced it and the hash of the protocol to which it applies.

The party loading a protocol document is responsible for trusting its verdict—either by running a verifier on the body itself or by trusting the party that did. A verdict in the document head records the outcome of such a verification run.

Note: Verdicts are unsigned, and the `verifier` field is an arbitrary string. A loader cannot cryptographically distinguish a locally executed verdict from one asserted by a third party.

### 3.3 Out-of-scope components

Adapters, drivers, and mappers lie outside this specification and are neither conforming nor non-conforming.

Separate specifications may define software built atop protocol documents and accepted messages. Such software is outside the scope of this document.

Note: Because CONF-2 binds every conforming engine, engine outputs are invariant regardless of surrounding adapter or driver software.

## 4. Terms of Part I

Each term below has a single meaning throughout this specification. Full definitions appear in the referenced sections.

| Term | Definition | Section |
|---|---|---|
| agent | A person, program, language model, or service that sends and receives messages. | 1 |
| multi-agent system | A collection of autonomous agents that coordinate by exchanging messages. | 1 |
| protocol | An interaction agreement among agents consisting of roles, parameters, and messages. | 5 |
| enactment | A single execution instance of a protocol by a set of agents, starting from its first message. | 5 |
| role | A participant position in a protocol; one agent occupies each role in an enactment. | 5 |
| parameter | A named, typed value declared in a protocol, classified as either a key or a non-key. | 5 |
| key | A parameter whose value identifies an enactment or a scoped part (such as a round) within it. | 5 |
| external parameter | A parameter whose value is supplied prior to the first message via the record seed. | 5 |
| message | A declaration specifying a sender role, a receiver role, and a set of parameters, each adorned `in`, `out`, or `nil`. | 5 |
| struct | A composite type with a fixed set of named, typed fields; values are JSON objects with exactly those fields. | 6 |
| protocol document | A canonical JSON document representing a protocol, composed of a `head` and a `body`. | 7 |
| hash | The SHA-256 digest of the canonical JSON of a protocol document's body; serves as the protocol's unique identifier. | 7 |
| verdict | The structured safety and completion analysis result produced by a verifier for a protocol. | 8 |
| safe | A protocol property stating that no reachable enactment state can produce a second binding for any parameter under the same keys. | 8.3 |
| completes | A protocol property stating that every reachable state of a safe protocol can still reach a done enactment record. | 8.3 |
| record | A caller's local view of a single enactment, containing the protocol hash, seed, entry key values, and cells. | 9 |
| seed | The map of external parameter values for a record. | 9 |
| cell | A partition of a record keyed by one binding of non-entry keys, storing each parameter value domiciled at those keys once along with the names of messages observed at those keys. | 9 |
| slot | A message recorded in a cell, identified by its message name and containing cell; its row holds all parameter values of that message. | 9 |
| message template | A description of a message a role is currently enabled to send, containing known input values and the names of outputs to supply. | 9 |
| transaction | A sender's submission to the engine combining a message's input keys with supplied output values. | 9 |
| outcome | The structured result returned by the engine when evaluating a transaction or received message. | 9 |
| engine | The pure set of functions computing transaction outcomes, next records, role message templates, completion status, and received-message outcomes. | 9 |
| caller | The host application or runtime invoking the engine. | 2 |

## 5. The protocol model

A protocol is a set of declarations comprising roles, parameters, and messages. The rules in this section govern the protocol contained in a protocol document.

**PRO-1.** A loader MUST refuse any protocol document whose protocol violates a rule of this section. [ours]

### 5.1 Protocol

**PRO-2.** A protocol MUST have one name, two or more roles, one or more parameters, and one or more messages. [BSPL L₁]

**PRO-3.** Two roles MUST NOT share the same name. Two parameters MUST NOT share the same name. Two messages MUST NOT share the same name. [ours]

**PRO-4.** Every name in a protocol MUST consist of one or more segments separated by a single `.` character, with no leading, trailing, or consecutive `.` characters. Each segment MUST begin with an ASCII letter (`A`–`Z` or `a`–`z`), followed by zero or more ASCII letters, digits (`0`–`9`), or `_`. Protocol names subject to this rule are the protocol name itself, role names, role type names, parameter names, message names, kind names, and struct field names. [ours]

Examples: `Decision` (one segment) and `review.Decision` (two segments) are valid names. `unit price`, `9lives`, and `a..b` are invalid.

Note: BSPL does not specify a lexical syntax for identifiers (BSPL §2 and L₁–L₄). PRO-4 aligns protocol document identifiers with charter syntax: an author declares single-segment names, and protocol composition prefixes included member names with an alias segment.

### 5.2 Roles

A role represents a participant position in a protocol. In an enactment, one agent occupies each role and sends or receives messages assigned to that role.

Each role has a role type. `Agent` is the sole built-in role type. A protocol may declare additional role types, each extending exactly one other role type.

**ROL-1.** Every role's role type MUST be `Agent` or a role type declared by the protocol. [ours]

**ROL-2.** A protocol MUST NOT declare a role type named `Agent`, and MUST NOT declare two role types with the same name. [ours]

**ROL-3.** Every declared role type MUST extend `Agent` or another declared role type. A role type MUST NOT extend itself, directly or transitively. [ours]

Note: Engines and verifiers ignore role types. Callers may inspect role types to determine what class of agent should occupy a role.

### 5.3 Parameters

A parameter is a named, typed value (section 6). A parameter may carry any combination of the following marks, subject to the rules below:

| Mark | Meaning |
|---|---|
| key | Identifies an enactment or a scoped part (such as a round) of an enactment. A parameter without this mark is a non-key. |
| external | Supplied before the first message via the record seed. |
| private | Excluded from the protocol's completion result; a record can be done while this parameter remains unbound. |
| nilable | Part of the protocol's result, but permitted to remain unbound when a record is done. |
| personal | Marks the parameter's values as personal data. |
| role *R* | Indicates that the parameter's value identifies the agent occupying role *R*. |

**PAR-1.** A protocol MUST declare at least one key. [BSPL §2, "Uniqueness"; BSPL L₃]

**PAR-2.** A key MUST NOT be private. [BSPL §3.4.3]

**PAR-3.** A key MUST NOT be nilable. [BSPL L₁]

**PAR-4.** A key MUST NOT have an optional type. [ours]

**PAR-5.** A key MUST NOT be personal. [ours]

**PAR-6.** A nilable parameter MUST NOT be private and MUST NOT be external. [ours]

**PAR-7.** If a protocol declares any external parameter, at least one key of the protocol MUST be external. [ours]

**PAR-8.** If a parameter carries the mark "role *R*", *R* MUST be a declared role of the protocol. [ours]

Note: Engines and verifiers do not inspect the `personal` or `role R` marks.

### 5.4 Messages

A message declaration specifies a name, a sender role, a receiver role, and a list of parameters, each carrying a single adornment:

| Adornment | Meaning | Source |
|---|---|---|
| `in` | The sender must already know the parameter's value. | LoST III-A |
| `out` | The sender does not yet know a value and supplies it in this message. | LoST III-A |
| `nil` | The sender does not know a value and supplies none. | BSPL L₅; LoST III-A |

**MSG-1.** The sender and receiver of a message MUST be declared roles of the protocol and MUST NOT be the same role. [BSPL L₃]

**MSG-2.** Every parameter listed in a message MUST be a declared parameter of the protocol, and no parameter MUST appear more than once in the same message. [ours]

**MSG-3.** Every parameter of a message MUST carry exactly one adornment: `in`, `out`, or `nil`. [departs: BSPL L₄, where the adornment is optional]

**MSG-4.** Every message MUST include at least one key among its parameters. [BSPL L₃]

**MSG-5.** A message MUST NOT adorn a key with `nil`. [LoST III-C]

**MSG-6.** A message MUST NOT adorn an external parameter with `out` or `nil`. [BSPL §3.3]

**MSG-7.** Every non-external parameter MUST be adorned `out` by at least one message. [BSPL §3.3]

### 5.5 Derived definitions and key integrity

The following terms are normative definitions used in subsequent sections:

| Term | Definition | Source |
|---|---|---|
| input of a message | A parameter adorned `in` by the message. | ours |
| output of a message | A parameter adorned `out` by the message. | ours |
| keys of a message | The keys appearing among the inputs and outputs of the message. | LoST III-C |
| minted key | A key adorned `out` by a message. | ours |
| home of a parameter | For a non-key, non-external parameter: the set of keys of any message that has the parameter as an output. | LoST III-C |
| entry key | An external key, or a key that is an output of a message having no key among its inputs. | ours |
| required parameter | A non-key parameter that is neither private nor nilable. | BSPL §2, "Integrity" |

**Key integrity.** A protocol satisfies key integrity if both of the following conditions hold for every non-key, non-external parameter: [LoST III-C]

1. Every message having the parameter as an output has the exact same set of keys; thus, the parameter has a unique home.
2. Every message mentioning the parameter (under any adornment) includes the parameter's home among its keys.

**MSG-8.** A protocol MUST satisfy key integrity. [LoST III-C]

Note: Under key integrity, every non-key parameter produced by a message has a unique home, which section 9 relies upon for cell placement and conflict detection.

Note: A message may include keys beyond a parameter's home; for instance, a round-scoped message can read a value whose home is the task-level entry key.

Note: Engines and verifiers assume key integrity rather than re-checking it. Loaders refuse protocol documents violating key integrity (PRO-1), and compilers refuse violating charters.

**MSG-9.** Every message MUST include every entry key of the protocol among its parameters. [departs: BSPL L₃, where a message has one key of the declaration or more]

A loader refuses any protocol document violating MSG-9 (PRO-1), and a compiler refuses any charter declaring a protocol that violates it.

Example (conforming): The entry key is `policy`. The key `claim` is not an entry key because the message minting it (`Request`) has a key among its inputs. (Adapted from BSPL §3.4.4 in charter syntax.)

```text
vendor -> subscriber.Create  { out policy; out details; }
subscriber -> vendor.Request { in policy; out claim; }
vendor -> subscriber.Answer  { in policy; in claim; out response; }
```

Example (non-conforming): The entry key is `id`. The message `Note` includes the round key `r` but omits `id`.

```text
a -> b.Open  { out id; }
a -> b.Start { in id; out r; }
b -> a.Note  { in r; out v; }
```

Note: The values of the entry keys in a message identify which enactment the message belongs to. A caller routes each transaction or received message to the record matching those entry key values, or to an empty record. The engine does not perform routing; it refuses any message whose entry keys mismatch the given record (OUT-7).

Note: Any non-empty record fixes a single value for each entry key, either in `seed` or in `entry` (REC-15). Two records sharing equal seeds and equal entry key values belong to the same enactment, which is the scope of `UNI-2`.

Note: Relation to BSPL. BSPL requires only that each message include at least one protocol key (BSPL L₃), and LoST defines a message's key as the subset of protocol keys it carries (LoST III-C). MSG-9 is stricter, rejecting protocols that BSPL permits while preserving the exact semantics of every accepted protocol. In BSPL, an enactment is a binding of all protocol keys (BSPL §2, "Uniqueness"); here, an enactment is identified by a binding of all entry keys, while non-entry keys distinguish rounds or sub-scopes within that enactment (REC-15). The listings in BSPL §3.4.4, BSPL §3.6.2, and LoST Listing 1 satisfy MSG-9; other listings in BSPL have not been checked against this rule.

Note: Expressiveness trade-off. MSG-9 disallows two protocol shapes: (1) a message carrying only a sub-scope key without the entry key (as in `Note` above), which is trivially resolved by adding the entry key as `in`; and (2) independently initiated branches that later join (e.g., `OpenX` minting `x`, `OpenY` minting `y`, and `Cell` taking both as `in`, as in `ForkEntry`), where decentralized per-agent records provide no mechanism to force agents to agree on the pair of entry keys; the author instead mints both entry keys in a single initiating message. In a historical test corpus of 356 protocols evaluated before MSG-9 was enforced, only four violated it (`MissingAbove`, `PairPartial`, `TwoEntries`, `EntryGrid`), all of which were safe only under a single shared record. Of the 20 peer-records analysis protocols, four violate it (`ForkEntry`, `PartialPick`, `HeldEntryStamp`, `Again`).

Basis of the two notes on enactments: proved in `docs/theory/enactment_key_proofs.md`, sections 1 and 4; verified empirically by `experiments/peer_records/way1_checks.py` across bounded walks with per-agent per-enactment records (`way1_checks.txt`) and `experiments/enactment_key/check.py`.

Note: Initiating messages (`docs/theory/enactment_key_proofs.md`, section 2). In a protocol with external keys, the entry keys are precisely the external keys, every message takes each external key as `in`, and `seed` supplies their values. In a protocol without external keys, every accepted message either takes every entry key as `in`, or has no input key and mints every entry key; the first message sent in an enactment is always of the latter kind. A message that takes a key as `in` while minting an entry key can never be accepted. Basis: formal proof; verified empirically in `way1_checks.py` (`Ping` of `PingPongChain`, `Half` of `TwoEntryKeys`).

Note: First receipt order. A receiver's record may begin with a message other than the initiating message. For example, if `Open` mints `id` and `Use` takes `id` as `in`, and `Use` arrives before `Open`, the receiver's record begins with `Use` (`FirstReceipt`). Because every message carries all entry keys, the receiver's record fixes the enactment identity on its very first slot, regardless of which message arrives first. Thus the first message *sent* in an enactment fixes its entry keys, whereas the first slot inserted into a receiver's record may be any message of that enactment.

Note: Isolation between enactments (`docs/theory/enactment_key_proofs.md`, section 3). For any message whose external keys match the seed, evaluating it against its enactment's record yields the exact same outcome (status word, reasons, collisions, and resolved `in` values) as evaluating it against a combined multi-enactment history with `OUT-7` removed. Thus MSG-9 with per-enactment records neither admits nor excludes any valid execution. Basis: formal proof; verified empirically by `way1_checks.py` and `menus_corpus.py` (33 protocols, 12,845 transactions, and 3,892 received messages compared with zero discrepancies).

Note: Routing errors on empty records. An empty record for a protocol without external keys fixes no entry key values and will therefore accept the first message of any enactment (`docs/theory/enactment_key_proofs.md`, section 1(c)). The engine cannot detect if a caller mistakenly passes an empty record for an already active enactment.

Note: Template queries for new enactments. Message templates are computed per record (TPL-3). For protocols without external keys, a caller queries an empty record to obtain templates that initiate new enactments. For protocols with external keys, the seed already identifies the single enactment; once that enactment's record is non-empty, the caller must not merge templates from an empty record, as doing so would re-offer messages that the active record refuses (`ExternalLimit`, `docs/theory/enactment_key_proofs.md`, section 3). Exact multi-record template aggregation is outside the scope of this specification.

## 6. Types, normal forms, and equality of values

Every parameter value is a JSON value conforming to its declared type. This section defines the numeric model, type system, value validation, first validation error reporting, normal forms, and JSON value equality.

### 6.1 Numbers

Every numeric value is an IEEE 754 binary64 floating-point number (referred to in this specification as a *double*).

The numeric value of a JSON number token is the finite double nearest to the mathematical number represented by the token. If no finite double is nearest to that number (i.e., it overflows to infinity), the JSON token does not represent a valid value.

Two numbers are equal if and only if they represent the same double, with `-0` and `+0` considered equal.

Note: This numeric model matches RFC 8785 (sections 3.1 and 3.2.2.3) and corresponds to the interoperable numeric range recommended by RFC 8259 (section 6).

Note: `1`, `1.0`, and `1e0` represent the same number. A double represents every integer from −(2^53 − 1) to 2^53 − 1 exactly. Outside that range, integers round to the nearest double (e.g., `9007199254740993` equals `9007199254740992`). `1e400` overflows and is not a valid value.

Note: Values requiring more precision than an IEEE 754 double must be encoded as strings (for example, using `Decimal`).

### 6.2 Type kinds

The type system comprises six kinds of types:

| Kind | Components |
|---|---|
| scalar | The scalar name. Only `Decimal` may additionally declare digits (a precision and a scale). |
| optional | One inner type. |
| list | One item type. |
| struct | A set of fields, each with a name and a type. A struct may have zero fields. |
| reference | The name of a kind declared by the protocol. |
| enumeration | An ordered list of string values, in declaration order. |

Section 7 defines the JSON encoding of each type kind in a protocol document.

**TYP-1.** The name of a scalar MUST be one of the following twelve names: `String`, `Boolean`, `Integer`, `Decimal`, `Float`, `Date`, `DateTime`, `Duration`, `URI`, `UUID`, `Bytes`, `JSON`. [ours]

**TYP-2.** No scalar other than `Decimal` MUST declare digits. A `Decimal` type MUST declare either both precision and scale or neither. Precision MUST be an integer from 1 to 38 inclusive, and scale MUST be an integer from 0 to precision inclusive. [ours]

**TYP-3.** Two fields of the same struct MUST NOT have the same name. [ours]

**TYP-4.** An enumeration MUST contain one or more values, and no two values in the same enumeration MUST be equal. [ours]

**TYP-5.** Every reference type MUST refer to a kind declared by the protocol, and a protocol MUST NOT declare the same kind more than once. [ours]

**TYP-6.** A loader MUST refuse any protocol document whose protocol violates any of rules TYP-1 through TYP-5. A compiler MUST refuse any charter whose protocol violates any of them. [ours]

Note: Loaders and compilers report the specific violated TYP-* rule identifier, just as for section 5 rules (CONF-7, CONF-9).

Note: Field names and kind names must conform to PRO-4.

Note: For `Decimal`, *precision* is the maximum total number of digits and *scale* is the maximum number of digits after the decimal point.

### 6.3 Values of each type

The table below defines when a JSON value is a valid value of a given type. Rules TRN-6 and REC-9 reference this definition.

| Type | Valid JSON values |
|---|---|
| `String` | Any JSON string. |
| `Boolean` | `true` or `false`. |
| `Integer` | Any JSON number with no fractional part in the range −(2^53 − 1) to 2^53 − 1 inclusive. |
| `Float` | Any JSON number (representing a finite double). |
| `Decimal` | Any JSON string matching an optional `-`, followed by one or more ASCII digits, optionally followed by `.` and one or more ASCII digits. |
| `Decimal` with precision *p* and scale *s* | Any valid `Decimal` string satisfying these digit bounds: if *s* = 0, no `.` and at most *p* digits; if *s* = *p*, the single digit `0` before `.` and at most *s* digits after `.`; otherwise, at most *p* − *s* digits before `.` and at most *s* digits after `.`. |
| `Date`, `DateTime`, `Duration`, `URI`, `UUID`, `Bytes` | Any JSON string matched completely by the corresponding regular expression in section 6.4. |
| `JSON` | Any non-`null` JSON value in which every number represents a finite double (section 6.1). `null` is permitted inside nested arrays or objects. |
| optional of *T* | `null`, or any valid value of *T*. |
| list of *T* | Any JSON array whose every element is a valid value of *T*. |
| struct | Any JSON object containing one member for each declared field (by field name) and no other members, where each member value is a valid value of its field's type. |
| reference | Any JSON string matched by the `URI` pattern (section 6.4). |
| enumeration | Any JSON string equal to one of the enumeration's declared values. |

Note: JSON numbers are not valid `Decimal` values (with or without precision/scale) because IEEE 754 doubles cannot represent arbitrary base-10 decimals exactly. Thus `89.9` is rejected for `Decimal`, whereas `"89.9"` is accepted.

Note: `true` and `false` are booleans, not numbers; neither is a valid `Integer` or `Float`.

Note: Leading and trailing zeros count as digits for `Decimal` bounds. For example, `"007.50"` has three digits before the decimal point and two after it.

Note: The kind named by a reference documents what the URI identifies; no validation rule inspects or compares the URI against the kind name.

### 6.4 Regular expression patterns for string scalars

Each pattern below matches a string if and only if it matches the entire string from start (`^`) to end (`$`). The patterns restrict themselves to literal characters, character classes `[...]`, grouping `(...)`, alternation `|`, quantifiers `?`, `*`, `+`, `{m,n}`, and escaped dots `\.`.

`Date` [RFC 3339, section 5.6, `full-date`; ours: valid Gregorian calendar dates in years 0001–9999]:

```
^((000[1-9]|00[1-9][0-9]|0[1-9][0-9]{2}|[1-9][0-9]{3})-((0[1-9]|1[0-2])-(0[1-9]|1[0-9]|2[0-8])|(0[13-9]|1[0-2])-(29|30)|(0[13578]|1[02])-31)|([0-9]{2}(0[48]|[2468][048]|[13579][26])|(0[48]|[2468][048]|[13579][26])00)-02-29)$
```

`DateTime` [RFC 3339, section 5.6, `date-time`; ours: uppercase `T` and `Z`, no leap seconds, zero UTC offset required in years 0001 and 9999]:

```
^(((000[2-9]|00[1-9][0-9]|0[1-9][0-9]{2}|[1-8][0-9]{3}|9[0-8][0-9]{2}|99[0-8][0-9]|999[0-8])-((0[1-9]|1[0-2])-(0[1-9]|1[0-9]|2[0-8])|(0[13-9]|1[0-2])-(29|30)|(0[13578]|1[02])-31)|([0-9]{2}(0[48]|[2468][048]|[13579][26])|(0[48]|[2468][048]|[13579][26])00)-02-29)T([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9](\.[0-9]{1,6}0*)?(Z|[+-]([01][0-9]|2[0-3]):[0-5][0-9])|(0001|9999)-((0[1-9]|1[0-2])-(0[1-9]|1[0-9]|2[0-8])|(0[13-9]|1[0-2])-(29|30)|(0[13578]|1[02])-31)T([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9](\.[0-9]{1,6}0*)?(Z|[+-]00:00))$
```

`Duration` [RFC 3339, appendix A, `duration`]:

```
^P(([0-9]+D|[0-9]+M([0-9]+D)?|[0-9]+Y([0-9]+M([0-9]+D)?)?)(T([0-9]+H([0-9]+M([0-9]+S)?)?|[0-9]+M([0-9]+S)?|[0-9]+S))?|T([0-9]+H([0-9]+M([0-9]+S)?)?|[0-9]+M([0-9]+S)?|[0-9]+S)|[0-9]+W)$
```

`URI` [RFC 3986, appendix A, `URI`]:

```
^[A-Za-z][A-Za-z0-9+.-]*:(//(([A-Za-z0-9._~!$&'()*+,;=:-]|%[0-9A-Fa-f]{2})*@)?(\[((([0-9A-Fa-f]{1,4}:){6}([0-9A-Fa-f]{1,4}:[0-9A-Fa-f]{1,4}|(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9]))|::([0-9A-Fa-f]{1,4}:){5}([0-9A-Fa-f]{1,4}:[0-9A-Fa-f]{1,4}|(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9]))|([0-9A-Fa-f]{1,4})?::([0-9A-Fa-f]{1,4}:){4}([0-9A-Fa-f]{1,4}:[0-9A-Fa-f]{1,4}|(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9]))|(([0-9A-Fa-f]{1,4}:)?[0-9A-Fa-f]{1,4})?::([0-9A-Fa-f]{1,4}:){3}([0-9A-Fa-f]{1,4}:[0-9A-Fa-f]{1,4}|(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9]))|(([0-9A-Fa-f]{1,4}:){0,2}[0-9A-Fa-f]{1,4})?::([0-9A-Fa-f]{1,4}:){2}([0-9A-Fa-f]{1,4}:[0-9A-Fa-f]{1,4}|(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9]))|(([0-9A-Fa-f]{1,4}:){0,3}[0-9A-Fa-f]{1,4})?::[0-9A-Fa-f]{1,4}:([0-9A-Fa-f]{1,4}:[0-9A-Fa-f]{1,4}|(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9]))|(([0-9A-Fa-f]{1,4}:){0,4}[0-9A-Fa-f]{1,4})?::([0-9A-Fa-f]{1,4}:[0-9A-Fa-f]{1,4}|(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9]))|(([0-9A-Fa-f]{1,4}:){0,5}[0-9A-Fa-f]{1,4})?::[0-9A-Fa-f]{1,4}|(([0-9A-Fa-f]{1,4}:){0,6}[0-9A-Fa-f]{1,4})?::)|[Vv][0-9A-Fa-f]+\.[A-Za-z0-9._~!$&'()*+,;=:-]+)\]|([A-Za-z0-9._~!$&'()*+,;=-]|%[0-9A-Fa-f]{2})*)(:[0-9]*)?(/([A-Za-z0-9._~!$&'()*+,;=:@-]|%[0-9A-Fa-f]{2})*)*|/(([A-Za-z0-9._~!$&'()*+,;=:@-]|%[0-9A-Fa-f]{2})+(/([A-Za-z0-9._~!$&'()*+,;=:@-]|%[0-9A-Fa-f]{2})*)*)?|([A-Za-z0-9._~!$&'()*+,;=:@-]|%[0-9A-Fa-f]{2})+(/([A-Za-z0-9._~!$&'()*+,;=:@-]|%[0-9A-Fa-f]{2})*)*)?(\?([A-Za-z0-9._~!$&'()*+,;=:@/?-]|%[0-9A-Fa-f]{2})*)?(#([A-Za-z0-9._~!$&'()*+,;=:@/?-]|%[0-9A-Fa-f]{2})*)?$
```

`UUID` [RFC 9562, section 4]:

```
^[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$
```

`Bytes` [RFC 4648, section 5; unpadded, section 3.2; canonical zero trailing bits, section 3.5]:

```
^([A-Za-z0-9_-]{4})*([A-Za-z0-9_-]{2}[AEIMQUYcgkosw048]|[A-Za-z0-9_-][AQgw])?$
```

Note: Each pattern completely defines the lexical domain of its scalar. `Date` enforces Gregorian calendar validity (February 29 is permitted only in leap years). `DateTime` requires an explicit UTC offset or `Z` so every value denotes a unique instant. `Bytes` uses unpadded base64url encoding.

Note: `tests/wire/vectors/scalars.json` provides positive and negative conformance test cases for every scalar pattern.

### 6.5 First validation error of a value

When a value fails to conform to its declared type, an engine reports a single validation error for that parameter (OUT-4). The *first validation error* of a value *v* against type *T* at path *path* (a list of path segments as defined in section 9.4) is determined recursively as follows:

| Type | First validation error |
|---|---|
| optional of *U* | None if *v* is `null`; otherwise, the first validation error of *v* against *U* at *path*. |
| list of *U* | `wrong type` at *path* if *v* is not a JSON array; otherwise, for the first element (by index order) that fails validation, the first validation error of that element against *U* at *path* appended with the element's 0-based index. |
| struct | `wrong type` at *path* if *v* is not a JSON object; otherwise, the first applicable error in this precedence order: (1) `missing` at *path* appended with the field name, for the first declared field (by name order) absent from *v*; (2) `not expected` at *path* appended with the member name, for the first member of *v* (by name order) that is not a declared field; (3) the first validation error of a member against its field's type at *path* appended with the field name, for the first declared field (by name order) whose member fails validation. |
| any other type | `wrong type` at *path* if *v* is not a valid value of *T*. |

Name ordering is defined in section 7.3.

### 6.6 Normal form

Every valid value of a type has a unique *normal form*. Engines store and emit all accepted values in normal form (OUT-3, REC-9).

| Type | Normal form |
|---|---|
| `Decimal` | The canonical decimal string representing the same number: leading zeros before the first non-zero digit removed (retaining a single `0` before `.` if the integer part is zero); trailing zeros after `.` removed; `.` removed if no fractional digits remain; leading `-` removed if the value is zero. |
| `Decimal` with scale *s* | The `Decimal` normal form above, then adjusted to have exactly *s* fractional digits by appending trailing `0`s (or omitting `.` if *s* = 0). |
| `DateTime` | The same instant converted to UTC, formatted as `YYYY-MM-DDTHH:MM:SS.ffffffZ` with exactly six fractional second digits. |
| `UUID` | The same string with all hexadecimal letters converted to lowercase. |
| `Integer`, `Float` | The corresponding IEEE 754 double (section 6.1). |
| `JSON` | The same JSON value with every nested number represented as its IEEE 754 double. |
| optional of *U* | `null`, or the normal form of the value for *U*. |
| list of *U* | The array of normal forms of each element for *U*. |
| struct | The object mapping each field name to the normal form of its member value for that field's type. |
| any other type | The value unchanged. |

Examples: For unbounded `Decimal`, `"007.50"` normalizes to `"7.5"` and `"-0.0"` normalizes to `"0"`. For `Decimal` with scale 2, `"7.5"` normalizes to `"7.50"` and `"0"` normalizes to `"0.00"`. For `DateTime`, `"2026-11-04T10:30:00+01:00"` normalizes to `"2026-11-04T09:30:00.000000Z"`.

Note: Numbers have no distinct normal form because `1` and `1.0` denote the same double. Section 7.5 specifies numeric serialization for canonical JSON hashing.

Note: Values of `Date`, `Duration`, `URI`, `Bytes`, `String`, and enumerations are never altered during normalization. In particular, `"P1D"` and `"PT24H"` remain distinct `Duration` values.

### 6.7 Equality of JSON values

Two JSON values are equal if and only if they have the same JSON kind and satisfy the corresponding condition:

| JSON kind | Equality condition |
|---|---|
| `null` | Both are `null`. |
| boolean | Both are `true` or both are `false`. |
| number | Both represent the same double (section 6.1). |
| string | Both contain the exact same sequence of Unicode characters. |
| array | Both have the same length and their elements are pairwise equal at each index. |
| object | Both have the exact same set of member names and equal values for each member name (member order is ignored). |

Values of different JSON kinds are never equal: `true` is not equal to `1`, and `"1"` is not equal to `1`.

Note: Engines always compare parameter values after normalization. Consequently, two distinct `DateTime` strings denoting the same instant compare equal once normalized.

## 7. The protocol document

A protocol document is a JSON text encoding a single protocol. It consists of two top-level objects: `body` and `head`. The `body` defines the protocol semantics and its canonical hash serves as the protocol's unique identifier. The `head` carries metadata that travels with the protocol without affecting its identity.

### 7.1 JSON text constraints

**DOC-1.** The text of a protocol document MUST be a valid JSON text per RFC 8259. [ours]

**DOC-2.** No JSON object in the text MUST contain duplicate member names. [RFC 8785, section 3.1; RFC 7493, section 2.3]

**DOC-3.** The text MUST NOT contain `NaN`, `Infinity`, or `-Infinity` as values, and every JSON number in the text MUST have a nearest finite IEEE 754 double (section 6.1). [RFC 8259, section 6; RFC 8785, section 3.2.2.3; ours]

**DOC-4.** No JSON string in the text (including object member names) MUST contain an unpaired UTF-16 surrogate code unit. [RFC 8785, sections 3.1 and 3.2.2.2; RFC 7493, section 2.1]

**DOC-5.** The nesting depth of the text MUST NOT exceed 64. Primitive values have depth 0; an empty array or empty object has depth 1; any non-empty array or object has depth equal to 1 plus the maximum depth of its elements or member values. [ours]

These rules govern the entire document text, covering both `head` and `body`.

Note: RFC 8259 (section 4) states only that object member names "SHOULD be unique". Because standard JSON parsers in some languages silently overwrite duplicate keys, accept `NaN`, or substitute replacement characters for unpaired surrogates, conforming loaders must configure their parsers strictly or perform these checks explicitly.

Note: The body hash is computed over RFC 8785 canonical JSON, which requires DOC-2 and DOC-4 for hashed data; this specification enforces them across `head` as well.

Note: RFC 8259 (section 9) leaves nesting limits to individual parsers. Fixing the limit at 64 guarantees uniform loader behavior: depth 64 is accepted and depth 65 is refused. Implementations must configure parser recursion limits to at least 64 and measure depth as defined in DOC-5.

Note: A protocol document with non-nested types has depth 5. Each nested struct adds 3 levels and each nested list adds 1 level, so a struct nested 19 levels deep yields depth 62.

### 7.2 Document envelope

**DOC-6.** A protocol document MUST be a JSON object containing exactly two members: `head` and `body`. [ours]

### 7.3 Name ordering

A single canonical ordering of names is used throughout this specification: one name precedes another if its sequence of UTF-16 code units is lexicographically smaller, comparing each code unit as an unsigned 16-bit integer. If one name is a prefix of another, the shorter name precedes the longer. [RFC 8785, section 3.2.3]

Note: Because valid protocol names contain only ASCII letters, digits, `_`, and `.` (PRO-4), UTF-16 code unit ordering coincides with ASCII code point ordering, with uppercase letters preceding lowercase letters.

### 7.4 The body

**DOC-7.** The `body` MUST be a JSON object containing the required members `form`, `name`, `roles`, `parameters`, and `messages`. It may additionally contain `roleTypes` and `kinds`, and MUST contain no other members. Each member MUST conform to the table below. [ours]

| Member | Content |
|---|---|
| `form` | The literal string `charter.protocol/1`. |
| `name` | The protocol name. |
| `roles` | An array of role objects. |
| `parameters` | An array of parameter objects. |
| `messages` | An array of message objects. |
| `roleTypes` | An array of declared role type objects. |
| `kinds` | An array of declared kind names. |

**DOC-8.** Each element of `roles`, `roleTypes`, `parameters`, and `messages` MUST be a JSON object containing only the members specified in the table below, with each member having the required JSON type and value. [ours]

| Component | Member | Content |
|---|---|---|
| role | `name` | String: role name. |
| | `type` | String: role type name. |
| role type | `name` | String: role type name. |
| | `extends` | String: parent role type name. |
| parameter | `name` | String: parameter name. |
| | `is` | `"in"` for an external parameter; `"out"` for any non-external parameter. |
| | `key` | `true` for a key; `false` for a non-key. |
| | `type` | Type object (DOC-9). |
| | `role` | Only for a parameter carrying the mark "role *R*": the string *R*. |
| | `private` | Only for a private parameter: `true`. |
| | `nilable` | Only for a nilable parameter: `true`. |
| | `personal` | Only for a personal parameter: `true`. |
| message | `name` | String: message name. |
| | `sender` | String: sender role name. |
| | `receiver` | String: receiver role name. |
| | `in` | Array of strings: names of parameters adorned `in`. |
| | `out` | Array of strings: names of parameters adorned `out`. |
| | `nil` | Array of strings: names of parameters adorned `nil`. |

**DOC-9.** Every type encoding MUST be a JSON object whose `type` member is one of the six strings below, containing exactly the additional members specified for that kind and no others. [ours]

| `type` | Type kind (section 6.2) | Additional members |
|---|---|---|
| `scalar` | scalar | `name`: scalar name string. Only for a `Decimal` declaring digits: `precision` and `scale`, each an integer JSON number. |
| `optional` | optional | `inner`: type object. |
| `list` | list | `item`: type object. |
| `struct` | struct | `fields`: array of field objects, each having exactly two members: `name` (string) and `type` (type object). |
| `ref` | reference | `of`: string naming the referenced kind. |
| `enum` | enumeration | `values`: array of strings. |

**DOC-10.** The following arrays MUST be sorted in canonical name order (section 7.3): `roles`, `parameters`, `messages`, and `roleTypes` (by each element's `name` member); `kinds`; the `in`, `out`, and `nil` arrays of every message; and the `fields` array of every struct (by each field's `name` member). The `values` array of an enumeration preserves declaration order. [ours]

**DOC-11.** Members marked "Only for" in the tables above MUST be omitted in all other cases. The `roleTypes` and `kinds` members MUST be omitted when empty. No member anywhere in `body` is `null`. [ours]

Example (parameter, message, and role objects):

```json
{"name": "amount", "is": "out", "key": false, "private": true,
 "type": {"type": "scalar", "name": "Decimal", "precision": 12, "scale": 2}}

{"name": "Approve", "sender": "support", "receiver": "customer",
 "in": ["item", "reason", "returnId"], "out": ["decision", "label"], "nil": ["rejection"]}

{"name": "carrier", "type": "Service"}
```

Note: DOC-10 and DOC-11 ensure every protocol has a unique canonical `body` and therefore a unique hash. Loaders refuse alternative encodings of the same protocol.

Note: No implicit type coercion is performed: `1` is not `true`, and `"2"` is not the number `2`.

Note: The protocol encoded in `body` must also satisfy all rules of section 5 and rules TYP-1 through TYP-5 of section 6.

### 7.5 The protocol hash

**DOC-12.** The hash of a protocol MUST be the string `sha256:` followed by the lowercase 64-character hexadecimal SHA-256 digest of the UTF-8 canonical JSON serialization of `body` as defined in RFC 8785. [RFC 8785; ours]

Note: Under RFC 8785, canonical JSON contains no insignificant whitespace (section 3.2.1), orders object members by UTF-16 code units as in section 7.3 (section 3.2.3), escapes strings per section 3.2.2.2, and serializes numbers per section 3.2.2.3. Within a protocol `body`, numbers occur only as `Decimal` `precision` and `scale` values.

Note: RFC 8785 specifies canonical serialization only; SHA-256 is mandated by this specification.

Example:

```
sha256:8ad5482c2e43c0d71c8bccb8a4bd5ffb15829b6f52e4d8baecf2901c2a425e2a
```

### 7.6 The head

**DOC-13.** The `head` MUST be a JSON object containing the required member `hash`, whose value MUST equal the hash of `body` (DOC-12). It may additionally contain `roleTypes`, `instructions`, `annotations`, and `verdicts`, and MUST contain no other members. [ours]

**DOC-14.** If present, `roleTypes` MUST be a JSON object whose member names are all role type names declared in `body`. Each member value MUST be a JSON object mapping single-segment names (PRO-4) to JSON values that are booleans (`true` or `false`), numbers, or strings. [ours]

**DOC-15.** If present, `instructions` MUST be a JSON object whose member names are all message names declared in `body`, with each member value being a string. [ours]

**DOC-16.** If present, `annotations` MUST be a JSON object whose member names are all parameter names declared in `body`. Each member value MUST be a non-empty JSON object mapping single-segment annotation names—none of which MUST be `key`, `external`, `role`, `private`, `nilable`, or `personal`—to either `null` or a valid value of the `JSON` scalar type (section 6.3). [ours]

**DOC-17.** If present, `verdicts` MUST be a JSON array of verdict objects. The `protocol` member of every verdict MUST equal the hash of `body`. Section 8.1 specifies the verdict schema (VER-1 through VER-5). [ours]

Example:

```json
{"hash": "sha256:8ad5482c2e43c0d71c8bccb8a4bd5ffb15829b6f52e4d8baecf2901c2a425e2a",
 "instructions": {"RequestReturn": "Open a return for an item on an order."},
 "verdicts": [{"protocol": "sha256:8ad5482c2e43c0d71c8bccb8a4bd5ffb15829b6f52e4d8baecf2901c2a425e2a",
               "verifier": "charter-reference/0.1", "budget": 3000,
               "safe": {"shown": true, "by": ["transfer"]},
               "completes": {"verdict": "proved", "by": ["one enactment"]}}]}
```

Note: Because `head` is excluded from the body hash, updating instructions, role type entries, annotations, or verdicts does not change the protocol's identity.

Note: Engines and verifiers ignore `roleTypes`, `instructions`, and `annotations` in `head`; these fields are consumed solely by callers.

Note: An annotation value of `null` represents a declared annotation written without an argument.

### 7.7 Loader validation

**DOC-18.** A loader MUST refuse any input text that violates any of rules DOC-1 through DOC-17. [ours]

Note: On refusal, the loader reports the violated rule identifier(s) per CONF-7. If the input cannot be parsed as valid JSON, the loader reports the applicable rule from section 7.1.

Note: A malformed element inside `verdicts` violates the relevant rule in section 8.1 (VER-1 through VER-5) rather than DOC-17.

## 8. Safety, completion, the verdict, and the loader

A verifier analyzes a protocol and emits a *verdict*—a JSON object stored in the `verdicts` array of a protocol document's `head` (DOC-17) and inspected by loaders.

### 8.1 Verdict schema

**VER-1.** A verdict MUST be a JSON object with exactly five members: `protocol`, `verifier`, `budget`, `safe`, and `completes`. [ours]

| Member | Content |
|---|---|
| `protocol` | Hash of the verified protocol (DOC-12). |
| `verifier` | Identifier of the verifier that emitted the verdict. |
| `budget` | State-space search limit used by the verifier. |
| `safe` | Object reporting whether safety was established. |
| `completes` | Object reporting completion analysis results. |

**VER-2.** Both `protocol` and `verifier` MUST be strings. [ours]

**VER-3.** `budget` MUST be a non-negative integer JSON number (no fractional part, >= 0). [ours]

**VER-4.** `safe` MUST be a JSON object containing a boolean member `shown` (`true` or `false`). If `shown` is `true`, `safe` MUST also contain a member `by` that is a non-empty array of strings. [ours]

**VER-5.** `completes` MUST be a JSON object containing a member `verdict` whose value MUST be one of `proved`, `refuted`, or `not established`. If `verdict` is `proved`, `completes` MUST also contain a member `by` that is a non-empty array of strings. [ours]

Example:

```json
{"protocol": "sha256:8ad5482c2e43c0d71c8bccb8a4bd5ffb15829b6f52e4d8baecf2901c2a425e2a",
 "verifier": "charter-reference/0.1", "budget": 3000,
 "safe": {"shown": true, "by": ["transfer"]},
 "completes": {"verdict": "proved", "by": ["one enactment"]}}
```

Note: The strings in `safe.by` and `completes.by` name the verification checks or proof strategies that established the result. Verifiers choose these names freely; loaders do not validate them against a fixed vocabulary.

Note: A `completes` verdict of `refuted` or `not established` does not require a `by` member.

Note: Both `safe` and `completes` may carry additional verifier-defined members (for example, diagnostics or counterexample runs), which loaders ignore. The top-level verdict object itself permits no additional members (VER-1).

Note: Because JSON numbers denote IEEE 754 doubles (section 6.1), `3000`, `3000.0`, and `3e3` denote the same `budget`. A `budget` of `0` indicates a verifier performing no bounded search.

Note: Verdicts are unsigned (section 3.2).

### 8.2 Loader handling of verdicts

A verdict is a *safe verdict* for a protocol document if its `protocol` member equals the hash of `body` and its `safe.shown` member is `true` (CONF-4).

**VER-6.** A loader MUST refuse a protocol document if any verdict in its `head.verdicts` array violates any of rules VER-1 through VER-5. [ours]

For a document that satisfies all other rules, a loader responds as follows:

| `head.verdicts` state | Loader response |
|---|---|
| Absent or empty | Refused (`CONF-4`) |
| Non-empty, all well-formed, none showing safety | Refused (`CONF-4`) |
| Non-empty, all well-formed, at least one safe verdict | Accepted |
| Any verdict violating VER-1 through VER-5 | Refused (violated VER-* rule) |

Note: One safe verdict suffices; other verdicts in the array may report `safe.shown: false`.

Note: Loaders validate only the schema of `completes` (VER-5) and accept safe protocols regardless of whether completion is proved.

Note: A loader never verifies a protocol itself; it only checks whether a safe verdict is present. CONF-4 guards against loading unverified documents, while trust in the named verifier remains the caller's responsibility (section 3.2).

Note: Every verdict in `head` applies to `body` (DOC-17). Engines ignore verdicts entirely.

### 8.3 Semantics of safety and completion

The terms below define safety and completion over a single protocol and the pure engine functions of section 9. They are semantic definitions rather than implementation rules.

| Term | Definition | Source |
|---|---|---|
| first record | A valid record containing no slots (empty `cells`). | ours |
| next record | Given a record and a transaction or sent message whose engine outcome is `accepted`, the record returned by ENG-2. | ours |
| enactment value | An assignment of one valid value to each entry key of the protocol. Because every message includes every entry key (MSG-9), every transaction and sent message carries an enactment value. | ours |
| peer state | For a given seed and an enactment value agreeing with that seed on all external keys: one record per role (representing that role's local state) paired with a set of sent messages. | ours |
| start | The peer state in which every role holds the first record for the seed and the set of sent messages is empty. | ours |
| send | A transition between peer states in which the agent for a role submits a transaction (whose message sender is that role and whose enactment value matches the peer state) to the engine with its local record. If the outcome is `accepted`, that agent adopts the next record and the accepted outcome—converted to a sent message (section 9.9)—is added to the set of sent messages. | LoST III-A, III-E |
| deliver | A transition between peer states in which the receiver role's agent submits a sent message from the peer state's sent set to the engine with its local record. If the outcome is `accepted`, that agent adopts the next record. Any sent message may be delivered at any time after sending, in any order, multiple times, or never. | LoST III-B, III-D |
| reached from | Peer state *B* is reached from peer state *A* if *B* = *A*, or if *B* follows by a `send` or `deliver` transition from a peer state reached from *A*. | ours |
| reached peer state | Any peer state reached from a `start` state. | ours |
| second production | Two distinct sent messages in the same peer state that both have the same parameter as an output: for a non-key, with equal values on all keys in the parameter's home; for a key, with equal values on that key and on all keys shared by both messages. | LoST III, before III-A |
| safe | A protocol is safe if no reached peer state contains a second production. | LoST III; Singh 2012, Definition 14 |
| record of the enactment | For a peer state: the record with the peer state's seed whose slots are precisely the peer state's set of sent messages (each once). | ours |
| completes | A safe protocol completes if, from every reached peer state, some peer state can be reached whose record of the enactment causes DON-1 to return `true`. | Singh 2012, Definition 15 |

A verifier's verdict values carry the following meanings:

| Member | Value | Claim |
|---|---|---|
| `safe.shown` | `true` | The protocol is safe. |
| `safe.shown` | `false` | Inconclusive: the verifier neither proved nor disproved safety. |
| `completes.verdict` | `proved` | The protocol is safe and completes. |
| `completes.verdict` | `refuted` | The protocol is safe and does not complete. |
| `completes.verdict` | `not established` | Inconclusive: no completion claim is made. |

Note: These claims belong solely to the verifier identified in `verifier`; this specification imposes no conformance requirements on verifiers (section 3.2).

Note: Safety and completion quantify universally over all valid seeds, enactment values, and typed transactions. Because parameter domains may be infinite, verifiers rely on symbolic or abstraction techniques rather than exhaustive value enumeration.

Note: Constraining the peer state's enactment value to agree with `seed` on external keys is essential. Any message whose external key mismatches `seed` is refused (OUT-7), so an inconsistent enactment value would block every send and vacuously test whether the first record is done. For example, given external key `t`, required parameter `g`, and message `a -> b.Finish { in t; out g; }`, `seed = {"t": "T"}` completes under enactment value `T` but stalls under `J`. Basis: proved in `docs/theory/peer_completion_proofs.md`, section 2 (`SeedMismatch`); verified empirically by `experiments/peer_completion/check.py`.

Note: Although these definitions analyze a single enactment, enactments are completely isolated: each agent maintains a separate record per enactment, messages of one enactment cannot alter outcomes of another, and messages of distinct enactments never form a second production. Thus single-enactment safety and completion lift directly to multi-enactment runs. Basis: proved in `docs/theory/enactment_key_proofs.md`, sections 3 and 4.

Note: A caller may share a single record across multiple collocated roles (section 9). For safe protocols, this corresponds to a subset of peer-state runs in which messages between collocated roles are delivered immediately upon sending, so the safety and completion definitions remain valid without modification. Basis: proved in `docs/theory/enactment_key_proofs.md`, section 6(b).

Note: Safety is a structural property of sent messages, independent of the values produced: two distinct messages outputting the same parameter under the same keys constitute a second production even if both supply equal values (LoST III, before III-A).

Note: Safety guarantees property `UNI-2` (section 9.10): in any safe protocol, no delivery produces `conflict`, and the union of all agents' records forms a valid record of the enactment satisfying section 9.1, ensuring DON-1 is well-defined on it. Basis: proved in `docs/theory/peer_records_proofs.md`, sections 5(a) and 6, and `docs/theory/enactment_key_proofs.md`, section 4.

Note: Safety is strictly stronger than the absence of `conflict` outcomes at runtime. A protocol can produce a second production without any agent observing `conflict`—for example, if two senders transmit conflicting bindings of `p` to different receivers, or transmit equal values. Consequently, runtime engine checks cannot replace static verification (`SplitReceivers`, `docs/theory/peer_records_proofs.md`, section 5(b); verified empirically by `experiments/peer_records/draft_checks.py`).

Note: Engines do not inspect verdicts; OUT-10 and RCV-5 enforce value-conflict detection on every protocol unconditionally.

Note: Completion is defined only for safe protocols. In an unsafe protocol, sent messages can contain conflicting values for a parameter, in which case no valid enactment record exists (section 9.1) and DON-1 is undefined.

Note: Enactment completion depends solely on the set of sent messages, not on which messages have been delivered, since every sent message resides in its sender's record. Basis: proved in `docs/theory/peer_records_proofs.md`, section 6(c), and `docs/theory/peer_completion_proofs.md`, section 1.

Note: Completion status is non-monotonic: sending a message that finishes a round can turn DON-1 from `false` to `true`, while initiating a new round can turn it back from `true` to `false` until that round's required parameters are bound (`UnseenRound`, `docs/theory/peer_records_proofs.md`, section 1(d); verified empirically in `experiments/peer_completion/check.py` with 32 transitions from done to not-done).

Note: No individual agent is required to know when an enactment is complete (LoST III-G). DON-1 evaluates only the record supplied to it; an agent's local record may report `false` when the enactment is complete, or `true` when another agent has started an unseen round (`Purchase`, `UnseenRound`, `docs/theory/peer_records_proofs.md`, section 6(d)). Determining global completion requires uniting the sent messages of all participating agents (`UNI-2`).

Note: A protocol may be safe without completing; loaders accept such documents (section 8.2).

Note: Completion guarantees only that a done state *remains reachable*, not that autonomous agents or unreliable transports will actually reach it (section 2).

Note: Every transaction accepted by an engine corresponds to exactly one message template of its sender (section 9.6). Therefore, in a completing protocol, a done state is always reachable using only template-derived transactions. Basis: proved in `docs/theory/peer_records_proofs.md`, section 8, and `docs/theory/enactment_key_proofs.md`, section 6(a).

Note: Equivalence to LoST liveness. Completion corresponds to BSPL/LoST liveness (Singh 2012, Definition 15) restricted to a single enactment: every reachable state can be extended by further sends and receptions to a complete state. A safe protocol completes if and only if it is live under LoST histories—state-changing transitions and completion coincide one-for-one. This equivalence requires only safety (not the stronger `transfer` check) and applies to full unbounded LoST executions rather than bounded, synchronous, or conflict-halting searches. Basis: proved in `docs/theory/peer_completion_proofs.md`, sections 1 and 2; verified empirically in `experiments/peer_completion/check.py` across 11 protocols and 1,133 states, matching `history.py` on every send, delivery, and `is_done` query.

Note: Comparison with synchronous single-record execution. Earlier revisions evaluated safety and completion under a single shared record (equivalent to immediate synchronous delivery upon every send). The relationship between asynchronous per-agent peer records (this specification) and synchronous single-record execution is summarized below:

| Relationship | Result | Basis |
|---|---|---|
| Safe here ⇒ safe on one record | Every protocol passing `transfer` is safe under a single record. | proved: `docs/theory/safe_and_completes_proofs.md`, sections 5 and 6. |
| Safe on one record ⇏ safe here | Protocols such as `Order` and `EitherOpens` are safe on a single record yet allow concurrent races across peer records (e.g., buyer cancels while seller ships). | run: `experiments/peer_completion/walk.py` (2 of 62 walked protocols). |
| Completes here ⇏ completes on one record | `RetryCross` completes under asynchronous peer records (its final message requires two crossing messages) but cannot complete synchronously. | proved: `docs/theory/peer_completion_proofs.md`, section 3(c); `docs/theory/forked_line_proofs.md`, section 2. |
| Completes on one record ⇏ completes here | `CrossStuck` (below) and its finite-domain variant `CrossStuckFinite` complete synchronously yet deadlock asynchronously. | proved: `docs/theory/peer_completion_proofs.md`, section 4(b); verified empirically in `walk.py` (all 31 peer states), `check.py`, and the reference verifier (`refuted`). |
| Sufficient condition for agreement | For a safe protocol, asynchronous and synchronous completion coincide if for every message *m* and every message *n* received by *m*'s sender, *n* contains no parameter adorned `out` or `nil` by *m*. (Sufficient, not necessary.) | proved: `docs/theory/peer_completion_proofs.md`, section 4; verified empirically across all 18 matching safe closed walks in `walk.py`. |
| Finite-enactment protocols | If a protocol admits only finitely many messages per enactment and completes asynchronously, it also completes synchronously; the converse fails (`CrossStuckFinite`). | proved: `docs/theory/peer_completion_proofs.md`, section 4(c). |

Example (`CrossStuck`): Roles `a` and `b` can both act concurrently, with each message forbidding the other; `x` and `y` are nilable and `g` is required.

```text
a -> b.Open { out id; }
a -> b.A    { in id; nil y; out x; }
b -> a.B    { in id; nil x; out y; }
a -> b.G    { in id; in x; nil y; out g; }
a -> b.G2   { in id; in y; nil x; out g; }
```

Under synchronous single-record execution, whichever of `A` or `B` fires first is immediately visible to the other role, allowing `a` to send `G` or `G2` and finish. Under asynchronous peer records, `a` can send `A` and `b` can send `B` concurrently before receiving each other's message; once `B` arrives at `a`, `a` knows both `x` and `y` and can send neither `G` nor `G2`, stranding the enactment. The protocol is safe but does not complete. Adding a reconciliation message `G3` taking both `x` and `y` as `in` restores completion (`CrossMended`).

### 8.4 Safety properties and the reference verifier

The fundamental property guaranteed by safe protocols is `UNI-2` (section 9.10), which is a descriptive property (section 1.5) rather than a normative rule.

Note: An earlier property `SAF-1` asserted that mutual visibility of competing output messages (same sender, or each sender is the other's receiver) suffices for safety. That property holds only under synchronous single-record execution and fails under asynchronous peer records; `SAF-1` has been retired and its identifier will not be reused.

Example (`Order`): `Cancel` and `Ship` both output `outcome` and are mutually visible, yet buyer and seller can send them concurrently before receiving the other's message, producing a second production:

```text
buyer -> seller.Place  { out id; out item; }
buyer -> seller.Cancel { in id; in item; out outcome; }
seller -> buyer.Ship   { in id; in item; out outcome; }
```

Basis: verified empirically by `experiments/peer_completion/walk.py` (4 of 13 single-value peer states contain a second production); the reference verifier reports unsafe under LoST histories.

Note: Sharing the exact same sender remains sufficient to prevent a race between two competing output messages (because an agent always observes its own sends), though no separate named property is defined for this subcase.

Note: The reference verifier identifies itself as `charter-reference/0.1`. For safety, it records the check name `transfer` in `safe.by`:

| Check name | Method | Basis |
|---|---|---|
| `transfer` | State-space search for one enactment under asynchronous per-role histories (LoST III-A) confirming no second production and no duplicate key minting across roles. | proved in `docs/theory/peer_records_proofs.md`, section 5(a), and `docs/theory/enactment_key_proofs.md`, section 5(a): implies safety for any number of enactments. |

Note: `transfer` is sound (sufficient) but incomplete (not necessary). It may conservatively report a potential conflict on a safe protocol (`PartialPickW`, `docs/theory/enactment_key_proofs.md`, section 5(b)), in which case the verifier emits `safe.shown: false` (no claim).

Note: Every search performed by the reference verifier is bounded by `budget` states; exhausting `budget` yields an inconclusive verdict.

Note: For any protocol shown safe, the reference verifier evaluates completion using the same asynchronous model and records the deciding strategy in `completes.by`. If safety is not shown, it emits `completes.verdict: "not established"`.

| Strategy name | Protocol class | Method |
|---|---|---|
| `one enactment` | Every message carries all protocol keys. | Explores all reachable sets of sent messages and verifies each can reach a done state. |
| `one round` | Has a round key whose messages cannot alter the enabledness of non-round messages. | Same exploration restricted to a single round. |
| `histories` | Round-keyed protocols within the verifier's constraint-solving fragment. | Walks per-role send/receive histories up to a bounded number of rounds. |
| `search` | Protocols outside the constraint fragment. | Bounded state-space search up to a round bound proved sufficient for the protocol's key shape. |
| `one path`, `one child of the task`, `series` | Hierarchical key chains (each key minted under its parent) or multiple round key types. | Explores sets with one child per parent, one child of the task, or a series of such sets. |
| `first record` | Used only with `refuted`. | Confirms that no role can send from the first record and the first record is not done. |

Note: When emitting `refuted`, the reference verifier also populates `completes.by`, `seed` (the initial record seed), and `run` (a witness trace leading to a state from which no done state is reachable). Each step in `run` has a `move` field: `"send"` steps carry `message`, `keys`, and `out` (a transaction minus `protocol`); `"receive"` steps carry `message` and `keys`. Before emitting a witness, the verifier replays `run` through an engine, confirming every send is accepted by its sender's record, every receipt is accepted by its receiver's record, and the union of sent messages is not done.

Note: The search evaluates all states in which at least one message has been sent; the initial empty peer state is checked separately. If the search finds no dead-end state, the protocol completes provided the first record is either already done or enables at least one send. Basis: argued (any transition from the first record enters a state covered by the search).

Note: The reference verifier emits `completes.verdict: "not established"` with a diagnostic `why` string in three cases: safety was not established, search exhausted `budget`, or the protocol's key shape has no proved finite round bound.

Basis of reference verifier completion verdicts: (1) Soundness and completeness of each strategy for LoST history liveness are proved in external design notes (`docs/theory/verifying_by_constraints_proofs.md`, `docs/theory/liveness_and_search_proofs.md`, and `docs/theory/how_many_siblings_are_enough.md`, not included in this repository) and in `docs/theory/key_shapes_proofs.md`. (2) Equivalence between LoST history liveness and section 8.3 completion for safe protocols (with enactment values matching `seed` on external keys) is proved in `docs/theory/peer_completion_proofs.md`, section 2. (3) Empirically validated in `tests/verdict/test_peer_verdict.py` across 51 protocols (exhaustive per-enactment peer walks with two values per non-entry key, totaling 5,247 states across closed walks): no protocol marked safe reached a second production; across all 34 protocols with definitive completion verdicts and non-exhausting keys, `proved` and `refuted` matched ground-truth reachability exactly; and every `refuted` witness trace replayed cleanly through the engine. Additional regression coverage is in `tests/wire/test_liveness.py`, `test_chain_liveness.py`, and `test_one_child.py`.

## 9. The engine

An engine is a pure set of functions parameterized by a single protocol (referred to in this section as "the protocol"). Each function accepts JSON values and returns a JSON value.

Note: CONF-3 governs every engine function: each function reads only its explicit arguments and the protocol definition, with no side effects or retained state. Conformance test vectors for every rule in this section reside in `tests/engine/vectors/engine.json`.

### 9.1 The record

A *record* is a caller's local view of a single enactment, storing the seed, non-external entry key values, and cells. Each cell stores parameter values domiciled at a specific binding of non-entry keys (each value once) together with the names of messages observed at those keys. A record is a JSON object.

**REC-1.** A record MUST be a JSON object containing exactly four members: `protocol`, `seed`, `entry`, and `cells`. [ours]

**REC-2.** The `protocol` member MUST equal the hash of the protocol. [ours]

**REC-3.** The `seed` member MUST be a JSON object containing one member for each external parameter of the protocol (under that parameter's name) and no other members. [departs: BSPL §3.3, where a protocol with an `in` parameter gets the value from another protocol]

**REC-15.** The `entry` member MUST be a JSON object. If `cells` is empty, `entry` MUST be empty. Otherwise, `entry` MUST contain one member for each non-external entry key of the protocol (under that key's name) and no other members. [ours]

**REC-4.** The `cells` member MUST be a JSON array whose every element is a valid cell object. [ours]

Each cell stores the record's state for one binding of non-entry keys. The cell rules below use four definitions:

| Term | Definition |
|---|---|
| cell keys of a message | The keys of the message that are not entry keys. |
| cell keys of a parameter | For a non-key, non-external parameter: the keys of its home that are not entry keys. |
| slot | A message name listed in a cell's `messages` array, paired with that cell. The message of the slot is the protocol message with that name. |
| keys of a slot | The complete key binding for the slot's message: from `seed` for external keys, from `entry` for non-external entry keys, and from the cell's `keys` object for all other keys. |

**REC-16.** Every cell MUST be a JSON object with exactly three members: `keys` (object), `values` (object), and `messages` (array). [ours]

**REC-17.** Every element of `messages` MUST be the name of a message of the protocol, and the member names of the cell's `keys` object MUST be exactly the cell keys of that message—no more and no fewer. [ours]

**REC-18.** Every member name of `values` MUST be the name of a non-key, non-external parameter of the protocol, and the member names of the cell's `keys` object MUST be exactly the cell keys of that parameter—no more and no fewer. [ours]

**REC-19.** Every cell MUST have at least one element in `messages` or at least one member in `values`. [ours]

**REC-20.** For every slot in the record and every non-key, non-external input or output parameter of its message, the record MUST contain a value for that parameter at the keys of the slot. A record contains a value for a parameter at keys *K* if and only if it contains a cell whose `keys` object has exactly the cell keys of the parameter with values equal to those in *K* (section 6), and whose `values` object contains a member for that parameter. [LoST III-C]

**REC-21.** For every cell and every parameter present in its `values` object, the record MUST contain at least one slot supplying that value—that is, a slot whose message lists the parameter as an input or output and whose keys equal the cell's `keys` object on every member name in the cell's `keys` (section 6). [ours]

**REC-22.** Cells in `cells` MUST appear in strictly ascending canonical order: a cell with fewer members in `keys` precedes one with more; cells with equal key counts are ordered by the RFC 8785 canonical JSON serialization of their `keys` objects compared using section 7.3 name ordering. Within each cell, elements of `messages` MUST appear in strictly ascending name order (section 7.3). [ours]

**REC-9.** Every parameter value in `seed`, `entry`, and `cells` MUST be a valid value of its parameter's type in normal form (section 6). [ours]

**REC-10.** If a record violates any of rules REC-1 through REC-4 or REC-15 through REC-22, an engine MUST refuse the record and MUST NOT return an outcome, next record, completion boolean, or template list. [ours]

When refusing a record, an engine returns `{"record": "refused", "rules": [...]}`, with `rules` formatted as specified for loaders in section 3.1.

Note: An engine is not required to report every violated record rule. It passes a refusal vector if its response lists one or more rules violated by the record and no others.

Note: Engines are not required to validate REC-9 on input records. Values stored in records originate from prior engine acceptances (OUT-3, ENG-2), and callers are responsible for preserving their integrity. Engine behavior on a record violating only REC-9 is undefined.

Example: A record for a protocol with external key `id` after accepting `Left` (output `p`). Because no non-external entry keys exist, `entry` is empty:

```json
{"protocol": "sha256:5f0c…",
 "seed": {"id": "R-1"},
 "entry": {},
 "cells": [{"keys": {}, "values": {"p": "from a"}, "messages": ["Left"]}]}
```

Example: A record for a protocol with minted entry key `id` (from `Open`) and round key `round` (from `Offer`), where `item` and `deal` have home `{id}` while `price` and `answer` have home `{id, round}`:

```json
{"protocol": "sha256:0cf8…",
 "seed": {},
 "entry": {"id": "h-17"},
 "cells": [
  {"keys": {},               "values": {"deal": "none", "item": "lamp"},           "messages": ["Close", "Open"]},
  {"keys": {"round": "r-0"}, "values": {"answer": "too high", "price": "140.00"}, "messages": ["Answer", "Offer"]},
  {"keys": {"round": "r-1"}, "values": {"answer": "too high", "price": "139.00"}, "messages": ["Answer", "Offer"]}]}
```

Note: Each value is stored exactly once: although `Offer` and `Answer` in every round take `item` as `in`, `item` resides solely in the empty-key cell because its home is the entry key alone.

Note: Because every message includes every entry key (MSG-9), a message's keys are the disjoint union of the protocol's entry keys and the message's cell keys, and every parameter's home includes all entry keys.

Note: A record represents a single enactment with a unique binding for every entry key (via `seed` for external keys and `entry` for minted entry keys). Any transaction or sent message carrying a different entry key value belongs to another enactment and is refused (OUT-7).

Note: By construction, the cell schema cannot represent duplicate bindings for an entry key or conflicting bindings for any parameter under its home.

Note: External parameter values reside exclusively in `seed` and never appear inside `cells`.

Note: Strict ordering in REC-22 guarantees that no two cells share equal `keys`, no message name appears twice in a cell, and the empty-key cell (if present) always comes first.

Note: Cell key identity follows section 6 JSON equality, which coincides with identity of RFC 8785 canonical JSON text as compared by REC-22. Implementations must not rely on host-language equality semantics that conflate distinct JSON types (for example, for a `JSON`-typed key, `true` and `1` are distinct values occupying separate cells; see `JsonRound` in `docs/theory/compact_record_proofs.md`).

Note: REC-22 orders cells lexicographically by canonical JSON text rather than numerically; for a numeric key, `"10"` precedes `"9"`.

Note: Cell and message ordering is canonical and independent of arrival order; two records containing the same messages are identical (UNI-1).

Note: A cell may contain `values` with an empty `messages` array. For example, if an agent receives only `Answer` for round `r-0` (carrying inputs `item` and `price`), `item` is placed in the empty-key cell with no messages:

```json
{"protocol": "sha256:0cf8…",
 "seed": {},
 "entry": {"id": "h-17"},
 "cells": [
  {"keys": {},               "values": {"item": "lamp"},                           "messages": []},
  {"keys": {"round": "r-0"}, "values": {"answer": "too high", "price": "140.00"}, "messages": ["Answer"]}]}
```

Note: REC-20 and REC-21 enforce mutual consistency between stored messages and stored values: every message has all its required values, and every stored value is witnessed by at least one message. ENG-2 preserves both invariants automatically; callers can violate them only by manually mutating a record.

Example (violating REC-20): `Left` is recorded without its output parameter `p`:

```json
{"protocol": "sha256:5f0c…",
 "seed": {"id": "R-1"},
 "entry": {},
 "cells": [{"keys": {}, "values": {}, "messages": ["Left"]}]}
```

Note: Rules REC-15 through REC-22 are mutually independent. Basis: proved in `docs/theory/compact_record_proofs.md`, "Independence" (exhibiting a witness record violating each rule alone); verified empirically by `experiments/compact_record/proof_reader/rule_witnesses.py`.

Note: Structural record validation does not provide tamper detection; a forged record can satisfy every rule. Callers requiring integrity protection should sign records or maintain hash chains outside the engine.

Note: A record with an empty `cells` array represents an enactment prior to its first recorded message. Records do not record agent identity, role ownership, sender metadata, or timestamps; a single record may track one agent or several collocated agents. Non-entry minted keys are stored under the `keys` object of the minting message's cell.

Note: Rule identifiers REC-5 through REC-8 and REC-11 through REC-14 belonged to an earlier slot-list record representation and are retired; they will not be reused.

### 9.2 The transaction

A *transaction* is a JSON object submitted by a sender to request sending a message.

**TRN-1.** A transaction MUST be a JSON object with exactly four members: `protocol`, `message`, `keys`, and `out`. [ours]

**TRN-2.** The `protocol` member MUST equal the hash of the protocol. [ours]

**TRN-3.** The `message` member MUST be the name of a message declared in the protocol. [ours]

**TRN-4.** The `keys` member MUST be a JSON object containing one member for each key adorned `in` by the message (under that key's name) and no other members. [ours]

**TRN-5.** The `out` member MUST be a JSON object containing one member for each parameter adorned `out` by the message (under that parameter's name) and no other members. [ours]

**TRN-6.** Every value in `keys` and `out` MUST be a valid value of its parameter's declared type (section 6). [ours]

Example: A transaction for `Right` (input key `id`, output `p`):

```json
{"protocol": "sha256:5f0c…", "message": "Right", "keys": {"id": "R-1"}, "out": {"p": "from b"}}
```

Note: Transactions omit non-key `in` parameters; the engine resolves their values from what the sender has already seen (section 9.3).

Note: A minted key is adorned `out`, so it appears under `out` in a transaction [BSPL §3.4.2] and moves under `keys` in the resulting `accepted` outcome and sent message.

Note: Transaction values need not be pre-normalized; the engine normalizes them in `accepted` outcomes (OUT-3).

Note: A transaction violating rules TRN-1 through TRN-6 is not a fatal error; the engine evaluates it and returns a `malformed` outcome (OUT-4).

### 9.3 Role knowledge definitions

The following normative definitions govern rules OUT-7, OUT-8, OUT-10 (section 9.4), TPL-3 (section 9.6), DON-1 (section 9.7), and RCV-5 (section 9.9). Each definition is evaluated relative to a single record.

| Term | Definition | Source |
|---|---|---|
| row of a slot | The key bindings of the slot (section 9.1), together with, for every non-key input or output parameter of the slot's message, its value from `seed` (if external) or the value stored in the record at the keys of the slot (if non-external, per REC-20). | LoST III-C |
| row of the seed | The map of members in `seed`. If the protocol declares no external parameters, there is no seed row. | ours |
| rows of the record | The row of the seed (if any), followed by the row of every slot ordered by cell order and then by `messages` order within each cell (REC-22). | ours |
| what a role has seen | The row of the seed (if any), followed by the row of every slot whose message has that role as either sender or receiver, preserving the order of the rows of the record. | LoST III-A |
| value that a role has seen for a parameter at keys | Given a non-key parameter *p*, a role, and a key map *K*: if *p* is external, the value of *p* in `seed`; otherwise, if *K* binds every key in the home of *p*, the value of *p* in any row seen by the role that binds *p* and agrees with *K* on every key in the home of *p*; otherwise, undefined (no value seen). | LoST III-A |
| candidate | The proposed parameter map for a message a role wishes to send: all given key values of the message, any given output values, and—for each non-key input—the value the sender has seen for that input at the candidate's keys (if any). | LoST III-E, Algorithm 3 |
| agrees | A row agrees with a candidate of a message if, for every parameter of the message bound in that row—excluding parameters adorned `nil` and non-key parameters adorned `out`—the candidate also binds that parameter and both values are equal (section 6). | departs: LoST III-E, Algorithm 3, lines 4 and 5 |
| knows | A role knows a parameter for a candidate if at least one row seen by that role binds the parameter and agrees with the candidate. | LoST III-E, Algorithm 3, lines 2 to 8 |

Note: Because a valid record stores each value at most once (section 9.1), a role can see at most one value for any parameter at a given key binding.

Note: A slot's row binds every parameter of its message except those adorned `nil`. References in later rules to a slot's `keys`, `in`, or `out` denote the subsets of its row corresponding to keys, non-key inputs, and non-key outputs respectively.

Note: In LoST, each agent maintains a local history of messages it has sent or received (LoST III-A); a single-agent record corresponds directly to that history.

Note: When a single record combines messages from multiple collocated agents, a role immediately sees every message addressed to it as soon as that message enters the record—equivalent to immediate synchronous delivery among collocated roles. This differs from independent per-agent records: a role may become enabled earlier, and a transaction may be refused due to an entry key mismatch from another role's unseen message (`EarlyKnowledge`, `OnlyOpen`, and `ForkEntry` in `docs/theory/peer_records_proofs.md`, section 7; verified empirically by `experiments/peer_records/draft_checks.py`).

Note: LoST compares a candidate against stored messages on every shared parameter (Algorithm 3, line 5), deferring conflicting non-key outputs to insertion time (Algorithm 1, lines 8–13). By excluding non-key outputs from `agrees`, a role that has already seen any value for an output immediately knows that output regardless of the candidate's proposed value, causing OUT-8 to return `refused` (`already known`) rather than reaching conflict detection.

### 9.4 Transaction outcomes

The engine's first function accepts a record and a transaction; its fifth function (section 9.9) accepts a record and a sent message. Both return an *outcome* JSON object.

**OUT-1.** Every outcome MUST be a JSON object containing an `outcome` member whose value is one of the five strings below, together with exactly the additional members listed for that value and no others. [ours]

| `outcome` | Meaning | Additional members |
|---|---|---|
| `accepted` | The message is valid and may be appended to the record. | `message`, `keys`, `in`, `out` |
| `duplicate` | An identical slot for this message already exists in the record. | none |
| `refused` | The sender is not currently enabled to send the message, or the message belongs to a different enactment or seed. | `reasons` |
| `malformed` | The transaction or sent message violates its structural or type schema. | `problems` |
| `conflict` | The record already holds a different value for at least one parameter of the message. | `collisions` |

**OUT-2.** The outcome of a transaction MUST be the first applicable status in this strict precedence order: `malformed` (OUT-4); `refused` due to entry key mismatch (OUT-7); `duplicate` (OUT-5); `refused` due to sender knowledge constraints (OUT-8); `conflict` (OUT-10); `accepted`. [LoST III-E, Algorithm 3]

**OUT-3.** In an `accepted` outcome: `message` MUST be the message name; `keys` MUST map every key of the message to its value; `in` MUST map every non-key input to its value (for a transaction, the value seen by the sender); and `out` MUST map every non-key output to its value. Every value MUST be in normal form (section 6). [ours]

Example:

```json
{"outcome": "accepted", "message": "Right", "keys": {"id": "R-1"}, "in": {}, "out": {"p": "from b"}}
```

#### Malformed

**OUT-4.** If a transaction violates any rule in section 9.2, the outcome MUST be `malformed`, and `problems` MUST be a non-empty array of problem objects, each having exactly two members: `problem` and `at`. [ours]

| `problem` | Meaning | `at` |
|---|---|---|
| `missing` | A required member is absent. | Path where the member belongs. |
| `not expected` | An unexpected member is present. | Path of the unexpected member. |
| `wrong type` | A value fails validation against its expected type. | Path of the invalid value. |
| `another protocol` | `protocol` does not match the protocol hash. | `["protocol"]` |
| `unknown message` | `message` is not a declared message name. | `["message"]` |

A *path* (`at`) is a JSON array of steps from the root of the transaction: strings denote object member names and 0-based integers denote array element indices.

Validation proceeds in four sequential stages; `problems` reports all errors discovered in the first stage that detects at least one error:

1. If the transaction is not a JSON object: report a single `wrong type` error at `[]`. Otherwise: report `missing` for each absent member among `protocol`, `message`, `keys`, and `out`, and `not expected` for each extra member.
2. If TRN-2 is violated: report `another protocol` at `["protocol"]`.
3. If TRN-3 is violated: report `unknown message` at `["message"]`.
4. Inspect `keys` and then `out`: if either is not a JSON object, report `wrong type` at that member; otherwise report `missing` for each required name absent under TRN-4/TRN-5 and `not expected` for each unexpected name. Then, for each required name present, report its first validation error (section 6.5) if its value fails type validation.

Example: Transaction missing `keys` and containing an extra member `extra`:

```json
{"outcome": "malformed",
 "problems": [{"problem": "missing", "at": ["keys"]}, {"problem": "not expected", "at": ["extra"]}]}
```

Note: Problem objects omit human-readable text, echoed input values, and expected type descriptions; callers can retrieve the offending value via `at` and the expected type from the protocol document.

#### Duplicate

**OUT-5.** If the record already contains a slot for the same message whose row equals the transaction on every key of the message and every non-key output—compared after normalization per section 6—the outcome MUST be `duplicate`. [LoST III-E, Algorithm 1, lines 5 to 6]

Note: Duplicate detection ensures idempotency: retrying a transaction whose prior acknowledgement was lost yields `duplicate` and leaves the record unchanged.

#### Refused

**OUT-6.** In a `refused` outcome, `reasons` MUST be a non-empty array of reason objects, each having exactly two members: `parameter` (a parameter name of the message) and `reason` (one of the five strings below). [ours]

| `reason` | Meaning | Source |
|---|---|---|
| `unknown` | Parameter is adorned `in`, and the sender does not know a value. | LoST III-A |
| `already known` | Parameter is adorned `out`, and the sender already knows a value. | LoST III-A |
| `must be unknown` | Parameter is adorned `nil`, and the sender knows a value. | LoST III-A |
| `another enactment` | Parameter is an entry key, and the record binds it to a different value. | ours |
| `another seed` | Parameter is a non-key external parameter, and `seed` binds it to a different value. | ours |

**OUT-7.** For every entry key of the message in a transaction or sent message: if the record already binds that key (via `seed` or `entry`) to a value not equal to the message's normalized value, the outcome MUST include a reason with that key and `another enactment`. If one or more such reasons arise, the outcome MUST be `refused`, and `reasons` MUST contain exclusively these reasons. [ours]

**OUT-8.** Construct the transaction's candidate from its key values, output values, and—for each non-key input—the value the sender has seen at those keys, evaluated over the rows the sender has seen. For each parameter of the message, emit a reason if and only if one of the three conditions below holds. If one or more reasons arise, the outcome MUST be `refused`, and `reasons` MUST contain exclusively these reasons. [LoST III-A; LoST III-E, Algorithm 3, lines 9 to 14]

| Adornment | Sender knowledge condition | `reason` |
|---|---|---|
| `in` | Sender does not know the parameter for the candidate | `unknown` |
| `out` | Sender knows the parameter for the candidate | `already known` |
| `nil` | Sender knows the parameter for the candidate | `must be unknown` |

Note: Each record tracks a single enactment with one binding per entry key (section 9.1); any transaction or sent message carrying another entry key value belongs to a different enactment and must be routed to that enactment's record.

#### Conflict

**OUT-9.** In a `conflict` outcome, `collisions` MUST be a non-empty array of collision objects, each having exactly three members: `parameter` (the conflicting parameter name), `message` (the message name of the colliding slot), and `keys` (the full key binding of that slot per section 9.1). [ours]

Example:

```json
{"outcome": "conflict",
 "collisions": [{"parameter": "p", "message": "Left", "keys": {"id": "R-1"}}]}
```

**OUT-10.** A slot in the record collides with a message on a parameter if and only if all five conditions below hold. For every slot and parameter on which a collision occurs, the outcome MUST include a corresponding collision object and no others; if at least one collision occurs, the outcome MUST be `conflict`. For a transaction, the message values are those of its candidate. [departs: LoST III-E, Algorithm 1, lines 8 to 13]

1. The parameter is neither a key nor external.
2. The message carries a value for the parameter (as an input or output).
3. The slot's row carries a value for the parameter.
4. The slot's row and the message have equal values for every key in the parameter's home.
5. Their values for the parameter are not equal.

Note: LoST performs conflict detection during message insertion for both sends and receives (Algorithm 1, invoked by Algorithm 3 at line 17), comparing messages on all keys they share. OUT-10 compares specifically on the parameter's home keys, catching conflicts across different rounds for a task-scoped parameter.

Note: Conflict detection checks value inequality rather than duplicate production: two distinct messages producing equal values for the same parameter do not trigger `conflict`. Static safety verification (section 8.3) prohibits second productions even when values coincide.

Note: On a single-agent record containing only messages sent or received by the sender, no transaction can ever yield `conflict`: any stored binding for an output parameter makes that parameter known to the sender, so OUT-8 refuses the transaction (`already known`) before OUT-10 is reached. Basis: proved in `docs/theory/peer_records_proofs.md`, section 2; verified empirically by `experiments/peer_records/draft_checks.py` across 20 protocols. This property does not hold for multi-agent shared records (`ThirdProducer` with two producers sharing one record).

Note: Collision objects intentionally omit the two conflicting values.

#### Seed mismatch on received messages

**OUT-12.** For every non-key external parameter of a sent message whose normalized value differs from the corresponding value in `seed`, the outcome MUST include a reason with that parameter name and `another seed`. [ours]

Note: OUT-12 applies only to received sent messages (RCV-5); transaction candidates automatically draw external parameter values from `seed`.

### 9.5 Computing the next record

The engine's second function accepts a record and an outcome returned for that record by the first function (section 9.4) or fifth function (section 9.9), and returns a record.

**ENG-1.** If the outcome is not `accepted`, the function MUST return the input record unchanged. [ours]

**ENG-2.** If the outcome is `accepted`, the function MUST return the unique valid record (satisfying section 9.1) containing all slots of the input record plus one additional slot for the outcome's message with the row formed from the outcome's `keys`, `in`, and `out`. The `protocol` and `seed` members MUST remain unchanged. [ours]

Note: UNI-1 guarantees uniqueness of the resulting record. The message name is inserted into the cell keyed by its cell keys, each non-external parameter value is stored in the cell keyed by its home's cell keys, and—when inserting the first slot—`entry` is populated with all non-external entry keys.

Note: Any value in the outcome already stored in the record is left as-is; because the outcome is `accepted` rather than `conflict` (OUT-10), it is guaranteed equal to the stored value.

Note: ENG-2 consults the protocol definition only for entry keys and parameter homes; it does not re-evaluate acceptance rules. A caller storing accepted outcomes can reconstruct the exact record from the first record by replaying them in any order.

Note: Behavior is defined only for an outcome produced by the first or fifth engine function for the same input record; behavior for arbitrary synthetic outcomes is undefined.

Basis of the uniqueness and placement note: proved in `docs/theory/compact_record_proofs.md`, section 4; verified empirically by `experiments/compact_record/draft_checks.py` and `tests/engine/test_section_9_reading.py`.

### 9.6 Message templates for a role

The engine's third function accepts a record and a role name, and returns an array of *message templates* (each a JSON object).

**TPL-1.** The role name MUST be a declared role of the protocol. Otherwise, the engine MUST refuse the call and MUST NOT return a template list. [ours]

When refusing an unknown role name, the engine returns `{"role": "refused", "rules": ["TPL-1"]}`.

**TPL-2.** Every message template MUST be a JSON object with exactly five members: `protocol` (the protocol hash), `message` (the name of a message sent by the role), `keys` (an object mapping every input key of the message to its value), `in` (an object mapping every non-key input of the message to its value), and `supply` (an array listing the names of all output parameters of the message). [ours]

**TPL-3.** The returned list MUST contain exactly one message template for each message *m* and input-key binding *K* satisfying all four conditions below, and no others: [LoST III-E, Algorithm 3; ours]

1. The sender of *m* is the specified role.
2. *K* maps each input key of *m* to a value appearing for that key in at least one row seen by the role.
3. For every non-key input of *m*, the role has seen a value at *K*.
4. Forming the candidate from *K*, the seen non-key input values from condition 3, and—for each entry key minted by *m* that the record already binds—that existing entry key value, no parameter of *m* produces a refusal reason under OUT-8.

Note: Because a record binds each entry key to a single value (section 9.1), any transaction supplying a different value for an already-bound minted entry key would be refused under OUT-7; condition 4 therefore tests the sole value the engine could accept. The template itself omits minted keys from `keys`, leaving the sender to supply them via `supply`.

Note: On a single-agent record, every accepted transaction corresponds to exactly one message template whose `message` and `keys` match the transaction and whose `in` matches the accepted outcome's `in`. Basis: proved in `docs/theory/peer_records_proofs.md`, section 8; verified empirically by `experiments/peer_records/draft_checks.py`.

Note: Conversely, a returned message template does not guarantee that an accepted transaction exists (for example, in `PartialPick`, a message mints two keys where the first key's type has only a single value already sent by that role; see `docs/theory/peer_records_proofs.md`, section 8).

Example: Role `c` has observed `Left` and is enabled to send `Round`, which mints key `r`:

```json
[{"protocol": "sha256:5f0c…", "message": "Round", "keys": {"id": "R-1"}, "in": {"p": "from a"}, "supply": ["r"]}]
```

Note: A caller constructs a transaction from a message template by copying `protocol`, `message`, and `keys` from the template and populating `out` with values for every parameter listed in `supply`.

Note: Minted keys do not appear in a template's `keys`; the sender supplies fresh values, and the engine validates freshness when evaluating the resulting transaction (OUT-8, OUT-10).

Note: Message templates expose only values that the queried role has already seen.

### 9.7 Completion check

The engine's fourth function accepts a record and returns `true` or `false`.

The following normative definitions are evaluated relative to a single record:

| Term | Definition | Source |
|---|---|---|
| task | A record has a task if at least one row of the record binds every entry key. | ours |
| binding | The restriction of a record row to the protocol's keys, for any row that binds at least one entry key. | ours |
| joined bindings | The smallest set containing every binding and closed under taking the union of any two members that agree on all keys they share. | ours |
| whole binding | A joined binding that binds every key of the protocol. | BSPL §2, "Uniqueness" |
| bound | A required parameter is bound in a whole binding if either (a) it is external (hence bound in `seed`), or (b) some row of the record binds the parameter and agrees with the whole binding on every key in the parameter's home. | LoST III-C |

**DON-1.** The function MUST return `true` if the record has a task and all three conditions below hold; otherwise, it MUST return `false`: [LoST III-C; ours]

1. The record has at least one whole binding.
2. Every required parameter is bound in every whole binding.
3. Every binding is extended by at least one whole binding (agreeing on every key of that binding).

Note: Because every record has at most one binding per entry key (section 9.1), all rows belong to the same enactment task, and every external parameter is automatically bound in every whole binding.

Note: Because every message includes every entry key (MSG-9), any non-empty record has a task. An empty record has a task if and only if the protocol declares external keys (which are then its sole entry keys and are bound by `seed`; see section 5.5).

Note: Condition 2 corresponds to LoST completeness (LoST III-C: every non-nilable parameter is bound). Condition 3 ensures no partial sub-scope (such as an unfinished round) remains dangling without completing into a whole binding.

Note: Completion reflects only the values currently present in the record, not whether further messages can be sent. Accepting an additional message (e.g., starting a new round) can transition DON-1 from `true` back to `false`.

Note: The engine emits no events on completion state changes; event streaming is outside this specification (section 3.3).

Note: DON-1 evaluates only the record provided. On an enactment record containing all sent messages, it reports global enactment completion. On a single agent's local record, it may return `false` when the enactment is globally complete (due to unobserved messages) or `true` when another agent has initiated an unseen round (`Purchase`, `UnseenRound` in `docs/theory/peer_records_proofs.md`, section 6(c)–(d)). Consistent with LoST III-G, protocols requiring an agent to know completion must declare an explicit notification message. For any record uniting the slots of multiple agents, DON-1 matches LoST's completion predicate across their histories even while messages remain in flight.

### 9.8 Deterministic ordering of output arrays

Every array returned by an engine has a unique canonical order derived strictly from names and record order, never from protocol document declaration order. "By name" refers to section 7.3 name ordering.

**ORD-1.** In a `refused` outcome, `reasons` MUST be ordered by `parameter` name. [ours]

**ORD-2.** In a `malformed` outcome, `problems` MUST be ordered as follows: in stage 1, all `missing` problems by name followed by all `not expected` problems by name; in stage 4, first the structural key problems for each top-level map (`keys`, then `out` for a transaction; `keys`, then `in`, then `out` for a sent message), ordered within each map as `missing` by name followed by `not expected` by name, and then the value validation errors for each top-level map in the same map order, ordered by parameter name within each map. [ours]

**ORD-3.** In a `conflict` outcome, `collisions` MUST be ordered by the colliding slot's position in the record (section 9.3), and within the same slot by `parameter` name. [ours]

Note: Record slot order is canonical (cell order then `messages` order per REC-22), independent of message arrival order. An earlier rule `ORD-4` specifying arrival order has been retired and will not be reused.

**ORD-5.** In a template list, templates MUST be ordered by `message` name. Templates for the same message MUST be ordered lexicographically by their input-key bindings, with input keys taken in canonical name order (the last key varying fastest), and values for each key ordered by their first appearance in the rows seen by the role (each distinct value once). Within each template, `supply` MUST be ordered by name. [ours]

### 9.9 Receiving a sent message

The engine's fifth function accepts a record and a *sent message* (a JSON object) and returns an outcome.

**RCV-1.** A sent message MUST be a JSON object with exactly five members: `protocol`, `message`, `keys`, `in`, and `out`. [ours]

**RCV-2.** `protocol` MUST equal the protocol hash, and `message` MUST be the name of a declared message of the protocol. [ours]

**RCV-3.** `keys` MUST be a JSON object with one member for each key of the message and no others; `in` MUST be a JSON object with one member for each non-key input of the message and no others; `out` MUST be a JSON object with one member for each non-key output of the message and no others. [ours]

**RCV-4.** Every value in `keys`, `in`, and `out` MUST be a valid value of its parameter's declared type (section 6). [ours]

**RCV-5.** The outcome MUST be the first applicable status in this strict precedence order: `malformed`, if any of rules RCV-1 through RCV-4 is violated; `refused`, if OUT-7 or OUT-12 yields one or more reasons (reporting exclusively those reasons); `duplicate`, if the record already contains a slot for the same message whose row equals the sent message on every key, input, and output (after normalization); `conflict` (OUT-10); `accepted`. [LoST III-E, Algorithms 1 and 2]

**RCV-6.** In an `accepted` outcome, `message`, `keys`, `in`, and `out` MUST equal those of the sent message with every value converted to normal form (section 6). [ours]

Validation errors for a `malformed` sent message follow the schema and four-stage procedure of OUT-4, checking the five members of RCV-1 in stage 1 and inspecting `keys`, `in`, and `out` in stage 4.

Example: A sent message constructed from the sender's `accepted` outcome for `Quote`:

```json
{"protocol": "sha256:5f0c…", "message": "Quote", "keys": {"id": "R-1"}, "in": {"item": "fig"}, "out": {"price": "5"}}
```

Note: A sent message carries the `message`, `keys`, `in`, and `out` members of the sender's `accepted` outcome plus `protocol`.

Note: Message reception ignores role knowledge: an agent can receive any sent message at any time (LoST III-D), including before receiving the message that originally produced one of its inputs.

Note: This function does not verify which role is receiving the message; the caller is responsible for routing each sent message to its intended receiver's record.

Note: Receiving an already-recorded message yields `duplicate` and leaves the record unchanged (LoST III-F). Receiving a message with `refused` (`another enactment`) indicates the message belongs to a different enactment record.

Note: Message transport and sender authentication are outside this specification (section 2).

### 9.10 Engine properties

The following invariants are descriptive properties (section 1.5), not implementation rules.

**UNI-1.** Let two valid records (satisfying section 9.1) have the same protocol and equal seeds. The two records are equal as JSON values if and only if they contain the exact same set of `(message, row)` slots (up to section 6 equality).

**UNI-2.** A *second production* is a pair of distinct sent messages both outputting the same parameter—for a non-key, with equal values on all keys in the parameter's home; for a key, with equal values on that key and on all keys shared by both messages. Suppose no second production is ever reached in an execution where each agent maintains a record with an equal seed, sends only transactions accepted by its engine, and receives sent messages at any later time, in any order, any number of times, or never. Then no received message ever produces `conflict` or `another seed`. Furthermore, for any set of agent records **sharing equal values for every entry key**, there exists a valid record (satisfying section 9.1) whose slots are the union of their slots; replaying the slots of any one record as sent messages into another in any order yields exclusively `accepted` or `duplicate`.

Note: By UNI-1, an agent's record—and therefore every engine function result, including all array orderings—is completely independent of message arrival order.

Note: Including the message name in UNI-1 is essential because distinct messages may share identical rows (for example, two messages `A` and `B` both carrying only key `t` yield distinct records: `A` is `duplicate` on the first and `accepted` on the second).

Basis of `UNI-1`: proved in `docs/theory/compact_record_proofs.md`, sections 2 and 3 (also refuting a message-name-free formulation via `NameOnly`); verified empirically by `experiments/compact_record/draft_checks.py` across 2,779 records under three message orderings. Order independence of engine acceptance/refusal decisions was also proved for slot-list records in `docs/theory/peer_records_proofs.md`, section 3.

Basis of `UNI-2`: proved in `docs/theory/peer_records_proofs.md`, sections 5(a) and 6. The bolded condition on equal entry keys is both necessary and sufficient. Verified empirically by `experiments/peer_records/draft_checks.py` across walks of 20 protocols with two values per parameter.

Note: Without the equal-entry-keys hypothesis, `UNI-2` fails: in `ForkEntry` (`docs/theory/peer_records_proofs.md`, section 6), no second production occurs across 313 states, yet 40 states yield two distinct entry key bindings across agents.

Note: The condition "no second production is reached" defines safety in section 8.3. The reference verifier's `transfer` check is sound for safety across any number of enactments (thanks to MSG-9 ensuring messages of distinct enactments never share all home or message keys), though not complete: `PartialPick` and `PartialPickW` (`docs/theory/enactment_key_proofs.md`, sections 4(c), 5(a)–(b)) reach no second production across 9 states yet are conservatively rejected by `transfer`. Basis: formal proof; verified empirically by `experiments/enactment_key/check.py`.

## 10. Conformance vector format

A conformance *vector* is a JSON object specifying a test input and the expected response of a conforming implementation. Vectors are grouped into vector files.

This section defines no additional rules; pass/fail criteria are established by CONF-2, CONF-5, CONF-7, and CONF-9.

### 10.1 Vector files

A vector file is a JSON object with the following members:

| Member | Content |
|---|---|
| `description` | Human-readable description of the test suite. |
| `vectors` | Array of vector objects. |
| `protocols` | Engine vector files only: an object mapping protocol names to protocol document `body` objects (section 7). |

Every vector carries a unique `name` string within its file.

Vector files have a maximum nesting depth of 64 (matching DOC-5), ensuring any parser capable of reading protocol documents can parse vector files.

### 10.2 Loader vectors

| Member | Content |
|---|---|
| `name` | Vector name. |
| `document` | Protocol document as a JSON value. |
| `text` | Alternative to `document`: raw document text as a JSON string, used when the defect is lexical/syntactic or exceeds the JSON nesting depth limit. |
| `answer` | `"accepted"` or `"refused"`. |
| `breaks` | Present only when `answer` is `"refused"`: array of every rule identifier violated by the input. |

A loader passes an `"accepted"` vector by accepting the input, and passes a `"refused"` vector by refusing the input with one or more rule identifiers from `breaks` and no others (CONF-7).

### 10.3 Compiler vectors

| Member | Content |
|---|---|
| `name` | Vector name. |
| `charter` | Charter source text as a JSON string. |
| `answer` | `"accepted"` or `"refused"`. |
| `breaks` | Present only when `answer` is `"refused"`: array of every rule identifier violated by the charter or its protocols. |
| `documents` | Optional when `answer` is `"accepted"`: an object mapping each declared protocol name to the exact protocol document emitted by a conforming compiler (section 15). |

A compiler passes an `"accepted"` vector if it accepts the charter and—when `documents` is present—emits exactly one protocol document per key in `documents` (and no others), each JSON-equal to the expected document (CONF-5). A compiler passes a `"refused"` vector by refusing the charter with one or more rule identifiers from `breaks` and no others (CONF-9).

Note: Document comparison uses section 6.7 JSON equality; object member order is ignored.

### 10.4 Engine vectors

Each engine vector tests a single invocation of one section 9 function with all required arguments:

| Member | Content |
|---|---|
| `name` | Vector name. |
| `rules` | Array of section 9 rule identifiers exercised by this vector. |
| `protocol` | Name of a protocol defined under the file's `protocols` map. |
| `function` | Target function: `outcome` (section 9.4), `next record` (section 9.5), `templates` (section 9.6), `done` (section 9.7), or `received` (section 9.9). |
| inputs | `record`, plus: `transaction` (for `outcome`), `outcome` (for `next record`), `role` (for `templates`), no additional argument (for `done`), or `sent` (for `received`). |
| `answer` | Expected JSON return value, or the string `"refused"`. |
| `breaks` | Present only when `answer` is `"refused"`: array of every rule identifier violated by `record` or `role`. |

An engine passes a vector when its return value equals `answer` under section 6.7 JSON equality (CONF-2). When `answer` is `"refused"`, the engine passes if it refuses the input (REC-10, TPL-1) and reports one or more rule identifiers from `breaks` and no others.

Example:

```json
{"name": "conflict: a second value from a sender that has not seen the first",
 "rules": ["OUT-9", "OUT-10", "OUT-2"],
 "protocol": "Race",
 "function": "outcome",
 "record": {"protocol": "sha256:957e…", "seed": {"id": "R-1"}, "entry": {},
            "cells": [{"keys": {}, "values": {"p": "from a"}, "messages": ["Left"]}]},
 "transaction": {"protocol": "sha256:957e…", "message": "Right", "keys": {"id": "R-1"}, "out": {"p": "from b"}},
 "answer": {"outcome": "conflict", "collisions": [{"parameter": "p", "message": "Left", "keys": {"id": "R-1"}}]}}
```

Note: Engine vectors are self-contained and mutually independent, allowing implementers to validate one engine function at a time.

Note: Protocols in engine vector files omit verdicts and need not be safe; verdict checks belong to loaders (CONF-4), not engines.

## Appendix A. Departures from BSPL and LoST

This appendix is informative. It summarizes where this specification diverges from the foundational BSPL and LoST papers and records the rationale for each departure (section 1.7).

### A.1 Reference papers

| Tag | Citation |
|---|---|
| BSPL | Munindar P. Singh. "Information-Driven Interaction-Oriented Programming: BSPL, the Blindingly Simple Protocol Language". Proceedings of the 10th International Conference on Autonomous Agents and Multiagent Systems (AAMAS 2011), Taipei, pages 491 to 498. |
| LoST | Munindar P. Singh. "LoST: Local State Transfer. An Architectural Style for the Distributed Enactment of Business Protocols". Proceedings of the IEEE International Conference on Web Services (ICWS 2011), pages 57 to 64. |

Citations within rules use the following notation:

| Notation | Meaning |
|---|---|
| BSPL §*n* | Section *n* of the BSPL paper (a quoted title denotes a named paragraph within that section). |
| BSPL L*n* | Syntax production line *n* in section 3 of the BSPL paper. |
| LoST III-*X* | Subsection *X* of section III of the LoST paper. |
| LoST III-E, Algorithm *n* | Algorithm *n* in subsection III-E of the LoST paper. |

### A.2 Normative rules that depart

Every rule tagged `[departs: …]` (section 1.4) is listed below:

| Rule | BSPL / LoST | This specification | Rationale |
|---|---|---|---|
| MSG-3 | BSPL L₄: parameter adornments are optional; unadorned parameters can act as `in` or `out` depending on context (BSPL §3.5.2). | Every message parameter carries exactly one explicit adornment (`in`, `out`, or `nil`). | In BSPL, enclosing protocol references resolve omitted adornments. A compiled Charter protocol document is standalone and contains no protocol references, leaving nothing to resolve an omitted adornment. |
| MSG-9 | BSPL L₃: a message must include at least one protocol key. LoST III-C: a message's key is the subset of protocol keys it carries. | Every message must include every entry key of the protocol. | Entry key values uniquely identify the enactment of every message, allowing each agent to partition state cleanly into isolated per-enactment records. |
| REC-3 | BSPL §3.3: a protocol declaring an `in` parameter obtains its value from an enclosing protocol; standalone enacted protocols have no public `in` parameters (BSPL §4). | Protocols declaring external (`in`) parameters may be enacted directly, with external values supplied via `seed`. | Allows a protocol to function as a self-contained unit within a larger system without requiring an enclosing wrapper protocol solely to supply external context. |
| OUT-10 | LoST III-E, Algorithm 1, lines 8–13: insertion rejects a message when the local store already holds a message agreeing on all shared keys with a different value for a shared parameter. | Conflict checks occur at both send and receive, comparing stored values specifically on the parameter's home keys. | Because a parameter holds a single value per binding of its home (section 9.1), comparing on home keys catches conflicting task-level values carried across distinct rounds (`TwoCarriers` in `docs/theory/peer_records_proofs.md`). |

### A.3 Architectural differences

The table below summarizes broader architectural differences spanning multiple `[ours]` rules:

| Topic | BSPL / LoST | This specification | Reference | Rationale |
|---|---|---|---|---|
| Enactment state representation | Each agent runs an adapter maintaining a mutable local store with one relation per sent/received message (LoST III-B, III-C, III-E). | A pure, caller-managed JSON record holds the seed, entry keys, and cells storing each parameter value once at its home alongside observed message names; engines retain no state between calls. | CONF-3, section 9.1, ENG-2 | Makes the engine stateless and storage-agnostic while deduplicating parameter values so record size grows only with newly bound values rather than repeating inputs on every message. |
| State validation | Adapters maintain store invariants implicitly via Algorithm 1 without specifying an external store schema (LoST III-E). | Callers pass the record on every invocation, and engines validate and refuse structurally invalid records. Cell layout enforces uniqueness by construction, while REC-20/21 verify value–message consistency. | REC-10, REC-20, REC-21, REC-22 | Because callers own, serialize, and may merge records outside the engine, defensive schema validation is required at the engine boundary. |
| Message transport | Adapters read and write agent queues, forward sent messages, deliver incoming messages, and notify senders on rejection (LoST III-B, III-E, Algorithms 2–3). | Engines perform no I/O and return pure JSON outcomes; callers handle transport, delivery, and error handling. | CONF-3, OUT-1, RCV-5, section 2 | Keeps the core engine completely portable and transport-independent. |
| Per-role visibility | Each role tracks its own history of sent and received messages with asynchronous delivery (LoST III-A, III-D; BSPL §4). | Matches asynchronous per-agent peer records via section 9.9, while also permitting callers to collocate multiple agents in a single record (yielding immediate delivery among collocated roles). | section 9.3, section 9.9 | Preserves decentralized peer semantics by default while accommodating single-process runtimes that execute multiple roles together. |
| Enactment scoping | Each message relation stores tuples for all enactments, distinguished by key values (LoST III-C). | Each record scopes a single enactment with one binding per entry key; messages for other enactments are refused (`another enactment`). | REC-15, OUT-7 | Keeps per-enactment records compact and archivable instead of passing the entire historical database into every engine call. |
| External context | No external seed (see A.2, REC-3). | `seed` binds external parameters; received messages with mismatched non-key external values are refused (`another seed`). | REC-3, OUT-12 | Agents initialized with different seeds cannot share an enactment and their records have no valid union (section 9.10). |
| Non-key input values | Senders supply all `in` values; adapters check them against local knowledge (LoST III-E, Algorithm 3). | Transactions supply only input keys and outputs; the engine populates non-key `in` values from what the sender has seen. | TRN-4, TRN-5, OUT-3, OUT-8 | Eliminates spurious input-mismatch errors because a valid record stores at most one value per parameter at its home (section 9.1). |
| Sender knowledge of outputs | Agreement compares stored messages against the candidate on all shared parameters including outputs (LoST III-E, Algorithm 3, lines 4–5). | `agrees` excludes non-key outputs and `nil` parameters. | section 9.3 ("agrees"), OUT-8 | Any sender that has already observed a value for an output immediately receives `refused` (`already known`) regardless of the value proposed, rather than passing Algorithm 3 and failing on insertion. |
| Enabled message discovery | Adapters test candidate messages and expose store state to the agent's reasoner; section III defines no template enumeration API (LoST III-B, III-E). | Engines provide `templates` returning every message a role can currently send along with its known keys and inputs. | TPL-1, TPL-2, TPL-3 | Allows agents (especially LLM or tool-driven agents) to discover valid actions directly without trial-and-error probing. |
| Protocol composition | Protocols may reference sub-protocols recursively; messages are atomic protocols (BSPL L₂, BSPL §3.2). | Compiled Charter protocol documents are flat (messages only). Composition (`include` and `aliases`) lives in AIL charters (Part II) and is flattened at compile time. | PRO-2; Part II, sections 14–15 | Isolates engines and verifiers from charter syntax evolution. |
| Parameter typing | Protocols place no type constraints on parameter values (BSPL §2, "Separating structure from meaning"). | Every parameter has a declared type; engines validate types, normalize values, and inspect values solely for type membership and equality. | section 6, TRN-6, OUT-4 | Deterministic cross-engine conformance (CONF-2) requires unambiguous value normalization and equality, which depends on types. |
| Pre-execution verification | Papers recommend static safety analysis ensuring single-role control over competing outputs (BSPL §4; LoST III, III-A). | Loaders refuse protocol documents lacking a safe verdict; engines additionally detect value conflicts (`conflict`) at runtime on every protocol. | CONF-4, OUT-10, section 8.3 | Engines cannot retract accepted messages and no single agent observes every second production; upfront verification prevents races before deployment. |
| Completion testing | An enactment is complete when every non-nilable parameter is bound (BSPL §2, "Integrity"; LoST III-C); LoST defines no completion API and does not require agents to detect completion (LoST III-G). | Engines expose `done` over any given record (matching LoST semantics on the union of all agents' records per section 9.10) and additionally require every partial key binding to extend to a whole binding. | DON-1, section 9.7, section 9.10 | Gives callers an explicit, deterministic completion predicate, while noting that completion is non-monotonic and may revert to `false` if a new round starts. |

Note: Three behaviors match LoST directly despite occasionally appearing unfamiliar: an agent may receive messages in any order, even prior to the message that produced an input (LoST III-D); duplicate deliveries are idempotent no-ops (LoST III-F); and two messages outputting equal values for the same parameter do not trigger a runtime insertion conflict—prohibiting second productions is a static protocol safety property.

Note: Rules tagged with a paper citation directly implement the cited semantics—for example, OUT-5 implements the duplicate check of LoST III-E Algorithm 1 lines 5–6, and RCV-5 implements Algorithms 1 and 2 (inserting received messages without checking receiver knowledge).

# Part II. Agent Interaction Language

## 11. Scope

Part II specifies Agent Interaction Language (AIL), the surface syntax in which authors write protocol *charters*, and defines how a compiler translates a charter into Charter protocol documents.

Part II builds upon the terminology and protocol model of Part I.

Constraints and graph projection are outside AIL; charters contain no syntax or blocks for them.

## 12. Conformance

One class of implementation can conform to Part II:

| Class | Description |
|---|---|
| Compiler | An implementation that validates an AIL charter and compiles it into Charter protocol documents. |

**CONF-5.** For every compiler conformance vector containing a `documents` member, a compiler MUST emit one protocol document for each protocol declared in the charter, each equal (under section 6.7 JSON equality) to the expected document in the vector. [ours]

**CONF-6.** A compiler MUST refuse any charter if any protocol declared in it violates a rule of section 5. [ours]

**CONF-8.** A compiler MUST refuse any charter text that violates a rule of section 14. [ours]

**CONF-9.** Whenever a compiler refuses a charter, its response MUST include one or more rule identifiers, and every reported identifier MUST correspond to a rule violated by the charter text or by a protocol declared within it. [ours]

When refusing a charter, a compiler returns `{"charter": "refused", "rules": [...]}`, with `rules` formatted as specified for loaders in section 3.1.

A compiler that accepts a charter emits the protocol documents specified in section 15 (CMP-1).

Note: When a protocol violates a section 5 rule, compilers report the same rule identifier as loaders, ensuring uniform diagnostics across the toolchain.

Note: A compiler is not required to report every violated rule, and this specification imposes no check ordering. A refusal vector lists every rule violated by its input; a compiler passes if its response reports one or more of those rules and no others.

Note: A charter failing to match the grammar in Appendix B violates CHA-1. Compilers report the specific violated section 14 rule identifier rather than CONF-8.

Note: Compiler refusal objects omit prose diagnostics and source coordinates; implementations may display line/column numbers and human-readable explanations to users.

## 13. Terms of Part II

| Term | Definition | Section |
|---|---|---|
| alias | The local prefix under which one protocol is included inside another protocol. | 14.6 |
| annotation | Metadata attached to a binding after its type using `@`, either built-in or user-declared. | 14.3 |
| binding | A parameter declaration within a protocol's `bindings` block. | 14.3 |
| charter | An AIL source text declaring types, kinds, annotations, role types, and protocols. | 14 |
| compiler | Software that validates an AIL charter and produces Charter protocol documents. | 12 |
| composite | A protocol that includes one or more other protocols. | 14.6 |
| entry | A key–value attribute inside a `roleType` declaration, or an aliasing rule inside an `aliases` block. | 14.4, 14.6 |

## 14. The charter

A charter is a single self-contained source text consisting of top-level declarations (Appendix B). Every reference in a charter must resolve to a declaration within that same charter; no external imports are defined by the language.

Note: External build tools may concatenate multiple source files into one charter before compilation; the rules of this section apply to the resulting combined charter text.

### 14.1 Top-level declarations

| Declaration | Purpose |
|---|---|
| `type T = …;` | Declares a named type alias (section 14.2). |
| `kind K;` | Declares a reference target kind (section 6.2). |
| `annotation n;` | Declares a custom binding annotation (section 14.3). |
| `roleType R …` | Declares a role type (section 14.4). |
| `protocol P { … }` | Declares a protocol (sections 14.5 and 14.6). |

Top-level declarations may appear in any order, and identifiers may be referenced before their point of declaration.

**CHA-1.** A charter MUST match the `charter` production of Appendix B completely, from its first character to its last. [ours]

**CHA-2.** A charter MUST NOT declare duplicate type names, duplicate kind names, duplicate annotation names, or duplicate protocol names. [ours]

**CHA-3.** Neither a declared type nor a declared kind MUST share the name of any built-in scalar (TYP-1), and no name MUST be declared as both a type and a kind. [ours]

Note: Role types, protocols, and types occupy separate namespaces—for example, a role type and a type (or a protocol and a type) may share a name. Only types and kinds share a namespace.

Note: Duplicate role type declarations violate ROL-2 (enforced via CHA-14).

Note: Doc comments (`///`, Appendix B.3) immediately preceding a message become that message's instruction text (section 15.5). Doc comments preceding top-level declarations have no semantic effect and are discarded by the compiler.

### 14.2 Type expressions

Type expressions follow Appendix B.5 and map to the type kinds of section 6.2 as follows:

| Syntax | Type kind |
|---|---|
| Scalar name (e.g., `String`) | That built-in scalar. |
| `Decimal(p, s)` | Scalar `Decimal` with precision *p* and scale *s*. |
| Declared type name | The underlying type of that declaration (expanded in place). |
| `Ref<K>` | Reference to kind *K*. |
| `{ f: T; g: U; }` | Struct with fields *f* of type *T* and *g* of type *U*. |
| `"a" \| "b"` | Enumeration with the listed string values in written order. |
| `T?` | Optional type of *T*. |
| `T[]` | List type of *T*. |

**CHA-4.** Every identifier written in type position MUST name either a built-in scalar or a type declared in the charter. [ours]

**CHA-5.** A declared type MUST NOT reference itself, directly or transitively through other declared types. [ours]

**CHA-6.** In `Ref<K>`, *K* MUST be the name of a kind declared in the charter. [ours]

**CHA-7.** A parameterized `Decimal(...)` expression MUST take exactly two arguments, and each argument MUST consist solely of ASCII digits. [ours]

**CHA-8.** Every type expression in a charter—including declared types not referenced by any binding—MUST satisfy TYP-2, TYP-3, and TYP-4. [ours]

Note: Bare `Decimal` (without parentheses) denotes unbounded `Decimal`. `Decimal()` violates CHA-7; `Decimal(2, 5)` satisfies CHA-7 but violates TYP-2.

Note: Kind names are not valid type expressions: given `kind Draft;`, writing `x: Draft;` violates CHA-4, whereas `x: Ref<Draft>;` is a valid reference type.

Example:

```
kind Draft;
type Money = Decimal(12, 2);
type Line = { item: Ref<Draft>; price: Money; note: String?; };
```

### 14.3 Bindings and annotations

A binding declares one protocol parameter—its name, type, and marks (section 5.3). Annotations follow the type as `@name` or `@name(argument)`.

The six built-in annotations correspond directly to the parameter marks of section 5.3:

| Annotation | Effect on parameter |
|---|---|
| `@key` | Marks the parameter as a key. |
| `@external` | Marks the parameter as external. |
| `@private` | Marks the parameter as private. |
| `@nilable` | Marks the parameter as nilable. |
| `@personal` | Marks the parameter as personal data. |
| `@role(R)` | Attaches the mark "role *R*". |

Custom annotations are declared via `annotation n;`. They carry no protocol-engine semantics and are emitted into the protocol document `head` along with their arguments (section 15.5).

**CHA-9.** No declared annotation MUST be named `key`, `external`, `private`, `nilable`, `personal`, or `role`. [ours]

**CHA-10.** Every annotation applied to a binding MUST be either a built-in annotation or an annotation declared in the charter. [ours]

**CHA-11.** No binding MUST carry the same annotation more than once. [ours]

**CHA-12.** `@key`, `@external`, `@private`, `@nilable`, and `@personal` MUST NOT take an argument. `@role` MUST take an argument consisting of a single `name` token (Appendix B.3). [ours]

**CHA-13.** If a declared annotation has an argument, the text inside parentheses MUST be a single valid JSON value (RFC 8259) satisfying DOC-2, DOC-3, and DOC-4, and MUST NOT be `null`. [ours]

Note: An argumentless declared annotation is written `@n`; writing `@n(null)` violates CHA-13.

Example:

```
annotation retention;

bindings {
  id: String @key;
  email: String @personal @retention({"days": 30});
  reviewer: String @role(reviewer);
}
```

### 14.4 Role types

`roleType R` declares role type *R*. If `extends B` is specified, *R* extends *B*; otherwise, *R* implicitly extends `Agent`.

A `roleType` may include an attribute block `{ name: value; }`. Entries carry no protocol-engine semantics and are emitted into the protocol document `head` (section 15.5).

An entry value may be a string literal, number literal, or bare identifier (`name`): `true` and `false` map to JSON booleans, and any other bare identifier maps to a JSON string containing its exact characters.

**CHA-14.** Every role type declared in a charter—including those unused by any role—MUST satisfy ROL-2 and ROL-3. [ours]

**CHA-15.** No `roleType` declaration MUST contain two entries with the same name. [ours]

Note: `mode: fast;` and `mode: "fast";` produce the identical entry value `"fast"`; `mode: null;` produces the string `"null"`.

### 14.5 Protocols

A `protocol` block contains items (Appendix B.4): `roles`, `bindings`, and `messages` declare roles, parameters, and messages respectively. Multiple blocks of the same kind may appear in one protocol; their declarations are combined.

| Declaration | Meaning |
|---|---|
| `r: T;` in `roles` | Declares role *r* with role type *T*. |
| `p: T @a;` in `bindings` | Declares parameter *p* with type *T* and marks given by its annotations (section 14.3). |
| `s -> r.M { in p; out q; nil x; }` in `messages` | Declares message *M* from sender *s* to receiver *r* with adornments `in p`, `out q`, and `nil x`. |

Every protocol declared in a charter must satisfy all section 5 rules (CONF-6) and rules TYP-1 through TYP-5 (TYP-6), including protocols declared solely to be included by other protocols.

**CHA-16.** For every protocol declared in a charter, the compiled protocol document defined in section 15 MUST satisfy all rules of section 7. [ours]

Note: A charter violates CHA-16 if, for instance, a role type entry contains an overflowing numeric literal (DOC-3) or a deeply nested annotation argument causes the resulting document to exceed nesting depth 64 (DOC-5).

### 14.6 Protocol composition

A protocol may include other protocols declared in the same charter via `include P as a;`, which incorporates protocol *P* under alias *a*. A protocol containing one or more `include` items is a *composite*.

Before aliasing, a composite contains:

- every role, parameter, and message declared directly inside the composite, under its declared name;
- every role, parameter, and message of each included protocol, with member *x* of the protocol included as *a* renamed to `a.x`.

Included messages retain their sender, receiver, and parameter references, all rewritten to their prefixed names in the composite. Included parameters carrying a `role R` mark likewise have *R* rewritten to its composite name.

An `aliases` entry `n: m1 | m2;` merges the listed members into a single member named *n* in the composite. Included members are written `a.x`; locally declared members are written `x`. If the composite directly declares a role or parameter already named *n*, that declaration is automatically merged into the entry as well. Multiple `aliases` entries sharing the same target name *n* are combined into one merge group.

**CHA-17.** Every protocol named in an `include` item MUST be declared in the charter. [ours]

**CHA-18.** A protocol MUST NOT include itself, directly or transitively. [ours]

**CHA-19.** No two `include` items in the same protocol MUST use the same alias. [ours]

**CHA-20.** Every member referenced in an `aliases` entry MUST resolve unambiguously to a single role or a single parameter: if written `a.x`, *a* MUST be an `include` alias of the composite and *x* MUST be the name of either a role or a parameter of that included protocol (not both); if written `x`, *x* MUST be the name of either a role or a parameter directly declared by the composite (not both). [ours]

**CHA-21.** All members merged by a single `aliases` entry MUST be either all roles or all parameters. [ours]

**CHA-22.** No member MUST appear in more than one `aliases` entry. [ours]

**CHA-23.** Whenever multiple roles are merged into one, their role types MUST be totally ordered under inheritance: for every pair of merged roles, either their role types are identical or one extends the other (directly or transitively). [ours]

**CHA-24.** Whenever multiple parameters are merged into one, all four conditions below MUST hold: [ours]

- For every pair of merged parameters, either their types are identical or one is the optional wrapper of the other.
- Either every merged parameter is a key, or none is a key.
- If two merged parameters carry a `role` mark, both referenced roles resolve to the same role name in the composite.
- If two merged parameters carry the same declared annotation, either both omit an argument or their arguments are JSON-equal.

Note: Both the composite as a whole and every included sub-protocol individually must satisfy section 5 (section 14.5).

Note: Included protocols may themselves be composites, yielding multi-segment prefixed names such as `a.b.x`.

Example: Composing two protocols and unifying their shared key and role:

```
protocol Both {
  include Collect as collect;
  include Review as review;

  aliases {
    itemId: collect.itemId | review.itemId;
    owner: collect.collector | review.requester;
  }
}
```

The resulting composite contains the unified parameter `itemId` and unified role `owner`, while unmerged members retain their alias prefixes (e.g., `collect.source`, `review.Decide`).

## 15. Compiler output

A compiler emits one Charter protocol document (section 7) for each protocol declared in a valid charter. This section defines the exact mapping from charter declarations to protocol documents.

**CMP-1.** For every protocol declared in a charter, a compiler MUST emit one protocol document containing no `verdicts` member in its `head`. [ours]

Note: Verdicts are produced separately by a verifier (section 8) and inserted into `head.verdicts` prior to loading.

### 15.1 Roles and role types

**CMP-2.** The `body` MUST list every role of the protocol with its declared role type. `body.roleTypes` MUST declare every non-`Agent` role type used by any role in the protocol, together with every ancestor role type transitively extended by them (excluding `Agent`), and MUST declare no other role types. [ours]

### 15.2 Parameters and types

**CMP-3.** The `body` MUST list every parameter of the protocol with its resolved type and marks as declared in the charter. [ours]

**CMP-4.** Every type in `body` MUST match the section 14.2 mapping. Named declared types MUST be expanded in place by their definitions (declared type names never appear in the document). Parameterized `Decimal` precision and scale MUST be encoded as JSON numbers equal to the parsed decimal integers. [ours]

**CMP-5.** `body.kinds` MUST declare every kind referenced by any `Ref<K>` type within the protocol's parameters and MUST declare no other kinds. [ours]

Note: `Decimal(012, 2)` and `Decimal(12, 2)` compile to the identical type object (`precision: 12`, `scale: 2`).

### 15.3 Messages

**CMP-6.** The `body` MUST list every message of the protocol with its sender, receiver, and adorned parameter lists (`in`, `out`, `nil`). [ours]

### 15.4 Composite protocols

Composite members carry the prefixed and aliased names defined in section 14.6. When an `aliases` entry merges multiple members into one, the resulting unified member's properties are computed as follows:

| Property | Merged member value |
|---|---|
| Role type (roles) | The most specific role type—the one that equals or extends every other merged role's type. |
| Type (parameters) | The optional type if any merged parameter has the optional type; otherwise, the shared type. |
| Key | Key if and only if every merged parameter is a key. |
| External | External if and only if every merged parameter is external. |
| Private | Private if and only if every merged parameter is private. |
| Nilable | Nilable if and only if every merged parameter is nilable. |
| Personal | Personal if at least one merged parameter is personal. |
| Role *R* | Carries the mark if at least one merged parameter carries it. |
| Declared annotations | Union of all declared annotations across merged parameters, preserving each annotation's argument. |

**CMP-7.** The `body` of a composite protocol MUST contain the members and names specified in section 14.6, with merged members resolved according to the table above. [ours]

### 15.5 The head

**CMP-8.** The `head` MUST contain `hash` (DOC-13) plus the optional members listed below whenever their inclusion condition holds, and MUST contain no other members. [ours]

| Member | Content | Inclusion condition |
|---|---|---|
| `roleTypes` | Object mapping each role type declared in `body` that has one or more entries to its entry map (section 14.4). | Present if and only if at least one role type in `body` has an entry. |
| `instructions` | Object mapping each message whose normalized doc comment text is non-empty to that string. | Present if and only if at least one message has non-empty doc comment text. |
| `annotations` | Object mapping each parameter carrying one or more declared annotations to an object of those annotations (using `null` for argumentless annotations). | Present if and only if at least one parameter carries a declared annotation. |

A message's doc comment text is normalized by stripping the leading `///` and trimming leading/trailing whitespace from each `doc` line, joining the lines with single line feeds (U+000A), and trimming leading/trailing whitespace from the combined result.

Example: The charter

```
roleType Human { interactive: true; }
annotation retention;

protocol Signup {
  roles { visitor: Human; site: Agent; }
  bindings { id: String @key; email: String @personal @retention({"days": 30}); }
  messages {
    /// Ask for an account.
    visitor -> site.Ask { out id; out email; }
  }
}
```

compiles to a protocol document with the following `head` (hash abbreviated):

```json
{"hash": "sha256:…",
 "roleTypes": {"Human": {"interactive": true}},
 "instructions": {"Ask": "Ask for an account."},
 "annotations": {"email": {"retention": {"days": 30}}}}
```

## Appendix B. Charter grammar

This appendix is normative. It defines the formal lexical and syntactic grammar of an AIL charter; semantic rules and compilation are specified in sections 14 and 15.

A source text is syntactically valid if and only if the `charter` production matches the entire text from its first character to its last.

### B.1 Notation

| Notation | Meaning |
|---|---|
| `"abc"` | Exact literal character sequence `abc`. |
| `A B` | Sequence: `A` followed by `B`. |
| `A \| B` | Alternation: `A` or `B`. |
| `[ A ]` | Optional: zero or one occurrence of `A`. |
| `{ A }` | Repetition: zero or more occurrences of `A`. |
| `( A )` | Grouping. |

### B.2 Whitespace and comments

Productions in B.4 and B.5 operate over sequences of tokens, where each token is either a quoted terminal in B.4/B.5 or a lexical token defined in B.3.

Whitespace and comments may appear before the first token, between any two tokens, and after the last token, but never inside a token.

| Construct | Definition |
|---|---|
| White space | Space (U+0020), horizontal tab (U+0009), carriage return (U+000D), or line feed (U+000A). No other characters count as white space. |
| Line comment | `//` not immediately followed by a third `/`, extending through the end of the line. |
| Block comment | `/*` extending through the first subsequent `*/`. Block comments do not nest. |

Note: `///` introduces a `doc` token (B.3) and is not skipped as a comment.

### B.3 Tokens

```
letter        = "A" … "Z" | "a" … "z"
digit         = "0" … "9"

name          = letter { letter | digit | "_" }
number        = [ "-" ] digit { digit } [ "." digit { digit } ]
string        = a string of JSON (RFC 8259, section 7)
doc           = "///" { any character except the line feed }

argument      = "(" { argument-part } ")"
argument-part = quoted | argument | any character except `"`, `(` and `)`
quoted        = `"` { "\" any character | any character except `"` and "\" } `"`
```

Every alphabetic quoted terminal in B.4 or B.5 is a keyword: `type`, `kind`, `annotation`, `roleType`, `extends`, `protocol`, `roles`, `bindings`, `messages`, `include`, `as`, `aliases`, `in`, `out`, `nil`, `Ref`, and `Decimal`. A keyword matches only when not immediately followed by a letter, digit, or `_`.

Keywords are contextual (not reserved): any keyword may also be used as a `name`.

The multi-character tokens `->`, `[]`, and `///` permit no internal whitespace.

Note: An `argument` captures balanced parentheses from `(` to its matching `)`, ignoring parentheses inside `quoted` string literals. Section 14.3 specifies the semantics and validation of the captured text.

### B.4 Declarations

```
charter         = { declaration }
declaration     = type-decl | kind-decl | annotation-decl | role-type-decl | protocol

type-decl       = { doc } "type" name "=" type ";"
kind-decl       = { doc } "kind" name ";"
annotation-decl = { doc } "annotation" name ";"

role-type-decl  = { doc } "roleType" name [ "extends" name ] [ "{" { entry } "}" ]
entry           = name ":" literal ";"
literal         = string | number | name

protocol        = { doc } "protocol" name "{" { item } "}"
item            = roles | bindings | messages | include | aliases

roles           = "roles" "{" { role } "}"
role            = name ":" name ";"

bindings        = "bindings" "{" { binding } "}"
binding         = name ":" type { annotation } ";"
annotation      = "@" name [ argument ]

messages        = "messages" "{" { message } "}"
message         = { doc } name "->" name "." name "{" { parameter } "}"
parameter       = ( "in" | "out" | "nil" ) name ";"

include         = "include" name "as" name ";"
aliases         = "aliases" "{" { alias } "}"
alias           = name ":" dotted-name { "|" dotted-name } ";"

dotted-name     = name { "." name }
```

`doc` tokens are valid only in positions explicitly marked `{ doc }` (before top-level declarations and before messages).

Items within a `protocol` block may appear in any order, and blocks of the same kind may repeat.

### B.5 Types

```
type            = type-atom { "?" | "[]" }
type-atom       = reference | decimal | struct | enumeration | "(" type ")" | name

reference       = "Ref" "<" dotted-name ">"
decimal         = "Decimal" "(" [ decimal-arg { "," decimal-arg } ] ")"
decimal-arg     = number | name | string
struct          = "{" { name ":" type ";" } "}"
enumeration     = string { "|" string }
```

In `type-atom`, `Ref` parses as `reference` only when immediately followed by `<`, and `Decimal` parses as `decimal` only when immediately followed by `(`. Otherwise, each parses as a `name`.

Note: Postfix operators bind tighter than alternation only when parenthesized: `"a" | "b"?` parses as an optional enumeration, whereas `("a" | "b")[]` parses as a list of an enumeration.

Note: Certain syntactically accepted forms (such as `Decimal()`, which omits precision and scale) are rejected during semantic validation (section 14.2).
