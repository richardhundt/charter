"""The shape of a body, as typed dictionaries.

A body is the canonical form of a protocol as a JSON value: what
:meth:`flint.model.protocol.Protocol.to_body` writes and
:meth:`~flint.model.protocol.Protocol.from_body` reads.  The dictionaries
here describe that value for a reader and for a type checker.  They check
nothing: ``from_body`` checks a value that it is handed.

A member marked ``NotRequired`` is left out when it has nothing to say: a
mark of a parameter that is false, a list that is empty, digits that a type
does not declare.
"""

from __future__ import annotations

from typing import Literal, NotRequired, TypedDict


class ScalarBody(TypedDict):
    type: Literal["scalar"]
    name: str
    precision: NotRequired[int]
    scale: NotRequired[int]


class OptionalBody(TypedDict):
    type: Literal["optional"]
    inner: TypeBody


class ListBody(TypedDict):
    type: Literal["list"]
    item: TypeBody


class FieldBody(TypedDict):
    name: str
    type: TypeBody


class StructBody(TypedDict):
    type: Literal["struct"]
    fields: list[FieldBody]


class RefBody(TypedDict):
    type: Literal["ref"]
    of: str


class EnumBody(TypedDict):
    type: Literal["enum"]
    values: list[str]


TypeBody = ScalarBody | OptionalBody | ListBody | StructBody | RefBody | EnumBody


class RoleBody(TypedDict):
    name: str
    type: str


class RoleTypeBody(TypedDict):
    name: str
    extends: str


# ``is`` and ``in`` are words of Python, so these two are written in the
# other form of a typed dictionary.
ParameterBody = TypedDict("ParameterBody", {
    "name": str,
    "is": Literal["in", "out"],
    "key": bool,
    "type": TypeBody,
    "role": NotRequired[str],
    "private": NotRequired[bool],
    "nilable": NotRequired[bool],
    "personal": NotRequired[bool],
})

MessageBody = TypedDict("MessageBody", {
    "name": str,
    "sender": str,
    "receiver": str,
    "in": list[str],
    "out": list[str],
    "nil": list[str],
})


class ProtocolBody(TypedDict):
    form: str
    name: str
    roles: list[RoleBody]
    parameters: list[ParameterBody]
    messages: list[MessageBody]
    roleTypes: NotRequired[list[RoleTypeBody]]
    kinds: NotRequired[list[str]]


__all__ = [
    "EnumBody", "FieldBody", "ListBody", "MessageBody", "OptionalBody", "ParameterBody", "ProtocolBody", "RefBody",
    "RoleBody", "RoleTypeBody", "ScalarBody", "StructBody", "TypeBody",
]
