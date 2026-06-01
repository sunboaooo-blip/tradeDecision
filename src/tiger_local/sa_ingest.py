from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

from .research_signal import Evidence, ResearchSignal, make_signal_id, utc_now


DEFAULT_TICKERS = [
    "MSFT",
    "MU",
    "NVDA",
    "AVGO",
    "PLTR",
    "HPE",
    "RKLB",
    "PYPL",
    "FCX",
    "SCCO",
    "HBM",
    "TECK",
    "ERO",
    "TGB",
    "COPX",
    "NEXA",
    "WDC",
    "STX",
    "SNDK",
    "INTC",
    "TSM",
    "AMD",
    "ASML",
    "AMAT",
    "LRCX",
]

AMBIGUOUS_TICKERS = {
    "HBM": "ambiguous: may be high-bandwidth memory rather than Hudbay Minerals ticker",
}


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self._current_heading: str | None = None
        self.title_parts: list[str] = []
        self.heading_parts: list[str] = []
        self.text_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style"}:
            self._skip_depth += 1
        if tag in {"title", "h1", "h2", "h3"}:
            self._current_heading = tag

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"} and self._skip_depth:
            self._skip_depth -= 1
        if tag == self._current_heading:
            self._current_heading = None

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        text = " ".join(data.split())
        if not text:
            return
        self.text_parts.append(text)
        if self._current_heading == "title":
            self.title_parts.append(text)
        elif self._current_heading in {"h1", "h2", "h3"}:
            self.heading_parts.append(text)


def html_to_text(html: str) -> tuple[str, str, list[str]]:
    parser = _TextExtractor()
    parser.feed(html)
    title = " ".join(parser.title_parts).strip()
    text = " ".join(parser.text_parts).strip()
    headings = parser.heading_parts
    return title, text, headings


def count_ticker_mentions(text: str, ticker: str) -> int:
    return len(re.findall(rf"(?<![A-Z]){re.escape(ticker)}(?![A-Z])", text))


def extract_sa_signals(report_path: Path, tickers: list[str] | None = None) -> list[ResearchSignal]:
    tickers = tickers or DEFAULT_TICKERS
    html = report_path.read_text(encoding="utf-8")
    title, text, headings = html_to_text(html)
    signals: list[ResearchSignal] = []
    for ticker in tickers:
        mentions = count_ticker_mentions(text, ticker)
        if mentions <= 0:
            continue
        ticker_context = AMBIGUOUS_TICKERS.get(ticker, "symbol")
        confidence = min(0.85, 0.35 + mentions * 0.04)
        warning = None if ticker_context == "symbol" else ticker_context
        summary = f"{ticker} appeared {mentions} times in SA weekly report: {title or report_path.name}."
        signals.append(
            ResearchSignal(
                signal_id=make_signal_id("sa", report_path, ticker, mentions),
                created_at=utc_now(),
                source_type="sa_weekly_report",
                source_path=str(report_path),
                ticker=ticker,
                ticker_context=ticker_context,
                theme=", ".join(headings[:3]) if headings else None,
                direction="unknown",
                confidence=confidence,
                stale_risk="medium",
                horizon="weekly",
                summary=summary,
                evidence=[
                    Evidence(source=str(report_path), note=title or report_path.name),
                    Evidence(source=str(report_path), note=warning) if warning else Evidence(source=str(report_path)),
                ],
                raw_mentions=mentions,
                record_type="factual_record",
                is_trade_instruction=False,
            )
        )
    return signals

