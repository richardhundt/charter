# Agent Interaction Language: specification

**Status:** the specification of version 0.1 of the project (Richard, 2026-12-02: "call it 0.1"). Version 0.1 is a draft that someone else can read whole. First draft of 2026-11-30, in two parts. Written: section 1; sections 2 to 5 of Part I; sections 6 to 10 and Appendix A as drafts; sections 11 to 13 and Appendix B of Part II; sections 14 and 15 as drafts. Richard read the whole text on 2026-12-02: "I've read the specification. Look really good!" The status of each section says what he decided and when; that he read the text does not make a draft more than a draft.

## 1. About this document

### 1.1 What it is for

Agent Interaction Language is a language for the coordination of multi-agent systems.

A multi-agent system is a set of agents that work together by the exchange of messages. An agent is a person, a program, a language model or a service. Each agent decides for itself what to send.

A protocol is the agreement between the agents. In a protocol, an author declares roles and the messages that each role can send. For each message, the author declares the values that the sender already knows and the values that the sender supplies. In one enactment of a protocol, one agent takes each role.

A protocol is declarative. It contains no order of steps. The order of the messages follows from what each agent knows: an agent can send a message only when the agent knows the values that the message needs.

### 1.2 The two parts

This document has two parts.

| Part | Subject | Reader |
|---|---|---|
| I | Flint: the protocol document and the engine | A person who writes an engine, a loader or a verifier |
| II | The language | A person who writes a protocol or a compiler |

Flint is the name of what Part I defines. Agent Interaction Language is the name of what Part II defines.

An author writes a protocol in Agent Interaction Language. A compiler makes a protocol document from that text. A Flint engine reads protocol documents. An engine does not read the language.

Part I does not depend on Part II, and Part I does not use the terms of Part II. Thus the language can change, and no protocol document and no engine has to change with it.

### 1.3 Key words

The key words MUST and MUST NOT have the meaning that is defined in BCP 14 (RFC 2119, RFC 8174). They have this meaning only when they are in capital letters.

No other key word of BCP 14 is used in this document. A rule with SHOULD has no vector that an implementation can fail. In place of MAY, the accepted inputs are listed.

### 1.4 Rules

A rule is a numbered requirement on an implementation or on a document. Each rule has an identifier, which is a topic and a number, for example `ENG-3`. An identifier does not change when a section moves. An identifier is not used again after its rule is removed.

Each rule ends with its source in brackets.

| Mark | Meaning |
|---|---|
| `[BSPL …]` | The rule is from the BSPL paper, at the section, rule or listing that is given. |
| `[LoST …]` | The rule is from the LoST paper, at the section, algorithm or line that is given. |
| `[RFC …]` | The rule is from the RFC that is given, at the section that is given. |
| `[ours]` | The subject is not in the papers. |
| `[departs: …]` | The rule differs from the paper at the place that is given. Each such rule is listed in Appendix A. |

Appendix A names the two papers and gives the form of a place in a paper.

### 1.5 Properties

A property is a statement that is true of every protocol or of every record. A property is not a requirement on an implementation. Each property has an identifier and a basis.

| Basis | Meaning |
|---|---|
| proved | A proof exists. The author of the proof and the method of checking are given with the property. |
| run | No counterexample was found in a bounded experiment. The experiment and its bounds are given with the property. |
| argued | There is an argument and no proof. |

### 1.6 Vectors

A vector is a JSON object in a vector file. It contains an input, the expected answer, and the identifiers of the rules that are tested with it. Each rule has at least one vector. The form of a vector is defined in section 10.

### 1.7 What is normative

The rules, the definitions of sections 4 and 13 and the grammar are normative. Notes and examples are not normative. A note starts with the word "Note".

This document is a reference. The reasons for a rule are not in this document. They are in the founding note and in the paper. Appendix A is the exception: it gives a reason for each difference from the two papers.

# Part I. Flint: the protocol document and the engine

## 2. Scope

Part I contains the definitions of three things:

- the protocol document, which is a protocol as JSON, and its hash;
- the verdict, which is the result that a verifier returns for a protocol;
- the engine, which is a set of functions that compute the next record from a record and a transaction.

The items that follow are outside this document. The caller is responsible for them.

- How a message moves between agents.
- Where a record is kept.
- The order in which transactions come to the engine.
- Who sent a transaction, and whether it was changed.
- What an agent does after the engine accepts a message.

## 3. Conformance

### 3.1 Classes

Three classes of thing can conform to Part I.

| Class | What it is |
|---|---|
| Protocol document | A JSON document that contains one protocol. |
| Engine | An implementation of the functions of section 9. |
| Loader | An implementation that accepts or refuses a protocol document before an engine reads it. |

**CONF-1.** A protocol document MUST have the form that is defined in section 7. [ours]

**CONF-2.** For each engine vector, an engine MUST return an answer that is equal to the expected answer. Equality of two JSON values is defined in section 6. [ours]

**CONF-3.** An engine MUST NOT read a clock, a store, a network or a secret. An engine MUST NOT keep data between two calls. [ours]

**CONF-4.** A loader MUST refuse a protocol document that has no safe verdict. A safe verdict is a verdict in the head of the document that has the result "safe" and the hash of the body. [ours]

**CONF-7.** If a loader refuses a protocol document, the answer of the loader MUST contain the identifier of one or more rules. Each rule in the answer MUST be a rule that the document breaks. [ours]

The answer of a loader is a JSON object.

| Case | Answer |
|---|---|
| The loader accepts the document. | `{"document": "accepted"}` |
| The loader refuses the document. | `{"document": "refused", "rules": [...]}` |

The member `rules` is a list of rule identifiers. The identifiers are in the order that section 7 defines for names.

Note: a loader does not have to find every rule that a document breaks. This document gives no order for the checks of a loader. A loader vector contains every rule that its document breaks. A loader passes the vector if the answer of the loader contains one or more of those rules and no other rule.

Note: a document that breaks CONF-1 breaks one or more of the rules DOC-1 to DOC-17 of section 7. The answer of a loader contains those rules and does not contain CONF-1. A loader vector does not list CONF-1.

Note: the answer contains no text. An implementation can give a text to a person in its own words.

### 3.2 The verifier

There is no conformance class for a verifier. There is one reference verifier. A verdict contains the name of the verifier that made it and the hash of the protocol that it applies to.

A party that loads a protocol document for use is responsible for its verdict. The party runs a verifier on the body of the document, or it trusts the party that did. A verdict in the head is the record of such a run.

Note: a verdict has no signature, and the name of a verifier is a string that each writer of a document can write. A loader cannot tell the run of its own party from the statement of another party.

### 3.3 What is outside

Adapters, drivers and mappers are outside this document. An implementation of them cannot conform or fail to conform.

A separate specification can define software that reads protocol documents and accepted messages. That software is outside this document.

Note: an engine returns the same answers with and without such software, because CONF-2 applies to every engine.

## 4. Terms of Part I

Each term has one meaning in this document. The full definition is in the section that is given.

| Term | Meaning | Section |
|---|---|---|
| agent | A person, a program, a language model or a service that sends and receives messages. | 1 |
| multi-agent system | A set of agents that work together by the exchange of messages. | 1 |
| protocol | The agreement between the agents: a set of roles, parameters and messages. | 5 |
| enactment | One use of a protocol by a set of agents, from the first message. | 5 |
| role | A position in a protocol. In one enactment, one agent takes each role. | 5 |
| parameter | A named value in a protocol. A parameter is a key or a non-key. | 5 |
| key | A parameter whose value identifies one enactment, or one part of it. | 5 |
| external parameter | A parameter whose value is given before the first message. | 5 |
| message | A declaration that has a sender, a receiver and parameters. Each parameter is `in`, `out` or `nil`. | 5 |
| struct | A type that has a fixed set of named fields. A value of the type is a JSON object that has exactly those fields. | 6 |
| protocol document | A protocol as JSON. It has a head and a body. | 7 |
| hash | The SHA-256 hash of the body of a protocol document. It is the identity of the protocol. | 7 |
| verdict | The result that a verifier returns for one protocol. | 8 |
| safe | A protocol is safe when no enactment of it can produce a second value for a parameter under the same keys. | 8.3 |
| completes | A protocol completes when each enactment of it can still come to a record that is done. | 8.3 |
| record | What one caller has of one enactment. It contains the hash of its protocol, a seed, the values of the entry keys, and cells. | 9 |
| seed | The values of the external parameters of a record. | 9 |
| cell | A part of a record, for one set of values of the keys that are not entry keys. It contains the values that live at those keys, each once, and the names of the messages of the record at those keys. | 9 |
| slot | One message of a record: its name in a cell. The row of the slot has each value of the message. | 9 |
| message template | A message that a role can send now. It contains the values that the sender already knows and the names of the values that the sender supplies. | 9 |
| transaction | A message template together with the supplied values. | 9 |
| outcome | The result that the engine returns for one transaction. | 9 |
| engine | A set of functions. They compute the outcome of a transaction, the next record, the message templates of a role, and whether a record is done. | 9 |
| caller | The software that calls the engine. | 2 |

## 5. The model

A protocol is a set of declarations: roles, parameters and messages. The rules of this section apply to the protocol in a protocol document.

**PRO-1.** A loader MUST refuse a protocol document if the protocol in it breaks a rule of this section. [ours]

### 5.1 Protocol

**PRO-2.** A protocol MUST have one name, two or more roles, one or more parameters and one or more messages. [BSPL L₁]

**PRO-3.** Two roles MUST NOT have the same name. Two parameters MUST NOT have the same name. Two messages MUST NOT have the same name. [ours]

**PRO-4.** A name in a protocol MUST consist of one or more parts. If a name has two or more parts, one `.` MUST be between each two parts, and a name MUST contain no other `.`. Each part MUST begin with a letter (`A` to `Z` or `a` to `z`). After the first letter, a part MUST contain only letters, digits (`0` to `9`) and `_`. The names in a protocol are the name of the protocol and the names of its roles, role types, parameters, messages and kinds, and the names of the fields of its structs. [ours]

Examples: `Decision` is a name of one part. `review.Decision` is a name of two parts. `unit price`, `9lives` and `a..b` are not names.

Note: BSPL gives no form for a name (BSPL §2 and L₁ to L₄). PRO-4 is the form of a name in a charter. An author declares a name of one part. When a protocol includes another protocol, a name of the included protocol gets a part in front of it.

### 5.2 Roles

A role is a position in a protocol. In one enactment, one agent takes each role. A role sends and receives messages.

Each role has a role type. `Agent` is the only role type that is built in. A protocol can declare more role types. Each declared role type extends one other role type.

**ROL-1.** The role type of a role MUST be `Agent` or a role type that the protocol declares. [ours]

**ROL-2.** A protocol MUST NOT declare a role type that has the name `Agent`. A protocol MUST NOT declare two role types that have the same name. [ours]

**ROL-3.** A declared role type MUST extend `Agent` or another declared role type. A role type MUST NOT extend itself, directly or through other role types. [ours]

Note: the engine and the verifier do not read role types. A caller can read them to decide which kind of agent takes a role.

### 5.3 Parameters

A parameter is a named value. Each parameter has a type (section 6). A parameter can have the marks that follow.

| Mark | Meaning |
|---|---|
| key | The value identifies one enactment, or one part of an enactment. A parameter without this mark is a non-key. |
| external | The value is given before the first message. It is in the seed of the record. |
| private | The parameter is not part of the result of the protocol. A record can be done while the parameter has no value. |
| nilable | The parameter is part of the result, but a record can be done while the parameter has no value. |
| personal | The values are personal data. |
| role *R* | The value identifies the agent that takes the role *R*. |

**PAR-1.** A protocol MUST have at least one key. [BSPL §2, "Uniqueness"; BSPL L₃]

**PAR-2.** A key MUST NOT be private. [BSPL §3.4.3]

**PAR-3.** A key MUST NOT be nilable. [BSPL L₁]

**PAR-4.** A key MUST NOT have an optional type. [ours]

**PAR-5.** A key MUST NOT be personal. [ours]

**PAR-6.** A nilable parameter MUST NOT be private. A nilable parameter MUST NOT be external. [ours]

**PAR-7.** If a protocol has an external parameter, then at least one key of the protocol MUST be external. [ours]

**PAR-8.** If a parameter has the mark "role *R*", then *R* MUST be a role of the protocol. [ours]

Note: the engine and the verifier do not read the marks "personal" and "role *R*".

### 5.4 Messages

A message has a name, a sender, a receiver and a list of parameters. The sender and the receiver are roles. Each parameter in the list has one adornment.

| Adornment | Meaning | Source |
|---|---|---|
| `in` | The sender already knows the value. | LoST III-A |
| `out` | The sender does not know a value. The sender supplies the value in this message. | LoST III-A |
| `nil` | The sender does not know a value, and the sender supplies none. | BSPL L₅; LoST III-A |

**MSG-1.** The sender and the receiver of a message MUST be roles of the protocol. The sender and the receiver MUST NOT be the same role. [BSPL L₃]

**MSG-2.** Each parameter of a message MUST be a parameter of the protocol. A message MUST NOT have the same parameter twice. [ours]

**MSG-3.** Each parameter of a message MUST have exactly one adornment, which is `in`, `out` or `nil`. [departs: BSPL L₄, where the adornment is optional]

**MSG-4.** A message MUST have at least one key among its parameters. [BSPL L₃]

**MSG-5.** A message MUST NOT adorn a key with `nil`. [LoST III-C]

**MSG-6.** A message MUST NOT adorn an external parameter with `out` or with `nil`. [BSPL §3.3]

**MSG-7.** For each parameter that is not external, at least one message MUST adorn the parameter with `out`. [BSPL §3.3]

### 5.5 Terms that the later sections use

These terms are definitions. They are not rules.

| Term | Definition | Source |
|---|---|---|
| input of a message | A parameter that the message adorns with `in`. | ours |
| output of a message | A parameter that the message adorns with `out`. | ours |
| keys of a message | The keys among the inputs and the outputs of the message. | LoST III-C |
| minted key | A key that is an output of a message. | ours |
| home of a parameter | For a non-key that is not external: the keys of a message that has the parameter as an output. | LoST III-C |
| entry key | An external key, or a key that is an output of a message that has no key among its inputs. | ours |
| required parameter | A non-key that is not private and not nilable. | BSPL §2, "Integrity" |

**Key integrity.** A protocol has key integrity when the two conditions that follow are true for each non-key that is not external. [LoST III-C]

1. All the messages that have the parameter as an output have the same keys. Thus the parameter has one home.
2. Each message that has the parameter in its list, with any adornment, has the home among its keys.

**MSG-8.** A protocol MUST have key integrity. [LoST III-C]

Note: with key integrity, each non-key that a message produces has exactly one home. The terms of section 9 use the home of a parameter.

Note: a message can have more keys than the home of a parameter that it mentions. A message of one round can read a value that has the key of the task as its home.

Note: an engine and a verifier do not check key integrity. A loader refuses a protocol document whose protocol does not have key integrity (PRO-1), and a compiler refuses the charter.

**MSG-9.** Each message MUST have each entry key of the protocol among its parameters. [departs: BSPL L₃, where a message has one key of the declaration or more]

Decided by Richard, 2026-12-01 ("So yes, way 1 is the only choice"; `section-9-for-peers.md` has the account). A loader refuses a protocol document whose protocol breaks the rule (PRO-1), and a compiler refuses the charter.

Example: a protocol that keeps the rule. The entry key is `policy`. The key `claim` is not an entry key, because the message that mints it has a key among its inputs. It is the listing of BSPL section 3.4.4 with the names of a charter.

```text
vendor -> subscriber.Create  { out policy; out details; }
subscriber -> vendor.Request { in policy; out claim; }
vendor -> subscriber.Answer  { in policy; in claim; out response; }
```

Example: a protocol that breaks the rule. The entry key is `id`. The message `Note` has the key `r` of a round and does not have `id`.

```text
a -> b.Open  { out id; }
a -> b.Start { in id; out r; }
b -> a.Note  { in r; out v; }
```

Note: the values of the entry keys in a message say which enactment the message is of. A caller gives a transaction, or a sent message, to the record that has those values, or to a record with no slot. No rule of an engine does this for the caller. An engine refuses a message that is given to the record of another enactment (OUT-7).

