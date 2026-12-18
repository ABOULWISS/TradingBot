from CoreEngineLair.markets import MARKETS, get_market, list_markets
from CoreEngineLair.validate import normalize_symbol
from DataLair.YahooData import fold_4h


def test_catalog_has_more_than_forty_markets_besides_bitcoin():
    others = [market for market in MARKETS if market["symbol"] != "BTCUSDT"]
    assert len(others) > 40
    assert {market["asset"] for market in others} == {"crypto", "forex", "stock"}
    symbols = [market["symbol"] for market in MARKETS]
    assert len(symbols) == len(set(symbols))
    for market in MARKETS:
        assert normalize_symbol(market["symbol"]) == market["symbol"]
        if market["source"] == "yahoo" and market["asset"] == "forex":
            assert market["provider_symbol"].endswith("=X")
        if market["source"] == "binance":
            assert market["symbol"].endswith("USDT")


def test_market_lookup_and_public_list_hide_provider_tickers():
    euro = get_market("eurusd")
    assert euro["provider_symbol"] == "EURUSD=X"
    assert get_market("NOTEXIST") is None
    public = list_markets()
    assert len(public) == len(MARKETS)
    assert "provider_symbol" not in public[0]
    assert {row["asset"] for row in public} == {"crypto", "forex", "stock"}


def test_hourly_candles_fold_into_four_hour_bars():
    hour = 3600
    start = 1_700_000_000 - (1_700_000_000 % (4 * hour))
    rows = []
    for step in range(8):
        price = 10 + step
        rows.append(
            {
                "timestamp": start + step * hour,
                "open": price,
                "high": price + 2,
                "low": price - 1,
                "close": price + 1,
                "volume": 3,
            }
        )

    folded = fold_4h(rows)

    assert len(folded) == 2
    assert folded[0]["timestamp"] == start
    assert folded[0]["open"] == 10
    assert folded[0]["close"] == 14
    assert folded[0]["high"] == 15
    assert folded[0]["low"] == 9
    assert folded[0]["volume"] == 12
    assert folded[0]["timeframe"] == "4h"
    assert folded[1]["open"] == 14
