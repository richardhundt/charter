"""The engine: ``decide``, ``receive`` and ``apply`` over one record.

An :class:`Engine` is made from one protocol.  It holds the protocol and
what the rules read of it, which it works out once.  It holds nothing of a
record or of an earlier call: every method is a pure function of the
protocol and of what the method is handed, with no I/O and no clock.

    engine = Engine(protocol)
    record = engine.initial_record(seed)
    templates = engine.enabled(record, role)
    result = engine.step(record, engine.fill(templates[0], values))
    engine.done(result["record"])

    sent = engine.sent_message(result["outcome"])        # what the sender passes on
    theirs = engine.apply(theirs, engine.receive(theirs, sent))   # at the receiver

The typed dictionaries of :mod:`flint.engine.types` describe each form
below.  What the engine raises is in :mod:`flint.engine.errors`: an error
says that a method was handed something that is not what it takes, and it
is never an outcome.

**The record** is ``{"protocol": ..., "seed": {...}, "entry": {...},
"cells": [...]}``.  It is what one caller has of one enactment of a
protocol: the messages of one agent, which sent or received each of them,
or the messages of several agents together.  ``protocol`` is the content
hash of that protocol, so a record says what it means wherever it is kept
or sent.  The seed is one value for each external parameter, known to every
role.  ``entry`` has the value of each entry key that is not external, once
the record has a message.  A cell is ``{"keys": {...}, "values": {...},
"messages": [...]}``: what the record has at one set of values of the keys
that are not entry keys.  ``values`` has each value that lives at those
keys, under the name of its parameter, and ``messages`` has the name of
each message that the record has at those keys.  A record has each value
once, in the cell of the keys of its home, however many of its messages
have the value.  It holds nothing of who sent a message or when.

The cells are in one order (fewer keys first, then by the canonical JSON of
the keys), and the names in a cell are by name.  So two records with the
same messages are equal, whatever the order in which they got them.

The rules do not read cells.  They read **slots**: a slot is one message of
the record with each of its values, ``{"message": ..., "keys": {...},
"in": {...}, "out": {...}}``: the keys it carries, the non-key values it
read and the non-key values it produced.  The engine reads the slot of each
name from the cells when it is handed a record
(:mod:`flint.engine.reading`).  The slots are in the order of their cells.

No place has to hold the whole enactment.  An agent keeps its own record,
sends with ``decide`` and receives with ``receive``; a message can arrive
late, after a later message, or more than once.  A caller that keeps the
messages of several agents in one record has those agents with each message
between them received at the moment it is sent.

**A transaction** is what a sender hands in: ``{"protocol": ..., "message":
..., "keys": {...}, "out": {...}}``.  ``protocol`` is the hash of the
protocol it is written for.  ``keys`` has a value for each key the message
reads, and ``out`` a value for everything the message produces: each key it
mints and each non-key it produces.  It carries no value for a non-key it
only reads: the engine fills that in with the value that the sender has
seen.  A key the message mints is under ``out`` in the transaction, as BSPL
has it (a minted key is an ``out`` parameter), and under ``keys`` in an
accepted outcome and in a sent message, with the other keys the message
carries.

**A sent message** is what a sender passes on and a receiver hands in:
``{"protocol": ..., "message": ..., "keys": {...}, "in": {...}, "out":
{...}}``.  It is the message of an ``accepted`` outcome with each of its
values, and the hash of the protocol (``engine.sent_message``).

**Which protocol.**  An engine is made from a protocol and reads its hash,
the member ``content_hash``, which every protocol has from the moment it is
built (:mod:`flint.model.protocol`).  No call of the engine works a hash
out; the engine has no hashing of its own.  A record that names another
protocol is an error (``InvalidRecord``), as a record of the wrong form is:
the caller handed in a record that is not this protocol's.  The error names
the rule of the specification that the record breaks (``REC-1`` to
``REC-4``; ``REC-15`` for the entry keys; ``REC-16`` to ``REC-19`` for a
cell; ``REC-20`` for a message without one of its values; ``REC-21`` for a
value that no message has; ``REC-22`` for the order), and its ``answer()``
is the engine's answer for such a
record as data: ``{"record": "refused", "rules": [...]}``.  Whether a value
inside a record is a value of its type is not checked (``REC-9``): the
engine made the values when it accepted the messages, and the caller keeps
them.  A transaction that names
another protocol is ``malformed``, with that as its one problem: nothing
else in it can be read against this protocol.

**engine.decide(record, transaction)** gives one outcome:

* ``accepted``: the message may be sent now, and the record has no other
  value for a parameter of it.  The outcome says that it is accepted and carries the completed message:
  ``{"outcome": "accepted", "message": ..., "keys": {...}, "in": {...},
  "out": {...}}``, with the name of the message, every key it carries (read
  or minted), the non-key values it read, as the sender has seen them, and
  the non-key values it produced.  In every form of the engine, ``message``
  is the name of a message.
* ``duplicate``: exactly this is already in the record.
* ``refused``: the sender may not send it now, with every reason.  The
  reasons of a transaction are ``unknown``, ``already known``, ``must be
  unknown`` and ``another enactment``.  A sent message can have a fifth,
  ``another seed``.
* ``malformed``: the transaction's own form is wrong, with every problem.
  A problem is data: ``{"problem": ..., "at": [...]}``: which problem it is, and
  the place in the transaction where it is.  The place is a list of steps from
  the top of the transaction: a string for a member of an object, a whole
  number for a position in a list.  The five problems are ``missing``, ``not
  expected``, ``wrong type``, ``another protocol`` and ``unknown message``.
  A problem holds no text: a sentence for a person is written from it
  outside the engine (``flint.adapters.texts``).
* ``conflict``: the record has another value for a parameter of the
  message, under the keys of the parameter's home.  Each collision is
  ``{"parameter": ..., "message": ..., "keys": {...}}``: the parameter, and
  the message and the keys of the slot that has the other value.  The two
  values are not in it.  For a record that has only the messages of the
  sender, a transaction never has this outcome.  It is here so that the
  record is protected whatever protocol the engine is handed.

**engine.receive(record, sent)** gives the outcome of a sent message for the
record of an agent that receives it: ``malformed``; ``refused``, when the
message is of another enactment or of another seed; ``duplicate``, when the
record has the message already; ``conflict``; or ``accepted``.  It reads
nothing of what a role knows: whether the sender could send the message was
the sender's engine's to say.

**The order of a list.**  Every list in an answer has one order, which
follows from names and from the record and never from the order in which the
protocol's parts were written or are held.  "By name" is the one order of
names, the order the canonical form uses
(``flint.model.names.sorted_names``).

* The message templates of ``enabled``: by the name of the message; for one
  message, by the choices of its keys, the keys taken by name and the last
  one varying fastest, the values of a key in the order in which the slots
  that the role has seen have them.
* ``supply`` in a template: by name.
* The reasons of ``refused``: by the name of the parameter.
* The problems of ``malformed``: what is wrong with the members of the
  transaction, then with the names under ``keys``, then with those under
  ``out`` (in each, what is missing by name, then what is not expected by
  name); then the values of the wrong type, those under ``keys`` first,
  each by name.  Inside a struct, the fields go by name.
* The collisions of ``conflict``: by slot, in the order of the slots; for
  one slot, by the name of the parameter.
* The slots of a record: in the order of their cells, and the slots of one
  cell by the name of the message.

**engine.apply(record, outcome)** gives a record: for ``accepted``, of
``decide`` or of ``receive`` for that record, the record with the message
added: its name in the cell of its keys, and each of its values in its
cell.  For any other outcome it gives the record as it is.  **engine.step(record,
transaction)** is ``apply`` after ``decide``.

**engine.enabled(record, role)** answers what *role* may send now, as a
list of message templates: ``{"protocol": ..., "message": ..., "keys":
{...}, "in": {...}, "supply": [...]}``.  A template has the protocol's hash,
a message, the keys already fixed, the values the message will read, and
the names the sender must supply (each key the message mints and each
non-key it produces).  Everything but ``supply`` is fixed by the record.  A
message that mints a key is enabled for any new value of it, so the answer
is a shape to fill in, not a list of transactions.  A *role* that the
protocol does not have is an error (``UnknownRole``), whose ``answer()`` is
``{"role": "refused", "rules": ["TPL-1"]}``.

**engine.fill(template, values)** makes the transaction: the template's protocol,
message and keys as they are, and *values* as ``out``.  So the code that
fills a role writes values and no structure: it picks a template, supplies
a value for each name in ``supply``, and hands the result to ``step``.

The engine writes no JSON Schema.  The schema of what a template asks for,
and one schema for several templates together, are functions of the
protocol and of the templates alone, not of the record; they are an
adapter's (``flint.adapters.schemas``), beside the engine and not part of
it.

**engine.done(record)** answers a level: whether the enactment is done as
of this record.  It is about what is bound, never about what may still be
sent, and it can stop holding when another message is accepted.  The engine
fires no event for it: a consumer outside the engine is told the level when
it attaches and at every change.

The rules are LoST's: a role's view is the seed and the slots of the
messages it sent or received, each slot read as its row (its keys, what it
read and what it produced).  The record of one agent is the history that
LoST gives the agent.  What is proved of these rules is in
``docs/theory/peer_records_proofs.md`` and
``docs/theory/enactment_key_proofs.md``: hand proofs, not mechanically
checked.

This package imports the protocol model, its key integrity, the check of a
value against its type, the one equality of values, the canonical JSON, and the one order of names.  It does not import the reference
rules, the published schemas or any adapter.

Its modules: :mod:`flint.engine.engine` (the class), :mod:`flint.engine.rules`
(what the rules read of a protocol), :mod:`flint.engine.reading` (one record
as the rules read it), :mod:`flint.engine.cells` (where a value and a
message are in a record, and the record with one more message),
:mod:`flint.engine.types` and :mod:`flint.engine.errors`.
"""