Note: a record that has a slot has a value for each entry key, in the seed or under `entry` (REC-15). Two records with equal seeds and equal values for each entry key are records of one enactment, and `UNI-2` is about such records.

Note: what BSPL says. A message has one key of the declaration or more (BSPL L₃), and the key of a message is the keys of the declaration that the message has (LoST III-C). `MSG-9` asks for more, and thus this document refuses protocols that BSPL permits. The meaning of a protocol that it does not refuse stays. In BSPL an enactment is one binding of all the keys (BSPL section 2, "Uniqueness"). In this document an enactment is one value for each entry key, and each other key tells the rounds of the enactment apart (REC-15). The listings of BSPL sections 3.4.4 and 3.6.2 and Listing 1 of the LoST paper keep `MSG-9`. read: by Claude, in the platform's transcriptions; the other listings of the BSPL paper were not checked against the rule.

Note: what an author loses. Two shapes. (1) A message names a round and not the enactment, as `Note` above. The author adds the entry key as an input, and the protocol says the same thing. (2) Two agents each begin by themselves, and a later message joins the two beginnings: `OpenX` mints `x`, `OpenY` mints `y`, and `Cell` has the two as inputs. With a record for each agent, nothing makes two agents take the same pair of values (`ForkEntry` has this shape). The author gives the protocol one beginning: one message mints the two keys. run: of the 356 protocols that the tests had on 2026-12-01, before a loader checked the rule, four broke it (`MissingAbove`, `PairPartial`; `TwoEntries`, `EntryGrid`), and each of the four was safe on one record only. The four went from the tests with the rule. Of the 20 protocols of the eleventh answer, four break it: `ForkEntry`, `PartialPick`, `HeldEntryStamp` and `Again`.

Basis of the two notes on enactments: proved: a proof by hand, by the proof reader, 2026-12-01 (`docs/theory/enactment_key_proofs.md`, sections 1 and 4). No machine checked the proof. run: `experiments/peer_records/way1_checks.py`, at each state of bounded walks in which each agent keeps a record for each enactment (`way1_checks.txt`); and the proof reader's `experiments/enactment_key/check.py`.

Note: which message begins an enactment (the same answer, section 2). In a protocol with an external key, the entry keys are the external keys, each message has each of them as an input, and the seed gives the enactment its values. In a protocol with no external key, an accepted message either has each entry key as an input, or has no key among its inputs and mints each entry key; the first message that is sent in an enactment is of the second kind. A message that has a key among its inputs and mints an entry key is never accepted. proved: by hand, the proof reader. run: `way1_checks.py` (`Ping` of `PingPongChain`, `Half` of `TwoEntryKeys`).

Note: the record of a receiver can begin with a later message. `Open` mints `id`, and `Use` has `id` as an input. An agent sends `Open` and then `Use`, and `Use` arrives first: the receiver's record begins with `Use` (`FirstReceipt` of the answer). Each message has the whole enactment value, so the record has it from its first slot, whichever message that is. Claude's sentence to Richard, "the first message fixes it", is true of the first message that is sent, and not of the first slot of each record.

Note: two enactments do not meet (the same answer, section 3). For a message that has the seed's values for the external keys, the outcome for the record of its enactment is the outcome for everything that the agent has of the protocol, in one list, with `OUT-7` taken out: the same word, the same reasons, the same collisions and the same `in`. So `MSG-9` with a record for each enactment adds no run and loses none. proved: by hand, the proof reader. run: `way1_checks.py`, and her `menus_corpus.py` (33 protocols, 12,845 transactions and 3,892 received messages compared, no difference).

Note: an engine does not always see a caller's mistake. A record with no slot, for a protocol with no external key, has no value for an entry key, and it accepts the first message of any enactment (the same answer, section 1 (c)).

Note: the message templates are of one record (TPL-3). For the messages that begin a new enactment, a caller asks for the templates of a record with no slot. That is right only for a protocol with no external key. With an external key the seed gives the one enactment, and when the record of that enactment has a slot, the templates of a record with no slot are not to be added: they offer again a message that the record refuses (`ExternalLimit`; the same answer, section 3). The answer gives the exact list of templates for everything an agent has; this document has no rule for it.

## 6. Types, normal forms and equality of values

**Status of this section:** draft of 2026-11-29. The statements about numbers were decided before (2026-11-27). Richard decided that a loader names the rules TYP-1 to TYP-5 (2026-11-29); he read the text on 2026-12-02 and said that it looks really good.

A value is a JSON value. Each parameter of a protocol has a type. This section defines numbers, the types, the values of each type, the normal form of a value, and when two values are equal.

### 6.1 Numbers

A number in a value is an IEEE 754 binary64 number. This document calls it a double.

The value of a JSON number is the double that is nearest to the number that the text contains. If no finite double is nearest to that number, the text is not a value.

Two numbers are equal if they are the same double. Zero and minus zero are equal.

Note: this is the number model of RFC 8785 (sections 3.1 and 3.2.2.3). RFC 8259 (section 6) gives it as the model with which implementations agree.

Note: `1`, `1.0` and `1e0` are one number. A double contains each integer from −(2^53 − 1) to 2^53 − 1 exactly. Outside that range, an integer is the nearest double: `9007199254740993` is `9007199254740992`. `1e400` is not a value.

Note: a value that needs more digits than a double has is put in a string.

### 6.2 The types

There are six kinds of type.

| Kind | Parts |
|---|---|
| scalar | The name of the scalar. The scalar `Decimal` can declare digits: a precision and a scale. |
| optional | One type. |
| list | One type, which is the type of each item. |
| struct | Fields. Each field has a name and a type. A struct can have no field. |
| reference | The name of a kind. A protocol declares its kinds. |
| enumeration | Values, which are strings, in the order in which they are declared. |

Section 7 gives the form of each kind of type in a protocol document.

**TYP-1.** The name of a scalar MUST be one of these twelve: `String`, `Boolean`, `Integer`, `Decimal`, `Float`, `Date`, `DateTime`, `Duration`, `URI`, `UUID`, `Bytes`, `JSON`. [ours]

**TYP-2.** A scalar other than `Decimal` MUST NOT declare digits. A `Decimal` MUST declare a precision and a scale, or neither. The precision MUST be a whole number from 1 to 38. The scale MUST be a whole number from 0 to the precision. [ours]

**TYP-3.** Two fields of one struct MUST NOT have the same name. [ours]

**TYP-4.** An enumeration MUST have one or more values. Two values of one enumeration MUST NOT be equal. [ours]

**TYP-5.** The kind of a reference MUST be a kind that the protocol declares. A protocol MUST NOT declare the same kind twice. [ours]

**TYP-6.** A loader MUST refuse a protocol document if the protocol in it breaks one of the rules TYP-1 to TYP-5. A compiler MUST refuse a charter if the protocol in it breaks one of them. [ours]

Note: a loader and a compiler use the identifier of the rule that is broken, as they do for a rule of section 5 (CONF-7, CONF-9).

Note: the name of a field and the name of a kind are names (PRO-4).

Note: the precision of a `Decimal` is the largest count of digits of a value. The scale is the largest count of digits after the point.

### 6.3 The values of a type

The table says when a JSON value is a value of a type. TRN-6 and REC-9 use this definition.

| Type | A JSON value is a value of the type when |
|---|---|
| `String` | it is a string. |
| `Boolean` | it is `true` or `false`. |
| `Integer` | it is a number that has no fraction and that is from −(2^53 − 1) to 2^53 − 1. |
| `Float` | it is a number. |
| `Decimal` | it is a string that has this form: `-` or nothing; then one or more digits; then nothing, or `.` and one or more digits. |
| `Decimal` with the precision *p* and the scale *s* | it is a value of `Decimal`, and it has the counts of digits that follow. If *s* is 0: no `.`, and *p* digits or less. If *s* is *p*: the digit `0` and no other digit before the point, and *s* digits or less after the point. In every other case: *p* − *s* digits or less before the point, and *s* digits or less after the point. |
| `Date`, `DateTime`, `Duration`, `URI`, `UUID`, `Bytes` | it is a string that the pattern of the scalar matches (section 6.4). |
| `JSON` | it is not `null`, and it is a JSON value in which each number is a double (section 6.1). A `null` inside a list or an object is permitted. |
| an optional type of *T* | it is `null`, or it is a value of *T*. |
| a list type of *T* | it is a list, and each item is a value of *T*. |
| a struct type | it is an object that has one member for each field, under the name of the field, and no other member, and each member is a value of the type of its field. |
| a reference type | it is a string that the pattern of `URI` matches. |
| an enumeration type | it is a string that is equal to one of the values of the enumeration. |

Note: a JSON number is not a value of `Decimal`, with or without digits. A double cannot contain the exact digits of every decimal. Thus `89.9` is refused for a `Decimal`, and `"89.9"` is accepted.

Note: `true` and `false` are not numbers. Neither is a value of `Integer` or of `Float`.

Note: each zero is a digit. `007.50` has three digits before the point and two after it.

Note: the kind of a reference says what the value refers to. No rule compares a value with the kind.

### 6.4 The patterns of six scalars

A pattern matches a string when it matches the whole string, from the first character to the last. `^` is the start of the string and `$` is the end. The patterns use only these parts of a regular expression: characters, classes of characters in `[` and `]`, groups in `(` and `)`, `|`, `?`, `*`, `+`, counts in `{` and `}`, and `\.` for a point.

`Date` [RFC 3339, section 5.6, `full-date`; ours: a date of the calendar, in the years 0001 to 9999]:

```
^((000[1-9]|00[1-9][0-9]|0[1-9][0-9]{2}|[1-9][0-9]{3})-((0[1-9]|1[0-2])-(0[1-9]|1[0-9]|2[0-8])|(0[13-9]|1[0-2])-(29|30)|(0[13578]|1[02])-31)|([0-9]{2}(0[48]|[2468][048]|[13579][26])|(0[48]|[2468][048]|[13579][26])00)-02-29)$
```

`DateTime` [RFC 3339, section 5.6, `date-time`; ours: `T` and `Z` in capital letters, no leap second, an offset of zero in the years 0001 and 9999]:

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

`Bytes` [RFC 4648, section 5; no padding, section 3.2; the bits that are left over are zero, section 3.5]:

```
^([A-Za-z0-9_-]{4})*([A-Za-z0-9_-]{2}[AEIMQUYcgkosw048]|[A-Za-z0-9_-][AQgw])?$
```

Note: each pattern is the whole definition of the values of its scalar. A `Date` is a date of the calendar: February has 29 days only in a leap year. A `DateTime` has an offset or `Z`, so that it names one instant. `Bytes` is base64url without padding.

Note: the vector file `tests/wire/vectors/scalars.json` has values that each pattern accepts and values that it refuses.

### 6.5 The first problem of a value

When a value is not a value of its type, an engine reports one problem for it (OUT-4). This is the first problem of a value *v* for a type *T* at a place. A place is a list of steps (section 9.4).

| Type | The first problem |
|---|---|
| an optional type of *U* | None, if *v* is `null`. Otherwise, the first problem of *v* for *U* at the place. |
| a list type of *U* | `wrong type` at the place, if *v* is not a list. Otherwise, for the first item that has a problem, in the order of the list: the first problem of that item for *U*, at the place and then the position of the item. |
| a struct type | `wrong type` at the place, if *v* is not an object. Otherwise, the first of these: `missing` at the place and then the name, for the first field by name that has no member; `not expected` at the place and then the name, for the first member by name that is not a field; the first problem of a member for the type of its field, at the place and then the name, for the first field by name whose member has a problem. |
| any other type | `wrong type` at the place, if *v* is not a value of the type. |

"By name" is the order that section 7 defines for names.

### 6.6 The normal form

Each value of a type has one normal form. An engine keeps each value in its normal form (OUT-3, REC-9).

| Type | The normal form of a value |
|---|---|
| `Decimal` | The same number as text, with these changes: no `0` before the first other digit, but one `0` before the point when no other digit is there; no `0` at the end after the point; no point when no digit is after it; no `-` when the number is zero. |
| `Decimal` with the scale *s* | The normal form of a `Decimal`, and then: exactly *s* digits after the point, with `0` added at the end; no point when *s* is 0. |
| `DateTime` | The same instant in UTC, in the form `YYYY-MM-DDTHH:MM:SS.ffffffZ`, with exactly six digits after the point. |
| `UUID` | The same string with each letter in lower case. |
| `Integer`, `Float` | The double (section 6.1). |
| `JSON` | The same value, with each number in it as its double. |
| an optional type of *U* | `null`, or the normal form of the value for *U*. |
| a list type of *U* | The list of the normal forms of the items for *U*. |
| a struct type | The object that has, under each name, the normal form of the member for the type of the field. |
| any other type | The value itself. |

Examples: for `Decimal`, `"007.50"` becomes `"7.5"` and `"-0.0"` becomes `"0"`. For `Decimal` with the scale 2, `"7.5"` becomes `"7.50"` and `"0"` becomes `"0.00"`. For `DateTime`, `"2026-11-04T10:30:00+01:00"` becomes `"2026-11-04T09:30:00.000000Z"`.

Note: a number has no second form. `1` and `1.0` are one double. Section 7 says how a number is written when a hash is computed.

Note: a `Date`, a `Duration`, a `URI`, a value of `Bytes`, a `String` and a value of an enumeration do not change. `P1D` and `PT24H` are two values.

### 6.7 Equality of two values

Two values are equal when they are of the same kind of JSON value and the statement for that kind is true.

| Kind of JSON value | The two values are equal when |
|---|---|
| `null` | both are `null`. |
| `true`, `false` | both are `true`, or both are `false`. |
| number | they are the same double (section 6.1). |
| string | they have the same characters in the same order. |
| list | they have the same count of items, and the items at each position are equal. |
| object | they have the same names of members, and the members under each name are equal. The order of the members is not read. |

Two values of different kinds are not equal. `true` is not equal to `1`, and `"1"` is not equal to `1`.

Note: an engine compares values in their normal form. Thus two texts of one `DateTime` instant are equal after each is put in its normal form.

## 7. The protocol document

**Status of this section:** draft of 2026-11-29. The rules about the text (7.1) were decided before (2026-11-28). A loader names the rules of this section, by the decision of 2026-11-29. Richard read the text on 2026-12-02 and said that it looks really good.

A protocol document is a JSON text that contains one protocol. It has a body and a head. The body is the protocol. The hash of the body is the identity of the protocol. The head contains what travels with the protocol and is not part of its identity.

### 7.1 The text

**DOC-1.** The text of a protocol document MUST be a JSON text (RFC 8259). [ours]

**DOC-2.** An object in the text MUST NOT have two members with the same name. [RFC 8785, section 3.1; RFC 7493, section 2.3]

**DOC-3.** The text MUST NOT contain `NaN`, `Infinity` or `-Infinity` as a value. For each number in the text, a finite double MUST be nearest to it (section 6.1). [RFC 8259, section 6; RFC 8785, section 3.2.2.3; ours]

**DOC-4.** A string in the text MUST NOT contain half of a surrogate pair that stands alone. The name of a member is a string. [RFC 8785, sections 3.1 and 3.2.2.2; RFC 7493, section 2.1]

**DOC-5.** The depth of nesting of the text MUST be 64 or less. The depth of a value that is not an array and not an object is 0. The depth of an empty array or an empty object is 1. The depth of any other array or object is 1 more than the largest depth of a value in it. [ours]

These rules are about the whole text: the head and the body.

Note: RFC 8259 (section 4) says only that the names in an object "SHOULD be unique". The standard parsers of some languages keep the last of two members with one name and give no error. Some accept `NaN`. Some put another character in the place of half of a surrogate pair. An implementation makes its parser refuse these texts, or it does the checks itself.

Note: the hash of the body is the hash of the canonical JSON of RFC 8785. That RFC requires DOC-2 and DOC-4 of the data that is hashed. Here they apply to the head also, which is not hashed.

Note: RFC 8259 (section 9) lets each parser set its own limit on the depth of nesting. With one number here, two loaders give the same answer for each text. A text of depth 64 is accepted, and a text of depth 65 is refused. An implementation sets the limit of its parser to 64 or more, and it counts the depth as this document does.

Note: the depth of a document with types that are not nested is 5. A struct around a type adds 3, and a list adds 1. Thus a struct that is nested 19 times gives the depth 62.

### 7.2 The document

**DOC-6.** A protocol document MUST be an object with exactly two members: `head` and `body`. [ours]

