"""Minimal protocol driver coupling the engine transducer with role mappers.

Follows the transducer/mapper architecture in ``docs/founding.md``
("Direction"):

- **Transducer**: ``Engine.step`` — maps ``(record, transaction)`` to
  ``{"outcome": ..., "record": ...}``.
- **Mapper**: user-supplied pure function for one role of one protocol — maps
  the enabled message templates for that role to a transaction, or ``None`` to
  pass.
- **Driver**: mediates between the two — queries ``Engine.enabled``, invokes
  registered mappers, passes any produced transaction to ``Engine.step``, and
  forwards the resulting record::

      record 0 -> [driver: enabled, mapper, step] -> record 1 -> [...] -> record 2

Mappers supply values only and never see the full enactment record, preserving
role-scoped visibility via message templates.

Each mapper is registered as ``(protocol, role, function)``. :class:`Driver`
validates all registrations and instantiates one :class:`~charter.engine.Engine`
per distinct protocol content hash, allowing a single record stream to
interleave multiple protocols::

    driver = Driver(mappers)
    for result in driver.run(record, limit=20): ...

Execution modes:
    - ``driver.hop(record)``: polls mappers registered for ``record``'s protocol
      in registration order and executes the first non-``None`` transaction via
      ``Engine.step``, returning the step result or ``None`` if no mapper moves.
    - ``driver.drive(records)``: applies ``hop`` across an iterable of records.
    - ``driver.run(record, limit=...)``: repeatedly feeds accepted records back
      into ``hop`` until no mapper moves or a non-``accepted`` outcome occurs.

The driver performs no I/O and retains no per-enactment state between calls.
Preventing concurrent drivers from branching the same record remains the
caller's responsibility.

This package is outside the core: nothing in the engine, verifier, or top-level
package imports it.
"""

from charter.driver.driver import Driver, Mapper, Registration

__all__ = ["Driver", "Mapper", "Registration"]
