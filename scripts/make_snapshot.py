from __future__ import annotations

from tiger_local.account_reader import read_accounts, read_assets
from tiger_local.bootstrap import build_runtime
from tiger_local.portfolio_reader import read_positions
from tiger_local.redaction import account_for_audit
from tiger_local.snapshot_writer import write_snapshot_bundle


def main() -> None:
    settings, logger, client = build_runtime()
    try:
        accounts = read_accounts(client)
        assets = read_assets(client)
        positions = read_positions(client)
        result = write_snapshot_bundle(
            local_dir=settings.portfolio_snapshot_dir,
            nas_snapshot_dir=settings.nas_snapshot_dir,
            accounts=accounts,
            assets=assets,
            positions=positions,
        )
        logger.append(
            actor="system",
            action="tiger.make_snapshot",
            account=account_for_audit(settings.tiger_account),
            input={"env": settings.tiger_env, "read_only": settings.tiger_read_only},
            output=result,
            risk_level="low",
            status="ok",
            file_hash=result["json_sha256"],
            notes="Read-only Tiger portfolio snapshot written locally and optionally copied to NAS.",
        )
        print(result)
    except Exception as exc:
        logger.append(
            actor="system",
            action="tiger.make_snapshot",
            account=account_for_audit(settings.tiger_account),
            input={"env": settings.tiger_env, "read_only": settings.tiger_read_only},
            output={"error": repr(exc)},
            risk_level="low",
            status="error",
        )
        raise


if __name__ == "__main__":
    main()
