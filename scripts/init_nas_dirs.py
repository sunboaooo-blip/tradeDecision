from __future__ import annotations

from tiger_local.bootstrap import build_runtime
from tiger_local.nas import create_investment_tree
from tiger_local.redaction import account_for_audit


def main() -> None:
    settings, logger, _client = build_runtime()
    if not settings.nas_investment_root:
        raise RuntimeError("Set NAS_INVESTMENT_ROOT before creating NAS investment directories.")
    result = create_investment_tree(settings.nas_investment_root)
    logger.append(
        actor="system",
        action="nas.init_investment_dirs",
        account=account_for_audit(settings.tiger_account),
        input={"nas_investment_root": str(settings.nas_investment_root)},
        output=result,
        risk_level="low",
        status="ok",
        notes="Created or verified local-first investment directory tree on NAS.",
    )
    print(result)


if __name__ == "__main__":
    main()

