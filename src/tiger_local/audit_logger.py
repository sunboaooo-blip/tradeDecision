from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class AuditEvent:
    timestamp: str
    actor: str
    action: str
    broker: str
    account: str | None
    input: Any
    output: Any
    risk_level: str
    status: str
    file_hash: str | None = None
    notes: str | None = None


class AuditLogger:
    def __init__(self, log_path: Path, nas_audit_dir: Path | None = None) -> None:
        self.log_path = log_path
        self.nas_audit_dir = nas_audit_dir
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        if self.nas_audit_dir:
            self.nas_audit_dir.mkdir(parents=True, exist_ok=True)

    def append(
        self,
        *,
        actor: str,
        action: str,
        input: Any,
        output: Any,
        broker: str = "tiger",
        account: str | None = None,
        risk_level: str = "low",
        status: str = "ok",
        file_hash: str | None = None,
        notes: str | None = None,
    ) -> AuditEvent:
        event = AuditEvent(
            timestamp=datetime.now(timezone.utc).isoformat(),
            actor=actor,
            action=action,
            broker=broker,
            account=account,
            input=input,
            output=output,
            risk_level=risk_level,
            status=status,
            file_hash=file_hash,
            notes=notes,
        )
        line = json.dumps(asdict(event), ensure_ascii=False, default=str)
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
        if self.nas_audit_dir:
            nas_log = self.nas_audit_dir / self.log_path.name
            with nas_log.open("a", encoding="utf-8") as f:
                f.write(line + "\n")
        return event


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
