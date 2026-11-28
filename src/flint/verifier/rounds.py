"""How many rounds of one task decide safety under LoST, read off the
protocol's text with no search.

The rules are the study's, ``docs/theory/how_many_siblings_are_enough.md``
("the study"), whose reference script is the function ``structure`` it names;
this module adds none.  Section numbers are the 0.4 draft's
(``docs/agent-protocol-language-spec-v0.4-draft.md``).  The Rust plane has
the same module (``flint_wire::rounds``), and both read
``tests/wire/vectors/rounds.json``.

**The key tree.**  The keys a message carries are its key, whatever their
adornment (R-11.1-1).  A key's parent is the set of keys taken ``in`` by the
messages that mint it (``out``).  An *entry key* is an ``@external`` key or a
key minted by a message that takes no key (R-4.7-3); it has no key above it.
A key minted under an ``@external`` key is below it (R-4.7-3: Planning's
``round``).

**The conditions** (the study, "Are rounds interchangeable?"):

* *Keys form a tree*: each key is minted under one set of keys; no key is
  minted, directly or through others, under itself; every message that
  carries a key carries every key above it.  A key minted under two sets is
  reported and nothing further is checked for the tree, since "above" is not
  defined; a key minted under itself likewise.
* *No sibling keys together*: no message carries two keys of which neither
  is above the other.
* *One home* (record 0013; R-11.5-1, R-11.5-2) is the verifier's
  (``integrity.check_key_integrity``) and is not checked again here: the number
  assumes it.  Only a parameter bound ``out`` under more than one key is
  reported, because "home" is then not defined and there is no number.  The
  home of a parameter no message binds ``out`` is the keys common to the
  messages that carry it (R-11.5-3).
* *A minted key is compared* (R-11.2-2) is a rule of the semantics, not of
  the protocol's text; the number assumes it.

**The count**, for each key ``k`` minted under another (the study, "The
number"):

* the *candidate pairs* are the pairs (``p``, ``X``) such that some message
  carrying ``k`` has ``p`` ``in``, ``p`` is a key above ``k`` or a parameter
  whose home lies above ``k``, and ``X`` is that message's receiver;
* a pair is *left out* when ``X`` surely knows ``p`` before the first round
  exists, in the first of three ways that applies (:class:`Way`), in their
  LoST form: ``p`` is ``@external``; ``X`` sends every message that mints
  ``k`` and ``p`` is ``in`` on each; or ``p`` is bound before any round can
  start, read as the study's script reads it (``p`` is ``in`` on every
  message that mints ``k``), and ``X`` sends every message that binds ``p``
  ``out``;
* the count ``D`` is the number of pairs kept.

**The numbers** for ``k``: rounds for safety ``1 + D`` (the study, "The
number"); rounds the liveness search reaches ``1 + 2·D``, and rounds up to
which a state is reported ``1 + D``, each raised to the number of values of
``k``'s type when that is finite and larger (the study, "The number", on
``Finite``).  The formula the study gives for today's engine is unproved and
is not here.  Each number is of children of **one** parent: rounds of one
task, or, in a chain, children of one binding of the keys above ``k``, never
a total over a level (record 0024).

**The chain** (record 0024; ``docs/theory/key_shapes_proofs.md``, section
2.1).  The keys form a chain ``k0, k1, …, km`` (``m ≥ 1``) when no condition
is broken, ``k0`` is the one entry key and is ``@external`` or minted by a
message, and the keys above each other key are ``k0`` and the keys before it
in the chain.  Then every message carries a prefix of the chain and, at depth
``i > 0``, takes the whole prefix or takes ``k0 … k(i−1)`` and mints ``ki``:
the tree conditions give that, since a message that mints ``ki`` takes
exactly its parent, the keys above it.  :attr:`Rounds.chain` gives
``k1 … km`` in that order, which is not always the protocol's order of keys;
a task with its rounds, record 0023's shape among them, is the chain of depth
one.  Record 0013 is assumed, as for the count.  The count of ``ki`` above is
section 2.1's ``D_i``: the messages that carry ``ki`` are those at depth
``i`` or deeper, the keys above it are its parent prefix, a parameter whose
home lies above it has its home in that prefix, and the three ways are
section 2.1's exclusions.  The basis of a chain is *proved*: section 2.2
proves the safety bound of each level and section 2.3 the liveness bounds,
each for each parent (record 0024).

**Two kinds** (record 0025; ``docs/theory/key_shapes_proofs.md``, section
4.1).  The keys are a task with two kinds of round when no condition is
broken, the one entry key is ``@external`` or minted by a message, and there
are exactly two other keys, each minted by messages that take the entry key
and no other: no message then carries both, or a key without the entry key.
:attr:`Rounds.kinds` gives the two in the protocol's order of keys.  The
count of a kind is section 4.1's ``d_j``, not the count above: the pairs
(``p``, ``X``) where a message carrying the kind's key has ``p`` adorned
``in`` or ``out``, ``p`` is the entry key or a parameter whose home is the
entry key alone and is not ``@external``, and ``X`` is that message's sender
or receiver.  Senders are counted and none of the three ways applies, so
every pair is kept.  The numbers follow from it as above: ``1 + d_j`` rounds
of the kind for safety, ``1 + 2·d_j`` searched and ``1 + d_j`` reported for
liveness, each of children of the task.  The basis is *proved*: section 4.1
proves the bounds for each kind (record 0025).

**The basis** (the study, "Key shapes"; :class:`Basis`): *proved* for one
entry key and one key under it, for a chain and for two kinds of round;
*argued* for any other tree under one entry key (three or more keys that
are neither a chain nor two kinds, a kind with rounds under it); *none*
when a condition is
broken or the shape is one "Key shapes" does not list (more than one entry
key, with a key minted under one of them; or no key minted under another
while some message does not carry every key); *not needed* when every
message carries every key of the protocol, but for the shape of record
0023.

**Record 0023.**  Two keys, of which one is ``@external`` and the only
entry key, and the other is minted under it alone, every message carrying
both: the basis is *proved*, with the minted key as the one key counted,
though every message carries every key.  Its rounds are rounds: the count is
zero (``docs/theory/key_shapes_proofs.md``, part 3), and the count above
gives zero for every protocol of the shape, since every value above the
minted key is a key or parameter supplied from outside.  A protocol in which
every message carries both keys and the first is minted, not supplied, stays
*not needed*.

The rule for *not needed* is this module's own reasoning, not the study's.  When every
message carries every key, two enactments differ on a key every instance
carries, so no instance of one agrees with a candidate of the other and no
insertion compares them (R-11.2-1, R-13.4-3): one enactment is the whole
job, and the tree and sibling conditions are not evaluated.  When some
message carries fewer keys, enactments can share what lives under those
keys even with no key minted under another (two entry keys minted apart and
carried together; two keys minted together and one carried alone), and the
study gives no number for that.  A message that carries no key is refused
before it gets here (R-11.1-2, record 0020).

Nothing here searches.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from flint.model.models import Designation, MessageDefinition
from flint.model.protocol import Protocol
from flint.model.synthetic import domain_size


class Basis(StrEnum):
    """How far the study stands behind a number (the study, "Key shapes")."""

    PROVED = "proved"
    """One entry key and one key minted under it: the study's proof, or for
    an ``@external`` entry key with every message carrying both keys,
    record 0023's; or a chain (record 0024); or two kinds of round under the
    task (record 0025)."""
    ARGUED = "argued"
    """Any other tree under one entry key: the study's reasoning, no
    proof."""
    NONE = "none"
    """No number: a condition is broken or the shape is not listed."""
    NOT_NEEDED = "not needed"
    """Every message carries every key, and the shape is not record 0023's:
    one enactment shares nothing with another (this module's reasoning, not
    the study's)."""


class Breach(StrEnum):
    """A broken condition, and what :attr:`Broken.subject` names."""

    TWO_HOMES = "parameter bound out under more than one key"
    """One home (R-11.5-1): the subject is the parameter, the groups its homes."""
    TWO_PARENTS = "key minted under more than one set of keys"
    """Keys form a tree: the subject is the key, the groups its parents."""
    UNDER_ITSELF = "key minted under itself"
    """Keys form a tree: the subject is the key, the one group the keys
    above it, itself among them."""
    MISSING_ABOVE = "message carries a key without a key above it"
    """Keys form a tree: the subject is the message, the groups the key it
    carries and the keys above it that it does not carry."""
    SIBLINGS = "message carries two keys of which neither is above the other"
    """No sibling keys together: the subject is the message, the one group
    the two keys."""
    SHAPE = "a shape of keys the study does not list"
    """Either more than one entry key with a key minted under one (the
    subject is empty, the one group the entry keys), or no key minted under
    another while a message does not carry every key (the subject is the
    first such message in the protocol's order, the one group the keys it
    does not carry)."""


@dataclass(frozen=True)
class Broken:
    """One breach of a condition, named."""

    breach: Breach
    subject: str
    groups: tuple[tuple[str, ...], ...]


class Way(StrEnum):
    """Why a role surely knows a value before the first round exists (the
    study, "The number"), in LoST's form."""

    EXTERNAL = "external"
    """The value is ``@external``: every role starts with it (R-9.7-1)."""
    SENDS_EVERY_START = "sends every start"
    """The role sends every message that mints the key, each taking the
    value ``in``."""
    SENDS_EVERY_BINDING = "sends every binding"
    """The value is ``in`` on every message that mints the key, and the role
    sends every message that binds it ``out``."""


@dataclass(frozen=True)
class Pair:
    """A candidate pair: a value ``value`` above the key and a role ``role``
    a round's message could tell it, or, for a kind of round, a role that
    sends or receives it in one.  ``way`` is why it is left out, or ``None``
    when it is kept, as every pair of a kind is."""

    value: str
    role: str
    way: Way | None


@dataclass(frozen=True)
class KeyCount:
    """The count and the numbers for one key minted under another."""

    key: str
    pairs: tuple[Pair, ...]
    count: int
    safety: int
    liveness_search: int
    liveness_report: int


@dataclass(frozen=True)
class Rounds:
    """The key tree, the breaches, the basis and, unless the basis is
    :attr:`Basis.NONE` or :attr:`Basis.NOT_NEEDED`, a count per key minted
    under another, in the protocol's order of keys."""

    entry: tuple[str, ...]
    parent: Mapping[str, tuple[str, ...]]
    breaches: tuple[Broken, ...]
    basis: Basis
    keys: tuple[KeyCount, ...]
    chain: tuple[str, ...]
    """When the keys form a chain, the keys below the first, the first under
    it and each under the one before; empty otherwise (the module's doc)."""
    kinds: tuple[str, ...]
    """When the keys are a task with two kinds of round, the two keys under
    the task, in the protocol's order of keys; empty otherwise (the module's
    doc)."""


def rounds(protocol: Protocol) -> Rounds:
    """The key tree, the conditions, the count and the numbers of
    *protocol*, as the module's doc states them."""
    return _KeyTree(protocol).rounds()


class _KeyTree:
    """The keys of one protocol as a tree, and what breaks the conditions.

    The constructor reads the protocol: which keys each message carries,
    the home of each parameter, and the parents of each key.
    :meth:`rounds` then checks the conditions in their order and gives the
    answer.  A breach is noted when it is found, so the breaches of the
    answer are in the order of the checks.
    """

    protocol: Protocol
    keys: list[str]
    key_set: set[str]
    external: set[str]
    adorn: dict[str, dict[str, Designation]]
    """For each message, the adornment of each parameter it carries."""
    carried: dict[str, frozenset[str]]
    """For each message, the keys it carries."""
    breaches: list[Broken]
    home: dict[str, frozenset[str]]
    """The home of each parameter that has exactly one."""
    parents: dict[str, set[frozenset[str]]]
    """For each key, the keys taken ``in`` by each message that mints it."""
    parent: dict[str, tuple[str, ...]]
    """For each key with exactly one set of parents that is not empty, that
    set."""
    entry: tuple[str, ...]
    """The keys that no message mints under another key."""
    inner: list[str]
    """The keys that a message mints under another key: the round keys."""
    above: dict[str, frozenset[str]]
    """For each key, every key above it in the tree; empty until the tree
    is known to be one."""

    def __init__(self, protocol: Protocol) -> None:
        self.protocol = protocol
        self.keys = [p.name for p in protocol.parameters if p.key]
        self.key_set = set(self.keys)
        self.external = {p.name for p in protocol.parameters if p.is_ is Designation.IN}
        self.adorn = {m.name: {mp.name: mp.is_ for mp in m.parameters} for m in protocol.messages}
        self.carried = {m.name: frozenset(x for x in self.adorn[m.name] if x in self.key_set) for m in protocol.messages}
        self.breaches = []
        self.home = self._one_home_each()
        self.parents = self._parents()
        self.parent = {k: tuple(sorted(next(iter(s)))) for k, s in self.parents.items() if len(s) == 1 and next(iter(s))}
        self.entry = tuple(sorted(k for k in self.keys if all(not s for s in self.parents[k])))
        self.inner = [k for k in self.keys if any(s for s in self.parents[k])]
        self.above = {}

    def _one_home_each(self) -> dict[str, frozenset[str]]:
        """Homes (R-11.5-1, R-11.5-3); only "more than one" is reported here."""
        home: dict[str, frozenset[str]] = {}
        for name, homes in _homes(self.protocol, self.adorn, self.carried).items():
            if len(homes) > 1:
                self.breaches.append(Broken(Breach.TWO_HOMES, name, tuple(sorted(tuple(sorted(h)) for h in homes))))
            else:
                home[name] = next(iter(homes))
        return home

    def _parents(self) -> dict[str, set[frozenset[str]]]:
        """The parents: the keys taken ``in`` by the messages that mint each key."""
        parents: dict[str, set[frozenset[str]]] = {k: set() for k in self.keys}
        for m in self.protocol.messages:
            adorned = self.adorn[m.name]
            taken = frozenset(x for x, a in adorned.items() if x in self.key_set and a is Designation.IN)
            for x, a in adorned.items():
                if x in self.key_set and a is Designation.OUT:
                    parents[x].add(taken)
        return parents

    def _has(self, breach: Breach) -> bool:
        return any(b.breach is breach for b in self.breaches)

    def _result(
        self, basis: Basis, counts: tuple[KeyCount, ...] = (), chain: tuple[str, ...] = (), kinds: tuple[str, ...] = ()
    ) -> Rounds:
        return Rounds(self.entry, self.parent, tuple(self.breaches), basis, counts, chain, kinds)

    def rounds(self) -> Rounds:
        """The answer: the checks in their order, each ending the work when
        it decides."""
        protocol, keys, entry, inner = self.protocol, self.keys, self.entry, self.inner
        if self._has(Breach.TWO_HOMES):
            return self._result(Basis.NONE)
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
        if not inner:
            partial = next(m for m in protocol.messages if self.carried[m.name] != self.key_set)
            missing = tuple(sorted(self.key_set - self.carried[partial.name]))
            self.breaches.append(Broken(Breach.SHAPE, partial.name, (missing,)))
            return self._result(Basis.NONE)
        if self.breaches:
            return self._result(Basis.NONE)
        if len(entry) > 1:
            self.breaches.append(Broken(Breach.SHAPE, "", (entry,)))
            return self._result(Basis.NONE)
        chain, kinds = self._chain_and_kinds()
        counts = tuple(self._count_of(k, kinds) for k in inner)
        proved = len(keys) == 2 or bool(chain) or bool(kinds)
        return self._result(Basis.PROVED if proved else Basis.ARGUED, counts, chain, kinds)

    def _round_key_under_an_external_key(self) -> bool:
        """Two keys, the entry key external, and the other minted under it."""
        return (
            len(self.keys) == 2 and len(self.entry) == 1 and self.entry[0] in self.external
            and [self.parents[k] for k in self.inner] == [{frozenset(self.entry)}]
        )

    def _keys_above(self) -> dict[str, frozenset[str]]:
        """For each key, every key above it.  A key under itself is a
        breach, and then nothing is above anything."""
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
        """A message that carries two keys, neither above the other."""
        for m in self.protocol.messages:
            ks = sorted(self.carried[m.name])
            for i, a in enumerate(ks):
                for b in ks[i + 1:]:
                    if a not in self.above[b] and b not in self.above[a]:
                        self.breaches.append(Broken(Breach.SIBLINGS, m.name, ((a, b),)))

    def _depth(self, key: str) -> int:
        return len(self.above[key])

    def _chain_and_kinds(self) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """The round keys as a chain, each under the one before, or as two
        kinds of round under the task; each empty when the keys are not of
        that shape."""
        protocol, entry, inner, above = self.protocol, self.entry, self.inner, self.above
        chain = tuple(sorted(inner, key=self._depth))
        minted = all(
            e in self.external or any(self.adorn[m.name].get(e) is Designation.OUT for m in protocol.messages) for e in entry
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
    """The round keys of *protocol*: its keys other than its entry keys
    (:attr:`Rounds.entry`), in the protocol's order of keys, which is the
    order of names.  A
    protocol of one key level has none.  Every number of rounds a verdict
    carries is a count for each of them, in this order (issue 114, step 5)."""
    entry = rounds(protocol).entry
    return tuple(p.name for p in protocol.parameters if p.key and p.name not in entry)


def _homes(
    protocol: Protocol, adorn: Mapping[str, Mapping[str, Designation]], carried: Mapping[str, frozenset[str]]
) -> dict[str, frozenset[frozenset[str]]]:
    """The homes of each parameter that is not a key (R-11.5-1, R-11.5-3):
    the keys of each message that binds it ``out``, or, when none does, the
    keys common to the messages that carry it."""
    homes: dict[str, frozenset[frozenset[str]]] = {}
    for p in protocol.parameters:
        if p.key:
            continue
        bound = frozenset(carried[m.name] for m in protocol.messages if adorn[m.name].get(p.name) is Designation.OUT)
        if not bound:
            carriers = [carried[m.name] for m in protocol.messages if p.name in adorn[m.name]]
            bound = frozenset({frozenset.intersection(*carriers) if carriers else frozenset()})
        homes[p.name] = bound
    return homes


def _count(
    protocol: Protocol,
    k: str,
    adorn: Mapping[str, Mapping[str, Designation]],
    carried: Mapping[str, frozenset[str]],
    above: frozenset[str],
    home: Mapping[str, frozenset[str]],
    external: set[str],
) -> KeyCount:
    """The candidate pairs of *k*, each with the way that leaves it out, the
    count and the numbers (the study, "The number")."""
    family = [m for m in protocol.messages if k in carried[m.name]]
    minters = [m for m in family if adorn[m.name][k] is Designation.OUT]
    candidates = sorted({
        (x, m.receiver) for m in family for x, a in adorn[m.name].items() if a is Designation.IN and _is_above(x, above, home)
    })
    pairs = tuple(Pair(x, role, _way(protocol, x, role, minters, adorn, external)) for x, role in candidates)
    return _numbers(protocol, k, pairs)


def _is_above(x: str, above: frozenset[str], home: Mapping[str, frozenset[str]]) -> bool:
    """Whether the parameter *x* is above the round key: a key that is
    above it, or a non-key whose home is."""
    return x in above if x not in home else home[x] <= above


def _way(
    protocol: Protocol,
    x: str,
    role: str,
    minters: list[MessageDefinition],
    adorn: Mapping[str, Mapping[str, Designation]],
    external: set[str],
) -> Way | None:
    """The way that leaves the pair of *x* and *role* out of the count, or
    none (the study, "The number")."""
    if x in external:
        return Way.EXTERNAL
    on_every_start = all(adorn[m.name].get(x) is Designation.IN for m in minters)
    if on_every_start and all(m.sender == role for m in minters):
        return Way.SENDS_EVERY_START
    producers = [m for m in protocol.messages if adorn[m.name].get(x) is Designation.OUT]
    if on_every_start and producers and all(m.sender == role for m in producers):
        return Way.SENDS_EVERY_BINDING
    return None


def _kind_count(
    protocol: Protocol,
    k: str,
    adorn: Mapping[str, Mapping[str, Designation]],
    carried: Mapping[str, frozenset[str]],
    task: frozenset[str],
    home: Mapping[str, frozenset[str]],
    external: set[str],
) -> KeyCount:
    """The pairs of the kind *k*, none left out, the count ``d_j`` and the
    numbers (the module's doc, "Two kinds")."""
    candidates = sorted({
        (x, role)
        for m in protocol.messages if k in carried[m.name]
        for x, a in adorn[m.name].items()
        if a is not Designation.NIL and x not in external and (x in task or x in home and home[x] <= task)
        for role in (m.sender, m.receiver)
    })
    return _numbers(protocol, k, tuple(Pair(x, role, None) for x, role in candidates))


def _numbers(protocol: Protocol, k: str, pairs: tuple[Pair, ...]) -> KeyCount:
    """The count of *k*, its pairs kept, and the numbers (the module's doc)."""
    d = sum(1 for p in pairs if p.way is None)
    size = domain_size(next(p.datatype for p in protocol.parameters if p.name == k)) or 0
    return KeyCount(k, pairs, d, 1 + d, max(1 + 2 * d, size), max(1 + d, size))
