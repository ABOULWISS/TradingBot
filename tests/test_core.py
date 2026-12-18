from datetime import datetime, timedelta, timezone

import pandas as pd

from CoreEngineLair.resample import resample_candles
from CoreEngineLair.structure import find_swings, label_swings, labels_from_frame
from CoreEngineLair.timeframes import TIMEFRAME_RULES, normalize_timeframe
from CoreEngineLair.validate import normalize_symbol
from DataLair.passwords import hash_password, verify_password
from DataLair.timeutil import to_unix_seconds, to_utc_datetime
from FastAPiLayer.limiter import RateLimiter
from FastAPiLayer.security import api_key_is_valid


def test_time_accepts_seconds_and_milliseconds():
    seconds = 1_700_000_000
    from_seconds = to_utc_datetime(seconds)
    from_millis = to_utc_datetime(seconds * 1000)
    assert from_seconds == from_millis
    assert from_seconds.tzinfo is not None
    assert to_unix_seconds(from_seconds) == seconds


def test_password_hash_verifies_and_uses_a_fresh_salt():
    stored = hash_password("correct horse")
    assert stored != "correct horse"
    assert verify_password("correct horse", stored)
    assert not verify_password("wrong", stored)
    assert hash_password("correct horse") != stored


def test_symbol_and_timeframe_validation():
    assert normalize_symbol("btcusdt") == "BTCUSDT"
    assert normalize_timeframe("1h") == "1h"
    for bad in ("", "EU", "EUR/USD", "x" * 21):
        try:
            normalize_symbol(bad)
        except ValueError as exc:
            assert str(exc) == "Invalid symbol"
        else:
            raise AssertionError(bad)
    try:
        normalize_timeframe("2h")
    except ValueError as exc:
        assert str(exc) == "Invalid timeframe"
    else:
        raise AssertionError("2h should be rejected")


def test_timeframe_map_is_the_only_supported_set():
    assert set(TIMEFRAME_RULES) == {"1m", "5m", "15m", "1h", "4h", "1d"}
    assert TIMEFRAME_RULES["1m"] == "1min"


def test_break_of_structure_and_change_of_character():
    swings = [
        {"idx": 1, "price": 10, "kind": "high"},
        {"idx": 2, "price": 5, "kind": "low"},
        {"idx": 3, "price": 12, "kind": "high"},
        {"idx": 4, "price": 8, "kind": "low"},
        {"idx": 5, "price": 9, "kind": "high"},
        {"idx": 6, "price": 4, "kind": "low"},
    ]
    labeled, trend = label_swings(swings)
    assert [item["structure"] for item in labeled] == ["HH", "HL", "LH", "LL"]
    assert labeled[0]["bos"] and not labeled[0]["choch"]
    assert not labeled[1]["bos"] and not labeled[1]["choch"]
    assert labeled[3]["choch"] and not labeled[3]["bos"]
    assert trend == "bearish"
    assert all(not (item["bos"] and item["choch"]) for item in labeled)


def test_find_swings_rejects_a_short_window_edge():
    highs = [1, 5, 2, 6, 3, 4, 2]
    lows = [0.5, 2, 1, 3, 1.5, 2, 0.4]
    swings = find_swings(highs, lows, lookback=1)
    assert ("high", 1, 5.0) in [(item["kind"], item["idx"], item["price"]) for item in swings]
    assert ("low", 2, 1.0) in [(item["kind"], item["idx"], item["price"]) for item in swings]


def test_labels_from_frame_keep_the_candle_id():
    frame = pd.DataFrame(
        [
            {"MarketDataID": 1, "Timestamp": 1, "High": 1, "Low": 0.4},
            {"MarketDataID": 2, "Timestamp": 2, "High": 5, "Low": 2},
            {"MarketDataID": 3, "Timestamp": 3, "High": 2, "Low": 1},
            {"MarketDataID": 4, "Timestamp": 4, "High": 6, "Low": 3},
            {"MarketDataID": 5, "Timestamp": 5, "High": 3, "Low": 1.5},
            {"MarketDataID": 6, "Timestamp": 6, "High": 4, "Low": 2},
            {"MarketDataID": 7, "Timestamp": 7, "High": 2, "Low": 0.2},
        ]
    )
    rows, _trend = labels_from_frame(frame, lookback=1, timeframe="1m")
    assert rows
    assert rows[0]["timeframe"] == "1m"
    assert rows[0]["market_data_id"] in set(frame["MarketDataID"])


def test_resample_uses_the_bucket_open():
    start = datetime(2024, 1, 1, 10, 0, tzinfo=timezone.utc)
    rows = []
    for index, close in enumerate([1, 2, 3, 4, 5]):
        rows.append(
            {
                "MarketDataID": index + 1,
                "Timestamp": start + timedelta(minutes=index),
                "Open": close,
                "High": close + 1,
                "Low": close - 1,
                "Close": close,
                "Volume": 1,
                "TimeFrame": "1m",
            }
        )
    frame = resample_candles(pd.DataFrame(rows), "5m")
    assert len(frame) == 1
    assert frame.iloc[0]["Open"] == 1
    assert frame.iloc[0]["Close"] == 5
    assert frame.iloc[0]["High"] == 6
    assert frame.iloc[0]["Low"] == 0
    assert int(frame.iloc[0]["MarketDataID"]) == 1
    assert frame.iloc[0]["TimeFrame"] == "5m"


def test_api_key_comparison_rejects_missing_and_mismatched_values():
    assert api_key_is_valid("abc", "abc")
    assert not api_key_is_valid("abc", "abcd")
    assert not api_key_is_valid("", "abc")
    assert not api_key_is_valid(None, None)


def test_rate_limiter_blocks_the_request_past_the_cap():
    limiter = RateLimiter(limit=2, window_seconds=60)
    assert limiter.allow()
    assert limiter.allow()
    assert not limiter.allow()
