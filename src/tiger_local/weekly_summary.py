from __future__ import annotations

import argparse
import html
import json
import re
import shutil
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from typing import Any


DEFAULT_RESEARCH_ROOT = Path(r"C:\agent_workspace\Codex\development_env\SA_analyse\research_runs")
DEFAULT_DECISION_ROOT = Path("outputs/decision_runs")
DEFAULT_OUTPUT_ROOT = Path("outputs/weekly_reports")

WATCHLIST_THRESHOLD = 0.18
STARTER_THRESHOLD = 0.32


@dataclass(frozen=True)
class DailyDecision:
    date_label: str
    research_run: Path
    decision_run: Path | None
    source_counts: dict[str, Any]
    candidates: list[dict[str, Any]]
    existing_records: list[dict[str, Any]]


def utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                records.append(json.loads(line))
    return records


def run_date(path: Path) -> str:
    match = re.match(r"(?P<date>\d{6})", path.name)
    if not match:
        return path.name
    raw = match.group("date")
    return f"20{raw[:2]}-{raw[2:4]}-{raw[4:6]}"


def find_week_research_runs(research_root: Path, max_runs: int = 7) -> list[Path]:
    runs = [path for path in research_root.iterdir() if path.is_dir() and re.match(r"\d{6}", path.name)]
    if not runs:
        raise RuntimeError(f"No dated research run directories found under {research_root}")
    return sorted(runs, key=run_date)[-max_runs:]


def find_latest_decision_run(decision_root: Path, research_run: Path) -> Path | None:
    matches = [
        path
        for path in decision_root.iterdir()
        if path.is_dir()
        and path.name != "latest"
        and path.name.startswith(f"{research_run.name}_")
        and (path / "decision_inputs.json").exists()
    ]
    if not matches:
        return None
    return sorted(matches, key=lambda path: path.stat().st_mtime, reverse=True)[0]


def load_daily_decisions(research_runs: list[Path], decision_root: Path) -> list[DailyDecision]:
    decisions: list[DailyDecision] = []
    for research_run in research_runs:
        decision_run = find_latest_decision_run(decision_root, research_run)
        inputs = load_json(decision_run / "decision_inputs.json") if decision_run else {}
        candidates = load_jsonl(decision_run / "new_position_candidates.jsonl") if decision_run else []
        existing = load_jsonl(decision_run / "action_scores.jsonl") if decision_run else []
        decisions.append(
            DailyDecision(
                date_label=run_date(research_run),
                research_run=research_run,
                decision_run=decision_run,
                source_counts=inputs.get("source_counts", {}),
                candidates=candidates,
                existing_records=existing,
            )
        )
    return decisions


def score_value(record: dict[str, Any], key: str) -> float:
    return float(record.get("scores", {}).get(key, 0.0) or 0.0)


def component_value(record: dict[str, Any], key: str) -> float:
    return float(record.get("components", {}).get(key, 0.0) or 0.0)


