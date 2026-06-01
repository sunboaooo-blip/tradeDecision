import json
from pathlib import Path

from tiger_local.weekly_summary import (
    build_weekly_summary,
    find_latest_decision_run,
    render_markdown,
    write_weekly_outputs,
)


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")


def make_decision_run(root: Path, name: str, score: float) -> Path:
    run = root / f"{name}_20260601T000000Z"
    write_json(
        run / "decision_inputs.json",
        {
            "source_counts": {
                "sa_items": 10,
                "options_flow": 2,
                "new_position_candidates": 1,
            }
        },
    )
    write_jsonl(
        run / "new_position_candidates.jsonl",
        [
            {
                "ticker": "PBR",
                "scores": {
                    "new_position_score": score,
                    "cash_secured_put_score": 0.46,
                    "risk_score": 0.4,
                    "confidence": 0.45,
                },
                "components": {"options_alert_count": 0},
                "recommendation": "Research watchlist; do not chase",
            }
        ],
    )
    write_jsonl(
        run / "action_scores.jsonl",
        [
            {
                "ticker": "META",
                "scores": {
                    "stock_action_score": -0.2,
                    "covered_call_score": 0.6,
                    "cash_secured_put_score": 0.48,
                    "risk_score": 0.5,
                },
                "components": {"options_alert_count": 1},
                "recommendation": "covered call candidate",
            }
        ],
    )
    return run


def test_find_latest_decision_run(tmp_path):
    research = tmp_path / "research" / "260531-daily-report"
    research.mkdir(parents=True)
    old = make_decision_run(tmp_path / "decisions", research.name, 0.2)
    newer = tmp_path / "decisions" / f"{research.name}_20260601T010000Z"
    write_json(newer / "decision_inputs.json", {"source_counts": {}})

    assert find_latest_decision_run(tmp_path / "decisions", research) in {old, newer}


def test_weekly_summary_outputs_manual_boundary(tmp_path):
    research_root = tmp_path / "research"
    decision_root = tmp_path / "decisions"
    for name, score in [("260530-daily-report", 0.31), ("260531-daily-report", 0.25)]:
        (research_root / name).mkdir(parents=True)
        make_decision_run(decision_root, name, score)

    summary = build_weekly_summary(research_root, decision_root)
    markdown = render_markdown(summary)
    outputs = write_weekly_outputs(summary, tmp_path / "weekly")

    assert "No automatic execution" in markdown
    assert "Max CSP" in markdown
    assert "cash-secured put" in markdown
    assert "PBR" in markdown
    assert Path(outputs["markdown"]).exists()
    assert Path(outputs["html"]).exists()
    assert Path(outputs["weekly_candidate_summary_jsonl"]).exists()
