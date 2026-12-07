# Mailroom

The second workflow run through Charter: a mail arrives, a person files it, and a policy decides whether it is urgent. Ported on 2026-11-25 from a fixture of the Charter platform (`tests/conformance/fixtures/mail.charter` at Charter `0e5660f7`, with its rule set and team beside it). It is small, three messages, and it is here for one thing: **a role filled by a rule, written as a pure function.**

```bash
python examples/mailroom/build.py      # the author's side: charter -> verified protocol document
python examples/mailroom/mappers.py    # two mails, run by the driver and three mappers
```

## What is here

| File | What |
|---|---|
| `mail.charter` | the protocol, from the platform's fixture, with what the policy decides on declared |
| `mail.protocol.json` | the protocol document with the verifier's verdict in its head, made by `build.py --write` |
| `mappers.py` | a mapper for each of the three roles, and two mails run by the driver |

## The policy, as a function

On the platform the policy role is a rule set with one rule: a mail filed under the folder its subject names is urgent. Here it is a mapper, which the driver calls with the message templates the role may fill:

```python
def policy(templates):
    [template] = templates
    if template["in"]["folder"] == template["in"]["subject"]:
        return charter.engine.fill(template, {"urgent": True})
    return None
```

What the policy role is shown for mail `M-1`:

```json
{ "protocol": "sha256:0700e398…", "message": "Flag", "keys": { "mailId": "M-1" },
  "in": { "folder": "invoices", "subject": "invoices" }, "supply": ["urgent"] }
```

| Mail | Subject | Filed under | What happens |
|---|---|---|---|
| `M-1` | invoices | invoices | `Arrive`, `File`, `Flag`: done |
| `M-2` | lunch on friday | social | `Arrive`, `File`, and the policy makes no move: not done |

## What the port showed

1. **The function can decide only because the charter says what the message reads.** The platform's fixture has the policy role told the mail's id and its folder and nothing else; its rule names the subject, which that role never knows, and Charter refuses the rule set for it (its issue 68). The platform's own fix carries the subject to the policy role on `File`. Here `Flag` also says it reads the subject, and that is what puts it in the template. With the fixture as it is, the template holds only the folder, and no function of it can compare the two. Both are in the test.
2. **Nothing new is told to anyone by declaring it.** `Flag` goes to the sorter, who already has the subject from `Arrive`. The policy role is never told the sender.
3. **A mapper may decline, and then the line stops.** The rule says when a mail is urgent and nothing about when it is not, so for `M-2` the policy sends nothing and the line is not done. The verdict says this protocol completes; that means no line is ever trapped, not that a role will choose to send. A protocol that wants every mail settled says so, with `urgent` set either way or a second message.
4. **The mailer and the sorter are people on the platform.** Here each is a mapper answering from a table. Who fills a role is not the engine's business.

## What the platform's fixture has that is not here

The rule set as a document, the team that binds a rule set to the policy role, and the platform's refusal of a rule that names what its role never knows. In Charter that last check has no home yet: nothing compares what a mapper reads with what its templates can carry, because a mapper is plain code.
