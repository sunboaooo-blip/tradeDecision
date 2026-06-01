from tiger_local.research_signal import ResearchSignal, make_signal_id, utc_now
from tiger_local.score_engine import score_research_candidates


def test_score_research_candidates_keeps_review_boundary():
    signal = ResearchSignal(
        signal_id=make_signal_id("test", "MU"),
        created_at=utc_now(),
        source_type="sa_weekly_report",
        ticker="MU",
        confidence=0.7,
        summary="MU appeared in research.",
        raw_mentions=5,
    )
    candidate = score_research_candidates([signal])[0]
    assert candidate.ticker == "MU"
    assert candidate.is_order_draft is False
    assert candidate.requires_rule_engine_review is True
