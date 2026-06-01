from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import is_dataclass, asdict
from typing import Any


def to_plain(obj: Any) -> Any:
    """Best-effort conversion of Tiger SDK objects into JSON-friendly values."""
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    if is_dataclass(obj):
        return to_plain(asdict(obj))
    if isinstance(obj, Mapping):
        return {str(k): to_plain(v) for k, v in obj.items()}
    if isinstance(obj, Sequence) and not isinstance(obj, (str, bytes, bytearray)):
        return [to_plain(x) for x in obj]
    if hasattr(obj, "__dict__"):
        return {k: to_plain(v) for k, v in vars(obj).items() if not k.startswith("_")}
    return str(obj)
