from __future__ import annotations

from pathlib import Path
from typing import Any


INVESTMENT_SUBDIRS = [
    "raw",
    "processed",
    "portfolio_snapshots",
    "order_drafts",
    "executed_orders",
    "audit_logs",
    "reports",
    "research_notes",
]


def investment_paths(root: Path) -> dict[str, Path]:
    return {name: root / name for name in INVESTMENT_SUBDIRS}


def create_investment_tree(root: Path) -> dict[str, Any]:
    root.mkdir(parents=True, exist_ok=True)
    result: dict[str, Any] = {"root": str(root), "directories": []}
    for name, path in investment_paths(root).items():
        existed = path.exists()
        path.mkdir(parents=True, exist_ok=True)
        result["directories"].append(
            {"name": name, "path": str(path), "status": "existing" if existed else "created"}
        )
    return result

