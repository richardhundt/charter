"""YAML loading and parsing for BSPL protocol definitions."""

from __future__ import annotations

import json
from collections.abc import Hashable
from pathlib import Path
from typing import Any

import yaml
from pydantic import TypeAdapter, ValidationError

from .charter import load_charter_file
from .models import (
    Designation,
    MessageDefinition,
    MessageParameter,
    ParamType,
    ParameterDefinition,
    Protocol,
    RoleDefinition,
    RoleType,
)

_PARAM_TYPE: TypeAdapter[ParamType] = TypeAdapter(ParamType)


class _StrictLoader(yaml.SafeLoader):
    """``yaml.SafeLoader`` that refuses a mapping key written twice.

    PyYAML keeps the last value; a protocol that says two things is refused,
    with the words the Rust plane's reader (``serde_yaml_ng``) uses.  flint-wire
    imports nothing of flint-core, so this is its own; ``flint.core.yaml``'s
    ``FlintLoader`` refuses the same way.
    """

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        seen: set[Any] = set()
        for key_node, _ in node.value:
            if key_node.tag == "tag:yaml.org,2002:merge":
                continue
            key = self.construct_object(key_node, deep=True)
            if not isinstance(key, Hashable):
                continue  # refused by SafeLoader: "found unhashable key"
            if key in seen:
                raise yaml.constructor.ConstructorError(
                    None, None, f"duplicate entry with key {json.dumps(key, ensure_ascii=False, default=str)}", key_node.start_mark,
                )
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


def _load(text: str) -> Any:
    return yaml.load(text, Loader=_StrictLoader)


def load_protocol_file(path: str | Path) -> Protocol:
    """Load a BSPL protocol from a YAML file or a ``.charter`` source file."""
    path = Path(path)
    if path.suffix == ".charter":
        return load_charter_file(path)
    raw = _load(path.read_text())
    return _parse_protocol(raw)


def load_protocol_string(yaml_str: str) -> Protocol:
    """Load a BSPL protocol from a YAML string."""
    raw = _load(yaml_str)
    return _parse_protocol(raw)


def _parse_protocol(raw: dict[str, Any]) -> Protocol:
    """Parse a raw YAML dict into a Protocol model."""
    # Parse roles: dict of name -> {type: ...}
    roles: list[RoleDefinition] = []
    for name, defn in raw["roles"].items():
        roles.append(RoleDefinition(
            name=name,
            type=RoleType(defn["type"]),
        ))

    # Parse parameters: dict of name -> {is: ..., key: ..., type: ..., ...}
    parameters: list[ParameterDefinition] = []
    for name, defn in raw["parameters"].items():
        if "datatype" in defn:
            # As the Rust plane's loader: the parameter named, the reader's reason.
            try:
                _PARAM_TYPE.validate_python(defn["datatype"])
            except ValidationError as err:
                raise ValueError(f"parameter '{name}': invalid datatype: {err}") from err
        parameters.append(ParameterDefinition(
            name=name,
            **{k: v for k, v in defn.items()},
        ))

    # Parse messages: dict of name -> {sender, receiver, parameters: {name: designation}}
    messages: list[MessageDefinition] = []
    for msg_name, msg_defn in raw["messages"].items():
        msg_params: list[MessageParameter] = []
        for param_name, designation in msg_defn["parameters"].items():
            msg_params.append(MessageParameter(
                name=param_name,
                is_=Designation(designation), # type: ignore
            ))
        messages.append(MessageDefinition(
            name=msg_name,
            sender=msg_defn["sender"],
            receiver=msg_defn["receiver"],
            parameters=msg_params,
            instruction=msg_defn.get("instruction", ""),
        ))

    return Protocol(
        name=raw.get("name") or raw["protocol"],
        roles=roles,
        parameters=parameters,
        messages=messages,
        kinds=list(raw.get("kinds") or []),
    )
