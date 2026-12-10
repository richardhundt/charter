# AIL Charter Language Guide

Agent Interaction Language (AIL) is the surface syntax for authoring Charter protocols. A single `.charter` file is self-contained and compiles to one or more canonical JSON protocol documents.

For the complete formal grammar and normative rules, see Part II of the [Formal Specification](../specification.md).

## File structure

A `.charter` file contains optional top-level declarations (`roleType`, `kind`, `annotation`, `type`) followed by one or more `protocol` blocks:

```text
roleType User
roleType Service

kind Order;
annotation retention;

type CurrencyAmount = Decimal(12, 2);

/// Customer return and refund workflow.
protocol Refund {
  roles {
    customer: User;
    support: Agent;
    payments: Service;
  }

  bindings {
    returnId: String @key;
    orderRef: Ref<Order>;
    amount: CurrencyAmount @private;
    reason: String @personal @retention("90d");
    decision: "approved" | "rejected";
    label: String? @private;
  }

  messages {
    /// Submit a return request for an order.
    customer -> support.RequestReturn {
      out returnId;
      out orderRef;
      out reason;
    }

    support -> payments.Approve {
      in returnId;
      in orderRef;
      out decision;
      out amount;
      out label;
    }
  }
}
```

## Top-level declarations

| Declaration | Purpose | Example |
|---|---|---|
| `roleType` | Declares a role type (implicitly extends built-in `Agent`). Can carry metadata entries stored in the document `head.roleTypes`. | `roleType User` |
| `kind` | Declares a nominal entity kind referenced by `Ref<K>`. | `kind Order;` |
| `annotation` | Declares a custom pass-through parameter annotation stored in `head.annotations`. | `annotation retention;` |
| `type` | Declares a named type alias expanded during compilation. | `type Money = Decimal(12, 2);` |
| `/// ...` | Doc comments immediately preceding a message are stored in `head.instructions` (useful as prompt instructions for LLM actors or form descriptions for humans). | `/// Approve and issue label.` |

## Parameter types

Charter has twelve built-in scalar types plus five type constructors:

### Scalar types

| Type | Wire JSON representation | Notes |
|---|---|---|
| `String` | JSON string | Arbitrary UTF-8 string without lone surrogates. |
| `Boolean` | `true` / `false` | Strict boolean (`1` and `0` are rejected). |
| `Integer` | JSON integer | Bounded to safe IEEE-754 integers (`±(2^53 − 1)`). |
| `Float` | JSON number | Finite IEEE-754 double (`NaN` and `Infinity` rejected). |
| `Decimal` | JSON string | Normalized plain decimal string (exact precision, never a JSON float). |
| `Decimal(p, s)` | JSON string | Fixed precision `p` and scale `s`, e.g. `Decimal(12, 2)`. |
| `Date` | JSON string | ISO 8601 calendar date (`YYYY-MM-DD`). |
| `DateTime` | JSON string | ISO 8601 timestamp with timezone offset or `Z`. |
| `Duration` | JSON string | ISO 8601 duration (e.g. `PT30M`, `P7D`). |
| `URI` | JSON string | RFC 3986 URI. |
| `UUID` | JSON string | Canonical UUID string. |
| `Bytes` | JSON string | Base64-encoded byte string. |
| `JSON` | Any non-null JSON value | Permits nested `null`; wrap as `JSON?` to allow top-level `null`. |

### Type constructors

| Syntax | Meaning | Example |
|---|---|---|
| `T?` | Optional (permits `null`) | `String?`, `("low" \| "high")?` |
| `T[]` | Homogeneous list | `String[]`, `Ref<Order>[]` |
| `Ref<K>` | Typed URI reference to declared `kind K` | `Ref<Order>` |
| `"a" \| "b"` | Ordered string enum | `"approved" \| "rejected"` |
| `{ f: T; ... }` | Closed struct (`additionalProperties: false`) | `{ street: String; city: String; }` |

## Built-in parameter annotations

Built-in annotations control protocol semantics or standard runtime metadata:

- **`@key`** — Marks a parameter as an enactment or round key. Every message must carry the enactment's entry key(s). Additional `@key` parameters can be minted per round (for example, `itemId` inside an order) to allow repeated independent sub-interactions within one enactment.
- **`@external`** — Marks a parameter provided in the initial `seed` before any message is sent (known to all roles from the start).
- **`@private`** — Excludes the parameter from enactment completion requirements. Public parameters (not marked `@private`) must be bound for `Engine.done(record)` to return `True`, unless they are explicitly marked `@nilable` or resolved by another branch.
- **`@personal`** — Marks personal data (PII) in the document head so downstream runtimes and GDPR crypto-shredding pipelines can identify personal fields without altering protocol structure.
- **`@nilable`** — Marks a parameter that may remain unbound at completion.
- **`@role`** — Marks a parameter carrying a role reference.

Any custom annotation declared with `annotation foo;` is validated at compile time and passed through verbatim into `document["head"]["annotations"]` without changing the canonical body hash.

## Message adornments (`in`, `out`, `nil`)

Inside a `messages` block, every message names a `sender -> receiver.MessageName` and lists its parameters with one of three adornments:

- **`in p`** — The sender must already know `p` in its local record before sending this message.
- **`out p`** — The sender must *not* already know `p`; sending this message produces and binds `p`.
- **`nil p`** — The sender must *not* know `p`, and this message does *not* bind `p`.

### Encoding mutual exclusion

Use `out` + `nil` together to enforce mutually exclusive branches without a central coordinator:

```text
support -> customer.Approve {
  in returnId;
  out decision;
  out label;
  nil rejection;
}

support -> customer.Reject {
  in returnId;
  out decision;
  out rejection;
  nil label;
}
```

Once `support` sends `Approve`, `decision` and `label` are bound in its local record, so `Reject` is permanently disabled (`out decision` and `nil label` both fail). Conversely, sending `Reject` permanently disables `Approve`.

### Gating downstream actions

Because a role can send a message only when every `in` parameter is present in its own local record, putting `in receivedAt;` on `Refund` makes it impossible for `support` to send `Refund` until the `carrier` has sent `Received` (the sole producer of `receivedAt`).

## Understanding verifier verdicts

`charter.verifier.verdict.verdict(protocol, max_states=...)` checks two properties under asynchronous, out-of-order message delivery (LoST semantics):

1. **Safety (`safe.shown`)**: Can two messages ever bind conflicting values to the same parameter under the same keys?
   - `{"shown": true, "by": ["transfer"]}` — Proven safe. `charter.protocol.load()` accepts this document.
   - `{"shown": false, "under_lost": "..."}` — Either a safety conflict was found (for instance, two roles can concurrently `out` the same parameter without mutual exclusion) or the state budget was exhausted. `load()` refuses this document.
2. **Completion (`completes.verdict`)**: Evaluated for safe protocols. Can every reachable state still reach a state where `Engine.done()` is `True`?
   - `"proved"` — Every reachable execution can complete.
   - `"refuted"` — Includes a replayable counterexample (`seed` and `run` of `send`/`receive` steps) ending in a deadlocked state.
   - `"not established"` — Budget exhausted or no proved round cutoff; includes a diagnostic `why` message.

## Round-tripping with `Printer`

You can format any compiled `Protocol` (and optional document `head`) back into canonical `.charter` source with `charter.ail.Printer`:

```python
from charter.ail import Printer

formatted = Printer(doc.protocol, doc.head()).text()
```
