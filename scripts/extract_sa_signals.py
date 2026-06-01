from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from tiger_local.bootstrap import build_runtime
from tiger_local.redaction import account_for_audit
from tiger_local.research_signal import write_signals_jsonl
from tiger_local.sa_ingest import extract_sa_signals
from tiger_local.snapshot_writer import utc_stamp


DEFAULT_REPORT = Path(
    r"C:\agent_workspace\Codex\development_env\SA_analyse\weekly_report\latest.html"
)


def main() -> None:
    settings, logger, _client = build_runtime()
    report_path = Path(sys.argv[1]) if len(sys.argv) > 1 else settings.sa_weekly_report_path
    report_path = report_path or DEFAULT_REPORT
    if not report_path.exists():
        raise RuntimeError(f"SA report not found: {report_path}")

    signals = extract_sa_signals(report_path)
    output_path = settings.research_signal_dir / f"sa_signals_{utc_stamp()}.jsonl"
    write_signals_jsonl(output_path, signals)

    nas_path = None
    if settings.nas_processed_dir:
        nas_dir = settings.nas_processed_dir / "research_signals"
        nas_dir.mkdir(parents=True, exist_ok=True)
        nas_path = nas_dir / output_path.name
        shutil.copy2(output_path, nas_path)

    result = {
        "report_path": str(report_path),
        "signals_path": str(output_path),
        "nas_signals_path": str(nas_path) if nas_path else None,
        "signals_count": len(signals),
        "tickers": [signal.ticker for signal in signals],
    }
    logger.append(
        actor="system",
        action="research.extract_sa_signals",
        account=account_for_audit(settings.tiger_account),
        input={"report_path": str(report_path)},
        output=result,
        risk_level="low",
        status="ok",
        notes="Research signal extraction only; not an order draft or trade instruction.",
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

