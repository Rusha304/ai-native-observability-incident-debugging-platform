"""JSON serialization helpers."""

import json
from typing import Any


def to_json(obj: Any) -> str:
    return json.dumps(obj, default=str)


def from_json(data: str) -> Any:
    return json.loads(data)
