"""Static round-bound analysis for safety and liveness under LoST.

Computes per-key child bounds directly from protocol syntax without state-space
search, following ``docs/theory/how_many_siblings_are_enough.md`` ("the study",
specifically its reference function ``structure``). Section and rule numbers
refer to the 0.4 draft (``docs/agent-protocol-language-spec-v0.4-draft.md``).
Conformance vectors live in ``tests/wire/vectors/rounds.json``.

Key tree:
    A message's key set comprises all keys it carries regardless of adornment
    (R-11.1-1). A key's parent is the set of keys taken ``in`` by messages that
    mint it (``out``). An *entry key* is either ``@external`` or minted by a
    message taking no keys (R-4.7-3) and has no ancestor. A key minted under an
    ``@external`` key sits below it (R-4.7-3, e.g., Planning's ``round``).

Structural conditions (the study, "Are rounds interchangeable?"):
    * *Keys form a tree*: each key is minted under a single parent set; no key
      is an ancestor of itself; every message carrying a key carries all of its
      ancestors. If any key has multiple parent sets or a cycle, further tree
      checks stop because ancestry is ill-defined.
    * *No sibling keys together*: no message carries two keys where neither is
      an ancestor of the other.
    * *Single home* (record 0013; R-11.5-1, R-11.5-2): enforced earlier by model
      rule ``MSG-8`` (:class:`~charter.model.integrity.KeyIntegrity`) and assumed
      here. Each parameter's home (or place per R-11.5-3 if never bound ``out``)
      is read from the model.
    * *Minted keys are compared* (R-11.2-2): a semantic invariant assumed by the
      bounds.

Per-key count ``D`` for a nested key ``k`` (the study, "The number"):
    * Candidate pairs ``(p, X)``: some message carrying ``k`` takes ``p`` as
      ``in``, ``p`` is an ancestor key of ``k`` or has its home among ``k``'s
      ancestors, and ``X`` is that message's receiver.
    * Exclusions (:class:`Way`, first matching rule wins, LoST form): ``p`` is
      ``@external``; ``X`` sends every message that mints ``k`` and each takes
      ``p`` as ``in``; or ``p`` is ``in`` on every message minting ``k`` and
      ``X`` sends every message binding ``p`` as ``out``.
    * ``D`` is the number of non-excluded candidate pairs.

Bounds for ``k`` (children per **single** parent binding, never a level-wide
total; record 0024):
    * Safety: ``1 + D`` (the study, "The number").
    * Liveness search: ``max(1 + 2*D, |k|)`` if ``k`` has finite domain size
      ``|k|``, else ``1 + 2*D`` (the study, "The number", on ``Finite``).
    * Liveness report: ``max(1 + D, |k|)`` if finite, else ``1 + D``.
    * The study's unproved formula for the legacy engine is omitted.

Chains (record 0024; ``docs/theory/key_shapes_proofs.md``, section 2.1):
    Keys form a chain ``k0, k1, ..., km`` (``m >= 1``) iff no condition is
    breached, ``k0`` is the sole entry key (either ``@external`` or minted by a
    message), and each ``ki`` has ancestors ``{k0, ..., k(i-1)}``. Every message
    then carries a chain prefix, either reading it whole or minting ``ki`` under
    ``k0..k(i-1)``. :attr:`Rounds.chain` lists ``k1..km`` in depth order (which
    may differ from protocol key order); a single task+round protocol (including
    record 0023) is a chain of depth 1. The count above equals section 2.1's
    ``D_i``. Basis is :attr:`Basis.PROVED` (safety proved in section 2.2;
    liveness in section 2.3).

Two kinds of round (record 0025; ``docs/theory/key_shapes_proofs.md``, section 4.1):
    A single entry key (``@external`` or minted) with exactly two child keys,
    each minted under the entry key alone. :attr:`Rounds.kinds` lists both in
    protocol key order. Each kind uses section 4.1's count ``d_j``: all pairs
    ``(p, X)`` where a message carrying the kind's key binds non-``@external``
    ``p`` as ``in`` or ``out``, ``p`` is the entry key or has home equal to the
    entry key, and ``X`` is either sender or receiver (no exclusions apply).
    Safety bound is ``1 + d_j``, liveness search ``1 + 2*d_j``, liveness report
    ``1 + d_j`` per task. Basis is :attr:`Basis.PROVED`.

Proof basis (:class:`Basis`; the study, "Key shapes"):
    * ``PROVED``: one entry key with one child key, a chain, or two kinds.
    * ``ARGUED``: any other tree under a single entry key.
    * ``NONE``: at least one structural condition is breached.
    * ``NOT_NEEDED``: every message carries all protocol keys (except the record
      0023 shape below). Because ``MSG-9`` requires every message to carry all
      entry keys and ``MSG-7`` requires non-``@external`` keys to be minted,
      flat protocols are ``NOT_NEEDED`` and multi-entry protocols with nested
      keys breach ``SIBLINGS``. Shapes rejected by the model are unhandled here.

Record 0023 exception:
    Two keys where the sole entry key is ``@external`` and the second is minted
    under it, with every message carrying both: classified ``PROVED`` (count 0;
    ``docs/theory/key_shapes_proofs.md``, part 3) rather than ``NOT_NEEDED``. If
    the first key is minted instead of ``@external``, the basis remains
    ``NOT_NEEDED``.

Note on ``NOT_NEEDED``:
    This classification is derived here rather than in the study. If every
    message carries every key, distinct enactments disagree on a universally
    carried key, so instances from different enactments never agree or collide
    under R-11.2-1 and R-13.4-3; a single enactment suffices and tree/sibling
    checks are skipped. Messages carrying no key are already rejected by the
    model (R-11.1-2, record 0020).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from charter.model.models import Adornment, MessageDefinition
from charter.model.protocol import Protocol
from charter.verifier.synthetic import domain_size


class Basis(StrEnum):
    """Theoretical justification backing the computed round bounds (the study, "Key shapes")."""

    PROVED = "proved"
    """Formally proved: one entry key with one child (including record 0023), a chain (record 0024), or two kinds (record 0025)."""
    ARGUED = "argued"
    """Supported by informal argument only: any other single-root key tree."""
    NONE = "none"
    """No bound available: at least one structural condition is breached."""
    NOT_NEEDED = "not needed"
    """Every message carries every key (excluding record 0023); enactments are isolated."""


class Breach(StrEnum):
    """Key-tree or sibling structural violation; specifies what :attr:`Broken.subject` names."""

    TWO_PARENTS = "key minted under more than one set of keys"
    """Tree violation: subject is the key, groups are its distinct parent key sets."""
    UNDER_ITSELF = "key minted under itself"
    """Tree violation: subject is the key, single group is its ancestor set (including itself)."""
    MISSING_ABOVE = "message carries a key without a key above it"
    """Tree violation: subject is the message, groups are ``((key,), missing_ancestors)``."""
    SIBLINGS = "message carries two keys of which neither is above the other"
    """Sibling violation: subject is the message, single group is the conflicting key pair."""


@dataclass(frozen=True)
class Broken:
    """Single structural breach identified during key-tree analysis.

    Attributes:
        breach: Category of structural violation.
        subject: Offending key or message name.
        groups: Contextual key tuples defined by ``breach``.
    """

    breach: Breach
    subject: str
    groups: tuple[tuple[str, ...], ...]


class Way(StrEnum):
    """Justification for excluding a ``(parameter, role)`` pair from ``D`` (the study, "The number")."""

    EXTERNAL = "external"
    """Parameter is ``@external`` and therefore known to all roles initially (R-9.7-1)."""
    SENDS_EVERY_START = "sends every start"
    """Role sends every message minting the round key, and each takes the parameter ``in``."""
    SENDS_EVERY_BINDING = "sends every binding"
    """Parameter is ``in`` on every round-key minter and the role sends every message binding it ``out``."""


@dataclass(frozen=True)
class Pair:
    """Candidate ``(value, role)`` pair evaluated for a round key's bound.

    Attributes:
        value: Ancestor key or ancestor-homed parameter name.
        role: Receiver role (or sender/receiver for two-kind counts).
        way: Exclusion reason if omitted from ``D``, or ``None`` if counted
            (always ``None`` for two-kind counts).
    """

    value: str
    role: str
    way: Way | None


@dataclass(frozen=True)
class KeyCount:
    """Per-parent round bounds for a single nested key.

    Attributes:
        key: Nested key parameter name.
        pairs: All candidate pairs evaluated for ``key``.
        count: Number of non-excluded pairs (``D`` or ``d_j``).
        safety: Safety bound ``1 + count`` per parent.
        liveness_search: Liveness search bound ``max(1 + 2 * count, domain_size)``.
        liveness_report: Liveness report bound ``max(1 + count, domain_size)``.
    """

    key: str
    pairs: tuple[Pair, ...]
    count: int
    safety: int
    liveness_search: int
    liveness_report: int


@dataclass(frozen=True)
class Rounds:
    """Complete static round-bound analysis for a protocol.

    Attributes:
        entry: Entry keys (no parent key), sorted by name.
        parent: Mapping from each uniquely parented nested key to its sorted parent keys.
        breaches: Structural breaches detected in check order.
        basis: Theoretical strength of the resulting bounds.
        keys: Per-key bounds in protocol key order (empty for ``NONE`` or ``NOT_NEEDED``).
        chain: Nested keys in depth order if the keys form a chain, else ``()``.
        kinds: Both child keys in protocol key order if the keys form two kinds, else ``()``.
    """

    entry: tuple[str, ...]
    parent: Mapping[str, tuple[str, ...]]
    breaches: tuple[Broken, ...]
    basis: Basis
    keys: tuple[KeyCount, ...]
    chain: tuple[str, ...]
    """Nested keys in depth order for a chain shape; empty otherwise."""
    kinds: tuple[str, ...]
    """Two child keys in protocol key order for a two-kind shape; empty otherwise."""


def rounds(protocol: Protocol) -> Rounds:
    """Compute the key tree, structural breaches, proof basis, and round bounds for ``protocol``.

    Args:
        protocol: Protocol definition to analyze.

    Returns:
        A :class:`Rounds` summary containing the key hierarchy, any breaches,
        and per-key bounds.
    """
    return _KeyTree(protocol).rounds()


class _KeyTree:
    """Internal builder for a protocol's key hierarchy and round bounds.

    Extracts message key sets, parameter homes, and minting parent sets on
    construction; :meth:`rounds` then executes structural checks in deterministic
    order and computes per-key counts.
    """

    protocol: Protocol
    keys: list[str]
    key_set: set[str]
    external: set[str]
    adorn: dict[str, dict[str, Adornment]]
    """Per-message mapping from carried parameter name to its adornment."""
    carried: dict[str, frozenset[str]]
    """Per-message set of carried key names."""
    breaches: list[Broken]
    home: dict[str, frozenset[str]]
    """Parameter homes (R-11.5-1) or places (R-11.5-3) read from :class:`~charter.model.integrity.KeyIntegrity`."""
    parents: dict[str, set[frozenset[str]]]
    """For each key, the distinct sets of ``in`` keys on messages that mint it."""
    parent: dict[str, tuple[str, ...]]
    """For each key with a unique non-empty parent set, that sorted parent tuple."""
    entry: tuple[str, ...]
    """Sorted keys never minted under another key."""
    inner: list[str]
    """Nested (round) keys in protocol parameter order."""
    above: dict[str, frozenset[str]]
    """Transitive ancestor set for each key; empty until verified acyclic."""

    def __init__(self, protocol: Protocol) -> None:
        self.protocol = protocol
        self.keys = [p.name for p in protocol.parameters if p.key]
        self.key_set = set(self.keys)
        self.external = {p.name for p in protocol.parameters if p.external}
        self.adorn = {m.name: {mp.name: mp.adornment for mp in m.parameters} for m in protocol.messages}
        self.carried = {m.name: frozenset(x for x in self.adorn[m.name] if x in self.key_set) for m in protocol.messages}
        self.breaches = []
        self.home = {name: frozenset(keys) for name, keys in protocol.key_integrity().places.items()}
        self.parents = self._parents()
        self.parent = {k: tuple(sorted(next(iter(s)))) for k, s in self.parents.items() if len(s) == 1 and next(iter(s))}
        self.entry = tuple(sorted(k for k in self.keys if all(not s for s in self.parents[k])))
        self.inner = [k for k in self.keys if any(s for s in self.parents[k])]
        self.above = {}

    def _parents(self) -> dict[str, set[frozenset[str]]]:
        """Collect the distinct ``in`` key sets of all messages minting each key."""
        parents: dict[str, set[frozenset[str]]] = {k: set() for k in self.keys}
        for m in self.protocol.messages:
            adorned = self.adorn[m.name]
            taken = frozenset(x for x, a in adorned.items() if x in self.key_set and a is Adornment.IN)
            for x, a in adorned.items():
                if x in self.key_set and a is Adornment.OUT:
                    parents[x].add(taken)
        return parents

    def _has(self, breach: Breach) -> bool:
        return any(b.breach is breach for b in self.breaches)

    def _result(
        self, basis: Basis, counts: tuple[KeyCount, ...] = (), chain: tuple[str, ...] = (), kinds: tuple[str, ...] = ()
    ) -> Rounds:
        return Rounds(self.entry, self.parent, tuple(self.breaches), basis, counts, chain, kinds)

    def rounds(self) -> Rounds:
        """Run structural checks in order and return the resulting :class:`Rounds`."""
        protocol, keys, inner = self.protocol, self.keys, self.inner
        if all(self.carried[m.name] == self.key_set for m in protocol.messages) and not self._round_key_under_an_external_key():
            return self._result(Basis.NOT_NEEDED)
        for k in keys:
            if len(self.parents[k]) > 1:
                self.breaches.append(Broken(Breach.TWO_PARENTS, k, tuple(sorted(tuple(sorted(s)) for s in self.parents[k]))))
        if not self._has(Breach.TWO_PARENTS):
            self.above = self._keys_above()
        if self.above:
            self._note_keys_carried_without_those_above()
            self._note_siblings()
        if self.breaches:
            return self._result(Basis.NONE)
        chain, kinds = self._chain_and_kinds()
        counts = tuple(self._count_of(k, kinds) for k in inner)
        proved = len(keys) == 2 or bool(chain) or bool(kinds)
        return self._result(Basis.PROVED if proved else Basis.ARGUED, counts, chain, kinds)

    def _round_key_under_an_external_key(self) -> bool:
        """Return whether the protocol matches the record 0023 shape (one ``@external`` entry key with one child)."""
        return (
            len(self.keys) == 2 and len(self.entry) == 1 and self.entry[0] in self.external
            and [self.parents[k] for k in self.inner] == [{frozenset(self.entry)}]
        )

    def _keys_above(self) -> dict[str, frozenset[str]]:
        """Compute transitive ancestors for each key, recording ``UNDER_ITSELF`` breaches on cycles."""
        above: dict[str, frozenset[str]] = {}
        for k in self.keys:
            seen: set[str] = set()
            todo = list(self.parent.get(k, ()))
            while todo:
                j = todo.pop()
                if j not in seen:
                    seen.add(j)
                    todo.extend(self.parent.get(j, ()))
            above[k] = frozenset(seen)
        for k in self.keys:
            if k in above[k]:
                self.breaches.append(Broken(Breach.UNDER_ITSELF, k, (tuple(sorted(above[k])),)))
        if self._has(Breach.UNDER_ITSELF):
            return {}
        return above

    def _note_keys_carried_without_those_above(self) -> None:
        for m in self.protocol.messages:
            for k in sorted(self.carried[m.name]):
                missing = self.above[k] - self.carried[m.name]
                if missing:
                    self.breaches.append(Broken(Breach.MISSING_ABOVE, m.name, ((k,), tuple(sorted(missing)))))

    def _note_siblings(self) -> None:
        """Record a ``SIBLINGS`` breach for every message carrying two incomparable keys."""
        for m in self.protocol.messages:
            ks = sorted(self.carried[m.name])
            for i, a in enumerate(ks):
                for b in ks[i + 1:]:
                    if a not in self.above[b] and b not in self.above[a]:
                        self.breaches.append(Broken(Breach.SIBLINGS, m.name, ((a, b),)))

    def _depth(self, key: str) -> int:
        return len(self.above[key])

    def _chain_and_kinds(self) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """Classify the nested keys as a chain, two sibling kinds, or neither."""
        protocol, entry, inner, above = self.protocol, self.entry, self.inner, self.above
        chain = tuple(sorted(inner, key=self._depth))
        minted = all(
            e in self.external or any(self.adorn[m.name].get(e) is Adornment.OUT for m in protocol.messages) for e in entry
        )
        if not minted or any(above[k] != {*entry, *chain[:i]} for i, k in enumerate(chain)):
            chain = ()
        kinds = tuple(inner) if minted and len(inner) == 2 and all(above[k] == {*entry} for k in inner) else ()
        return chain, kinds

    def _count_of(self, key: str, kinds: tuple[str, ...]) -> KeyCount:
        if kinds:
            return _kind_count(self.protocol, key, self.adorn, self.carried, frozenset(self.entry), self.home, self.external)
        return _count(self.protocol, key, self.adorn, self.carried, self.above[key], self.home, self.external)


def round_keys(protocol: Protocol) -> tuple[str, ...]:
    """Return the non-entry (round) keys of ``protocol`` in protocol key order.

    Returns an empty tuple for single-level protocols. Every per-key round
    vector attached to a verdict follows this ordering (issue 114, step 5).
    """
    entry = rounds(protocol).entry
    return tuple(p.name for p in protocol.parameters if p.key and p.name not in entry)


def _count(
    protocol: Protocol,
    k: str,
    adorn: Mapping[str, Mapping[str, Adornment]],
    carried: Mapping[str, frozenset[str]],
    above: frozenset[str],
    home: Mapping[str, frozenset[str]],
    external: set[str],
) -> KeyCount:
    """Compute candidate pairs, exclusions, and round bounds for nested key ``k`` (the study, "The number")."""
    family = [m for m in protocol.messages if k in carried[m.name]]
    minters = [m for m in family if adorn[m.name][k] is Adornment.OUT]
    candidates = sorted({
        (x, m.receiver) for m in family for x, a in adorn[m.name].items() if a is Adornment.IN and _is_above(x, above, home)
    })
    pairs = tuple(Pair(x, role, _way(protocol, x, role, minters, adorn, external)) for x, role in candidates)
    return _numbers(protocol, k, pairs)


def _is_above(x: str, above: frozenset[str], home: Mapping[str, frozenset[str]]) -> bool:
    """Return whether ``x`` is an ancestor key in ``above`` or a non-key whose home is a subset of ``above``."""
    return x in above if x not in home else home[x] <= above


def _way(
    protocol: Protocol,
    x: str,
    role: str,
    minters: list[MessageDefinition],
    adorn: Mapping[str, Mapping[str, Adornment]],
    external: set[str],
) -> Way | None:
    """Return the first applicable exclusion :class:`Way` for ``(x, role)``, or ``None`` (the study, "The number")."""
    if x in external:
        return Way.EXTERNAL
    on_every_start = all(adorn[m.name].get(x) is Adornment.IN for m in minters)
    if on_every_start and all(m.sender == role for m in minters):
        return Way.SENDS_EVERY_START
    producers = [m for m in protocol.messages if adorn[m.name].get(x) is Adornment.OUT]
    if on_every_start and producers and all(m.sender == role for m in producers):
        return Way.SENDS_EVERY_BINDING
    return None


def _kind_count(
    protocol: Protocol,
    k: str,
    adorn: Mapping[str, Mapping[str, Adornment]],
    carried: Mapping[str, frozenset[str]],
    task: frozenset[str],
    home: Mapping[str, frozenset[str]],
    external: set[str],
) -> KeyCount:
    """Compute section 4.1's unexcluded pair count ``d_j`` and bounds for one of two sibling kinds."""
    candidates = sorted({
        (x, role)
        for m in protocol.messages if k in carried[m.name]
        for x, a in adorn[m.name].items()
        if a is not Adornment.NIL and x not in external and (x in task or x in home and home[x] <= task)
        for role in (m.sender, m.receiver)
    })
    return _numbers(protocol, k, tuple(Pair(x, role, None) for x, role in candidates))


def _numbers(protocol: Protocol, k: str, pairs: tuple[Pair, ...]) -> KeyCount:
    """Assemble the :class:`KeyCount` bounds for ``k`` from its evaluated ``pairs``."""
    d = sum(1 for p in pairs if p.way is None)
    size = domain_size(next(p.type for p in protocol.parameters if p.name == k)) or 0
    return KeyCount(k, pairs, d, 1 + d, max(1 + 2 * d, size), max(1 + d, size))