def summarize_candidates(decisions: list[DailyDecision]) -> list[dict[str, Any]]:
    grouped: dict[str, list[tuple[DailyDecision, dict[str, Any]]]] = defaultdict(list)
    for decision in decisions:
        for candidate in decision.candidates:
            grouped[str(candidate["ticker"])].append((decision, candidate))

    summaries: list[dict[str, Any]] = []
    for ticker, rows in grouped.items():
        scores = [score_value(record, "new_position_score") for _, record in rows]
        csp_scores = [score_value(record, "cash_secured_put_score") for _, record in rows]
        risks = [score_value(record, "risk_score") for _, record in rows]
        confidences = [score_value(record, "confidence") for _, record in rows]
        option_days = sum(1 for _, record in rows if component_value(record, "options_alert_count") > 0)
        positive_days = sum(1 for score in scores if score >= WATCHLIST_THRESHOLD)
        starter_days = sum(1 for score in scores if score >= STARTER_THRESHOLD)
        latest_decision, latest_record = sorted(rows, key=lambda item: item[0].date_label)[-1]
        latest_score = score_value(latest_record, "new_position_score")
        max_score = max(scores)
        summaries.append(
            {
                "ticker": ticker,
                "appearances": len(rows),
                "positive_days": positive_days,
                "starter_days": starter_days,
                "avg_score": round(mean(scores), 4),
                "max_score": round(max_score, 4),
                "latest_score": round(latest_score, 4),
                "avg_csp": round(mean(csp_scores), 4),
                "max_csp": round(max(csp_scores), 4),
                "avg_risk": round(mean(risks), 4),
                "avg_confidence": round(mean(confidences), 4),
                "option_signal_days": option_days,
                "latest_date": latest_decision.date_label,
                "latest_recommendation": latest_record.get("recommendation", ""),
                "weekly_read": make_candidate_weekly_read(
                    appearances=len(rows),
                    positive_days=positive_days,
                    starter_days=starter_days,
                    max_score=max_score,
                    latest_score=latest_score,
                    avg_risk=mean(risks),
                    option_days=option_days,
                    max_csp=max(csp_scores),
                ),
            }
        )
    return sorted(
        summaries,
        key=lambda row: (
            row["starter_days"],
            row["positive_days"],
            row["max_score"],
            row["latest_score"],
            row["appearances"],
        ),
        reverse=True,
    )


def make_candidate_weekly_read(
    *,
    appearances: int,
    positive_days: int,
    starter_days: int,
    max_score: float,
    latest_score: float,
    avg_risk: float,
    option_days: int,
    max_csp: float,
) -> str:
    if max_csp >= 0.42 and avg_risk < 0.60:
        read = "cash-secured put review candidate after live option-chain and assignment checks"
    elif starter_days >= 1 and latest_score >= STARTER_THRESHOLD and avg_risk < 0.60:
        read = "starter candidate only after live price/IV/earnings check"
    elif positive_days >= 3 and latest_score >= WATCHLIST_THRESHOLD:
        read = "recurring watchlist; wait for pullback or stronger confirmation"
    elif max_score >= STARTER_THRESHOLD and latest_score < WATCHLIST_THRESHOLD:
        read = "signal faded; keep on watchlist, no chase"
    elif option_days > 0 and max_score < WATCHLIST_THRESHOLD:
        read = "options-flow mention only; insufficient weekly confirmation"
    else:
        read = "low conviction; no new position from weekly evidence"
    if avg_risk >= 0.55:
        read += "; elevated risk"
    if appearances >= 4:
        read += "; repeated across week"
    return read


