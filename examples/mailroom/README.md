# Mailroom

A three-message workflow demonstrating a deterministic policy rule acting as a protocol role via `charter.driver.Driver`: mail arrives, a sorter files it into a folder, and a policy flags it as urgent when the folder matches the subject.

```bash
python examples/mailroom/build.py      # author side: charter -> verified protocol document
python examples/mailroom/mappers.py    # run two mails with the driver and three role mappers
```

## Files

| File | Purpose |
|---|---|
| `mail.charter` | Three-role, three-message AIL charter (`Arrive`, `File`, `Flag`) |
| `mail.protocol.json` | Compiled protocol document with the verifier's verdict in its head (`build.py --write`) |
| `mappers.py` | Three pure-function role mappers (`mailer`, `sorter`, `policy`) executed by `Driver` |

## A policy role as a pure function

The `policy` mapper receives the enabled message templates for its role and returns either a filled transaction or `None`:

```python
def policy(templates):
    [template] = templates
    if template["in"]["folder"] == template["in"]["subject"]:
        return Engine.fill(template, {"urgent": True})
    return None
```

Because `Flag` declares `in folder; in subject;`, the engine populates both fields in the template offered to `policy`:

```json
{ "protocol": "sha256:0700e398…", "message": "Flag", "keys": { "mailId": "M-1" },
  "in": { "folder": "invoices", "subject": "invoices" }, "supply": ["urgent"] }
```

| Mail | Subject | Filed under | Result |
|---|---|---|---|
| `M-1` | `invoices` | `invoices` | `Arrive`, `File`, `Flag` (`done: true`) |
| `M-2` | `lunch on friday` | `social` | `Arrive`, `File`, then `policy` declines (`done: false`) |

## Key takeaways

1. **Templates expose only declared `in` parameters.** `Flag` declares `in subject;` alongside `in folder;` so the policy mapper can compare them. Because `Flag` is addressed to `sorter` (who already received `subject` via `Arrive`), declaring `in subject;` discloses nothing new.
2. **Completion means no enactment is trapped, not that every role must act.** The protocol verifies as completing, yet for `M-2` the `policy` mapper declines to flag the mail and execution halts with `done: false`. If every mail must settle, the protocol should express both outcomes explicitly (e.g., an `urgent: Boolean` decision either way, or a second closing message).
3. **Role implementation is opaque to the engine.** Whether a role is backed by a person, a language model, a lookup table, or a deterministic rule, the engine sees only transactions.
