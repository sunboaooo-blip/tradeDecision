from __future__ import annotations

from pathlib import Path

from .research_signal import Evidence, ResearchSignal, make_signal_id, utc_now


def make_options_flow_source_note(source_url: str | None) -> dict[str, str | None | bool]:
    return {
        "source_type": "discord_options_flow",
        "source_url": source_url,
        "read_only": True,
        "requires_manual_export_or_authorized_browser_session": True,
    }


def ingest_options_flow_text(path: Path, source_url: str | None = None) -> list[ResearchSignal]:
    text = path.read_text(encoding="utf-8")
    signals: list[ResearchSignal] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line or "$" not in line:
            continue
        ticker = line.split("$", 1)[1].split()[0].upper().strip(".,:;()[]{}")
        if not ticker.isalpha() or len(ticker) > 6:
            continue
        signals.append(
            ResearchSignal(
                signal_id=make_signal_id("options_flow", path, line_no, ticker, line),
                created_at=utc_now(),
                source_type="options_flow",
                source_path=str(path),
                source_url=source_url,
                ticker=ticker,
                ticker_context="symbol_from_discord_text",
                direction="unknown",
                confidence=0.35,
                stale_risk="high",
                horizon="short_term",
                summary=f"{ticker} appeared in manually exported options-flow text.",
                evidence=[Evidence(source=str(path), quote=line[:240])],
                raw_mentions=1,
                record_type="factual_record",
                is_trade_instruction=False,
            )
        )
    return signals

