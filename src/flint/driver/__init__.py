"""A first driver: it runs the transducer and calls the mappers.

The words are Richard's (2026-11-25, ``docs/founding.md``, "Direction").
The **transducer** is the engine's ``step``: a record and a transaction in,
an outcome and the next record out.  A **mapper** is the user's code for one
role of one protocol: a pure function from the message templates the role
may fill to a transaction, or to ``None`` when it makes no move.  The
**driver** is what stands between them: it holds the record, asks the engine
what the mapper's role may send, calls the mapper, hands what the mapper
returns to ``step``, and passes on the record the engine built.

    record 0 -> [driver: enabled, mapper, step] -> record 1 -> [...] -> record 2

So a mapper writes values and no structure, and it never holds a record: a
record is the whole enactment, and a role may know only part of it.  What a
mapper sees is its templates, which carry what its role may know.

A mapper is registered as ``(protocol, role, function)``.  A
:class:`Driver` is made from the registrations, which it checks, and holds
one engine for each protocol.  The protocols a driver can read are the ones
its mappers are registered for; a record says which it is of, by hash, so
one stream may carry records of several.

    driver = Driver(mappers)
    for result in driver.run(record, limit=20): ...

**driver.hop(record)** takes one step from one record, or none: the
mappers registered for the record's protocol are asked in the order given,
each with the templates of its role, and the first to return a transaction
has it handed to ``step``.  The answer is what ``step`` returns, ``{"outcome":
..., "record": ...}``, or ``None`` when no mapper moves.

**driver.drive(records)** is ``hop`` over a stream: one step, or none, for
each record that comes in.  **driver.run(record, limit=...)** feeds each
accepted record back in, from one record until no mapper moves, and stops at
the first outcome that is not ``accepted``.

Nothing here does I/O, and a driver keeps nothing of a record or of an
earlier call.  One driver takes
one step at a time, so the record it extends has one succession; two drivers
extending the same record are the caller's to prevent, as before.

Not part of the core: nothing in the engine, the verifier or the package's
top level imports this.
"""

from flint.driver.driver import Driver, Mapper, Registration

__all__ = ["Driver", "Mapper", "Registration"]
