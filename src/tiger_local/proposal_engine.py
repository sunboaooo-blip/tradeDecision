from __future__ import annotations

from typing import Any

from .research_signal import ResearchCandidate


def research_candidates_to_review_items(candidates: list[ResearchCandidate]) -> list[dict[str, Any]]:
    return [
        {
            "ticker": candidate.ticker,
            "score": candidate.score,
            "summary": candidate.summary,
            "warnings": candidate.warnings,
            "status": "research_review_only",
            "is_order_draft": False,
            "requires_rule_engine_review": True,
        }
        for candidate in candidates
    ]

