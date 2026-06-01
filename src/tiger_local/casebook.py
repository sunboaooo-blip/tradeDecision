from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .research_signal import utc_now


def append_case_event(path: Path, *, event_type: str, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    event = {
        "timestamp": utc_now(),
        "event_type": event_type,
        "payload": payload,
    }
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")
    return path

