from CoreEngineLair.setups import detect_setup


def _candle(index, open_, high, low, close):
    return {
        "id": index + 1,
        "time": 1_700_000_000 + index * 60,
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
    }


def test_bullish_entry_sits_in_the_gap_and_the_optimal_trade_entry():
    candles = [
        _candle(0, 10, 11, 9.6, 10.4),
        _candle(1, 10.4, 12, 10, 11),
        _candle(2, 11, 20, 10.8, 19),
        _candle(3, 19, 19.2, 14, 15),
        _candle(4, 15, 15.5, 10, 12),
        _candle(5, 12, 16, 11.5, 15),
        _candle(6, 15, 22, 14.8, 21),
        _candle(7, 21, 21.3, 13, 14),
        _candle(8, 14, 14.4, 10.2, 12.2),
        _candle(9, 12.2, 13, 11.2, 12.4),
        _candle(10, 12.4, 12.6, 9.3, 11.6),
        _candle(11, 11.6, 18.5, 11.4, 18),
        _candle(12, 18, 19, 13.4, 18.5),
        _candle(13, 18.5, 18.8, 16, 17),
        _candle(14, 17, 17.4, 15.8, 16.5),
    ]

    setup = detect_setup(candles, lookback=1)

    assert setup is not None
    assert setup["direction"] == "bullish"
    assert setup["swept_side"] == "sell-side"
    assert setup["ote_low"] <= setup["entry"] <= setup["ote_high"]
    assert setup["fvg_low"] <= setup["entry"] <= setup["fvg_high"]
    assert setup["entry"] < setup["equilibrium"]
    assert setup["stop"] < setup["entry"] < setup["target"]
    assert setup["reward_risk"] >= 1
    assert setup["time"] == candles[11]["time"]


def test_no_gap_means_no_entry():
    candles = [_candle(index, 100, 101, 99, 100) for index in range(20)]
    assert detect_setup(candles, lookback=1) is None
