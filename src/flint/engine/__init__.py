"""The engine: ``decide`` and ``apply`` over one record.

An :class:`Engine` is made from one protocol.  It holds the protocol and
what the rules read of it, which it works out once.  It holds nothing of a
record or of an earlier call: every method is a pure function of the
protocol and of what the method is handed, with no I/O and no clock.

    engine = Engine(protocol)
    record = engine.initial_record(seed)
    templates = engine.enabled(record, role)
    result = engine.step(record, engine.fill(templates[0], values))
    engine.done(result["record"])

The typed dictionaries of :mod:`flint.engine.types` describe each form
below.  What the engine raises is in :mod:`flint.engine.errors`: an error
says that a method was handed something that is not what it takes, and it
is never an outcome.

**The record** is ``{"protocol": ..., "seed": {...}, "slots": [...]}``.  It
is the state of one enactment of a protocol.  ``protocol`` is the content
hash of that protocol, so a record says what it
means wherever it is kept or sent.  The seed is one value for each external
parameter, known to every role.  A slot is ``{"message": ..., "keys":
{...}, "out": {...}}``: a message that was accepted, the keys it carries,
and the non-key values it produced, each once.  It holds nothing else: not
the values the message only read, and nothing of who sent it or when.  The
slots are in the order the messages were accepted.  No rule that accepts or
refuses a message reads that order.  Two orders in the answers do follow
it: the order of the key choices that ``enabled`` offers, and the order of
the collisions in a ``conflict``.

**A transaction** is what a sender hands in: ``{"protocol": ..., "message":
..., "keys": {...}, "out": {...}}``.  ``protocol`` is the hash of the
protocol it is written for.  ``keys`` has a value for each key the message
reads, and ``out`` a value for everything the message produces: each key it
mints and each non-key it produces.  It carries no value for a non-key it
only reads.  So a transaction differs from a slot in one place: a key the
message mints is under ``out`` in the transaction, as BSPL has it (a minted
key is an ``out`` parameter), and under ``keys`` in the slot, with the other
keys the message carries.

**Which protocol.**  An engine is made from a protocol and reads its hash,
the member ``content_hash``, which every protocol has from the moment it is
built (:mod:`flint.model.protocol`).  No call of the engine works a hash
out; the engine has no hashing of its own.  A record that names another
protocol is an error (``InvalidRecord``), as a record of the wrong form is:
the caller handed in a record that is not this protocol's.  The error names
the rule of the specification that the record breaks (``REC-1`` to
``REC-8``, and ``REC-11`` for a slot that has another value for an external
key than the seed), and its ``answer()`` is the engine's answer for such a
record as data: ``{"record": "refused", "rules": [...]}``.  Whether a value
inside a record is a value of its type is not checked (``REC-9``): the
engine made the values when it accepted the messages, and the caller keeps
them.  A transaction that names
another protocol is ``malformed``, with that as its one problem: nothing
else in it can be read against this protocol.

**engine.decide(record, transaction)** gives one outcome:

* ``accepted``: the message may be sent now and produces nothing already
  produced.  The outcome says that it is accepted and carries the completed message:
  ``{"outcome": "accepted", "message": ..., "keys": {...}, "in": {...},
  "out": {...}}``, with the name of the message, every key it carries (read
  or minted), the non-key values it read, filled in from the record, and
  the non-key values it produced.  In every form of the engine, ``message``
  is the name of a message.
* ``duplicate``: exactly this is already in the record.
* ``refused``: the sender may not send it now, with every reason.  The
  five reasons are ``unknown``, ``already known``, ``must be unknown``,
  ``another enactment`` and ``already minted``.  A record mints an entry key
  once (``OUT-11``): a message that mints an entry key that the record has a
  value for is refused, when no rule before gives another outcome.  So the
  transactions that are accepted are the ones that a message template
  offers.
* ``malformed``: the transaction's own form is wrong, with every problem.
  A problem is data: ``{"problem": ..., "at": [...]}``: which problem it is, and
  the place in the transaction where it is.  The place is a list of steps from
  the top of the transaction: a string for a member of an object, a whole
  number for a position in a list.  The five problems are ``missing``, ``not
  expected``, ``wrong type``, ``another protocol`` and ``unknown message``.
  A problem holds no text: a sentence for a person is written from it
  outside the engine (``flint.adapters.texts``).
* ``conflict``: the sender may send it, and it would produce something
  already produced.  Each collision is ``{"parameter": ..., "message": ...,
  "keys": {...}}``: the parameter, and the message and the keys of the slot
  that produced it.  The values of that slot are not in it: the sender has
  not seen them.  This cannot arise for a protocol shown safe; it is here
  so that the record is protected whatever protocol the engine is handed.

**The order of a list.**  Every list in an answer has one order, which
follows from names and from the record and never from the order in which the
protocol's parts were written or are held.  "By name" is the one order of
names, the order the canonical form uses
(``flint.model.names.sorted_names``).

* The message templates of ``enabled``: by the name of the message; for one
  message, by the choices of its keys, the keys taken by name and the last
  one varying fastest, the values of a key in the order in which the role
  first saw them.
* ``supply`` in a template: by name.
* The reasons of ``refused``: by the name of the parameter.
* The problems of ``malformed``: what is wrong with the members of the
  transaction, then with the names under ``keys``, then with those under
  ``out`` (in each, what is missing by name, then what is not expected by
  name); then the values of the wrong type, those under ``keys`` first,
  each by name.  Inside a struct, the fields go by name.
* The collisions of ``conflict``: by slot, in the order of the record; for
  one slot, by the name of the parameter.
* The slots of a record: in the order the messages were accepted.

**engine.apply(record, outcome)** gives a record: for ``accepted`` the record with the
slot appended, for any other outcome the record as it is.  It reads no
protocol, so it can be called on the class too.  **engine.step(record,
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

The rules are LoST's, evaluated on the record: a role's view is the seed and
the slots of the messages it sent or received, each slot read as the row it
stands for (its keys, what it produced, and what it read, looked up at each
value's home).  That the record is enough for this, under key integrity, is
``docs/theory/slot_rebuild_proofs.md``: a hand proof, not mechanically
checked.  ``tests/engine`` holds this module to the reference rules
(``flint.verifier.history``) on every run of one enactment of every charter fixture.

This package imports the protocol model, its key integrity, the check of a
value against its type, the one equality of values, and the one order of names.  It does not import the reference
rules, the published schemas or any adapter.

Its modules: :mod:`flint.engine.engine` (the class), :mod:`flint.engine.rules`
(what the rules read of a protocol), :mod:`flint.engine.reading` (one record
as the rules read it), :mod:`flint.engine.types` and
:mod:`flint.engine.errors`.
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
    ALREADY_MINTED,
    ANOTHER_ENACTMENT,
    ANOTHER_PROTOCOL,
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
    "ACCEPTED", "ALREADY_KNOWN", "ALREADY_MINTED", "ANOTHER_ENACTMENT", "ANOTHER_PROTOCOL", "CONFLICT", "DUPLICATE", "MALFORMED", "MISSING",
    "MUST_BE_UNKNOWN", "NOT_EXPECTED", "OUTCOMES", "PROBLEMS", "REASONS", "REFUSED", "UNKNOWN", "UNKNOWN_MESSAGE", "WRONG_TYPE",
    "Engine", "EngineError", "InvalidOutcome", "InvalidRecord", "InvalidSeed", "InvalidTemplate", "InvalidValues", "UnknownRole",
]
