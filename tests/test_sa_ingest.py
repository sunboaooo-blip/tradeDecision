from tiger_local.sa_ingest import extract_sa_signals


def test_extract_sa_signals_counts_known_tickers(tmp_path):
    report = tmp_path / "latest.html"
    report.write_text(
        """
        <html><head><title>Weekly</title></head>
        <body><h1>AI weekly</h1><p>MU and MSFT lead. MU again. HBM demand matters.</p></body>
        </html>
        """,
        encoding="utf-8",
    )
    signals = extract_sa_signals(report, tickers=["MU", "MSFT", "HBM"])
    by_ticker = {signal.ticker: signal for signal in signals}
    assert by_ticker["MU"].raw_mentions == 2
    assert by_ticker["MSFT"].raw_mentions == 1
    assert "ambiguous" in by_ticker["HBM"].ticker_context

