from __future__ import annotations

import json
from tiger_local.account_reader import read_accounts
from tiger_local.bootstrap import build_runtime
from tiger_local.redaction import account_for_audit, redact


def main() -> None:
    settings, logger, client = build_runtime()
    try:
        accounts = read_accounts(client)
        logger.append(
            actor="system",
            action="tiger.read_accounts",
            account=account_for_audit(settings.tiger_account),
            input={"env": settings.tiger_env},
            output={"accounts_count": len(accounts)},
            risk_level="low",
            status="ok",
        )
        print(json.dumps(redact(accounts), ensure_ascii=False, indent=2, default=str))
    except Exception as exc:
        logger.append(
            actor="system",
            action="tiger.read_accounts",
            account=account_for_audit(settings.tiger_account),
            input={"env": settings.tiger_env},
            output={"error": repr(exc)},
            risk_level="low",
            status="error",
        )
        raise


if __name__ == "__main__":
    main()