### 7.3 The order of names

One order of names is used in this document. A name comes before another name when its UTF-16 code units come first, each code unit compared as a number. When one name is the start of another, the shorter name comes first. [RFC 8785, section 3.2.3]

Note: the names in a protocol have only letters, digits, `_` and `.` (PRO-4). For these names, the order is the order of the codes of their characters. An upper case letter comes before a lower case letter.

### 7.4 The body

**DOC-7.** The body MUST be an object. It MUST have the members `form`, `name`, `roles`, `parameters` and `messages`. It can have the members `roleTypes` and `kinds`. It MUST have no other member. Each member MUST have the content that the table gives. [ours]

| Member | Content |
|---|---|
| `form` | The string `flint.protocol/1`. |
| `name` | The name of the protocol. |
| `roles` | A list of roles. |
| `parameters` | A list of parameters. |
| `messages` | A list of messages. |
| `roleTypes` | A list of the role types that the protocol declares. |
| `kinds` | A list of the names of the kinds that the protocol declares. |

**DOC-8.** Each part of the body MUST be an object with the members of the table that follows, and no other member. Each member MUST be of the JSON kind that the table gives. [ours]

| Part | Member | Content |
|---|---|---|
| role | `name` | A string: the name of the role. |
| | `type` | A string: the role type of the role. |
| role type | `name` | A string: the name of the role type. |
| | `extends` | A string: the role type that it extends. |
| parameter | `name` | A string: the name of the parameter. |
| | `is` | `in` for an external parameter. `out` for any other parameter. |
| | `key` | `true` for a key. `false` for a non-key. |
| | `type` | The type of the parameter (DOC-9). |
| | `role` | Only for a parameter with the mark "role *R*": the string *R*. |
| | `private` | Only for a private parameter: `true`. |
| | `nilable` | Only for a nilable parameter: `true`. |
| | `personal` | Only for a personal parameter: `true`. |
| message | `name` | A string: the name of the message. |
| | `sender` | A string: the name of the role that sends the message. |
| | `receiver` | A string: the name of the role that receives the message. |
| | `in` | A list of strings: the names of the parameters that the message adorns `in`. |
| | `out` | A list of strings: the names of the parameters that the message adorns `out`. |
| | `nil` | A list of strings: the names of the parameters that the message adorns `nil`. |

**DOC-9.** A type MUST be an object. Its member `type` MUST be one of the six strings in the table that follows. The object MUST have the other members that the table gives for that string, and no other member. [ours]

| `type` | Kind of type (section 6.2) | Other members |
|---|---|---|
| `scalar` | scalar | `name`: the name of the scalar. Only for a `Decimal` that declares digits: `precision` and `scale`, each a whole number. |
| `optional` | optional | `inner`: a type. |
| `list` | list | `item`: a type. |
| `struct` | struct | `fields`: a list of fields. A field is an object with exactly two members: `name`, a string, and `type`, a type. |
| `ref` | reference | `of`: a string, the name of the kind. |
| `enum` | enumeration | `values`: a list of strings. |

**DOC-10.** Each of these lists MUST be in the order of names (section 7.3): `roles`, `parameters`, `messages` and `roleTypes`, each by the member `name` of its items; `kinds`; the lists `in`, `out` and `nil` of a message; the `fields` of a struct, by the member `name`. The `values` of an enumeration are in the order in which the protocol declares them. [ours]

**DOC-11.** A member that the tables give "only for" a case MUST NOT be there in any other case. The members `roleTypes` and `kinds` MUST NOT be there when the list is empty. No member of the body is `null`. [ours]

Example: a parameter, a message and a role.

```json
{"name": "amount", "is": "out", "key": false, "private": true,
 "type": {"type": "scalar", "name": "Decimal", "precision": 12, "scale": 2}}

{"name": "Approve", "sender": "support", "receiver": "customer",
 "in": ["item", "reason", "returnId"], "out": ["decision", "label"], "nil": ["rejection"]}

{"name": "carrier", "type": "Service"}
```

Note: DOC-10 and DOC-11 give each protocol exactly one body. Thus each protocol has exactly one hash. A loader refuses a body that says the same protocol in another way.

Note: nothing is converted. `1` is not `true`, and `"2"` is not the number 2.

Note: the protocol in the body obeys the rules of section 5 and the rules TYP-1 to TYP-5 of section 6.

### 7.5 The hash

**DOC-12.** The hash of a protocol MUST be the string `sha256:` and then the SHA-256 hash of the canonical JSON of the body, as 64 hexadecimal digits in lower case. The canonical JSON is the UTF-8 text that RFC 8785 defines. [RFC 8785; ours]

Note: in the canonical JSON there is no white space between tokens (RFC 8785, section 3.2.1). The members of each object are in the order of section 7.3 (section 3.2.3). A string is written as section 3.2.2.2 says, and a number as section 3.2.2.3 says. A body has numbers only for the digits of a `Decimal`.

Note: RFC 8785 gives no hash. SHA-256 is the choice of this document.

Example: the hash of a protocol.

```
sha256:8ad5482c2e43c0d71c8bccb8a4bd5ffb15829b6f52e4d8baecf2901c2a425e2a
```

### 7.6 The head

**DOC-13.** The head MUST be an object. It MUST have the member `hash`, which MUST be the hash of the body. It can have the members `roleTypes`, `instructions`, `annotations` and `verdicts`. It MUST have no other member. [ours]

**DOC-14.** The member `roleTypes` MUST be an object. Each name of a member MUST be the name of a role type that the body declares. Each member MUST be an object of entries. The name of an entry MUST be one part of a name (PRO-4). The value of an entry MUST be `true`, `false`, a number or a string. [ours]

**DOC-15.** The member `instructions` MUST be an object. Each name of a member MUST be the name of a message of the body. Each member MUST be a string. [ours]

**DOC-16.** The member `annotations` MUST be an object. Each name of a member MUST be the name of a parameter of the body. Each member MUST be an object with one or more annotations. The name of an annotation MUST be one part of a name, and MUST NOT be `key`, `external`, `role`, `private`, `nilable` or `personal`. The value of an annotation MUST be `null`, or a value of the scalar `JSON` (section 6.3). [ours]

**DOC-17.** The member `verdicts` MUST be a list. Each item of the list is a verdict. The member `protocol` of each verdict MUST be the hash of the body. Section 8.1 gives the rules for the form of a verdict (VER-1 to VER-5). [ours]

Example: a head.

```json
{"hash": "sha256:8ad5482c2e43c0d71c8bccb8a4bd5ffb15829b6f52e4d8baecf2901c2a425e2a",
 "instructions": {"RequestReturn": "Open a return for an item on an order."},
 "verdicts": [{"protocol": "sha256:8ad5482c2e43c0d71c8bccb8a4bd5ffb15829b6f52e4d8baecf2901c2a425e2a",
               "verifier": "flint-reference/0.1", "budget": 3000,
               "safe": {"shown": true, "by": ["transfer"]},
               "completes": {"verdict": "proved", "by": ["one enactment"]}}]}
```

Note: the head is not part of the hash. A change of an instruction, an entry of a role type, an annotation or a verdict does not change the identity of the protocol.

Note: the engine and the verifier do not read the entries of a role type, the instructions or the annotations. A caller reads them.

Note: an annotation with the value `null` is an annotation without an argument.

### 7.7 The loader

**DOC-18.** A loader MUST refuse a text that breaks one of the rules DOC-1 to DOC-17. [ours]

Note: the answer of the loader contains the rule that the text breaks (CONF-7). A text that is not JSON has no document, so the loader names a rule of section 7.1 for it.

Note: an item of `verdicts` that has not the form of a verdict breaks a rule of section 8.1, and not DOC-17.

## 8. Safety, completion, the verdict and the loader

**Status of this section:** draft of 2026-11-29 for the form of a verdict (8.1) and what a loader does with it (8.2). Sections 8.3 and 8.4 were written again on 2026-12-01 for agents that each keep a record, from the draft `section-8-for-peers.md`, when the reference verifier followed it (Richard: "Yes, write them", then "Yes, start it"). The two sections as they were, for one record of a whole enactment, are at commit `afc2d70`. Richard read the text on 2026-12-02 and said that it looks really good. The draft says which choices Claude made.

A verifier examines a protocol and makes a verdict. A verdict is a JSON object. The head of a protocol document contains a list of verdicts (DOC-17). A loader reads them.

### 8.1 The verdict

**VER-1.** A verdict MUST be an object with exactly five members: `protocol`, `verifier`, `budget`, `safe` and `completes`. [ours]

| Member | Content |
|---|---|
| `protocol` | The hash of the protocol that the verdict is about (DOC-12). |
| `verifier` | The name of the verifier that made the verdict. |
| `budget` | The limit of the search that the verifier made. |
| `safe` | Whether the verifier showed that the protocol is safe. |
| `completes` | What the verifier found about completion. |

**VER-2.** The member `protocol` MUST be a string. The member `verifier` MUST be a string. [ours]

**VER-3.** The member `budget` MUST be a number that has no fraction and that is 0 or more. [ours]

**VER-4.** The member `safe` MUST be an object. It MUST have a member `shown`, which MUST be `true` or `false`. If `shown` is `true`, the object MUST have a member `by`, which MUST be a list of one or more strings. [ours]

**VER-5.** The member `completes` MUST be an object. It MUST have a member `verdict`, which MUST be one of these three strings: `proved`, `refuted`, `not established`. If `verdict` is `proved`, the object MUST have a member `by`, which MUST be a list of one or more strings. [ours]

Example: a verdict.

```json
{"protocol": "sha256:8ad5482c2e43c0d71c8bccb8a4bd5ffb15829b6f52e4d8baecf2901c2a425e2a",
 "verifier": "flint-reference/0.1", "budget": 3000,
 "safe": {"shown": true, "by": ["transfer"]},
 "completes": {"verdict": "proved", "by": ["one enactment"]}}
```

Note: the strings in `by` of `safe` are the names of the checks that showed the protocol safe. The strings in `by` of `completes` are the names of the checks that proved that the protocol completes. The verifier chooses the names. A loader does not compare them with a list.

Note: a verdict that says `refuted` or `not established` needs no member `by`.

Note: the objects `safe` and `completes` can have other members. A verifier writes there what it found: for example, why safety is not shown. A loader does not read those members. A verdict itself has no other member (VER-1).

Note: a number is a double (section 6.1). `3000`, `3000.0` and `3e3` are one budget.

Note: a budget of 0 is for a verifier that makes no search.

Note: a verdict has no signature (section 3.2).

### 8.2 The loader

A verdict shows a protocol safe when its member `protocol` is the hash of the protocol, and the member `shown` of its member `safe` is `true`. This is the safe verdict of CONF-4.

**VER-6.** A loader MUST refuse a protocol document if a verdict in its head breaks one of the rules VER-1 to VER-5. [ours]

The table gives the answer of a loader for a document that breaks no other rule.

| The verdicts in the head | Answer |
|---|---|
| No verdict. | Refused: CONF-4. |
| One or more verdicts, and none shows the protocol safe. | Refused: CONF-4. |
| One or more verdicts, and one of them shows the protocol safe. | Accepted. |
| A verdict that breaks one of the rules VER-1 to VER-5. | Refused: that rule. |

Note: one safe verdict is sufficient. The other verdicts in the list can say that safety is not shown.

Note: a loader reads the member `completes` only for its form (VER-5). It accepts a document whose protocol is not shown to complete.

Note: a loader does not make a verdict, and it does not examine the protocol for safety. It reads what a verdict says. Thus CONF-4 finds a document for which no verifier was run. It does not show that a verdict is true. The party that loads the document is responsible for the verdict (section 3.2).

Note: each verdict in the head is about the body of the document (DOC-17). An engine does not read a verdict.

### 8.3 What a verdict says

These terms are definitions. They are not rules. Each term is about one protocol and the functions of an engine for that protocol (section 9).

| Term | Definition | Source |
|---|---|---|
| first record | A record that has no slot. | ours |
| next record | For a record, and a transaction or a sent message whose outcome for that record is `accepted`: the record that ENG-2 gives. | ours |
| enactment value | One value for each entry key of the protocol. Each message has each entry key (MSG-9), and thus each transaction and each sent message has an enactment value. | ours |
| peer state | For one seed, and one enactment value that has the seed's value for each external key: one record for each role, which is the record of the agent of that role, and a set of sent messages. | ours |
| start | The peer state in which each record is the first record with the seed, and the set has no sent message. | ours |
| send | A step from one peer state to the next. The agent of a role gives an engine its record and a transaction of a message whose sender is the role, with the enactment value. If the outcome is `accepted`, the agent has the next record, and the outcome, as a sent message (section 9.9), is one more member of the set. | LoST III-A, III-E |
| deliver | A step from one peer state to the next. The agent of the receiver of a sent message of the set gives an engine its record and that sent message. If the outcome is `accepted`, the agent has the next record. A sent message can be delivered at any time after it is sent, in any order with the others, more than once, or never. | LoST III-B, III-D |
| reached from | A peer state *B* is reached from a peer state *A* when *B* is *A*, or when a send or a delivery gives *B* from a peer state that is reached from *A*. | ours |
| reached peer state | A peer state that is reached from a start. | ours |
| second production | Two sent messages of one peer state, not equal, whose messages both have a parameter as an output: for a non-key, with equal values of each key of its home; for a key, with equal values of the key and of each key that both messages have. | LoST III, before III-A |
| safe | A protocol is safe when no reached peer state has a second production. | LoST III; Singh 2012, Definition 14 |
| record of the enactment | For a peer state: the record that has the seed and, as its slots, each sent message of the set, once. | ours |
| completes | A safe protocol completes when, from each reached peer state, a peer state is reached for whose record of the enactment the answer of DON-1 is `true`. | Singh 2012, Definition 15 |

The table gives the statement that a verifier makes with each value.

| Member | Value | Statement |
|---|---|---|
| `shown` of `safe` | `true` | The protocol is safe. |
| `shown` of `safe` | `false` | No statement. The verifier did not show that the protocol is safe. It did not show that the protocol is not safe. |
| `verdict` of `completes` | `proved` | The protocol is safe, and it completes. |
| `verdict` of `completes` | `refuted` | The protocol is safe, and it does not complete. |
| `verdict` of `completes` | `not established` | No statement. |

Note: a statement is the statement of the verifier that the verdict names. This document has no rule for a verifier (section 3.2). The caller decides which verifier to trust.

Note: the definitions are about every seed, every enactment value and every transaction. Thus they are about every value of every type. A verifier cannot try each value.

Note: the enactment value of a peer state has the seed's value for each external key. A message with another value for an external key is refused for each record that has the seed (OUT-7), so with such an enactment value nothing is ever sent, and the definition would ask whether the first record is done. Example: `t` is an external key, `g` is required, and the one message is `a -> b.Finish { in t; out g; }`. The seed has `T` for `t`. With the enactment value `J`, `Finish` is refused and no state is done; with `T`, the protocol completes. The first draft let the seed and the enactment value be chosen freely, and it was wrong. proved: a proof by hand, by the proof reader (`docs/theory/peer_completion_proofs.md`, section 2, `SeedMismatch`). run: her `experiments/peer_completion/check.py`.

Note: the definitions are about one enactment. Two enactments do not meet: an agent keeps one record for each enactment, a message of one enactment changes no outcome for the record of another, and two sent messages of two enactments are never a second production. Thus a statement about each enactment by itself is a statement about a run with any number of enactments. proved: a proof by hand, by the proof reader, 2026-12-01 (`docs/theory/enactment_key_proofs.md`, sections 3 and 4). No machine checked the proof.

Note: a peer state has one agent for each role, and each agent has its own record. A caller can keep the messages of several agents in one record (section 9). The definitions do not change for that: for a safe protocol, such a record is those agents with each message between them delivered at the moment it is sent, and each run of that kind is a run of the definitions. proved: a proof by hand, by the proof reader (`docs/theory/enactment_key_proofs.md`, section 6 (b)). No machine checked the proof.

Note: "safe" is about the messages that are sent, not about their values. Two messages that both produce one parameter under the same keys are a second production also when the two values are equal. LoST says it of one enactment: one message at most with the same `out` parameter is sent (LoST III, before III-A). read: in the platform's transcription.

