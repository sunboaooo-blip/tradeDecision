from tiger_local.snapshot_writer import write_snapshot_bundle


def test_write_snapshot_bundle(tmp_path):
    result = write_snapshot_bundle(
        local_dir=tmp_path,
        nas_snapshot_dir=None,
        accounts=[{"account": "paper"}],
        assets=[{"cash": 100}],
        positions=[{"contract": {"symbol": "AAPL", "sec_type": "STK", "currency": "USD"}, "position_qty": 1}],
    )
    assert result["positions_count"] == 1
    assert result["accounts_count"] == 1
    assert result["json_sha256"]
    assert result["csv_sha256"]