from flint.engine.engine import Engine
from flint.engine.errors import (
    EngineError,
    InvalidOutcome,
    InvalidRecord,
    InvalidSeed,
    InvalidTemplate,
    InvalidValues,
    UnknownRole,
)
from flint.engine.types import (
    ACCEPTED,
    ALREADY_KNOWN,
    ANOTHER_ENACTMENT,
    ANOTHER_PROTOCOL,
    ANOTHER_SEED,
    CONFLICT,
    DUPLICATE,
    MALFORMED,
    MISSING,
    MUST_BE_UNKNOWN,
    NOT_EXPECTED,
    OUTCOMES,
    PROBLEMS,
    REASONS,
    REFUSED,
    UNKNOWN,
    UNKNOWN_MESSAGE,
    WRONG_TYPE,
)

__all__ = [
    "ACCEPTED", "ALREADY_KNOWN", "ANOTHER_ENACTMENT", "ANOTHER_PROTOCOL", "ANOTHER_SEED", "CONFLICT", "DUPLICATE", "MALFORMED", "MISSING",
    "MUST_BE_UNKNOWN", "NOT_EXPECTED", "OUTCOMES", "PROBLEMS", "REASONS", "REFUSED", "UNKNOWN", "UNKNOWN_MESSAGE", "WRONG_TYPE",
    "Engine", "EngineError", "InvalidOutcome", "InvalidRecord", "InvalidSeed", "InvalidTemplate", "InvalidValues", "UnknownRole",
]
