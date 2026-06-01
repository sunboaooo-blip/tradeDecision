---
name: tiger-local-decision-workflow
description: Generate local-first Tiger trading decision-support reports from completed research runs, smoothed research/option signals, simulated or read-only portfolio inputs, and risk limits. Never creates or executes real orders.
---

# Tiger Local Decision Workflow

## Role

Use this skill for `02_decision_workflow` and weekly summaries in the
`tiger-local` project. Convert completed ingestion outputs into auditable
decision-support reports. Do not trade, submit orders, cancel orders, or turn
research text into execution instructions.

## Inputs

- Latest or specified `SA_analyse/research_runs/*` directory.
- `research_report.md`, `sa_items.jsonl`, and `options_flow.jsonl`.
- Real read-only holdings/cash when available, otherwise explicit simulated
  holdings.
- Optional live price, IV, earnings, FX, bucket targets, and risk limits.

## Scoring Model

Daily action scoring uses a decayed multi-run window, not a single-day snapshot.
Default window is 5 research runs with time decay `lambda = 0.70`:

```text
latest = 1.0
previous = 0.70
two back = 0.49
three back = 0.343
four back = 0.2401
```

SA and options-flow records are weighted by this decay before summarization.
This prevents scores from collapsing to zero when a ticker has no fresh article
or option alert on the latest day.

New-position score is still a decision-support heuristic:

```text
new_position_score =
  0.58 * smoothed_sa_score
+ 0.30 * smoothed_options_flow_score
+ report_strategy_bonus
+ cash_bonus
- 0.20 * risk_score
```

Held-position stock action score uses smoothed SA/options scores plus portfolio
drift and risk adjustment.

## Options Normalization

Do not use one global premium denominator for all tickers. Normalize option
premium by ticker-level benchmark:

```text
normalized_options_premium = decayed_options_premium / ticker_option_premium_benchmark
options_risk = clamp(normalized_options_premium * 0.12, 0, risk_cap)
```

Current benchmark examples:

- MAG7: `5M`
- `MU`, `AMD`, `ORCL`, `AVGO`, `INTC`: `2M`
- `PBR`, `OXY`, `UNH`: `1M`
- smaller/high-beta names such as `POET`, `BLZE`, `UMAC`, `CIFR`, `VRRM`: `200k`
- unknown ticker default: `500k`

## SA Rating Divergence

Detect rating disagreement within the smoothing window. If the same ticker has
both positive ratings (`Buy` / `Strong Buy`) and negative ratings (`Sell` /
`Strong Sell`):

- set `has_rating_divergence = true`
- append warning: `High rating divergence detected between analysts.`
- apply a small SA score penalty
- reduce confidence
- show the warning in Markdown output

Do not treat averaged disagreement as equivalent to neutral/no signal.

## Outputs

Daily workflow writes:

```text
daily_action_score_report.md
daily_action_score_report.html
action_scores.jsonl
new_position_candidates.jsonl
simulated_holdings.csv
decision_inputs.json
```

Weekly workflow writes:

```text
weekly_trading_summary.md
weekly_trading_summary.html
weekly_summary.json
weekly_candidate_summary.jsonl
```

Reports must show:

- smoothing window and decay
- smoothed SA and options-flow evidence
- ticker-normalized option premium components
- rating divergence warnings when present
- stock action, covered call, cash-secured put, risk, and confidence scores

## Safety

- Reports are decision support only.
- No order drafts unless a separate draft workflow is explicitly requested.
- No market orders.
- No automatic execution.
- Any real trade requires separate manual review, risk check, and confirmation.
