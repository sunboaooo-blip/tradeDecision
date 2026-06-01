from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


SignalSource = Literal["sa_weekly_report", "options_flow", "manual_note"]
SignalDirection = Literal["bullish", "bearish", "neutral", "mixed", "unknown"]
StaleRisk = Literal["low", "medium", "high"]
RecordType = Literal["factual_record", "analysis", "proposal"]


class Evidence(BaseModel):
    source: str
    quote: str | None = None
    note: str | None = None


class ResearchSignal(BaseModel):
    signal_id: str
    created_at: str
    source_type: SignalSource
    source_path: str | None = None
    source_url: str | None = None
    ticker: str
    ticker_context: str = "symbol"
    theme: str | None = None
    direction: SignalDirection = "unknown"
    confidence: float = Field(ge=0.0, le=1.0)
    stale_risk: StaleRisk = "medium"
    horizon: str | None = None
    summary: str
    evidence: list[Evidence] = Field(default_factory=list)
    raw_mentions: int = 0
    record_type: RecordType = "factual_record"
    is_trade_instruction: bool = False


class ResearchCandidate(BaseModel):
    ticker: str
    score: float
    confidence: float
    signal_count: int
    source_types: list[str]
    summary: str
    warnings: list[str] = Field(default_factory=list)
    is_order_draft: bool = False
    requires_rule_engine_review: bool = True


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def make_signal_id(*parts: object) -> str:
    digest = hashlib.sha256()
    for part in parts:
        digest.update(str(part).encode("utf-8"))
        digest.update(b"\0")
    return digest.hexdigest()[:24]


def write_signals_jsonl(path: Path, signals: list[ResearchSignal]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for signal in signals:
            f.write(json.dumps(signal.model_dump(mode="json"), ensure_ascii=False) + "\n")
    return path


def read_signals_jsonl(path: Path) -> list[ResearchSignal]:
    signals: list[ResearchSignal] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                signals.append(ResearchSignal.model_validate_json(line))
    return signals

