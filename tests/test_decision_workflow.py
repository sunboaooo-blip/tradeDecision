from pathlib import Path

from tiger_local.decision_workflow import (
    build_action_scores,
    build_simulated_mag7_portfolio,
    find_latest_research_run,
    option_premium_risk,
    render_markdown,
    write_decision_outputs,
)


def test_simulated_mag7_portfolio_cash_is_30_percent():
    portfolio = build_simulated_mag7_portfolio()
    assert round(portfolio.stock_weight, 2) == 0.70
    assert round(portfolio.cash_weight, 2) == 0.30
    assert len(portfolio.holdings) == 7
    assert all(holding.shares == 100 for holding in portfolio.holdings)


def test_build_action_scores_keeps_manual_execution_boundary(tmp_path):
    run = tmp_path / "research_run"
    run.mkdir()
    (run / "research_report.md").write_text("NVDA is hot. TSLA call flow.", encoding="utf-8")
    (run / "sa_items.jsonl").write_text(
        '{"ticker":"NVDA","rating":"Strong Buy","title":"Nvidia bullish"}\n',
        encoding="utf-8",
    )
    (run / "options_flow.jsonl").write_text(
        '{"ticker":"TSLA","side":"Ask","contract_type":"call","premium_usd":6000000}\n',
        encoding="utf-8",
    )
    result = build_action_scores(research_run=run)
    markdown = render_markdown(result)
    assert "No automatic execution" in markdown
    assert len(result["records"]) == 7


def test_build_action_scores_includes_non_held_research_candidates(tmp_path):
    run = tmp_path / "research_run"
    run.mkdir()
    (run / "research_report.md").write_text(
        "\n".join(
            [
                "## Ticker Strategy Map",
                "MU:",
                "- Quant 4.99, rank 1.",
                "- Direct HBM bottleneck signal.",
                "LITE / POET / MXL / TTMI:",
                "- Optical and board/system bottleneck basket.",
                "## Next-Week Scenarios",
                "- Add LITE on pullbacks and hold cash.",
            ]
        ),
        encoding="utf-8",
    )
    (run / "sa_items.jsonl").write_text(
        '{"ticker":"MU","rating":"Strong Buy","quant_score":4.99,"title":"Micron bullish"}\n'
        '{"ticker":"LITE","rating":"Buy","quant_score":4.99,"title":"Optical bottleneck"}\n',
        encoding="utf-8",
    )
    (run / "options_flow.jsonl").write_text(
        '{"ticker":"ORCL","side":"Ask","contract_type":"call","premium_usd":642000}\n',
        encoding="utf-8",
    )

    result = build_action_scores(research_run=run)
    tickers = {record["ticker"] for record in result["new_position_candidates"]}
    markdown = render_markdown(result)

    assert {"MU", "LITE", "ORCL"}.issubset(tickers)
    assert "ADD" not in tickers
    assert "HOLD" not in tickers
    assert "CASH" not in tickers
    assert "## New Position Candidates" in markdown
    assert "new_position_score" in markdown


def test_write_decision_outputs(tmp_path):
    run = tmp_path / "research_run"
    run.mkdir()
    (run / "research_report.md").write_text("No direct signal.", encoding="utf-8")
    result = build_action_scores(research_run=run)
    outputs = write_decision_outputs(result, tmp_path / "outputs")
    assert Path(outputs["markdown"]).exists()
    assert Path(outputs["html"]).exists()
    assert Path(outputs["action_scores_jsonl"]).exists()
    assert Path(outputs["new_position_candidates_jsonl"]).exists()


def test_recent_research_runs_use_latest_first_for_smoothing(tmp_path):
    root = tmp_path / "runs"
    for name in ["260529-daily-report", "260530-daily-report", "260531-daily-report"]:
        (root / name).mkdir(parents=True)

    runs = find_latest_research_run(root, max_runs=2)

    assert [run.name for run in runs] == ["260531-daily-report", "260530-daily-report"]


def test_time_decay_keeps_prior_research_signal_alive(tmp_path):
    old_run = tmp_path / "260530-daily-report"
    latest_run = tmp_path / "260531-daily-report"
    old_run.mkdir()
    latest_run.mkdir()
    (old_run / "research_report.md").write_text("NVDA older positive signal.", encoding="utf-8")
    (latest_run / "research_report.md").write_text("No direct latest NVDA article.", encoding="utf-8")
    (old_run / "sa_items.jsonl").write_text(
        '{"ticker":"NVDA","rating":"Strong Buy","title":"Nvidia older bullish"}\n',
        encoding="utf-8",
    )

    result = build_action_scores(research_run=[latest_run, old_run], time_decay=0.7)
    nvda = next(record for record in result["records"] if record["ticker"] == "NVDA")
    markdown = render_markdown(result)

    assert nvda["components"]["sa_score"] > 0
    assert result["smoothing"]["window_size"] == 2
    assert "Signal Smoothing" in markdown


def test_rating_divergence_warning_lowers_confidence(tmp_path):
    run = tmp_path / "260531-daily-report"
    run.mkdir()
    (run / "research_report.md").write_text("AAPL conflict.", encoding="utf-8")
    (run / "sa_items.jsonl").write_text(
        '{"ticker":"AAPL","rating":"Strong Buy","title":"Apple bullish"}\n'
        '{"ticker":"AAPL","rating":"Sell","title":"Apple bearish"}\n',
        encoding="utf-8",
    )

    result = build_action_scores(research_run=run)
    aapl = next(record for record in result["records"] if record["ticker"] == "AAPL")
    markdown = render_markdown(result)

    assert aapl["components"]["has_rating_divergence"] is True
    assert "High rating divergence detected between analysts." in aapl["warnings"]
    assert "High rating divergence detected between analysts." in markdown


def test_option_premium_risk_is_ticker_normalized():
    same_premium = 1_000_000.0

    assert option_premium_risk("POET", same_premium, risk_cap=0.25) > option_premium_risk(
        "NVDA", same_premium, risk_cap=0.25
    )
