from __future__ import annotations

import csv
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .audit_logger import sha256_file


def utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def write_json(path: Path, payload: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2, default=str)
    return path


def _position_symbol(position: dict[str, Any]) -> str:
    contract = position.get("contract") or {}
    if isinstance(contract, dict):
        return str(contract.get("symbol") or contract.get("identifier") or "")
    return ""


def write_positions_csv(path: Path, positions: list[dict[str, Any]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "symbol",
        "sec_type",
        "currency",
        "position_qty",
        "quantity",
        "average_cost",
        "market_price",
        "market_value",
        "unrealized_pnl",
        "realized_pnl",
    ]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for p in positions:
            contract = p.get("contract") or {}
            if not isinstance(contract, dict):
                contract = {}
            writer.writerow(
                {
                    "symbol": _position_symbol(p),
                    "sec_type": contract.get("sec_type", ""),
                    "currency": contract.get("currency", ""),
                    "position_qty": p.get("position_qty", ""),
                    "quantity": p.get("quantity", ""),
                    "average_cost": p.get("average_cost", ""),
                    "market_price": p.get("market_price", ""),
                    "market_value": p.get("market_value", ""),
                    "unrealized_pnl": p.get("unrealized_pnl", ""),
                    "realized_pnl": p.get("realized_pnl", ""),
                }
            )
    return path


def copy_to_nas(local_file: Path, nas_dir: Path | None) -> Path | None:
    if not nas_dir:
        return None
    nas_dir.mkdir(parents=True, exist_ok=True)
    dest = nas_dir / local_file.name
    shutil.copy2(local_file, dest)
    return dest


def build_snapshot(accounts: list[dict], assets: list[dict], positions: list[dict]) -> dict[str, Any]:
    return {
        "schema_version": "tiger-local.snapshot.v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "broker": "Tiger Brokers",
        "mode": "read_only",
        "accounts": accounts,
        "assets": assets,
        "positions": positions,
    }


def write_snapshot_bundle(
    *,
    local_dir: Path,
    nas_snapshot_dir: Path | None,
    accounts: list[dict],
    assets: list[dict],
    positions: list[dict],
) -> dict[str, Any]:
    stamp = utc_stamp()
    snapshot = build_snapshot(accounts, assets, positions)
    json_path = write_json(local_dir / f"portfolio_snapshot_{stamp}.json", snapshot)
    csv_path = write_positions_csv(local_dir / f"positions_{stamp}.csv", positions)
    nas_json = copy_to_nas(json_path, nas_snapshot_dir)
    nas_csv = copy_to_nas(csv_path, nas_snapshot_dir)
    return {
        "json_path": str(json_path),
        "json_sha256": sha256_file(json_path),
        "csv_path": str(csv_path),
        "csv_sha256": sha256_file(csv_path),
        "nas_json_path": str(nas_json) if nas_json else None,
        "nas_csv_path": str(nas_csv) if nas_csv else None,
        "positions_count": len(positions),
        "accounts_count": len(accounts),
    }
