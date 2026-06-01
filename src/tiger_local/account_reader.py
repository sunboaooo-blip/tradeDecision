from __future__ import annotations

from .tiger_client import TigerReadOnlyClient


def read_accounts(client: TigerReadOnlyClient) -> list[dict]:
    return client.get_managed_accounts()


def read_assets(client: TigerReadOnlyClient) -> list[dict]:
    return client.get_assets()