Note: what "safe" gives is the property `UNI-2` of section 9. In a safe protocol no delivery has the outcome `conflict`, and the records of the agents have a union that is a record. So the record of the enactment keeps each rule of section 9.1, and DON-1 has an answer for it. proved: a proof by hand, by the proof reader, 2026-12-01 (`docs/theory/peer_records_proofs.md`, sections 5 (a) and 6; `docs/theory/enactment_key_proofs.md`, section 4). No machine checked the proofs.

Note: "safe" is more than "no outcome is `conflict`". A protocol can reach a second production while no engine gives the outcome `conflict`: when the two messages go to two receivers, or when the two values are equal. Thus no agent sees every failure of safety, and an engine cannot stand in for a verifier. Example: `a` sends `p` to `c`, and `b` sends `p` to `d`, under the same key. proved: the same answer, section 5 (b) (`SplitReceivers`). run: `experiments/peer_records/draft_checks.py`.

Note: an engine does not read a verdict. OUT-10 and RCV-5 apply to every protocol.

Note: "completes" is defined for a safe protocol. For a protocol that is not safe, the sent messages can have two values for one parameter. Then no record has each of them, because a record has one value for a parameter under the keys of its home (section 9.1), and DON-1 has no answer.

Note: whether an enactment is done is a fact about the messages that were sent. It does not depend on which of them were delivered: each sent message is in the record of its sender. proved: `docs/theory/peer_records_proofs.md`, section 6 (c). No machine checked the proof. The same for a list of sent messages of which some were never delivered: `docs/theory/peer_completion_proofs.md`, section 1.

Note: a send can change whether an enactment is done in the two directions. A message that completes a round makes it done. A message that begins a new round makes it not done, until that round has each required parameter. proved: the same answer, section 1 (d) (`UnseenRound`). run: her `check.py`: 32 steps of that protocol go from a done state to a state that is not done.

Note: no agent needs to know that an enactment is done (LoST III-G). The function of section 9.7 answers for the record that it is given. For the record of one agent, the answer can be `false` when the enactment is done, and `true` when it is not. proved: the same answer, section 6 (d) (`Purchase`, `UnseenRound`). A party that must know whether an enactment is done collects the sent messages of the agents; their union is a record (`UNI-2`).

Note: a protocol can be safe and not complete. A loader accepts a document whose protocol is not shown to complete (section 8.2).

Note: "completes" says that a done state can be reached. It does not say that the agents reach one. Each agent decides which message it sends, and the definition lets each sent message be delivered. A message that is never delivered can keep an enactment from being done; this document does not say how a message moves (section 2).

Note: each transaction that an engine accepts is made from exactly one message template of its sender (section 9.6). Thus, when a protocol completes, a done state can be reached with transactions that are made from message templates only. proved: `docs/theory/peer_records_proofs.md`, section 8, and `docs/theory/enactment_key_proofs.md`, section 6 (a). No machine checked the proofs.

Note: "completes" is the liveness of Singh's paper of 2012 (Definition 15), for one enactment: each state that sends and receptions reach can be made complete by more sends and receptions. read: in the platform's notes on the paper, not in the paper. A safe protocol completes exactly when it is live with the histories of LoST: the steps that change a state are the same in the two, one for one, and so is "done". The proof needs "safe" only; it does not need the verdict `transfer`. It is about every run of LoST in which each sent message has each of its values. A search that stops at a limit, a search with each message delivered at once, and a search that stops where it reports a conflict do not decide it. proved: a proof by hand, by the proof reader, 2026-12-01 (`docs/theory/peer_completion_proofs.md`, sections 1 and 2). No machine checked the proof. run: her `check.py`, on 11 protocols and 1,133 states: each send and each delivery has the same answer by the draft's rules and by LoST's rules in `history.py`, and "done" computed from the sent messages is `is_done` of the histories.

Note: how this differs from one record. Until 2026-12-01 this section was about one record of a whole enactment (the text is at commit `afc2d70`). The runs of that text are the runs of this section in which each message is delivered at the moment it is sent. The table gives what is known. In it, "on one record" is the sense of that text.

| | Known | Basis |
|---|---|---|
| Shown safe here, and safe on one record | Each protocol with the verdict `transfer` is safe on one record. | proved: `docs/theory/safe_and_completes_proofs.md`, sections 5 and 6, for section 9 as it was until 2026-12-01. |
| Safe on one record, and not safe here | Such protocols exist. In `Order`, the buyer cancels and the seller ships, each before it has the other's message. | run: `experiments/peer_completion/walk.py`; 2 of the 62 protocols walked (`Order`, `EitherOpens`). Until 2026-12-01 the reference verifier showed the two safe on one record, by the checks `mutual visibility` and `exposed pairs`, which went. |
| Completes here, and not on one record | Such a protocol exists: `RetryCross`. Its last message needs two messages that cross. | proved: `docs/theory/peer_completion_proofs.md`, section 3 (c), for the definitions of this section; `docs/theory/forked_line_proofs.md`, section 2, for the histories of LoST. |
| Completes on one record, and not here | Such a protocol exists: `CrossStuck`, below. Also with types of one value each (`CrossStuckFinite`). | proved: a proof by hand, by the proof reader (`docs/theory/peer_completion_proofs.md`, section 4 (b)). run: the walk, which has every peer state of it (31), her `check.py`, and the reference verifier, which wrote `proved` for one record and writes `refuted` now. |
| When the two agree | For a safe protocol they agree when this is true of the declarations: for each message *m*, and each message *n* that the sender of *m* receives, *n* has no parameter that *m* adorns `out` or `nil`. The condition is sufficient. It is not necessary. | proved: the same answer, section 4. run: the walk asserts it for the 18 protocols that have the condition, are safe in the walk and whose walk closed. |
| A protocol with finitely many messages for one enactment | If it completes here, it completes on one record. The reverse is not true (`CrossStuckFinite`). | proved: the same answer, section 4 (c). |

Example: the protocol `CrossStuck`. Each of two roles can take the first step, and each step forbids the other. The parameters `x` and `y` are nilable, and `g` is required.

```text
a -> b.Open { out id; }
a -> b.A    { in id; nil y; out x; }
b -> a.B    { in id; nil x; out y; }
a -> b.G    { in id; in x; nil y; out g; }
a -> b.G2   { in id; in y; nil x; out g; }
```

On one record, one of `A` and `B` is sent, because the other role has it at once; then `a` sends `G` or `G2`, and the record is done. Here, `a` sends `A` and `b` sends `B`, each before it has the other's message. When `B` arrives, `a` has `x` and `y`, and it can send neither `G` nor `G2`: no state after that is done. The protocol is safe, and it does not complete. One more message for the case that the two crossed mends it (`G3`, with `x` and `y` as inputs; `CrossMended` completes in the walk).

### 8.4 A property of safe protocols

The property of safe protocols is `UNI-2` of section 9. It is a property (section 1.5). It is not a rule.

Until 2026-12-01 this section had the property `SAF-1`. It said that a protocol is safe when each two messages that produce one parameter are mutually visible: they have the same sender, or the sender of each is the receiver of the other. That is true for one record, where each message is received at the moment it is sent. It is not true for agents that each keep a record, and the property went.

Example: the protocol `Order`. `Cancel` and `Ship` both produce `outcome`. The sender of each is the receiver of the other, so the two are mutually visible. The buyer sends `Cancel` and the seller sends `Ship`, each before the other's message arrives. The two are a second production.

```text
buyer -> seller.Place  { out id; out item; }
buyer -> seller.Cancel { in id; in item; out outcome; }
seller -> buyer.Ship   { in id; in item; out outcome; }
```

run: `experiments/peer_completion/walk.py`: of the 13 peer states of `Order` with one value of each parameter, 4 have a second production; the reference verifier's search with the histories of LoST says unsafe.

Note: the condition "the two messages have the same sender" stays sufficient for those two messages: an agent sees each message that it sent. This document has no property for it, because the reference verifier does not use it by itself.

Note: the reference verifier has the name `flint-reference/0.1`. It writes one name in `by` of `safe`. The proof is a proof by hand, and no machine checked it.

| Name | The check | Basis |
|---|---|---|
| `transfer` | A search for one enactment found no second production, and no message that mints a key that another role has minted, when each role decides with its own history and a message can arrive late (LoST III-A). | proved: `docs/theory/peer_records_proofs.md`, section 5 (a), and `docs/theory/enactment_key_proofs.md`, section 5 (a): a protocol with this verdict is safe, for any number of enactments. |

Note: the check is sufficient. It is not necessary. The search can report a conflict for a protocol in which no second production is reached (`PartialPickW` of `docs/theory/enactment_key_proofs.md`, section 5 (b)). For such a protocol the verifier writes `false` under `shown`, which is no statement.

Note: each search of the reference verifier examines at most `budget` states. A search that stops at that limit shows nothing.

Note: the reference verifier decides completion with the same search, for a protocol that it shows safe. It writes one name in `by` of `completes`: the way that decided. For a protocol that it does not show safe it writes `not established`.

| Name | The protocol | What the verifier examined |
|---|---|---|
| `one enactment` | Each message has each key of the protocol. | Each set of sent messages that the agents can reach. Each can still be made complete. |
| `one round` | The protocol has a key of a round, and no message of a round can change what a message without that key can send. | The same, with one round. |
| `histories` | Another protocol with a key of a round, of the shapes that the constraints of the verifier cover. | A walk over what each role has sent and received, up to a number of rounds. |
| `search` | A protocol of a shape that the constraints do not cover. | The states of a search, up to a number of rounds that is proved for the shape. |
| `one path`, `one child of the task`, `series` | A chain of keys, each minted under the one before it; or two kinds of round. | The sets with one child of each parent; or with one child of the task; or a series of such sets. |
| `first record` | Only with `refuted`. | No role can send a message from the first record, and the first record is not done. |

Note: with `refuted`, the reference verifier also writes `by`, the member `seed`, which is the seed of the first records, and the member `run`: a run to a state from which no done state is reached. The run is a list of steps. A step with `move` equal to `send` has `message`, `keys` and `out`, which are a transaction without its member `protocol`. A step with `move` equal to `receive` has `message` and `keys`: the agent of the receiver receives that sent message. The verifier makes the run with an engine before it writes it: each agent has a record, each send is accepted for the record of its sender, each receipt for the record of its receiver, and at the end the sent messages do not make a done record.

Note: the search judges each state in which one or more message was sent. The first records are judged apart: when the search finds no failure, the protocol completes if the first record is done or a role can send a message from it. Basis: argued, by Claude: the state after that message is a state that the search judged.

Note: the reference verifier writes `not established`, with a sentence in the member `why`, in three cases. The protocol is not shown safe. Or a search did not finish within `budget`. Or the verifier has no number of rounds that decides completion for the shape of the protocol.

Basis of the verdict on completion, in three parts. (1) That each way decides whether the protocol is live with the histories of LoST: proofs by hand in the notes of the platform that the code was borrowed from (`docs/theory/verifying_by_constraints_proofs.md`, `docs/theory/liveness_and_search_proofs.md` and `docs/theory/how_many_siblings_are_enough.md` of that checkout), and `docs/theory/key_shapes_proofs.md` here. The first three are not in this repository, and Claude did not read them against this code. No machine checked the proofs. (2) That a safe protocol is live with the histories of LoST exactly when it completes: proved: a proof by hand, by the proof reader, 2026-12-01 (`docs/theory/peer_completion_proofs.md`, section 2), for an enactment value that has the seed's value for each external key. No machine checked the proof. (3) run: `tests/verdict/test_peer_verdict.py`. For 51 protocols, an engine walks every peer state of one enactment, with two values of each key that is not an entry key: 5,247 states, and each walk closes. No protocol that is shown safe reaches a second production. For the 34 protocols with a verdict on completion in whose walk no key can run out of values, `proved` is "each state reaches a done state" and `refuted` is "some state reaches none". Each run of a `refuted` is accepted by the engine, step by step.

Note: the code that decides completion was in the verifier until 2026-11-30, was removed at commit `62e4247` when the verdict was for one record, and came back as it was on 2026-12-01 (Richard: "Yes, start it"). Its own tests and vectors came back with it (`tests/wire/test_liveness.py`, `test_chain_liveness.py`, `test_one_child.py`).

Note: until 2026-12-01 the reference verifier decided completion on one record, in six ways (`one level`, `one round`, `rounds`, `round messages`, `chosen round`, `every value`). They went with the verdict for one record; the code is in the history of the repository at commit `70a14b7`. The name `one round` is now the name of a way of the search.

## 9. The engine

**Status of this section:** written again on 2026-12-01 for agents that each keep a record, from the draft `section-9-for-peers.md`, on Richard's word of that day ("Yes, build it"). The section as it was until then, for one record of a whole enactment, is in the history of the repository at commit `afc2d70`. Richard decided that each agent keeps its own record, with no place that has the whole enactment, and that each message has each entry key (MSG-9, section 5.5). He decided earlier what an engine does with a record of the wrong form (REC-10) and that a record has one value for each entry key. Since 2026-12-01 a record has cells, with each value once (Richard: "Yes, build it", from the draft `record-as-cells.md`): section 9.1 was written again, and the sentences of sections 9.3 to 9.10 that name a slot. The record as it was until then, a list of slots with each value of each message, is in the history of the repository at commit `d7231ca`. He read the text on 2026-12-02 and said that it looks really good. The vectors for the engine are in `tests/engine/vectors/engine.json`, one or more for each rule of this section. The draft says which choices Claude made and what each note rests on.

An engine is a set of functions. Each function takes JSON values and returns a JSON value. An engine is made for one protocol, which this section calls "the protocol".

Note: CONF-3 applies to each function. A function reads its inputs and the protocol, and nothing else.

### 9.1 The record

A record is what one caller has of one enactment: the seed, the values of the entry keys, and cells. A cell has values, each once, and the names of messages. A record is a JSON object.

**REC-1.** A record MUST have exactly four members: `protocol`, `seed`, `entry` and `cells`. [ours]

**REC-2.** The member `protocol` MUST be the hash of the protocol. [ours]

**REC-3.** The member `seed` MUST be an object. The seed MUST have one member for each external parameter of the protocol, under the name of the parameter. The seed MUST have no other member. [departs: BSPL §3.3, where a protocol with an `in` parameter gets the value from another protocol]

**REC-15.** The member `entry` MUST be an object. If `cells` has no item, `entry` MUST have no member. Otherwise `entry` MUST have one member for each entry key of the protocol that is not external, under the name of the key, and no other member. [ours]

**REC-4.** The member `cells` MUST be a list. Each item of the list MUST be a cell. [ours]

A cell has what the record has at one set of values of the keys that are not entry keys. A cell is a JSON object. The rules of a cell use four terms.

| Term | Definition |
|---|---|
| cell keys of a message | The keys of the message that are not entry keys. |
| cell keys of a parameter | For a non-key that is not external: the keys of its home that are not entry keys. |
| slot | A name under `messages` of a cell, with that cell. The message of the slot is the message of that name. |
| keys of a slot | A value for each key of the message of the slot: the value in the seed, for an external key; the value under `entry`, for another entry key; the value under `keys` of the cell, for each other key. |

**REC-16.** A cell MUST have exactly three members: `keys`, `values` and `messages`. `keys` and `values` MUST be objects. `messages` MUST be a list. [ours]

**REC-17.** Each item of `messages` MUST be the name of a message of the protocol. The names under `keys` of the cell MUST be the cell keys of that message: each of them, and no other name. [ours]

**REC-18.** Each name under `values` MUST be the name of a parameter of the protocol that is not a key and is not external. The names under `keys` of the cell MUST be the cell keys of that parameter: each of them, and no other name. [ours]

**REC-19.** A cell MUST have one or more item in `messages`, or one or more member under `values`. [ours]

**REC-20.** For each slot of the record, and for each input and each output of its message that is not a key and is not external, the record MUST have a value for the parameter at the keys of the slot. The record has a value for a parameter at keys *K* when it has a cell whose `keys` has, for each cell key of the parameter, a value that is equal to the value of *K* (section 6), and no other member, and that cell has the parameter under `values`. [LoST III-C]

**REC-21.** For each cell and each parameter under its `values`, the record MUST have a slot that has the value. A slot has the value when its message has the parameter as an input or as an output, and the keys of the slot have, for each name under `keys` of the cell, an equal value (section 6). [ours]

