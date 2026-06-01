from __future__ import annotations

from .tiger_client import TigerReadOnlyClient


def read_positions(client: TigerReadOnlyClient) -> list[dict]:
    return client.get_stock_positions()
