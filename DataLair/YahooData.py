"""Candles from Yahoo Finance for forex and stocks.

Binance does not publish those books. The chart symbol stays plain, such as
EURUSD or AAPL. This module asks Yahoo with the provider ticker.
"""

import json
import logging
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

logger = logging.getLogger("tradingbot.yahoo")

_QUERY = {
    "1m": ("1m", "5d"),
    "5m": ("5m", "1mo"),
    "15m": ("15m", "1mo"),
    "1h": ("1h", "6mo"),
    "4h": ("1h", "6mo"),
    "1d": ("1d", "5y"),
}
_FOUR_HOURS = 4 * 60 * 60


def fetch_yahoo_klines(provider_symbol: str, timeframe: str, limit: int = 500, live: bool = False) -> list[dict]:
    interval, span = _QUERY[timeframe]
    if live:
        span = "5d" if timeframe == "1d" else "1d"
    rows = _download(provider_symbol, interval, span)
    if timeframe == "4h":
        rows = fold_4h(rows)
    if len(rows) > limit:
        rows = rows[-limit:]
    return rows


def fold_4h(records: list[dict]) -> list[dict]:
    buckets: dict[int, dict] = {}
    order: list[int] = []
    for row in records:
        stamp = int(row["timestamp"])
        if stamp > 10**12:
            stamp //= 1000
        bucket = stamp - (stamp % _FOUR_HOURS)
        current = buckets.get(bucket)
        if current is None:
            buckets[bucket] = {
                "timestamp": bucket,
                "timeframe": "4h",
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": float(row["close"]),
                "volume": float(row["volume"] or 0),
                "source": "Yahoo",
            }
            order.append(bucket)
            continue
        current["high"] = max(current["high"], float(row["high"]))
        current["low"] = min(current["low"], float(row["low"]))
        current["close"] = float(row["close"])
        current["volume"] += float(row["volume"] or 0)
    return [buckets[key] for key in order]


def _download(provider_symbol: str, interval: str, span: str) -> list[dict]:
    url = (
        "https://query1.finance.yahoo.com/v8/finance/chart/"
        f"{quote(provider_symbol, safe='')}?interval={interval}&range={span}"
    )
    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urlopen(request, timeout=12) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (URLError, TimeoutError, json.JSONDecodeError) as exc:
        logger.warning("yahoo download failed for %s %s", provider_symbol, interval)
        raise RuntimeError("Market data source is unavailable") from exc

    result = (payload.get("chart") or {}).get("result") or []
    if not result:
        raise RuntimeError("Market data source is unavailable")
    block = result[0]
    stamps = block.get("timestamp") or []
    quote_block = ((block.get("indicators") or {}).get("quote") or [{}])[0]
    rows = []
    for index, stamp in enumerate(stamps):
        open_ = _at(quote_block.get("open"), index)
        high = _at(quote_block.get("high"), index)
        low = _at(quote_block.get("low"), index)
        close = _at(quote_block.get("close"), index)
        if open_ is None or high is None or low is None or close is None:
            continue
        volume = _at(quote_block.get("volume"), index) or 0
        rows.append(
            {
                "timestamp": int(stamp),
                "timeframe": interval if interval != "1h" else "1h",
                "open": float(open_),
                "high": float(high),
                "low": float(low),
                "close": float(close),
                "volume": float(volume),
                "source": "Yahoo",
            }
        )
    if not rows:
        raise RuntimeError("Market data source is unavailable")
    return rows


def _at(values, index: int):
    if not values or index >= len(values):
        return None
    value = values[index]
    if value is None:
        return None
    return value