**REC-22.** Each cell MUST come before the next cell of the list, in this order: a cell with fewer members under `keys` comes first; two cells with the same number are in the order of the canonical JSON of their `keys` (RFC 8785), the two texts compared as section 7.3 compares names. Each item of `messages` MUST come before the next item, in the order of names (section 7.3). [ours]

**REC-9.** Each value in the seed, under `entry` and in a cell MUST be a value of the type of its parameter, in its normal form (section 6). [ours]

**REC-10.** If a record breaks one of the rules REC-1 to REC-4, or one of the rules REC-15 to REC-22, an engine MUST refuse the record. For such a record, an engine MUST NOT return an outcome, a record or a list of message templates. [ours]

The answer of an engine that refuses a record is a JSON object: `{"record": "refused", "rules": [...]}`. The member `rules` has the form that section 3.1 defines for the answer of a loader.

Note: an engine does not have to find every rule that a record breaks. An engine passes a vector for a refused record if its answer contains one or more of the rules that the record breaks and no other rule.

Note: an engine does not have to check REC-9. The values in a record are the values that an engine put there when it accepted the messages (OUT-3, ENG-2). The caller keeps the record and is responsible for those values. This document defines no answer for a record that breaks REC-9 and no other rule.

Example: a record of a protocol with the external key `id`, after the message `Left` was accepted. `Left` has the output `p`. The protocol has no other entry key, so `entry` has no member.

```json
{"protocol": "sha256:5f0c…",
 "seed": {"id": "R-1"},
 "entry": {},
 "cells": [{"keys": {}, "values": {"p": "from a"}, "messages": ["Left"]}]}
```

Example: a record of a protocol with the entry key `id`, which the message `Open` mints, and the key `round`, which the message `Offer` mints. The home of `item` and of `deal` is `id`. The home of `price` and of `answer` is `id` and `round`. The record has the messages of two rounds.

```json
{"protocol": "sha256:0cf8…",
 "seed": {},
 "entry": {"id": "h-17"},
 "cells": [
  {"keys": {},               "values": {"deal": "none", "item": "lamp"},           "messages": ["Close", "Open"]},
  {"keys": {"round": "r-0"}, "values": {"answer": "too high", "price": "140.00"}, "messages": ["Answer", "Offer"]},
  {"keys": {"round": "r-1"}, "values": {"answer": "too high", "price": "139.00"}, "messages": ["Answer", "Offer"]}]}
```

Note: a record has each value once. `Offer` and `Answer` of each round have the input `item`, and the record has `item` in one place: the cell with no key, because the home of `item` is the entry key alone.

Note: each message has each entry key (MSG-9). Thus the keys of a message are the entry keys and its cell keys, and the home of a parameter has each entry key.

Note: a record has the messages of one enactment, and an enactment has one value for each entry key: the seed has the value of an external key, and `entry` has the value of each other entry key. A message with another value for an entry key is a message of another enactment, and an engine refuses the transaction or the sent message (OUT-7).

Note: a record does not have a value twice. So it cannot have two values for an entry key, and it cannot have two values for a parameter under the keys of its home. A caller cannot write such a record in this form.

Note: a record does not have the value of an external parameter in a cell. The seed has it.

Note: `REC-22` asks that each item comes before the next. Thus no two cells have equal `keys`, and no name is twice in a cell. The cell with no key is first.

Note: two cells are at the same place when their `keys` are equal by section 6. That is when the canonical JSON of the two is the same text, which is what `REC-22` compares. An engine does not use the equality of its host language for this. Example: for a key of the type `JSON`, the values `true` and `1` are two values, and their cells are two cells; in some languages the two are equal. Basis: found by the proof reader, 2026-12-01, in the reading of an experiment (`JsonRound` of `docs/theory/compact_record_proofs.md`).

Note: the order of `REC-22` compares texts. It is not the order of numbers: for a key of a number type, the cell of 10 comes before the cell of 9.

Note: the order of the cells and of the names is not the order in which the record got its messages. A record does not say that order. Two records that have the same messages are equal (UNI-1).

Note: a cell can have values and no message. Example: an agent received `Answer` of the round `r-0` of the protocol above, and nothing else. `Answer` has the inputs `item` and `price`. The record of the agent has `item` in the cell with no key, and that cell has no message.

```json
{"protocol": "sha256:0cf8…",
 "seed": {},
 "entry": {"id": "h-17"},
 "cells": [
  {"keys": {},               "values": {"item": "lamp"},                           "messages": []},
  {"keys": {"round": "r-0"}, "values": {"answer": "too high", "price": "140.00"}, "messages": ["Answer"]}]}
```

Note: `REC-20` and `REC-21` say that the values and the messages of a record fit: each message has its values, and each value is in a message. No engine makes a record that breaks one of them (ENG-2). A caller can make one, for example when it takes a name or a value out of a cell.

Example: a record that breaks REC-20. The record has the message `Left`, and it does not have the value of `p`, which `Left` produces.

```json
{"protocol": "sha256:5f0c…",
 "seed": {"id": "R-1"},
 "entry": {},
 "cells": [{"keys": {}, "values": {}, "messages": ["Left"]}]}
```

Note: none of the rules REC-15 to REC-22 follows from the others. Basis: proved: a proof by hand, by the proof reader, 2026-12-01 (`docs/theory/compact_record_proofs.md`, "Independence"): for each rule, a record that breaks that rule and keeps the seven others. No machine checked the proof. run: `experiments/compact_record/proof_reader/rule_witnesses.py`.

Note: the rules of this section do not show that a record was not changed. A changed record can keep each of them. A caller that needs to know that a record was not changed can sign the record or keep a chain of hashes. That is outside this document.

Note: a record with no cell is the record of an enactment before the first message.

Note: a record does not say which agent keeps it, and it does not say which role the agent has. A record can have the messages of one agent, or of several.

Note: a record does not contain the sender of a message or a time.

Note: a key that a message mints, and that is not an entry key, is under `keys` of the cell of the message.

Note: the rules REC-5 to REC-8 and REC-11 to REC-14 were rules of a record that was a list of slots, until 2026-12-01. Their identifiers are not used again.

### 9.2 The transaction

A transaction is what a sender gives to the engine. A transaction is a JSON object.

**TRN-1.** A transaction MUST have exactly four members: `protocol`, `message`, `keys` and `out`. [ours]

**TRN-2.** The member `protocol` MUST be the hash of the protocol. [ours]

**TRN-3.** The member `message` MUST be the name of a message of the protocol. [ours]

**TRN-4.** The member `keys` MUST be an object. It MUST have one member for each key that is an input of the message, under the name of the key. It MUST have no other member. [ours]

**TRN-5.** The member `out` MUST be an object. It MUST have one member for each output of the message, under the name of the parameter. It MUST have no other member. [ours]

**TRN-6.** Each value under `keys` and under `out` MUST be a value of the type of its parameter (section 6). [ours]

Example: a transaction for the message `Right`, which has the input `id` and the output `p`.

```json
{"protocol": "sha256:5f0c…", "message": "Right", "keys": {"id": "R-1"}, "out": {"p": "from b"}}
```

Note: a transaction has no value for an input that is not a key. The engine takes the value that the sender has seen (section 9.3).

Note: a key that the message mints is an output, so it is under `out` in the transaction [BSPL §3.4.2]. In an accepted outcome and in a sent message, it is under `keys`.

Note: a value in a transaction does not have to be in its normal form. The engine puts each value in its normal form (OUT-3).

Note: a transaction that breaks a rule of this section is not an error. Its outcome is `malformed` (OUT-4).

### 9.3 What a role knows

The terms of this section are definitions. They are not rules. The rules OUT-7, OUT-8 and OUT-10 (section 9.4), TPL-3 (section 9.6), DON-1 (section 9.7) and RCV-5 (section 9.9) use them. Each term is about one record.

| Term | Definition | Source |
|---|---|---|
| row of a slot | The keys of the slot (section 9.1). And for each input and each output of the message of the slot that is not a key: the value in the seed, when the parameter is external; otherwise the value that the record has for the parameter at the keys of the slot (REC-20). | LoST III-C |
| row of the seed | The members of the seed. A protocol that has no external parameter has no row of the seed. | ours |
| rows of the record | The row of the seed, and then the row of each slot. The slots are in the order of their cells, and the slots of one cell are in the order of its `messages`. | ours |
| what a role has seen | The row of the seed, and then the row of each slot whose message has the role as its sender or as its receiver, in the order of the rows of the record. | LoST III-A |
| value that a role has seen for a parameter at keys | For a parameter *p* that is not a key, a role, and a set of values of keys *K*. If *p* is external: the value of *p* in the seed. Otherwise, if *K* has a value for each key of the home of *p*: the value of *p* in a row that the role has seen, when that row has a value for *p* and has, for each key of the home of *p*, the value of *K*. In every other case, the role has seen no value of *p* at *K*. | LoST III-A |
| candidate | The values of a message that a role sends or wants to send: a value for each key of the message that is given, the values of its outputs when they are given, and, for each input that is not a key, the value that the sender has seen for it at the keys of the candidate, when it has seen one. | LoST III-E, Algorithm 3 |
| agrees | A row agrees with a candidate of a message when the statement that follows is true for each parameter of the message that the row has a value for. A parameter that the message adorns `nil`, and an output of the message that is not a key, are left out. The statement: the candidate has a value for the parameter, and the two values are equal (section 6). | departs: LoST III-E, Algorithm 3, lines 4 and 5 |
| knows | A role knows a parameter for a candidate when one of the rows that the role has seen has a value for the parameter and agrees with the candidate. | LoST III-E, Algorithm 3, lines 2 to 8 |

Note: the role has seen one value at most: a record has a value once (section 9.1).

Note: the row of a slot has a value for each parameter of its message that is not adorned `nil`. A rule that speaks of `keys`, `in` or `out` of a slot speaks of the values of the row for the keys, for the inputs that are not keys, and for the outputs that are not keys.

Note: in LoST each agent keeps its own history of the messages that it sent or received (LoST III-A). A record of one agent is that history.

Note: when a record has the messages of several agents, a role has seen each message of the record that it is the receiver of, from the moment the message is in the record. Such a record is those agents with each message between them received at once. It is not those agents with a record each: a role can send earlier than it could with its own record, and a transaction can be refused for the value of an entry key that the role has not seen. Basis: the eleventh answer, section 7 (`EarlyKnowledge`, `OnlyOpen`, and `ForkEntry` with two of its roles in one record); run, `experiments/peer_records/draft_checks.py`.

Note: LoST compares a candidate with a stored message on every parameter that both have (Algorithm 3, line 5), and finds a second value for an output when the message is inserted (Algorithm 1, lines 8 to 13). Here the outputs that are not keys are left out of the comparison. Thus a role that has seen a value of an output knows that output, whatever value the candidate has for it, and the outcome is `refused` with the reason `already known`.

### 9.4 The outcome

The first function of an engine takes a record and a transaction. The function of section 9.9 takes a record and a sent message. Each returns an outcome. An outcome is a JSON object.

**OUT-1.** An outcome MUST have the member `outcome`. The value MUST be one of the five words in the table. An outcome MUST have the other members that the table gives for that word, and no other member. [ours]

| `outcome` | Meaning | Other members |
|---|---|---|
| `accepted` | The message can be added to the record. | `message`, `keys`, `in`, `out` |
| `duplicate` | The record already has a slot that is equal to this message. | none |
| `refused` | The sender cannot send the message now. Or the message is not a message of this record. | `reasons` |
| `malformed` | The transaction or the sent message breaks a rule of its form. | `problems` |
| `conflict` | The record has another value for a parameter of the message. | `collisions` |

**OUT-2.** The outcome of a transaction MUST be the first of these that applies: `malformed` (OUT-4); `refused` because of another enactment (OUT-7); `duplicate` (OUT-5); `refused` because of what the sender knows (OUT-8); `conflict` (OUT-10); `accepted`. [LoST III-E, Algorithm 3]

**OUT-3.** In an `accepted` outcome, `message` MUST be the name of the message. `keys` MUST have the value of each key of the message. `in` MUST have the value of each input that is not a key: for a transaction, the value that the sender has seen. `out` MUST have the value of each output that is not a key. Each value MUST be in its normal form (section 6). [ours]

Example:

```json
{"outcome": "accepted", "message": "Right", "keys": {"id": "R-1"}, "in": {}, "out": {"p": "from b"}}
```

#### Malformed

**OUT-4.** If the transaction breaks a rule of section 9.2, the outcome MUST be `malformed`. The member `problems` MUST be a list of one or more problems. A problem MUST be an object with exactly two members: `problem` and `at`. [ours]

| `problem` | Meaning | `at` |
|---|---|---|
| `missing` | A member that the form requires is not there. | The place where the member belongs. |
| `not expected` | A member is there, and the form has no such member. | The place of the member. |
| `wrong type` | The value is not of the type that belongs at the place. | The place of the value. |
| `another protocol` | The member `protocol` is not the hash of the protocol. | `["protocol"]` |
| `unknown message` | The member `message` is not the name of a message of the protocol. | `["message"]` |

A place is a list of steps from the top of the transaction. A step is a string for a member of an object, or a whole number for a position in a list. The first position is 0.

The problems of a transaction are found in four stages. The list contains the problems of the first stage that finds one or more.

1. The transaction is not an object: one problem, `wrong type` at `[]`. Otherwise: `missing` for each of the four members that is not there, and `not expected` for each other member.
2. `another protocol`, if TRN-2 is broken.
3. `unknown message`, if TRN-3 is broken.
4. For `keys` and then for `out`: `wrong type` at the member if it is not an object; otherwise `missing` for each name that TRN-4 or TRN-5 requires and that is not there, and `not expected` for each other name. Then, for each value that is there under a required name: `wrong type` if the value is not of the type of its parameter. For a value of a struct type or a list type, section 6 gives the one place that is reported.

Example: the transaction has no `keys`, and it has a member `extra`.

```json
{"outcome": "malformed",
 "problems": [{"problem": "missing", "at": ["keys"]}, {"problem": "not expected", "at": ["extra"]}]}
```

Note: a problem contains no text, no copy of the value and no name of the expected type. The value is at the place, and the protocol has the type.

#### Duplicate

**OUT-5.** If the record has a slot of the same message whose row has, for each key of the message and for each output that is not a key, a value that is equal to the value of the transaction, the outcome MUST be `duplicate`. Equality is the equality of section 6, after each value is put in its normal form. [LoST III-E, Algorithm 1, lines 5 to 6]

Note: a sender that does not know whether the engine received a transaction can send the transaction again. The second outcome is `duplicate`, and the record does not change.

#### Refused

**OUT-6.** In a `refused` outcome, the member `reasons` MUST be a list of one or more reasons. A reason MUST be an object with exactly two members: `parameter`, which is the name of a parameter of the message, and `reason`, which is one of the five words in the table. [ours]

| `reason` | Meaning | Source |
|---|---|---|
| `unknown` | The parameter is an input, and the sender does not know a value. | LoST III-A |
| `already known` | The parameter is an output, and the sender already knows a value. | LoST III-A |
| `must be unknown` | The parameter is adorned `nil`, and the sender knows a value. | LoST III-A |
| `another enactment` | The parameter is an entry key, and the record has another value for it. | ours |
| `another seed` | The parameter is external and is not a key, and the seed has another value for it. | ours |

**OUT-7.** For each entry key of the message of a transaction or of a sent message: if the record has a value for that key, and the value is not equal to the value in the transaction or in the sent message, the outcome MUST have a reason with that key and the word `another enactment`. The value that the record has for a key is the value in the seed, or else the value under `entry`. If there is one or more such reason, the outcome MUST be `refused`, and `reasons` MUST have these reasons and no other. [ours]

**OUT-8.** The candidate of a transaction has the value of each key of the message, the value of each output, and, for each input that is not a key, the value that the sender has seen at those keys. The rows are the rows that the sender of the message has seen. For each parameter of the message, the outcome MUST have a reason in the three cases that follow, and in no other case. If there is one or more such reason, the outcome MUST be `refused`, and `reasons` MUST have these reasons and no other. [LoST III-A; LoST III-E, Algorithm 3, lines 9 to 14]

| Adornment of the parameter | The sender | `reason` |
|---|---|---|
| `in` | does not know the parameter for the candidate | `unknown` |
| `out` | knows the parameter for the candidate | `already known` |
| `nil` | knows the parameter for the candidate | `must be unknown` |

