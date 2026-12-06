"""Optional adapter modules layered over the core engine and model.

Adapters depend on the core, never the reverse (``PRINCIPLES.md``, tripwire 7).
Nothing in this package is imported by the engine, the verifier, or the
top-level package; callers import individual adapters explicitly.
"""
