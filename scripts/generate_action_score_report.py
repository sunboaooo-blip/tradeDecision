from __future__ import annotations

import argparse
import json
from pathlib import Path

from tiger_local.decision_workflow import (
    build_action_scores,
    find_latest_research_run,
    find_recent_research_runs,
    write_decision_outputs,
)


DEFAULT_RESEARCH_ROOT = Path(r"C:\agent_workspace\Codex\development_env\SA_analyse\research_runs")
DEFAULT_OUTPUT_ROOT = Path("outputs/decision_runs")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate 02_decision_workflow action score report.")
    parser.add_argument("--research-root", type=Path, default=DEFAULT_RESEARCH_ROOT)
    parser.add_argument("--research-run", type=Path, default=None)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument("--lookback-runs", type=int, default=5)
    parser.add_argument("--time-decay", type=float, default=0.70)
    args = parser.parse_args()

    research_run = (
        find_recent_research_runs(
            args.research_run.parent,
            max_runs=args.lookback_runs,
            latest_run=args.research_run,
        )
        if args.research_run
        else find_latest_research_run(args.research_root, max_runs=args.lookback_runs)
    )
    result = build_action_scores(research_run=research_run, time_decay=args.time_decay)
    outputs = write_decision_outputs(result, args.output_root)
    print(json.dumps(outputs, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
