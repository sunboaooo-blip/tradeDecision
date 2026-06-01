from __future__ import annotations

from collections import defaultdict

from .research_signal import ResearchCandidate, ResearchSignal


def score_research_candidates(signals: list[ResearchSignal]) -> list[ResearchCandidate]:
    grouped: dict[str, list[ResearchSignal]] = defaultdict(list)
    for signal in signals:
        grouped[signal.ticker].append(signal)

    candidates: list[ResearchCandidate] = []
    for ticker, ticker_signals in grouped.items():
        confidence = sum(s.confidence for s in ticker_signals) / len(ticker_signals)
        mentions = sum(s.raw_mentions for s in ticker_signals)
        score = round(min(100.0, confidence * 60 + min(mentions, 20) * 2), 2)
        warnings = []
        if any(signal.ticker_context != "symbol" for signal in ticker_signals):
            warnings.append("Ticker context is ambiguous; require manual disambiguation.")
        if any(signal.stale_risk == "high" for signal in ticker_signals):
            warnings.append("At least one source has high stale risk.")
        candidates.append(
            ResearchCandidate(
                ticker=ticker,
                score=score,
                confidence=round(confidence, 3),
                signal_count=len(ticker_signals),
                source_types=sorted({s.source_type for s in ticker_signals}),
                summary=f"{ticker}: {len(ticker_signals)} research signal(s), {mentions} raw mention(s).",
                warnings=warnings,
                is_order_draft=False,
                requires_rule_engine_review=True,
            )
        )
    return sorted(candidates, key=lambda item: item.score, reverse=True)

