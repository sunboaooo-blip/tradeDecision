from __future__ import annotations

import json
from tiger_local.bootstrap import build_runtime
from tiger_local.portfolio_reader import read_positions
from tiger_local.redaction import account_for_audit, redact


def main() -> None:
    settings, logger, client = build_runtime()
    try:
        positions = read_positions(client)
        logger.append(
            actor="system",
            action="tiger.read_positions",
            account=account_for_audit(settings.tiger_account),
            input={"env": settings.tiger_env, "sec_type": "STK"},
            output={"positions_count": len(positions)},
            risk_level="low",
            status="ok",
        )
        print(json.dumps(redact(positions), ensure_ascii=False, indent=2, default=str))
    except Exception as exc:
        logger.append(
            actor="system",
            action="tiger.read_positions",
            account=account_for_audit(settings.tiger_account),
            input={"env": settings.tiger_env, "sec_type": "STK"},
            output={"error": repr(exc)},
            risk_level="low",
            status="error",
        )
        raise


if __name__ == "__main__":
    main()
