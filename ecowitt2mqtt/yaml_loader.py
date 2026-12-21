"""Load configuration YAML with YAML 1.2 scalar semantics."""

from __future__ import annotations

import re
from collections.abc import Hashable
from typing import Any

import yaml
from yaml.constructor import ConstructorError
from yaml.nodes import MappingNode, ScalarNode


class ConfigLoader(yaml.SafeLoader):  # pylint: disable=too-many-ancestors
    """Preserve configuration scalar and duplicate-key behavior."""

    def __init__(self, stream: Any) -> None:
        """Initialize the loader."""
        super().__init__(stream)
        self._validated_mapping_node_ids: set[int] = set()

    yaml_implicit_resolvers = {  # noqa: RUF012
        first: [
            (tag, pattern)
            for tag, pattern in resolvers
            if tag
            not in {
                "tag:yaml.org,2002:bool",
                "tag:yaml.org,2002:int",
                "tag:yaml.org,2002:float",
            }
        ]
        for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
    }

    def flatten_mapping(self, node: MappingNode) -> None:
        """Validate original mapping keys before flattening merge sources."""
        node_id = id(node)
        if node_id not in self._validated_mapping_node_ids:
            self._validated_mapping_node_ids.add(node_id)
            self._validate_mapping_keys(node)
        super().flatten_mapping(node)

    def _validate_mapping_keys(self, node: MappingNode) -> None:
        """Reject duplicate explicit keys while allowing merge overrides."""
        keys: set[Hashable] = set()
        has_merge = False
        for key_node, _ in node.value:
            if key_node.tag == "tag:yaml.org,2002:merge":
                if has_merge:
                    raise ConstructorError(
                        "while constructing a mapping",
                        node.start_mark,
                        "found duplicate merge key",
                        key_node.start_mark,
                    )
                has_merge = True
                continue
            if key_node.tag == "tag:yaml.org,2002:value":
                key_node.tag = "tag:yaml.org,2002:str"
            key = self.construct_object(key_node)
            if not isinstance(key, Hashable):
                raise ConstructorError(
                    "while constructing a mapping",
                    node.start_mark,
                    "found unhashable key",
                    key_node.start_mark,
                )
            if key in keys:
                raise ConstructorError(
                    "while constructing a mapping",
                    node.start_mark,
                    f"found duplicate key {key!r}",
                    key_node.start_mark,
                )
            keys.add(key)

    def construct_yaml_int(self, node: ScalarNode) -> int:
        """Interpret leading-zero decimals and explicit octal numbers as YAML 1.2."""
        value = self.construct_scalar(node).replace("_", "")
        unsigned = value.lstrip("+-")
        base = 0 if unsigned.startswith(("0b", "0o", "0x")) else 10
        return int(value, base)


ConfigLoader.add_implicit_resolver(
    "tag:yaml.org,2002:bool",
    re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"),
    list("tTfF"),
)
ConfigLoader.add_implicit_resolver(
    "tag:yaml.org,2002:int",
    re.compile(r"^[-+]?(?:0b[01_]+|0o[0-7_]+|0x[0-9a-fA-F_]+|[0-9][0-9_]*)$"),
    list("-+0123456789"),
)
ConfigLoader.add_implicit_resolver(
    "tag:yaml.org,2002:float",
    re.compile(
        r"^(?:[-+]?[0-9][0-9_]*\.[0-9_]*(?:[eE][-+]?[0-9]+)?"
        r"|[-+]?[0-9][0-9_]*[eE][-+]?[0-9]+"
        r"|[-+]?\.[0-9_]+(?:[eE][-+]?[0-9]+)?"
        r"|[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN))$"
    ),
    list("-+0123456789."),
)
ConfigLoader.add_constructor("tag:yaml.org,2002:int", ConfigLoader.construct_yaml_int)
