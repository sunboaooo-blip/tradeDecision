from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from tiger_local.bootstrap import build_runtime
from tiger_local.redaction import account_for_audit
from tiger_local.research_signal import read_signals_jsonl
from tiger_local.score_engine import score_research_candidates
from tiger_local.snapshot_writer import utc_stamp, write_json


def _latest_signal_file(signal_dir: Path) -> Path:
    files = sorted(signal_dir.glob("*.jsonl"), key=lambda path: path.stat().st_mtime, reverse=True)
    if not files:
        raise RuntimeError(f"No research signal files found under {signal_dir}")
    return files[0]


def main() -> None:
    settings, logger, _client = build_runtime()
    signal_path = Path(sys.argv[1]) if len(sys.argv) > 1 else _latest_signal_file(settings.research_signal_dir)
    signals = read_signals_jsonl(signal_path)
    candidates = score_research_candidates(signals)
    output_path = settings.research_candidate_dir / f"research_candidates_{utc_stamp()}.json"
    write_json(output_path, [candidate.model_dump(mode="json") for candidate in candidates])

    nas_path = None
    if settings.nas_processed_dir:
        nas_dir = settings.nas_processed_dir / "research_candidates"
        nas_dir.mkdir(parents=True, exist_ok=True)
        nas_path = nas_dir / output_path.name
        shutil.copy2(output_path, nas_path)

    result = {
        "signal_path": str(signal_path),
        "candidates_path": str(output_path),
        "nas_candidates_path": str(nas_path) if nas_path else None,
        "candidates_count": len(candidates),
        "top": [candidate.ticker for candidate in candidates[:5]],
    }
    logger.append(
        actor="system",
        action="research.score_candidates",
        account=account_for_audit(settings.tiger_account),
        input={"signal_path": str(signal_path)},
        output=result,
        risk_level="low",
        status="ok",
        notes="Research candidates only; rule engine review required before any order draft.",
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

