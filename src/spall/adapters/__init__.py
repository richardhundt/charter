"""Adapters: optional conveniences around the core.

An adapter depends on the core; the core depends on no adapter
(``PRINCIPLES.md``, tripwire 7).  Nothing here is imported by the engine, the
verifier or the package's top level: a caller that wants one imports it by
name.
"""
