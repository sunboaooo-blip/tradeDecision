from tiger_local.tiger_client import _as_records


def test_as_records_wraps_single_dict():
    assert _as_records({"account": "paper"}) == [{"account": "paper"}]


def test_as_records_handles_none():
    assert _as_records(None) == []


def test_as_records_wraps_scalar():
    assert _as_records("ok") == [{"value": "ok"}]
