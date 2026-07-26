"""Exact JSON leaf paths with type-preserving values."""

from __future__ import annotations

import re
from typing import Any


_SAFE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
MAX_DEPTH = 200
MAX_LEAVES = 100_000


def scalar_type(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    raise TypeError(f"unsupported scalar type: {type(value).__name__}")


def child(parent: str, key: str) -> str:
    if _SAFE.match(key):
        return f"{parent}.{key}"
    escaped = key.replace("\\", "\\\\").replace("'", "\\'")
    return f"{parent}['{escaped}']"


def flatten(value: Any, path: str = "$", *, _depth: int = 0) -> list[dict[str, Any]]:
    """Flatten a JSON-compatible value into exact path/value/type leaves.

    Empty arrays and objects are retained as typed leaves. Object order is sorted so
    repeated indexing produces deterministic output independent of source key order.
    """

    if _depth > MAX_DEPTH:
        raise ValueError(f"JSON nesting exceeds {MAX_DEPTH} levels")

    output: list[dict[str, Any]] = []
    if isinstance(value, dict):
        if not value:
            return [{"path": path, "value": {}, "value_type": "object"}]
        for key in sorted(value, key=str):
            output.extend(flatten(value[key], child(path, str(key)), _depth=_depth + 1))
    elif isinstance(value, list):
        if not value:
            return [{"path": path, "value": [], "value_type": "array"}]
        for index, item in enumerate(value):
            output.extend(flatten(item, f"{path}[{index}]", _depth=_depth + 1))
    else:
        output.append(
            {"path": path, "value": value, "value_type": scalar_type(value)}
        )

    if len(output) > MAX_LEAVES:
        raise ValueError(f"JSON document exceeds {MAX_LEAVES} indexed leaves")
    return output