Note: a record has the messages of one enactment. An entry key has one value in a record (section 9.1). A transaction or a sent message that has another value for an entry key belongs to another enactment, and thus to another record.

#### Conflict

**OUT-9.** In a `conflict` outcome, the member `collisions` MUST be a list of one or more collisions. A collision MUST be an object with exactly three members: `parameter`, `message` and `keys`. `parameter` is the name of a parameter of the message for which the record has another value. `message` is the message of the slot that has the other value, and `keys` is the keys of that slot (section 9.1). [ours]

Example:

```json
{"outcome": "conflict",
 "collisions": [{"parameter": "p", "message": "Left", "keys": {"id": "R-1"}}]}
```

**OUT-10.** A slot collides with a message on a parameter when the five statements that follow are true. For each slot of the record and each parameter on which the slot collides with the message, the outcome MUST have one collision, and no other. If there is one or more collision, the outcome MUST be `conflict`. For a transaction, the values of the message are the values of its candidate. [departs: LoST III-E, Algorithm 1, lines 8 to 13]

1. The parameter is not a key, and it is not external.
2. The message has a value for the parameter, as an input or as an output.
3. The row of the slot has a value for the parameter.
4. For each key of the home of the parameter, the row and the message have equal values.
5. The two values of the parameter are not equal.

Note: LoST makes this check when an adapter inserts a message, for a message that the agent sends and for one that it receives (Algorithm 1, which Algorithm 3 calls at line 17). LoST compares a stored message with the new one on each key that both have. This rule compares on the keys of the home of the parameter. The two differ when a message has more keys than the home: two messages of two rounds that each have a value of a parameter of the task are compared here, and not there.

Note: a collision is a second value. Two messages that each produce a parameter, with equal values, are not a collision, and an engine accepts the second. A verifier shows that a safe protocol has no second production (section 8.3).

Note: for a record that has only the messages of the sender, no transaction has the outcome `conflict`: a row with a value for an output makes the output known, and OUT-8 refuses the transaction before this rule. Basis: proved: a proof by hand, by the proof reader, 2026-12-01 (`docs/theory/peer_records_proofs.md`, section 2). No machine checked the proof. run: `experiments/peer_records/draft_checks.py`: in the walks of 20 protocols, no transaction for an agent's own record has the outcome `conflict`. For a record of several agents the note is false (`ThirdProducer` with two producers in one record).

Note: a collision does not contain the two values.

#### A sent message of another seed

**OUT-12.** For each external parameter of a sent message that is not a key: if the value in the sent message is not equal to the value in the seed, the outcome MUST have a reason with that parameter and the word `another seed`. [ours]

Note: OUT-12 applies to a sent message (RCV-5). It does not apply to a transaction: the candidate of a transaction has the value of the seed.

### 9.5 The next record

The second function of an engine takes a record and an outcome that the first function, or the function of section 9.9, returned for that record. It returns a record.

**ENG-1.** If the outcome is not `accepted`, the function MUST return the record without a change. [ours]

**ENG-2.** If the outcome is `accepted`, the function MUST return the record that keeps the rules of section 9.1 and that has the slots of the record and one more: the slot of the message of the outcome, with the row that has the members of `keys`, `in` and `out` of the outcome. The members `protocol` and `seed` MUST NOT change. [ours]

Note: there is one such record (UNI-1). The name of the message is in the cell of its keys, and each value of the outcome that is not external is in the cell of the keys of its home. With the first message, `entry` gets the value of each entry key that is not external.

Note: a value of the outcome that the record already has is not written again. It is equal to the value of the record, because the outcome is `accepted` and not `conflict` (OUT-10).

Note: the function reads the protocol: it needs the entry keys and the home of each parameter. It applies no rule that accepts or refuses a message. A caller that keeps the accepted outcomes can make the record again from the first record, in any order.

Note: this document defines the function for an outcome that the first function, or the function of section 9.9, returned for the same record. It defines no answer for another outcome.

Basis of the first note: proved: a proof by hand, by the proof reader, 2026-12-01 (`docs/theory/compact_record_proofs.md`, section 4). No machine checked the proof. run: `experiments/compact_record/draft_checks.py`, and `tests/engine/test_section_9_reading.py`, which holds each next record of the reference engine to this rule.

### 9.6 The message templates of a role

The third function of an engine takes a record and the name of a role. It returns a list of message templates. A message template is a JSON object.

**TPL-1.** The name MUST be the name of a role of the protocol. If it is not, an engine MUST refuse it, and MUST NOT return a list of message templates. [ours]

The answer of an engine that refuses the name of a role is a JSON object: `{"role": "refused", "rules": ["TPL-1"]}`.

**TPL-2.** A message template MUST have exactly five members: `protocol`, `message`, `keys`, `in` and `supply`. `protocol` MUST be the hash of the protocol. `message` MUST be the name of a message whose sender is the role. `keys` MUST be an object with the value of each key that is an input of the message. `in` MUST be an object with the value of each input that is not a key. `supply` MUST be the list of the names of the outputs of the message. [ours]

**TPL-3.** The list MUST have one message template for each message *m* and each choice *K* for which all the statements that follow are true, and no other template. [LoST III-E, Algorithm 3; ours]

1. The sender of *m* is the role.
2. *K* has one value for each key that is an input of *m*. Each value is a value that a row that the role has seen has for that key.
3. For each input of *m* that is not a key, the role has seen a value at *K*.
4. Let the candidate have *K*, the values of statement 3, and, for each entry key that *m* mints and that the record has a value for, that value. For this candidate, no parameter of *m* gives a reason (OUT-8).

Note: a record has one value for each entry key (section 9.1). When *m* mints an entry key that the record has a value for, a transaction with another value is of another enactment (OUT-7). Thus statement 4 tests the one value that an engine can accept.

Note: a message template does not have that value. The sender supplies it, as it supplies each minted key.

Note: for the record of one agent, each transaction that an engine accepts has exactly one message template: the template has the message and the input keys of the transaction, and its `in` is the `in` of the outcome. Basis: proved: a proof by hand, by the proof reader, 2026-12-01 (`docs/theory/peer_records_proofs.md`, section 8). No machine checked the proof. run: `experiments/peer_records/draft_checks.py`, at each accepted send of the walks.

Note: a message template can have no transaction that an engine accepts. The same section gives the exact test. Example (`PartialPick`): a message mints two keys, the type of the first has one value, and the sender has already sent that value in another message.

Example: the role `c` has seen the message `Left`, and can send `Round`, which mints the key `r`.

```json
[{"protocol": "sha256:5f0c…", "message": "Round", "keys": {"id": "R-1"}, "in": {"p": "from a"}, "supply": ["r"]}]
```

Note: a transaction that is made from a message template has the `protocol`, the `message` and the `keys` of the template, and `out` with a value for each name in `supply`.

Note: a message template has no value for a key that the message mints. The sender supplies a new value. The engine does not know which values are new; the outcome of the transaction says whether the value is one (OUT-8, OUT-10).

Note: an agent that reads a message template sees only values that its role has seen.

### 9.7 Whether a record is done

The fourth function of an engine takes a record. It returns `true` or `false`.

These terms are definitions. Each is about one record.

| Term | Definition | Source |
|---|---|---|
| task | A record has a task when one row of the record has a value for each entry key. | ours |
| binding | The values that one row of the record has for the keys of the protocol, for a row that has a value for one or more entry keys. | ours |
| joined bindings | The smallest set that has each binding, and that has the union of each two of its members that are equal on each key that both have. | ours |
| whole binding | A joined binding that has a value for each key of the protocol. | BSPL §2, "Uniqueness" |
| bound | A required parameter is bound in a whole binding in one of two cases. The parameter is external: the seed has its value. Or a row of the record has a value for the parameter, and that row has, for each key of the home of the parameter, the value of the whole binding. | LoST III-C |

**DON-1.** The function MUST return `true` when the record has a task and the three statements that follow are true. In every other case the function MUST return `false`. [LoST III-C; ours]

1. The record has one or more whole binding.
2. Each required parameter is bound in each whole binding.
3. For each binding, a whole binding has an equal value for each key of the binding.

Note: a record has one value for each entry key (section 9.1). Thus a record is about one task: each row that has an entry key has the same value for it. For the same reason an external parameter is bound in each whole binding: each slot that has an external key has the value of the seed for it.

Note: each row of a slot has each entry key (MSG-9). Thus a record has a task when it has a slot. A record with no slot has a task when the protocol has an external key: the entry keys are then the external keys, and the seed has them (the note of MSG-9 on which message begins an enactment).

Note: statement 2 is the completeness of LoST III-C: each parameter that is not nilable gets a value. Statement 3 says that nothing is left half made: each set of keys that a message started is part of a whole binding.

Note: the answer is about the values that the record has. It is not about the messages that a role can still send. The answer can be `true` for one record and `false` for the next record, after another message is accepted.

Note: an engine sends no event when the answer changes. Software outside the engine can give events to a consumer: one with the answer when the consumer starts to listen, and one at each change after that. That software is outside this document (section 3.3).

Note: the answer is about the record that is given. For a record that has each message of the enactment, the answer is the answer for the enactment.

Note: a record of one agent can lack a message that the agent did not send or receive. Then the answer for that record can be `false` when the enactment is complete, and it can stay `false`. LoST does not require that an agent knows that an enactment is complete (LoST III-G). A protocol in which an agent must know has a message that tells it.

Note: the answer for a record of one agent can be `true` when another agent has started a part of the enactment that this agent has not seen.

Basis of the three notes: the eleventh answer, section 6 (c) and (d) (`Purchase`, `UnseenRound`). For a record that has the slots of several agents, the answer is the answer of LoST's test of completion for their histories, also while messages are on their way.

### 9.8 The order of each list

Each list in an answer of an engine has one order. The order follows from names and from the record. It does not follow from the order in which a protocol document has its parts.

"By name" is the order that section 7 defines for names.

**ORD-1.** The reasons of a `refused` outcome MUST be in the order of the names of their parameters. [ours]

**ORD-2.** The problems of a `malformed` outcome MUST be in this order: in stage 1, the `missing` problems by name and then the `not expected` problems by name; in stage 4, the problems of the names under each member, in each the `missing` problems by name and then the `not expected` problems by name; then the `wrong type` problems of the values under each member, by name. The members are `keys` and then `out` for a transaction, and `keys`, then `in`, then `out` for a sent message. [ours]

**ORD-3.** The collisions of a `conflict` outcome MUST be in the order of their slots in the record. The collisions with one slot MUST be in the order of the names of their parameters. [ours]

Note: the order of the slots of a record is the order of section 9.3: by cell, and in one cell by name (REC-22). It is not the order in which the record got its messages. Until 2026-12-01 a rule `ORD-4` said that the slots were in the order of arrival; its identifier is not used again.

**ORD-5.** The message templates of a role MUST be in the order of the names of their messages. The templates of one message MUST be in the order of their choices: the keys are taken by name, and the last key changes first. The values of one key MUST be in the order in which the rows that the role has seen have them, each value once. `supply` MUST be by name. [ours]

### 9.9 Receiving a message

The fifth function of an engine takes a record and a sent message. It returns an outcome. A sent message is a JSON object.

**RCV-1.** A sent message MUST have exactly five members: `protocol`, `message`, `keys`, `in` and `out`. [ours]

**RCV-2.** The member `protocol` MUST be the hash of the protocol. The member `message` MUST be the name of a message of the protocol. [ours]

**RCV-3.** The member `keys` MUST be an object with one member for each key of the message, and no other member. The member `in` MUST be an object with one member for each input of the message that is not a key, and no other member. The member `out` MUST be an object with one member for each output of the message that is not a key, and no other member. [ours]

**RCV-4.** Each value under `keys`, under `in` and under `out` MUST be a value of the type of its parameter (section 6). [ours]

**RCV-5.** The outcome MUST be the first of these that applies: `malformed`, if the sent message breaks one of the rules RCV-1 to RCV-4; `refused`, if OUT-7 or OUT-12 gives one or more reason, with those reasons and no other; `duplicate`, if the record has a slot of the message whose row has, for each key, each input and each output of the message, a value that is equal to the value of the sent message; `conflict` (OUT-10); `accepted`. [LoST III-E, Algorithms 1 and 2]

**RCV-6.** In an `accepted` outcome, `message`, `keys`, `in` and `out` MUST be those of the sent message, with each value in its normal form (section 6). [ours]

The problems of a `malformed` sent message have the form of OUT-4, and they are found in the four stages of OUT-4, with the five members of RCV-1 in stage 1 and with `keys`, `in` and `out` in stage 4.

Example: the sender's engine accepted `Quote`. The sender passes this on.

```json
{"protocol": "sha256:5f0c…", "message": "Quote", "keys": {"id": "R-1"}, "in": {"item": "fig"}, "out": {"price": "5"}}
```

Note: a sent message has the members `message`, `keys`, `in` and `out` of the `accepted` outcome of its sender, and the hash of the protocol.

Note: no rule of this function reads what a role knows. An agent can receive a message at any time (LoST III-D). A message can arrive before the message that produced one of its inputs.

Note: the function does not ask which role receives the message. The caller gives a message to the record of an agent that is its receiver.

Note: a message that arrives a second time has the outcome `duplicate`, and the record does not change (LoST III-F).

Note: the outcome `refused` with `another enactment` says that the message is of an enactment that has another record. The caller gives it to that record.

Note: this document does not say how a message moves from one agent to another, or who sent it (section 2).

### 9.10 Two properties

Each is a property (section 1.5). It is not a rule.

**UNI-1.** Let two records keep each rule of section 9.1, and let them have the same protocol and equal seeds. The two records are equal if, and only if, the one has a slot of a message with a row exactly when the other has a slot of that message with an equal row.

**UNI-2.** A second production is two sent messages whose messages both have a parameter as an output: for a non-key, with equal values of each key of its home; for a key, with equal values of the key and of each key that both have. Let no second production be reached. Let each agent keep a record, each with an equal seed; let each agent send only what its engine accepts for its record; and let each sent message be received at any later time, in any order, any number of times, or never. Then no sent message has the outcome `conflict` or the reason `another seed`. And for each set of the records **that have equal values for each entry key**, there is a record that keeps each rule of section 9.1 and whose slots are the slots of those records; giving each slot of one of the records to an engine with another, as a sent message, in any order, has the outcome `accepted` or `duplicate` each time.

Note: thus the record of an agent does not depend on the order in which the agent got its messages, and each function of an engine gives the same answer, with each list in the same order.

Note: the message of a slot is part of the statement. Two messages can have the same row. Example: the messages `A` and `B` each have the key `t` and no other parameter. A record with `A` alone and a record with `B` alone have one slot each, with equal rows, and they are two records: a transaction of `A` is a `duplicate` for the first, and the second accepts it.

Basis of `UNI-1`: proved: a proof by hand, by the proof reader, 2026-12-01 (`docs/theory/compact_record_proofs.md`, sections 2 and 3). A first sentence, about rows without their messages, is refuted there (`NameOnly`). No machine checked the proof. run: `experiments/compact_record/draft_checks.py`: for each of 2,779 records, the accepted messages in three orders give equal records; and `NameOnly`. That no rule that accepts or refuses a message reads the order of the messages was proved for a record that was a list of slots: `docs/theory/peer_records_proofs.md`, section 3.

Basis of `UNI-2`: proved: the same answer, sections 5 (a) and 6. No machine checked the proofs. The condition in bold is necessary and sufficient. run: the same script, at each state of the walks of 20 protocols, with two values of each parameter.

Note: `UNI-2` as first written had no condition on the entry keys, and it was false. In `ForkEntry` (section 6 of the answer) no second production is reached, each of four messages is accepted where it is sent and where it is received, and then two agents have two values of one entry key. run: 313 states, none with a second production, 40 in which the slots of all the agents have two values for one entry key (a record was then a list of slots, and the rule was `REC-11`).

Note: "no second production is reached" is the property that section 8.3 can name "safe". The verdict `transfer` of the reference verifier is sufficient for it and not equivalent to it: the search can report a conflict for a protocol in which no second production is reached (`PartialPick`, section 5 (c) of the answer; run: 9 states, none with a second production, and the search says unsafe).