def summarize_existing_positions(decisions: list[DailyDecision]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for decision in decisions:
        for record in decision.existing_records:
            grouped[str(record["ticker"])].append(record)

    summaries: list[dict[str, Any]] = []
    for ticker, records in grouped.items():
        stock_scores = [score_value(record, "stock_action_score") for record in records]
        cc_scores = [score_value(record, "covered_call_score") for record in records]
        csp_scores = [score_value(record, "cash_secured_put_score") for record in records]
        risk_scores = [score_value(record, "risk_score") for record in records]
        options_days = sum(1 for record in records if component_value(record, "options_alert_count") > 0)
        latest = records[-1]
        summaries.append(
            {
                "ticker": ticker,
                "avg_stock_action": round(mean(stock_scores), 4),
                "latest_stock_action": round(score_value(latest, "stock_action_score"), 4),
                "avg_covered_call": round(mean(cc_scores), 4),
                "max_covered_call": round(max(cc_scores), 4),
                "avg_csp": round(mean(csp_scores), 4),
                "max_csp": round(max(csp_scores), 4),
                "max_risk": round(max(risk_scores), 4),
                "options_signal_days": options_days,
                "weekly_read": make_existing_weekly_read(
                    avg_stock_action=mean(stock_scores),
                    max_covered_call=max(cc_scores),
                    max_csp=max(csp_scores),
                    max_risk=max(risk_scores),
                    options_days=options_days,
                ),
                "latest_recommendation": latest.get("recommendation", ""),
            }
        )
    return sorted(summaries, key=lambda row: row["max_covered_call"], reverse=True)


def make_existing_weekly_read(
    *,
    avg_stock_action: float,
    max_covered_call: float,
    max_csp: float,
    max_risk: float,
    options_days: int,
) -> str:
    if max_covered_call >= 0.55:
        read = "covered-call candidate if willing to cap upside"
    elif max_csp >= 0.45 and max_risk < 0.60:
        read = "cash-secured put candidate only at pre-defined strike, premium, and assignment size"
    elif avg_stock_action >= 0.18 and max_risk < 0.55:
        read = "constructive hold; staged add only after live checks"
    elif avg_stock_action <= -0.15:
        read = "avoid adding; manage exposure"
    else:
        read = "hold"
    if options_days > 0:
        read += "; options-flow touched this week"
    return read


def day_by_day_rows(decisions: list[DailyDecision]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for decision in decisions:
        top_candidates = [
            f"{record['ticker']} {score_value(record, 'new_position_score'):+.2f}"
            for record in decision.candidates[:5]
        ]
        existing = sorted(
            decision.existing_records,
            key=lambda record: score_value(record, "covered_call_score"),
            reverse=True,
        )
        strongest_existing = ""
        if existing:
            first = existing[0]
            strongest_existing = (
                f"{first['ticker']} CC {score_value(first, 'covered_call_score'):.2f}"
            )
        rows.append(
            {
                "date": decision.date_label,
                "research_run": decision.research_run.name,
                "sa_items": decision.source_counts.get("sa_items", 0),
                "options_flow": decision.source_counts.get("options_flow", 0),
                "top_candidates": ", ".join(top_candidates),
                "strongest_existing": strongest_existing,
            }
        )
    return rows


def build_weekly_summary(research_root: Path, decision_root: Path, max_runs: int = 7) -> dict[str, Any]:
    research_runs = find_week_research_runs(research_root, max_runs=max_runs)
    decisions = load_daily_decisions(research_runs, decision_root)
    candidate_summary = summarize_candidates(decisions)
    existing_summary = summarize_existing_positions(decisions)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "period": {
            "start": decisions[0].date_label,
            "end": decisions[-1].date_label,
            "research_runs": [str(decision.research_run) for decision in decisions],
        },
        "source_totals": {
            "sa_items": sum(int(decision.source_counts.get("sa_items", 0)) for decision in decisions),
            "options_flow": sum(
                int(decision.source_counts.get("options_flow", 0)) for decision in decisions
            ),
            "daily_runs": len(decisions),
        },
        "candidate_summary": candidate_summary,
        "existing_summary": existing_summary,
        "day_by_day": day_by_day_rows(decisions),
        "missing_decision_runs": [
            str(decision.research_run) for decision in decisions if decision.decision_run is None
        ],
    }


def render_markdown(summary: dict[str, Any]) -> str:
    period = summary["period"]
    totals = summary["source_totals"]
    candidates = summary["candidate_summary"]
    existing = summary["existing_summary"]
    day_rows = summary["day_by_day"]
    top_candidates = candidates[:15]
    strongest = candidates[0] if candidates else None
    lines = [
        "# Weekly Trading Research Summary",
        "",
        f"Generated: {summary['generated_at']}",
        f"Period: {period['start']} to {period['end']}",
        "",
        "## Boundary",
        "",
        "- This report is decision support only.",
        "- It does not create order drafts.",
        "- It does not execute trades.",
        "- Live price, IV, earnings date, liquidity, and sizing checks remain required.",
        "",
        "## Input Coverage",
        "",
        f"- Daily research runs: {totals['daily_runs']}",
        f"- SA items: {totals['sa_items']}",
        f"- Options-flow alerts: {totals['options_flow']}",
        "",
        "## Executive Summary",
        "",
    ]
    if strongest:
        lines += [
            f"- Strongest repeated new-position signal: {strongest['ticker']} "
            f"(max {strongest['max_score']:+.2f}, latest {strongest['latest_score']:+.2f}).",
        ]
    lines += [
        "- New-position evidence is watchlist-grade unless the ticker table explicitly says starter.",
        "- Energy/value names and AI infrastructure names were the main recurring groups.",
        "- Options-flow alerts are treated as stale/high-stale-risk and need live-chain confirmation.",
        "- Existing MAG7 actions remain portfolio/risk management first; no automatic execution.",
        "",
        "## New-Position Scoreboard",
        "",
        "| Ticker | Days | Watch Days | Starter Days | Max | Avg | Latest | Avg Risk | "
        "Max CSP | Options Days | Weekly Read |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for row in top_candidates:
        lines.append(
            f"| {row['ticker']} | {row['appearances']} | {row['positive_days']} | "
            f"{row['starter_days']} | {row['max_score']:+.2f} | {row['avg_score']:+.2f} | "
            f"{row['latest_score']:+.2f} | {row['avg_risk']:.2f} | "
            f"{row['max_csp']:.2f} | {row['option_signal_days']} | {row['weekly_read']} |"
        )

    lines += [
        "",
        "## Existing Position Playbook",
        "",
        "| Ticker | Avg Stock | Latest Stock | Max CC | Max CSP | Avg CSP | Max Risk | "
        "Options Days | Weekly Read |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for row in existing:
        lines.append(
            f"| {row['ticker']} | {row['avg_stock_action']:+.2f} | "
            f"{row['latest_stock_action']:+.2f} | {row['max_covered_call']:.2f} | "
            f"{row['max_csp']:.2f} | {row['avg_csp']:.2f} | {row['max_risk']:.2f} | "
            f"{row['options_signal_days']} | {row['weekly_read']} |"
        )

    lines += [
        "",
        "## Day-By-Day Trace",
        "",
        "| Date | Research Run | SA | Options | Top New Candidates | Strongest Existing Action |",
        "|---|---|---:|---:|---|---|",
    ]
    for row in day_rows:
        lines.append(
            f"| {row['date']} | {row['research_run']} | {row['sa_items']} | "
            f"{row['options_flow']} | {row['top_candidates']} | {row['strongest_existing']} |"
        )

    lines += [
        "",
        "## New Week Checklist",
        "",
        "- Re-check live prices and earnings dates before acting on any candidate.",
        "- Treat repeated watchlist names as candidates for manual review, not trade instructions.",
        "- For covered calls, confirm willingness to cap upside and check live IV/skew/liquidity.",
        "- For cash-secured puts, pre-define acceptable assignment price, max notional, and cash reserve.",
        "- Do not convert this report into order drafts without a separate risk-check step.",
        "- No automatic execution.",
    ]
    if summary["missing_decision_runs"]:
        lines += ["", "## Missing Decision Runs", ""]
        lines.extend(f"- {path}" for path in summary["missing_decision_runs"])
    return "\n".join(lines)


def render_html(markdown_text: str, summary: dict[str, Any]) -> str:
    candidate_rows = []
    for row in summary["candidate_summary"][:20]:
        candidate_rows.append(
            "<tr>"
            f"<td>{html.escape(row['ticker'])}</td>"
            f"<td>{row['appearances']}</td>"
            f"<td>{row['max_score']:+.2f}</td>"
            f"<td>{row['latest_score']:+.2f}</td>"
            f"<td>{row['avg_risk']:.2f}</td>"
            f"<td>{row['max_csp']:.2f}</td>"
            f"<td>{html.escape(row['weekly_read'])}</td>"
            "</tr>"
        )
    existing_rows = []
    for row in summary["existing_summary"]:
        existing_rows.append(
            "<tr>"
            f"<td>{html.escape(row['ticker'])}</td>"
            f"<td>{row['avg_stock_action']:+.2f}</td>"
            f"<td>{row['max_covered_call']:.2f}</td>"
            f"<td>{row['max_csp']:.2f}</td>"
            f"<td>{row['max_risk']:.2f}</td>"
            f"<td>{html.escape(row['weekly_read'])}</td>"
            "</tr>"
        )
    body = html.escape(markdown_text)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Weekly Trading Research Summary</title>
  <style>
    body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif; color: #1f2937; background: #f6f8fb; }}
    header {{ padding: 24px 32px; background: #172033; color: #fff; }}
    main {{ max-width: 1220px; margin: 0 auto; padding: 24px; }}
    table {{ width: 100%; border-collapse: collapse; background: #fff; border: 1px solid #d7dee8; margin-bottom: 24px; }}
    th, td {{ padding: 10px 12px; border-bottom: 1px solid #e3e8ef; text-align: left; vertical-align: top; }}
    th {{ background: #edf2f7; }}
    pre {{ white-space: pre-wrap; background: #fff; border: 1px solid #d7dee8; padding: 18px; line-height: 1.55; }}
  </style>
</head>
<body>
  <header>
    <h1>Weekly Trading Research Summary</h1>
    <p>Decision support only. No order drafts. No automatic execution.</p>
  </header>
  <main>
    <h2>New-Position Summary</h2>
    <table>
      <thead><tr><th>Ticker</th><th>Days</th><th>Max</th><th>Latest</th><th>Risk</th><th>Max CSP</th><th>Weekly Read</th></tr></thead>
      <tbody>{''.join(candidate_rows)}</tbody>
    </table>
    <h2>Existing Position Summary</h2>
    <table>
      <thead><tr><th>Ticker</th><th>Avg Stock</th><th>Max CC</th><th>Max CSP</th><th>Max Risk</th><th>Weekly Read</th></tr></thead>
      <tbody>{''.join(existing_rows)}</tbody>
    </table>
    <pre>{body}</pre>
  </main>
</body>
</html>
"""


def write_weekly_outputs(summary: dict[str, Any], output_root: Path) -> dict[str, str]:
    period = summary["period"]
    out_dir = output_root / f"{period['start']}_{period['end']}_{utc_stamp()}"
    out_dir.mkdir(parents=True, exist_ok=True)

    summary_json = out_dir / "weekly_summary.json"
    summary_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    candidates_jsonl = out_dir / "weekly_candidate_summary.jsonl"
    with candidates_jsonl.open("w", encoding="utf-8") as f:
        for row in summary["candidate_summary"]:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    markdown = render_markdown(summary)
    md_path = out_dir / "weekly_trading_summary.md"
    md_path.write_text(markdown, encoding="utf-8")
    html_path = out_dir / "weekly_trading_summary.html"
    html_path.write_text(render_html(markdown, summary), encoding="utf-8")

    latest_dir = output_root / "latest"
    latest_dir.mkdir(parents=True, exist_ok=True)
    for path in [summary_json, candidates_jsonl, md_path, html_path]:
        shutil.copy2(path, latest_dir / path.name)

    return {
        "output_dir": str(out_dir),
        "markdown": str(md_path),
        "html": str(html_path),
        "weekly_summary_json": str(summary_json),
        "weekly_candidate_summary_jsonl": str(candidates_jsonl),
        "latest_dir": str(latest_dir),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate weekly trading research summary.")
    parser.add_argument("--research-root", type=Path, default=DEFAULT_RESEARCH_ROOT)
    parser.add_argument("--decision-root", type=Path, default=DEFAULT_DECISION_ROOT)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument("--max-runs", type=int, default=7)
    args = parser.parse_args()

    summary = build_weekly_summary(args.research_root, args.decision_root, args.max_runs)
    outputs = write_weekly_outputs(summary, args.output_root)
    print(json.dumps(outputs, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
