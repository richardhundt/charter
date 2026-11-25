# Returns desk

The first workflow run through Spall end to end: a return of goods, from the customer's request to a refund or a rejection. Ported on 2026-11-25 from the Flint platform's example of the same name (`examples/returns-desk` at Flint `0e5660f7`).

```bash
python examples/returns-desk/build.py     # the author's side: charter -> verified protocol document
python examples/returns-desk/walk.py      # the consumer's side: load the document, replay the runs
```

## What is here

| File | What | Made by |
|---|---|---|
| `refund.charter` | the protocol: five roles, nine messages, two exclusive choices | copied from Flint, with the two role types it uses declared and the amount's places declared |
| `refund.protocol.json` | the protocol document: the hashed body, and a head holding the verifier's verdict | `build.py --write` |
| `runs/*.json` | three returns, step by step, with what the engine answers at each step and the state at the end | written for this port; see below |
| `build.py` | compiles the charter, verifies it, writes the document | |
| `walk.py` | loads the document and replays the runs, using the loader and the engine only | |

## The two sides

**The author** runs the verifier once. The verdict for this protocol:

```json
{ "protocol": "sha256:68a64b2b…", "verifier": "spall-reference/0.1", "budget": 3000,
  "safe": { "shown": true, "by": ["transfer", "exposed pairs"] },
  "completes": { "verdict": "proved", "by": "transfer" } }
```

**A consumer** never runs the verifier. It hands the document to the loader, which refuses it unless a verdict about that exact body shows it safe. After that there are five questions it can put to the engine, each a pure function of what it is handed:

| Question | Call |
|---|---|
| What may this role send now, and what must it supply? | `enabled(protocol, state, role)` |
| One schema for choosing among those and filling in at once | `transaction_schema(entries)` |
| Is this transaction accepted, and if not, why? | `decide(protocol, state, transaction)` |
| What is the state after that outcome? | `apply(state, outcome)` |
| Is the return settled? | `done(protocol, state)` |

## Filling a role

What the engine answers for a role is a list of entries. An entry's message, keys and read values are fixed; its `supply` is a JSON Schema of what the sender writes. For support, after the customer's request:

```json
{ "message": "Approve", "keys": { "returnId": "R-5521" }, "in": {},
  "supply": { "type": "object",
              "properties": { "decision": { "type": "string" }, "label": { "type": "string" } },
              "required": ["decision", "label"], "additionalProperties": false } }
```

The entry's `message` and `keys`, with a document the schema accepts as `out`, is a transaction:

```json
{ "message": "Approve", "keys": { "returnId": "R-5521" },
  "out": { "decision": "approved", "label": "DHL-RET-0001" } }
```

| Who fills the role | How |
|---|---|
| A person at a form | the fixed parts and the `in` values as disabled fields; one input for each member of `supply`, typed by its schema; what is entered is validated against `supply` |
| A model | one constrained decode against `transaction_schema(entries)`: an `anyOf` with one alternative for each entry, its message and keys as constants. The decoded document is the transaction; nothing the message reads is copied back |

The customer's opening request mints the return's id, so `returnId` is one of the members to supply and sits under `out` in the transaction. The schema cannot say that the id must be new: a used one passes the schema and the engine refuses it.

## The runs

| Run | Path taken | Where the values come from |
|---|---|---|
| `alice-approved-refunded` | request, approve, ship, receive, refund, refunded | the scripted run in Flint's README |
| `bram-approved-escalated` | request, approve, ship, receive, escalate, authorize, refunded | the request from Flint's email; the rest written here |
| `chen-rejected` | request, reject | the request from Flint's email; the rejection written here |

Each run also holds steps that are not accepted, with a note saying what they show: a refund before the carrier's receipt, a refund after an escalation, a refund by payments before finance has authorized it, a second refund, an approval after a rejection, a request with a value missing, a second return on the same line.

A step in a run file:

```json
{ "role": "support",
  "transaction": { "message": "Refund", "keys": { "returnId": "R-5521" }, "out": { "amount": "89.90" } },
  "offered": false,
  "outcome": { "outcome": "refused", "reasons": [ { "parameter": "receivedAt", "reason": "unknown" } ] },
  "done": false }
```

`role`, `transaction` and `note` were written by hand. `offered`, `outcome`, `done` and the final `state` were recorded from the engine and then read against the charter. The form of these files is this example's own; it is not the form of the specification's test vectors, which is not decided.

## What Flint's example has that is not here

Flint's returns desk is a tenant on a platform. Spall is the part of it that says which message may follow which. The rest is a caller's:

| In Flint's example | In Spall |
|---|---|
| The charter | here, unchanged but for the role type declarations and the type of `amount` |
| Whether the protocol is safe and completes | the verdict in the document's head |
| What a role may send next (the agent's choice among `Approve` and `Reject`) | `enabled`, and `transaction_schema` for one constrained decode |
| Accepting or refusing a message | `decide` |
| The enactment's record | the state: the seed and one slot for each accepted message |
| The model provider, the agent's prompt, the stub that answers for the model | outside: whoever fills a role decides what to send |
| Who may send as which role | outside: a transaction does not say who sent it |
| The data store, the ontology, the pipeline that reads the emails, grounding | outside |
| The trail, with the model and prompt hash on each transaction | outside: an envelope around the transaction |

## What the port showed

1. **The charter came across word for word.** The only addition needed was `roleType User` and `roleType Service`: in Spall `Agent` is the one built-in role type. One line was then changed by choice (Richard, 2026-11-25: "Yes, declare it"): `amount` is `Decimal(12, 2)` where Flint has `Decimal`.
2. **One line holds one return.** A second `RequestReturn` on a line that has one is refused. Three returns are three states.
3. **Values are kept in a normal form.** As first ported, with Flint's plain `Decimal`, an amount given as `"89.90"` was kept as `"89.9"`, and declaring digits did not change that. It was decided the same day that a decimal with declared places is kept with exactly those places, and this charter now declares them: `"89.90"` stays `"89.90"`, and `"134.5"` is kept as `"134.50"`. A time is kept as the same instant in UTC, with microseconds.
4. **A role is offered only what it can know.** After `Escalate`, payments has no entry: it has seen no message of this return. After `Authorize` it has one for `Refunded`, with the amount it will read.
5. **An entry shows its sender only what the message declares it reads.** Support's entries for `Approve` and `Reject` carry nothing of the item or the reason, because the charter does not say those messages read them; Flint's agents read the role's whole history. Run: with `in item; in reason;` added to `Approve`, its entry carries both and the verdict is unchanged. Whether the ported charters declare what each decision reads is not decided.
6. **Lists in the engine's answers follow the protocol it was handed.** A protocol read from its document has its parameters in the document's order (sorted by name), not the charter's, so the members of a `supply` read `settlement`, `transactionId` here. Whether such lists are compared in order or as sets is for the specification.
