from datetime import datetime, timedelta, timezone

from CoreEngineLair.timeframes import timeframes_down_to
from CoreEngineLair.zones import detect_order_blocks, detect_order_flow


def _candle(index, open_, high, low, close, volume=100.0, taker_buy=50.0):
    return {
        "id": index + 1,
        "time": datetime(2024, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=index),
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
        "taker_buy": taker_buy,
    }


def test_chart_timeframes_run_from_daily_down_to_the_selected_bar():
    assert timeframes_down_to("1d") == ("1d",)
    assert timeframes_down_to("1h") == ("1d", "4h", "1h")
    assert timeframes_down_to("1m") == ("1d", "4h", "1h", "15m", "5m", "1m")


def test_bullish_order_block_starts_on_the_last_opposing_candle():
    candles = [
        _candle(0, 10, 11, 9, 10.5),
        _candle(1, 10.5, 12, 10, 11),
        _candle(2, 11, 20, 10.5, 19),
        _candle(3, 19, 19.2, 16, 16.5),
        _candle(4, 16.5, 17, 15.5, 16),
        _candle(5, 16, 16.4, 14.8, 15),
        _candle(6, 15, 31, 14.6, 30),
        _candle(7, 30, 31.2, 17, 28),
        _candle(8, 28, 34, 27, 33),
        _candle(9, 33, 33.2, 29, 30),
        _candle(10, 30, 31, 28.5, 29.5),
        _candle(11, 29.5, 30, 28, 29),
    ]

    blocks = detect_order_blocks(candles, lookback=1)

    bullish = [block for block in blocks if block["direction"] == "bullish"]
    assert bullish
    origin = bullish[-1]
    assert origin["market_data_id"] == candles[5]["id"]
    assert origin["time"] == candles[5]["time"]
    assert origin["zone_high"] == 16
    assert origin["zone_low"] == 15
    assert origin["kind"] == "order_block"
    assert origin["broken"] is False


def test_order_flow_zone_starts_on_the_first_imbalanced_candle():
    candles = [_candle(index, 100, 101, 99, 100.2) for index in range(12)]
    candles[9] = _candle(9, 100, 104, 99.5, 103.5, volume=400, taker_buy=370)
    candles[10] = _candle(10, 103.5, 108, 103, 107, volume=420, taker_buy=390)
    candles[11] = _candle(11, 109.2, 110, 109, 109.6, volume=90, taker_buy=45)

    zones = detect_order_flow(candles)

    assert zones
    zone = zones[-1]
    assert zone["kind"] == "imbalance"
    assert zone["direction"] == "bullish"
    assert zone["market_data_id"] == candles[9]["id"]
    assert zone["time"] == candles[9]["time"]
    assert zone["zone_high"] == 108
    assert zone["zone_low"] == 99.5
    assert zone["broken"] is False
    assert zone["mitigated"] is False


def test_order_flow_without_taker_volume_is_empty():
    candles = [_candle(index, 100, 101, 99, 100) for index in range(12)]
    for candle in candles:
        candle["taker_buy"] = None
    assert detect_order_flow(candles) == []
