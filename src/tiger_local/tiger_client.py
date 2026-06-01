from __future__ import annotations

from pathlib import Path
from typing import Any

from .config import Settings
from .serialization import to_plain


def _as_records(value: Any) -> list[dict[str, Any]]:
    plain = to_plain(value)
    if plain is None:
        return []
    if isinstance(plain, list):
        return [item if isinstance(item, dict) else {"value": item} for item in plain]
    if isinstance(plain, dict):
        return [plain]
    return [{"value": plain}]


class TigerReadOnlyClient:
    """Small read-only wrapper around tigeropen TradeClient.

    This wrapper deliberately exposes only read methods. There is no place_order,
    cancel_order, or modify_order method in Phase 0 / Phase 1.
    """

    def __init__(self, settings: Settings) -> None:
        if not settings.tiger_read_only:
            raise RuntimeError("TIGER_READ_ONLY must stay true in this skeleton.")
        self.settings = settings
        self._config = None
        self._trade_client = None

    def _build_config(self) -> Any:
        try:
            from tigeropen.tiger_open_config import TigerOpenClientConfig
        except Exception as exc:  # pragma: no cover
            raise RuntimeError("tigeropen is not installed. Run: pip install -e .") from exc

        if self.settings.tiger_props_path:
            props_path = str(Path(self.settings.tiger_props_path).expanduser())
            return TigerOpenClientConfig(props_path=props_path)

        if not (self.settings.tiger_id and self.settings.tiger_account and self.settings.tiger_private_key_path):
            raise RuntimeError(
                "Missing Tiger credentials. Set TIGER_PROPS_PATH or TIGER_ID/TIGER_ACCOUNT/TIGER_PRIVATE_KEY_PATH."
            )

        key_path = Path(self.settings.tiger_private_key_path).expanduser()
        private_key = key_path.read_text(encoding="utf-8")
        config = TigerOpenClientConfig()
        config.tiger_id = self.settings.tiger_id
        config.account = self.settings.tiger_account
        config.private_key = private_key
        if self.settings.tiger_secret_key:
            config.secret_key = self.settings.tiger_secret_key
        return config

    @property
    def trade_client(self) -> Any:
        if self._trade_client is None:
            try:
                from tigeropen.trade.trade_client import TradeClient
            except Exception as exc:  # pragma: no cover
                raise RuntimeError("Cannot import tigeropen.trade.trade_client.TradeClient") from exc
            self._config = self._build_config()
            self._trade_client = TradeClient(self._config)
        return self._trade_client

    def ping(self) -> dict[str, Any]:
        accounts = self.get_managed_accounts()
        return {"ok": True, "managed_accounts_count": len(accounts)}

    def get_managed_accounts(self) -> list[dict[str, Any]]:
        res = self.trade_client.get_managed_accounts()
        return _as_records(res)

    def get_assets(self) -> list[dict[str, Any]]:
        # Tiger docs recommend get_prime_assets for prime and paper accounts.
        # Try that first, then fall back to get_assets for global accounts.
        client = self.trade_client
        if hasattr(client, "get_prime_assets"):
            try:
                return _as_records(client.get_prime_assets())
            except Exception:
                pass
        return _as_records(client.get_assets(segment=True, market_value=True))

    def get_stock_positions(self) -> list[dict[str, Any]]:
        from tigeropen.common.consts import Currency, Market, SecurityType

        res = self.trade_client.get_positions(
            sec_type=SecurityType.STK,
            currency=Currency.ALL,
            market=Market.ALL,
        )
        return _as_records(res)
