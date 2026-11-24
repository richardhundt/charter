"""Reference values (spec 6.10): a URI plus an optional content hash.

A ``Ref<K>`` value is the object ``{"uri": U, "hash": H}`` with ``hash``
optional.  Whether a message carrying one is accepted is the message
schema's to say, through a compliant JSON Schema validator
(:func:`spall.schema.validate_out_values`, docs/refs.md section 10).
``Ref<K>`` lowers to two positive shapes, and this module holds their
grammar:

* a ``tag:`` URI, ``tag:<authority>,<date>:<kind>/<id>``, whose ``<kind>``
  is ``K``'s path segment (:attr:`~spall.models.RefType.uri_kind`,
  :func:`tag_uri_pattern`), with ``hash`` required: the spec owns the tag
  grammar, the issuer owns the ids and their resolution;
* an ``https:`` or ``http:`` URI (:data:`HTTP_URI_PATTERN`), which carries no
  kind in its syntax, with ``hash`` optional;
* ``hash``, when present, is ``sha256:`` plus 64 lowercase hex digits
  (:data:`HASH_PATTERN`); no other members.

:func:`ref_problem` is the resolver's reading of a value it is asked to
look up, not an acceptance rule: no message is accepted or refused by it.

Tag URIs are parsed here rather than with ``flint.core.tag_uri`` so that
flint-wire stays free of dependencies on the rest of the platform.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .models import BUILTIN_REF_KINDS, RefType

URI_KINDS: frozenset[str] = frozenset(RefType(of=k).uri_kind for k in BUILTIN_REF_KINDS)
"""The path segments that begin a platform asset's tag URI for the kinds a
charter may name: ``document``, ``blob``, ``transaction``, ``protocol``,
``entity``.  A vocabulary of URIs, not of types: ``Ref<Document>`` is the
type, ``document/<id>`` the path.  A ``Ref<K>`` slot's schema requires a
tag URI to carry ``K``'s segment (:func:`tag_uri_pattern`).  A resolver may
know further segments (the control plane's ``resource``) that no charter
names."""

HASH_PATTERN = "^sha256:[0-9a-f]{64}$"
"""The pattern of a reference's ``hash``, as the JSON Schema view spells it."""

HTTP_URI_PATTERN = r"^[Hh][Tt][Tt][Pp][Ss]?://\S+$"
"""The pattern of a reference's ``uri`` under the web schemes, which carry
no kind: ``https://`` or ``http://`` (a scheme is case-insensitive, RFC
3986 section 3.1) and no whitespace.  Schemes are enumerated, so a
reference under any other scheme is refused."""


def tag_uri_pattern(uri_kind: str) -> str:
    """The pattern of a ``tag:`` reference's ``uri`` whose path begins with
    *uri_kind* (``blob``, ``document``, ``entity``, ...).

    The grammar is :func:`parse_tag_uri`'s, written for every regular
    expression dialect a validator or a constrained decoder speaks (no
    lookaround, no inline flags): ``tag:``, an authority without ``,``,
    ``:`` or whitespace, a date ``YYYY``, ``YYYY-MM`` or ``YYYY-MM-DD``,
    then ``<uri_kind>/`` and a non-empty id without whitespace.  The scheme
    is matched in any case, as :func:`parse_tag_uri` matches it, by
    character classes rather than an inline flag.
    """
    if not re.fullmatch(r"[a-z]+", uri_kind):
        raise ValueError(f"a tag URI kind is a lower-case word, not {uri_kind!r}")
    return rf"^[Tt][Aa][Gg]:[^,:\s]+,[0-9]{{4}}(-[0-9]{{2}}){{0,2}}:{uri_kind}/\S+$"


_HASH_RE = re.compile(r"sha256:[0-9a-f]{64}")
_URI_RE = re.compile(r"(?P<scheme>[A-Za-z][A-Za-z0-9+.\-]*):\S+")
# RFC 4151: tag:authority,date:specific with date YYYY[-MM[-DD]].
_TAG_RE = re.compile(r"(?i:tag):(?P<authority>[^,:\s]+),(?P<date>[0-9]{4}(?:-[0-9]{2}(?:-[0-9]{2})?)?):(?P<specific>\S+)")

_MEMBERS = frozenset({"uri", "hash"})


@dataclass(frozen=True)
class TagURIParts:
    """The parts of an RFC 4151 tag URI: ``tag:authority,date:specific``."""

    authority: str
    date: str
    specific: str

    @property
    def kind(self) -> str:
        """The first path segment of ``specific``: the asset's URI kind."""
        return self.specific.split("/", 1)[0]


def parse_tag_uri(uri: str) -> TagURIParts:
    """Split a tag URI into its parts.  Raises ``ValueError`` if *uri* is
    not one."""
    m = _TAG_RE.fullmatch(uri)
    if m is None:
        raise ValueError(f"not a tag URI: {uri!r}")
    return TagURIParts(authority=m["authority"], date=m["date"], specific=m["specific"])


def ref_problem(value: Any, *, require_hash: bool = True) -> str | None:
    """Why *value* is not a reference, or ``None`` if it is.

    A resolver's reading of a value it is asked to look up; acceptance of a
    message is the message schema's (:func:`spall.schema.validate_out_values`).
    The kind plays no part here and any scheme is read.  ``require_hash=False`` relaxes
    the tag rule's hash requirement, for a resolver that is asked to look a
    tag URI up by name alone; a hash that is present must still be well
    formed.
    """
    if not isinstance(value, dict):
        return f"a reference is an object {{uri, hash?}}, not {type(value).__name__}"
    extra = set(value) - _MEMBERS
    if extra:
        return f"a reference carries only 'uri' and 'hash', not {sorted(map(str, extra))}"
    uri = value.get("uri")
    if not isinstance(uri, str):
        return "a reference needs 'uri', a string"
    m = _URI_RE.fullmatch(uri)
    if m is None:
        return f"'uri' {uri!r} is not a URI with a scheme"
    if "hash" in value:
        h = value["hash"]
        if not isinstance(h, str) or _HASH_RE.fullmatch(h) is None:
            return "'hash' must be 'sha256:' and 64 lowercase hex digits"
    if m["scheme"].lower() != "tag":
        return None
    try:
        parse_tag_uri(uri)
    except ValueError as err:
        return str(err)
    if require_hash and "hash" not in value:
        return f"a tag URI names a platform asset and needs its 'hash': {uri!r}"
    return None


__all__ = [
    "HASH_PATTERN",
    "HTTP_URI_PATTERN",
    "URI_KINDS",
    "TagURIParts",
    "parse_tag_uri",
    "ref_problem",
    "tag_uri_pattern",
]
