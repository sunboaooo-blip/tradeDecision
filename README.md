# tiger-local

Local-first Tiger Brokers assistant skeleton for Windows + WSL + NAS.

This project is **read-only by default**. It is designed to replace the earlier IBKR skeleton after NISA lock-in made IBKR unsuitable for the current route.

## Safety model

Current scope:

- connect to Tiger OpenAPI
- read managed accounts
- read account assets
- read stock positions
- write portfolio snapshots
- append audit logs

Explicitly not implemented:

- place order
- modify order
- cancel order
- market order
- option order automation
- margin expansion
- short selling
- natural language to execution

## Setup in WSL

```bash
cd ~/code
unzip tiger-local.zip -d .
cd tiger-local

python3 -m venv .venv
source .venv/bin/activate
pip install -e .

cp .env.example .env
```

## Tiger OpenAPI secrets

Recommended layout:

```text
D:\tiger-secrets\tigeropen\
  tiger_openapi_config.properties
  tiger_openapi_token.properties   # if required by your market/license
  tiger_private_key.pem            # optional if not using properties file
```

In WSL this becomes something like:

```text
/mnt/c/Users/boa/tiger-secrets/tigeropen
```

Edit `.env` accordingly.

## Commands

```bash
python scripts/connect_test.py
python scripts/read_accounts.py
python scripts/read_assets.py
python scripts/read_positions.py
python scripts/make_snapshot.py
python scripts/write_snapshot_to_nas.py
python scripts/init_nas_dirs.py
python scripts/extract_sa_signals.py
python scripts/score_research_candidates.py
python scripts/generate_action_score_report.py
python scripts/generate_weekly_summary_report.py
```

## Outputs

Local:

```text
data/local_cache/portfolio_snapshot_*.json
data/local_cache/positions_*.csv
logs/audit_log.jsonl
```

NAS, if configured:

```text
NAS/investment/portfolio_snapshots/
NAS/investment/audit_logs/
NAS/investment/processed/research_signals/
NAS/investment/processed/research_candidates/
```

## Development order

1. Verify OpenAPI developer registration and keys.
2. Confirm read-only connection.
3. Read managed accounts.
4. Read assets and positions.
5. Generate snapshot.
6. Extract research signals from SA / options-flow sources.
7. Score research candidates for review.
8. Add portfolio rule engine.
9. Add order draft engine.
10. Add risk checker.
11. Add confirmation gate.
12. Only after that, consider a disabled-by-default executor.

Research signals are evidence only. They are not order drafts and cannot bypass the
rule engine, risk checker, or confirmation gate.

## Decision workflow

`02_decision_workflow` reads a completed `SA_analyse/research_runs/*` folder and
generates decision-support outputs under `outputs/decision_runs/`:

```text
daily_action_score_report.md
daily_action_score_report.html
action_scores.jsonl
new_position_candidates.jsonl
simulated_holdings.csv
decision_inputs.json
```

Current simulation: MAG7, 100 shares each, stock bucket 70%, cash 30%.
The report includes both existing-position actions and non-held new-position
candidates extracted from the research run. It is not an order draft and never
executes trades.

## Weekly summary workflow

`weekly_summary` aggregates the latest dated research runs and their matching
daily decision outputs into:

```text
outputs/weekly_reports/latest/weekly_trading_summary.md
outputs/weekly_reports/latest/weekly_trading_summary.html
outputs/weekly_reports/latest/weekly_summary.json
outputs/weekly_reports/latest/weekly_candidate_summary.jsonl
```

It is a trend and planning report only. It does not create order drafts or
execute trades.

## Docs

```text
docs/safety_policy.md
docs/order_lifecycle.md
docs/portfolio_rules.md
docs/research_signal_workflow.md
docs/nas_layout.md
```
