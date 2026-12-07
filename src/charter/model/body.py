"""TypedDict definitions for the canonical JSON protocol body.

Describes the JSON structure produced by
:meth:`charter.model.protocol.Protocol.to_body` and validated by
:meth:`charter.model.protocol.Protocol.from_body`. Performs no runtime validation.

Fields marked ``NotRequired`` are omitted in canonical form when empty, false,
or undeclared (e.g., false parameter flags, empty ``kinds``/``roleTypes`` lists,
or unspecified decimal precision/scale).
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


# Functional TypedDict syntax is required because ``is`` and ``in`` are Python keywords.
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
