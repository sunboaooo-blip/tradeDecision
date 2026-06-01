from __future__ import annotations

from tiger_local.bootstrap import build_runtime
from tiger_local.redaction import account_for_audit


def main() -> None:
    settings, logger, client = build_runtime()
    try:
        result = client.ping()
        logger.append(
            actor="system",
            action="tiger.connect_test",
            account=account_for_audit(settings.tiger_account),
            input={"env": settings.tiger_env, "read_only": settings.tiger_read_only},
            output=result,
            risk_level="low",
            status="ok",
            notes="Read-only connection test via managed accounts query.",
        )
        print(result)
    except Exception as exc:
        logger.append(
            actor="system",
            action="tiger.connect_test",
            account=account_for_audit(settings.tiger_account),
            input={"env": settings.tiger_env, "read_only": settings.tiger_read_only},
            output={"error": repr(exc)},
            risk_level="low",
            status="error",
        )
        raise


if __name__ == "__main__":
    main()