Note: with `MSG-9`, two sent messages of two enactments are never a second production, of a non-key or of a key, because each home and each message has each entry key. So "no second production is reached" is a property of each enactment by itself, and the verdict `transfer`, which the search gives for one enactment, is sufficient for it in a run with any number of enactments. proved: by hand, the proof reader (`docs/theory/enactment_key_proofs.md`, sections 4 (c) and 5 (a)). The verdict is still not equivalent to it: `PartialPickW` has `MSG-9`, the search says unsafe, and no second production is reached (section 5 (b); run: her `check.py`, and Claude's `own_checks.py`: 9 states, none with a second production).

## 10. The form of a vector

**Status of this section:** draft of 2026-11-29. Richard decided that a vector for an engine is one call of one function (2026-11-28); he read the text on 2026-12-02 and said that it looks really good.

A vector is a JSON object. It has an input and the answer that a conforming implementation gives for that input. Vectors are in vector files.

This section has no rules. CONF-2, CONF-7 and CONF-9 say when an implementation passes a vector.

### 10.1 The vector file

A vector file is a JSON object with the members that follow.

| Member | Content |
|---|---|
| `description` | A text for a person. |
| `vectors` | A list of vectors. |
| `protocols` | Only in a vector file for an engine: an object that has the body of a protocol document (section 7) under the name of each protocol. |

Each vector has the member `name`, a string. Two vectors of one file do not have the same name.

The depth of nesting of a vector file is 64 or less, as for a protocol document (section 7). Thus a parser that reads protocol documents reads the vector files.

### 10.2 A vector for a loader

| Member | Content |
|---|---|
| `name` | The name of the vector. |
| `document` | The protocol document, as a JSON value. |
| `text` | In place of `document`: the text of the document, as a string. A vector has `text` when the fault is in the text itself, or when the document is nested too deep for a vector file. |
| `answer` | `accepted` or `refused`. |
| `breaks` | Only when the answer is `refused`: every rule that the input breaks. |

A loader passes a vector with the answer `accepted` when it accepts the input. A loader passes a vector with the answer `refused` when it refuses the input and its answer contains one or more of the rules under `breaks` and no other rule (CONF-7).

### 10.3 A vector for a compiler

| Member | Content |
|---|---|
| `name` | The name of the vector. |
| `charter` | The text of the charter, as a string. |
| `answer` | `accepted` or `refused`. |
| `breaks` | Only when the answer is `refused`: every rule that the text breaks, or that a protocol in the text breaks. |
| `documents` | Only when the answer is `accepted`, and not in every such vector: an object. Under the name of each protocol that the charter declares, it has the protocol document that a compiler makes (section 15). |

A compiler passes a vector with the answer `accepted` when it does not refuse the text. If the vector has the member `documents`, the compiler also makes one protocol document for each name under `documents` and for no other name, and each document is equal to the document under that name (CONF-5). A compiler passes a vector with the answer `refused` when it refuses the text and its answer contains one or more of the rules under `breaks` and no other rule (CONF-9).

Note: two documents are equal when they are equal as JSON values. The order of the members of an object does not count.

### 10.4 A vector for an engine

A vector for an engine is one call of one function of section 9, with each input of that call.

| Member | Content |
|---|---|
| `name` | The name of the vector. |
| `rules` | The rules of section 9 that the vector tests. |
| `protocol` | The name of a protocol under `protocols` of the file. The engine is made for that protocol. |
| `function` | Which function is called: `outcome` (section 9.4), `next record` (section 9.5), `templates` (section 9.6), `done` (section 9.7) or `received` (section 9.9). |
| the inputs | `record`, and with it: `transaction` for `outcome`; `outcome` for `next record`; `role` for `templates`; nothing more for `done`; `sent`, a sent message, for `received`. |
| `answer` | The value that the function returns, or the word `refused`. |
| `breaks` | Only when the answer is `refused`: every rule that the record or the name of the role breaks. |

An engine passes a vector when its answer is equal to `answer` (CONF-2). Equality of two JSON values is defined in section 6.

When `answer` is the word `refused`, an engine passes the vector when it refuses the input (REC-10, TPL-1) and its answer contains one or more of the rules under `breaks` and no other rule.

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

Note: a vector does not depend on another vector. A person who writes an engine can pass the vectors of one function before the other functions are written.

Note: a protocol in a vector file for an engine has no verdict, and it does not have to be safe. An engine does not read a verdict; a loader does (CONF-4).

## Appendix A. Where the rules depart from BSPL and LoST

**Status of this appendix:** written on 2026-11-30, and again on 2026-12-01 for agents that each keep a record (Richard: "Yes, write it"). read, for the second writing: the LoST paper, section III and its subsections A to G with the three algorithms, in the transcription of the platform that this project began from. The places of the BSPL paper that the appendix names are as they were written on 2026-11-30, but for the row of MSG-9; they were not read again for the second writing. Richard read the text on 2026-12-02 and said that it looks really good.

This appendix is not normative. It is for a reader who knows the two papers. It says where this document differs from them, and it gives a reason for each difference (section 1.7).

### A.1 The papers

| Mark | Paper |
|---|---|
| BSPL | Munindar P. Singh. "Information-Driven Interaction-Oriented Programming: BSPL, the Blindingly Simple Protocol Language". Proceedings of the 10th International Conference on Autonomous Agents and Multiagent Systems (AAMAS 2011), Taipei, pages 491 to 498. |
| LoST | Munindar P. Singh. "LoST: Local State Transfer. An Architectural Style for the Distributed Enactment of Business Protocols". Proceedings of the IEEE International Conference on Web Services (ICWS 2011), pages 57 to 64. |

A place in a paper is given in one of these forms.

| Form | Place |
|---|---|
| BSPL §*n* | A section of the BSPL paper. A name in quotation marks is the name of a paragraph of that section. |
| BSPL L*n* | A line of the syntax in section 3 of the BSPL paper. |
| LoST III-*X* | A subsection of section III of the LoST paper. |
| LoST III-E, Algorithm *n* | An algorithm of that subsection. |

### A.2 The rules that depart

The table has each rule that has the mark `[departs: …]` (section 1.4).

| Rule | The paper | This document | Reason |
|---|---|---|---|
| MSG-3 | BSPL L₄: the adornment of a parameter is optional. A parameter without an adornment can be `in` or `out` (BSPL §3.5.2). | Each parameter of a message has exactly one adornment. | In BSPL, a reference to the protocol chooses the adornment of a parameter that has none. A protocol in a protocol document has no reference to a protocol, so nothing can choose. |
| MSG-9 | BSPL L₃: a message has one key of the declaration or more. LoST III-C: the key of a message is the keys of the declaration that the message has. | Each message has each entry key. | The values of the entry keys in a message say which enactment the message is of. An agent then keeps one record for each enactment, and no record has two. |
| REC-3 | BSPL §3.3: a protocol whose declaration adorns a parameter `in` gets the value from another protocol. A protocol that stands alone adorns each parameter `out`. Only a protocol with no public `in` parameter is enacted (BSPL §4). | A protocol that has external parameters is enacted. The caller gives the value of each external parameter in the seed of the record. | A protocol can be one part of a larger interaction. A value that is made outside the protocol comes in by the seed, and no second protocol is needed to give it. |
| OUT-10 | LoST III-E, Algorithm 1, lines 8 to 13: an adapter does not insert a message when its store has a message with equal keys and another value for a parameter that the two messages have. The agent makes the check when it sends a message and when it receives one. The two messages are compared on each key that both have. | An engine makes the check at the same two moments. It compares at the keys of the home of the parameter. | A parameter has one value under the keys of its home (section 9.1). Two messages of two rounds can each have a value of a parameter whose home is the task; they are compared here, and they are not compared in LoST (`TwoCarriers` of `docs/theory/peer_records_proofs.md`). |

### A.3 Differences that are not in one rule

Most of the rules that make these differences have the mark `[ours]`, because the subject of each such rule is not in the papers. The table gives the differences for the two papers as a whole.

| Subject | The papers | This document | Where | Reason |
|---|---|---|---|---|
| The state of an enactment | Each agent has an adapter. The adapter keeps a local store, with a relation for each message that the agent sends or receives (LoST III-B, III-C, III-E). | A record has what one caller has of one enactment: the seed, and the messages that an agent sent or received. It has each value once, under its parameter and the keys of its home, and the names of the messages. The caller keeps the record and gives it to each function. An engine keeps no data between two calls. | CONF-3, section 9.1, ENG-2 | An engine is a function of the record. It runs with no data store, and the caller decides where the record is kept. LoST keeps a relation for each message, with a tuple for each message that was sent or received, and it does not keep the relation of the protocol (LoST III-C). A record has, of the relation of the protocol, the part that the agent has seen, and which messages brought it; so a record grows by the new values of a message, and not by each value of it. |
| What is checked of the state | The adapter makes its store with Algorithm 1 and reads it as it is. No rule says what a store must be (LoST III-E). | The caller gives the record at each call, and an engine refuses a record that breaks a rule of its form. What Algorithm 1 keeps true of a store, a record has by its form: no message is there twice, and a parameter has one value. The rules say that the messages and the values of a record fit. | REC-10, REC-20, REC-21, REC-22 | An engine did not make the record that it is given. A caller can put a record together, for example from the records of two agents. |
| Who moves a message | The adapter reads from a queue and writes to the queues of other agents. It forwards a message that it sent, it gives a message that it received to the agent, and it tells the sender of a message that it did not insert (LoST III-B, III-E, Algorithms 2 and 3). | An engine sends nothing and reads nothing. Each function returns an outcome. The caller passes a sent message on, gives a received message to the engine, and decides what follows an outcome that is not `accepted`. | CONF-3, OUT-1, RCV-5, section 2 | An engine has no input or output, so it runs in each place and with each way to move a message. This document does not say how a message moves. |
| When a role has a message | Each role has a history of the messages that it sent or received. A role receives a message after the sender sent it, at any later time. A role can always receive (LoST III-A, III-D; BSPL §4). | The same, with the function of section 9.9. In addition, a caller can keep the messages of several agents in one record; then each message between those agents is received at the moment it is sent. | section 9.3, section 9.9 | Each agent keeps its own record, and no place has the whole enactment (Richard, 2026-12-01). One record for several agents is for a caller that runs them together. |
| The count of enactments | A relation has one tuple for each enactment. The key tells the enactments apart (LoST III-C). | A record has the messages of one enactment. It has one value for each entry key. An engine refuses a transaction or a sent message that has another value. Another enactment is another record. | REC-15, OUT-7 | A record stays small, and a caller can put the record of a finished enactment away. With one store for every enactment, the whole store goes to the engine for each decision. |
| A value from outside the protocol | No such value: A.2, the row of REC-3. | The seed has the value of each external parameter. The agents of one enactment have equal seeds: an engine refuses a sent message that has another value for an external parameter than the seed of its record. | REC-3, OUT-12 | Two agents that have two seeds do not have one enactment between them, and their records have no union (section 9.10). |
| The values of the inputs | The sender gives the value of each `in` parameter. The adapter verifies that each is the value that the agent knows (LoST III-E, Algorithm 3). | A transaction has the values of the keys and of the outputs. It has no value for an input that is not a key. The engine takes the value that the sender has seen, and writes it in the outcome. | TRN-4, TRN-5, OUT-3, OUT-8 | A sender cannot give a wrong value for an input. The sender has seen one value at most (section 9.1). |
| What a sender knows | A sender knows a parameter when its store has a message that is equal to the new message on each parameter that the two have. The outputs of the new message are compared also (LoST III-E, Algorithm 3, lines 4 and 5). | A row agrees with a candidate when the two are equal on each parameter that both have, without the outputs of the message that are not keys and without the parameters that it adorns `nil`. | section 9.3, the term "agrees"; OUT-8 | A role that has seen a value of an output knows that output, whatever value the candidate has for it. The outcome is then `refused`, with the reason `already known`. In LoST such a message passes Algorithm 3 and fails when it is inserted. |
| What a role can send | The adapter says whether a message that the agent attempts is legal, and it gives the agent's reasoner the information that the store has (LoST III-B, III-E). Section III of the LoST paper has no list of what an agent can send. | An engine has a function that gives the message templates of a role: each message that the role can send now, with its keys and with the values that it reads. | TPL-1, TPL-2, TPL-3 | An agent is given what it can send, and it does not have to try each message. |
| Composition | A protocol can refer to other protocols. A message is a protocol (BSPL L₂, BSPL §3.2). | A protocol in a protocol document has messages and no reference to a protocol. A charter can compose protocols, and a compiler makes one protocol from them. | PRO-2; Part II, sections 14 and 15 | The document is what an engine and a verifier read. The language above it can change without a change to them. |
| The values of a parameter | A protocol does not constrain the values of its parameters (BSPL §2, "Separating structure from meaning"). | Each parameter has a type, and an engine does not accept a value that is not of the type. No rule reads a value for more than its type and its equality with a value of the same parameter. | section 6, TRN-6, OUT-4 | Two engines give equal answers for equal inputs (CONF-2). For that, equality of two values is defined, and the definition needs the type. |
| Before a protocol is used | The papers advise an analysis. For two messages that produce the same parameter, one role is to control which of them occurs (BSPL §4; LoST III). LoST gives correct enactments when a choice of one role comes before each choice that is not of one role (LoST III-A). | A loader refuses a protocol document that has no verdict that shows the protocol safe. An engine gives `conflict` for a second value in each protocol. | CONF-4, OUT-10, section 8.3 | An engine cannot take back a message that it accepted, and no agent sees each second production. A protocol that is shown safe never gets one, so the check is made once, before use. |
| Whether an enactment is complete | An enactment is complete when each parameter that is not nilable has a value (BSPL §2, "Integrity"; LoST III-C). No agent has to know that an enactment is complete; a protocol can have a message that tells a role (LoST III-G). LoST has no function for the question. | An engine has a function that takes a record and says whether it is done. The answer is about the record that is given. For the record of one agent it can differ from the answer for the enactment, as in LoST. A party that has the sent messages of each agent has one record of them, by the second property of section 9.10, and gets the answer for the enactment. The function asks one thing more than the papers: each set of keys that a message began is part of a whole one. | DON-1, section 9.7, section 9.10 | The question becomes one that a caller can put, for the record that it has. The answer is a level: it can become `false` again. |

Note: three things are the same as in LoST, and a reader of section 9 can take them for differences. An agent can receive a message at any time, also before the message that produced one of its inputs (LoST III-D). A message that arrives a second time changes nothing (LoST III-F). And a second message that produces a parameter with an equal value is inserted by Algorithm 1 and accepted by an engine; that no second production occurs is a condition on the protocol in LoST, and the verdict of a verifier here.

Note: the reason for MSG-9 is Richard's decision of 2026-12-01. The other reasons were proposed by Claude. Richard confirmed them on 2026-12-02: "I'm happy with the reasons in the appendix".

Note: a rule whose mark is a place in a paper has the content of the paper at that place. Example: OUT-5 is the test for a duplicate of LoST III-E, Algorithm 1, lines 5 to 6. RCV-5 is Algorithm 2 with Algorithm 1: a message that is received is inserted, with no test of what a role knows.

# Part II. Agent Interaction Language

## 11. Scope

Part II contains the definition of the language in which an author writes a protocol. The text that an author writes is a charter. A compiler makes a protocol document from a charter.

Part II uses the terms of Part I.

Constraints and graph projection are not part of the language. A charter has no block for them.

## 12. Conformance

One class of thing can conform to Part II.

| Class | What it is |
|---|---|
| Compiler | An implementation that makes a protocol document from a charter. |

**CONF-5.** For each compiler vector that has the member `documents`, a compiler MUST make the protocol documents of the vector: one for each protocol that the charter declares, each equal to the document that the vector has for that protocol. [ours]

**CONF-6.** A compiler MUST refuse a charter if a protocol in it breaks a rule of section 5. [ours]

**CONF-8.** A compiler MUST refuse a text that breaks a rule of section 14. [ours]

**CONF-9.** If a compiler refuses a text, the answer of the compiler MUST contain the identifier of one or more rules. Each rule in the answer MUST be a rule that the text breaks or a rule that a protocol in the text breaks. [ours]

The answer of a compiler that refuses a text is a JSON object: `{"charter": "refused", "rules": [...]}`. The member `rules` has the form that section 3.1 defines for the answer of a loader.

A compiler that does not refuse a text makes the protocol documents that section 15 describes (CMP-1).

Note: if a protocol breaks a rule of section 5, a compiler uses the identifier of that rule, as a loader does. Thus one fault in a protocol has one identifier.

Note: a compiler does not have to find every rule that is broken. This document gives no order for the checks of a compiler. A compiler vector for a refusal contains every rule that is broken. A compiler passes the vector if its answer contains one or more of those rules and no other rule.

Note: a text that does not match the grammar of Appendix B breaks CHA-1. A compiler uses the identifier of the rule of section 14 that is broken, and not CONF-8.

Note: the answer contains no text and no position. An implementation can give a line, a column and a text to a person in its own words.

## 13. Terms of Part II

| Term | Meaning | Section |
|---|---|---|
| alias | The name under which a protocol is included in another protocol. | 14.6 |
| annotation | A word after the type of a binding, written with `@`. It is built-in or declared. | 14.3 |
| binding | The declaration of one parameter in a charter. | 14.3 |
| charter | The text in which an author writes a protocol. | 14 |
| compiler | Software that makes a protocol document from a charter. | 12 |
| composite | A protocol that includes a protocol. | 14.6 |
| entry | A name with a value in the declaration of a role type. Also: one line of `aliases`. | 14.4, 14.6 |

## 14. The charter

**Status of this section:** draft of 2026-11-30. Richard decided that day that a charter is one text, and that `aliases` is the one way to say that several members are one. He read the text on 2026-12-02 and said that it looks really good.

A charter is one text. It consists of declarations (Appendix B). A charter uses only what it declares: no declaration comes from another text.

Note: a tool can join several texts into one charter. The rules of this section are then rules about the text that results.

### 14.1 The declarations of a charter

| Declaration | What it declares |
|---|---|
| `type T = …;` | A name for a type (section 14.2). |
| `kind K;` | A kind. A reference names a kind (section 6.2). |
| `annotation n;` | An annotation that a binding can have (section 14.3). |
| `roleType R …` | A role type (section 14.4). |
| `protocol P { … }` | A protocol (sections 14.5 and 14.6). |

The declarations can be in any order. A name can be used before the place where it is declared.

**CHA-1.** A charter MUST match the production `charter` of Appendix B, from its first character to its last character. [ours]

**CHA-2.** A charter MUST NOT declare two types that have the same name. It MUST NOT declare two kinds that have the same name. It MUST NOT declare two annotations that have the same name. It MUST NOT declare two protocols that have the same name. [ours]

**CHA-3.** A declared type MUST NOT have the name of a scalar (TYP-1). A declared kind MUST NOT have the name of a scalar. A name MUST NOT be the name of a declared type and of a declared kind. [ours]

Note: a role type and a type can have the same name, and so can a protocol and a type. Only types and kinds have their names in common.

Note: two role types that have the same name break ROL-2 (CHA-14).

Note: a doc comment (`///`, B.3) before a message is the instruction of the message (section 15.5). A doc comment before a declaration has no meaning, and a compiler does not keep it.

### 14.2 Types

A type is written as B.5 defines. The table gives the type of section 6.2 that each form is.

| Form | Type |
|---|---|
| The name of a scalar, for example `String` | That scalar. |
| `Decimal(p, s)` | The scalar `Decimal` with the precision *p* and the scale *s*. |
| The name of a declared type | The type that the declaration gives for the name. |
| `Ref<K>` | A reference to the kind *K*. |
| `{ f: T; g: U; }` | A struct with the field *f* of the type *T* and the field *g* of the type *U*. |
| `"a" \| "b"` | An enumeration with the values that are written, in the order in which they are written. |
| `T?` | The optional type of *T*. |
| `T[]` | The list type of *T*. |

**CHA-4.** A name that is written as a type MUST be the name of a scalar or the name of a type that the charter declares. [ours]

**CHA-5.** The definition of a declared type MUST NOT contain the name of that type, directly or through other declared types. [ours]

**CHA-6.** In `Ref<K>`, *K* MUST be the name of a kind that the charter declares. [ours]

**CHA-7.** `Decimal` with parentheses MUST have exactly two arguments. Each argument MUST consist of digits only. [ours]

**CHA-8.** Each type that is written in a charter MUST obey the rules TYP-2, TYP-3 and TYP-4. This includes a declared type that no binding has. [ours]

Note: `Decimal` without parentheses is the scalar `Decimal` that declares no digits. `Decimal()` breaks CHA-7. `Decimal(2, 5)` obeys CHA-7 and breaks TYP-2.

Note: the name of a kind is not a type. If `Draft` is a kind, then `x: Draft;` breaks CHA-4, and `x: Ref<Draft>;` is a reference to the kind.

Example:

```
kind Draft;
type Money = Decimal(12, 2);
type Line = { item: Ref<Draft>; price: Money; note: String?; };
```

### 14.3 Bindings and annotations

A binding declares one parameter of a protocol: its name, its type and its marks (section 5.3). An annotation of a binding is written after the type, as `@name` or as `@name(argument)`.

The built-in annotations are the marks of section 5.3.

| Annotation | The parameter |
|---|---|
| `@key` | is a key. |
| `@external` | is external. |
| `@private` | is private. |
| `@nilable` | is nilable. |
| `@personal` | is personal. |
| `@role(R)` | has the mark "role *R*". |

A charter can declare other annotations, each with `annotation n;`. A declared annotation has no meaning in this document. A compiler puts it in the head of the protocol document, with its argument (section 15.5).

**CHA-9.** A declared annotation MUST NOT have the name `key`, `external`, `private`, `nilable`, `personal` or `role`. [ours]

**CHA-10.** Each annotation of a binding MUST be a built-in annotation or an annotation that the charter declares. [ours]

**CHA-11.** A binding MUST NOT have the same annotation twice. [ours]

**CHA-12.** `@key`, `@external`, `@private`, `@nilable` and `@personal` MUST NOT have an argument. `@role` MUST have an argument, and the argument MUST be one `name` (B.3). [ours]

**CHA-13.** The argument of a declared annotation MUST be the text of one JSON value (RFC 8259). The value MUST obey DOC-2, DOC-3 and DOC-4. The value MUST NOT be `null`. [ours]

Note: a declared annotation with no argument is written `@n`. `@n(null)` breaks CHA-13.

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

`roleType R` declares the role type *R*. If `extends B` is written, *R* extends the role type *B*. If it is not written, *R* extends `Agent`.

A role type can have entries, `{ name: value; }`. An entry has no meaning in this document. A compiler puts the entries in the head of the protocol document (section 15.5).

The value of an entry is a string, a number or a word. The word `true` is the value `true`. The word `false` is the value `false`. Any other word is the string that has the letters of the word.

**CHA-14.** Each role type that a charter declares MUST obey ROL-2 and ROL-3. This includes a role type that no role has. [ours]

**CHA-15.** Two entries of one role type MUST NOT have the same name. [ours]

Note: `mode: fast;` and `mode: "fast";` are the same entry. `mode: null;` gives the string `"null"`.

### 14.5 Protocols

A protocol declaration has items (B.4). The items `roles`, `bindings` and `messages` declare the roles, the parameters and the messages of the protocol. A protocol can have an item of one sort more than once. The declarations of all of them are taken together.

| Declaration | Meaning |
|---|---|
| `r: T;` in `roles` | The role *r* has the role type *T*. |
| `p: T @a;` in `bindings` | The parameter *p* has the type *T* and the marks that its annotations give (section 14.3). |
| `s -> r.M { in p; out q; nil x; }` in `messages` | The role *s* sends the message *M*, and the role *r* receives it. The message adorns *p* `in`, *q* `out` and *x* `nil`. |

The protocol that a declaration describes is a protocol of section 5. A compiler refuses the charter if one of its protocols breaks a rule of section 5 (CONF-6) or one of the rules TYP-1 to TYP-5 (TYP-6). This includes a protocol that the charter declares only to include it in another protocol.

**CHA-16.** For each protocol that a charter declares, the protocol document that section 15 describes MUST obey the rules of section 7. [ours]

Note: a charter breaks CHA-16 if the value of an entry of a role type is a number that has no finite double nearest to it (DOC-3), or if the argument of an annotation makes the document nested deeper than 64 (DOC-5).

### 14.6 Protocols that include protocols

A protocol can include other protocols of the charter. `include P as a;` includes the protocol *P* under the alias *a*. In this section, a protocol that includes a protocol is a composite.

A composite has these members:

- each role, each parameter and each message that the composite declares itself, under the name that is written;
- each role, each parameter and each message of each included protocol. A member *x* of the protocol that is included under the alias *a* has the name `a.x` in the composite.

A message of an included protocol keeps its sender, its receiver and its parameters. Each of them has its name in the composite. A parameter with the mark "role *R*" keeps the mark, and *R* has its name in the composite.

An entry of `aliases` says that several members are one member. In the entry `n: m1 | m2;`, the members *m1* and *m2* are one member, and its name in the composite is *n*. A member of an included protocol is written `a.x`. A member that the composite declares is written `x`. If the composite declares a role or a parameter that has the name *n*, it is one of the members of the entry. Two entries that have the same name are one entry.

**CHA-17.** The protocol that an `include` names MUST be a protocol that the charter declares. [ours]

**CHA-18.** A protocol MUST NOT include itself, directly or through other protocols. [ours]

**CHA-19.** Two `include` items of one protocol MUST NOT have the same alias. [ours]

**CHA-20.** Each member that an entry of `aliases` names MUST be exactly one role or exactly one parameter. If it is written `a.x`, then *a* MUST be the alias of an `include` of the composite, and *x* MUST be the name of a role or of a parameter of the included protocol, and not of both. If it is written `x`, then *x* MUST be the name of a role or of a parameter that the composite declares, and not of both. [ours]

**CHA-21.** The members of one entry MUST be all roles or all parameters. [ours]

**CHA-22.** A member MUST NOT be a member of two entries. [ours]

**CHA-23.** If several roles are one role, then for each two of them the role types MUST be the same, or one MUST extend the other, directly or through other role types. [ours]

**CHA-24.** If several parameters are one parameter, then all of these MUST be true. [ours]

- For each two of them, the types are the same, or one is the optional type of the other.
- Each of them is a key, or none of them is a key.
- If two of them have the mark "role", the two roles have the same name in the composite.
- If two of them have the same declared annotation, the two arguments are equal, or neither has an argument.

Note: a composite is a protocol of section 5 as a whole, and so is each protocol that it includes (section 14.5).

Note: an included protocol can be a composite. A member of a protocol that is included in an included protocol has a name with three parts, for example `a.b.x`.

Example: two protocols are included, and their keys are one key.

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

The composite has the parameter `itemId` and the role `owner`. Each other member has a name with an alias, for example `collect.source` and `review.Decide`.

## 15. What a compiler makes

**Status of this section:** draft of 2026-11-30. Richard read the text on 2026-12-02 and said that it looks really good.

A compiler makes one protocol document (section 7) for each protocol that a charter declares. This section says what is in the document.

**CMP-1.** For each protocol that a charter declares, a compiler MUST make one protocol document. The document MUST have no verdict. [ours]

Note: a verifier makes a verdict (section 8). The party that has the document puts the verdict in the head.

### 15.1 Roles and role types

**CMP-2.** The body MUST have one role for each role of the protocol, with the role type that the charter gives it. The body MUST declare each role type that a role of the protocol has, and each role type that one of those extends, directly or through other role types. It MUST NOT declare `Agent`, and it MUST declare no other role type. [ours]

### 15.2 Parameters and types

**CMP-3.** The body MUST have one parameter for each parameter of the protocol, with the type and the marks that the charter gives it. [ours]

**CMP-4.** A type in the body MUST be the type that section 14.2 gives for the form that is written. The body MUST have the definition of a declared type in the place of its name. The precision and the scale of a `Decimal` MUST be the numbers that the digits are. [ours]

**CMP-5.** The body MUST declare each kind that the type of a parameter refers to. It MUST declare no other kind. [ours]

Note: `Decimal(012, 2)` and `Decimal(12, 2)` are one type. The name of a declared type is not in the document.

### 15.3 Messages

**CMP-6.** The body MUST have one message for each message of the protocol, with its sender, its receiver and the parameters that it adorns. [ours]

### 15.4 A composite

The members of a composite have the names that section 14.6 gives. The table says what the one member has when several members are one.

| | The one member |
|---|---|
| Role type of a role | The role type that is the same as each of the others or extends it. |
| Type of a parameter | The optional type, if one of the types is the optional type of the others. If not, the type that all have. |
| Key | It is a key if each is a key. |
| External | It is external only if each is external. |
| Private | It is private only if each is private. |
| Nilable | It is nilable only if each is nilable. |
| Personal | It is personal if one of them is personal. |
| Role *R* | It has the mark if one of them has it. |
| Declared annotations | It has each declared annotation that one of them has, with its argument. |

**CMP-7.** The body of a composite MUST have the members of section 14.6, under the names that section 14.6 gives. Where several members are one member, the one member MUST be as the table says. [ours]

### 15.5 The head

**CMP-8.** The head MUST have the member `hash` (DOC-13) and the members that the table gives. It MUST have no other member. [ours]

| Member | Content | The member is there |
|---|---|---|
| `roleTypes` | For each role type of the body that has one or more entries: its entries (section 14.4). | If one or more role types of the body have an entry. |
| `instructions` | For each message whose doc comment has a text that is not empty: that text. | If one or more messages have such a doc comment. |
| `annotations` | For each parameter that has one or more declared annotations: each of them, with its argument. An annotation that has no argument has the value `null`. | If one or more parameters have a declared annotation. |

The text of a doc comment is made in this way. Each line of the doc comment loses its `///` and the white space at its two ends. The lines are put together with one line feed (U+000A) between each two. The white space at the two ends of the result is removed.

Example: the charter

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

gives a document with this head (the hash is shortened):

```json
{"hash": "sha256:…",
 "roleTypes": {"Human": {"interactive": true}},
 "instructions": {"Ask": "Ask for an account."},
 "annotations": {"email": {"retention": {"days": 30}}}}
```

## Appendix B. The grammar of a charter

This appendix is normative. It defines the syntax of a charter. It does not define what a construct means; sections 14 and 15 do that.

A text is a charter in syntax if the production `charter` matches the text from its first character to its last character.

### B.1 Notation

| Notation | Meaning |
|---|---|
| `"abc"` | The characters `abc`. |
| `A B` | `A`, then `B`. |
| `A \| B` | `A` or `B`. |
| `[ A ]` | `A`, or nothing. |
| `{ A }` | `A` zero or more times. |
| `( A )` | Grouping. |

### B.2 Characters between tokens

The productions of B.4 and B.5 are sequences of tokens. A token is a quoted terminal of B.4 or B.5, or one of the tokens of B.3.

White space and comments can be before the first token, between two tokens and after the last token. They cannot be inside a token.

| Thing | Definition |
|---|---|
| White space | The space (U+0020), the tab (U+0009), the carriage return (U+000D) and the line feed (U+000A). No other character is white space. |
| Line comment | `//` that is not followed by a third `/`, and the characters up to the end of the line. |
| Block comment | `/*`, and the characters up to the first `*/` that follows. A block comment does not contain a block comment. |

Note: `///` starts a doc comment, which is a token (B.3). It is not a comment.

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

A quoted terminal that consists of letters is a keyword. The keywords are `type`, `kind`, `annotation`, `roleType`, `extends`, `protocol`, `roles`, `bindings`, `messages`, `include`, `as`, `aliases`, `in`, `out`, `nil`, `Ref` and `Decimal`. A keyword matches only if the character after it is not a letter, not a digit and not `_`.

A keyword is not reserved. A `name` can be the same word as a keyword.

The tokens `->`, `[]` and `///` contain no white space.

Note: an `argument` is the text between a `(` and the `)` that closes it. Parentheses inside it are in pairs, and a parenthesis inside a `quoted` part does not count. Section 14.3 defines what the text means.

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

A `doc` can be only where a production has `{ doc }`: before a declaration and before a message.

A protocol can have the items in any order, and it can have an item of one sort more than once.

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

In `type-atom`, `Ref` is a `reference` only if `<` follows it, and `Decimal` is a `decimal` only if `(` follows it. If not, each is a `name`.

Note: `"a" | "b"?` is an optional enumeration. `("a" | "b")[]` is a list of an enumeration.

Note: the grammar accepts some texts that a compiler refuses for another reason. An example is `Decimal()`, which has no digits.
