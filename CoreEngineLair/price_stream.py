import asyncio
import json
import logging
import random
import time

import websockets

from CoreEngineLair.markets import get_market
from CoreEngineLair.timeframes import BAR_SECONDS, binance_symbol_supported, normalize_timeframe
from CoreEngineLair.validate import normalize_symbol
from DataLair.YahooData import fetch_yahoo_klines

logger = logging.getLogger("tradingbot.stream")


async def stream_klines(symbol: str, timeframe: str):
    symbol = normalize_symbol(symbol)
    timeframe = normalize_timeframe(timeframe)
    delay = 1
    while True:
        market = get_market(symbol)
        if market and market["source"] == "yahoo":
            try:
                async for candle in _yahoo_live(market["provider_symbol"], symbol, timeframe):
                    delay = 1
                    yield candle
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.warning("price feed interrupted for %s %s", symbol, timeframe)
                await asyncio.sleep(delay)
                delay = min(delay * 2, 30)
            continue
        if not binance_symbol_supported(symbol):
            logger.info("%s is not a Binance spot symbol; streaming a labeled simulator", symbol)
            async for candle in _simulate(symbol, timeframe, iterations=30):
                yield candle
            continue
        try:
            async for candle in _binance_once(symbol, timeframe):
                delay = 1
                yield candle
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.warning("Binance stream interrupted for %s %s; simulator for %ss", symbol, timeframe, delay)
            async for candle in _simulate(symbol, timeframe, iterations=max(5, delay)):
                yield candle
            await asyncio.sleep(delay)
            delay = min(delay * 2, 30)


async def _binance_once(symbol: str, timeframe: str):
    url = f"wss://stream.binance.com:9443/ws/{symbol.lower()}@kline_{timeframe}"
    async with websockets.connect(
        url,
        ping_interval=20,
        ping_timeout=20,
        open_timeout=10,
        max_queue=32,
    ) as socket:
        async for raw in socket:
            message = json.loads(raw)
            kline = message.get("k")
            if not kline:
                continue
            yield {
                "time": int(kline["t"]) // 1000,
                "open": float(kline["o"]),
                "high": float(kline["h"]),
                "low": float(kline["l"]),
                "close": float(kline["c"]),
                "volume": float(kline["v"]),
                "closed": bool(kline["x"]),
                "source": "binance",
                "symbol": symbol,
                "timeframe": timeframe,
            }


async def _yahoo_live(provider_symbol: str, symbol: str, timeframe: str):
    """Yield the newest real candle. History stays on the HTTP download."""
    last_closed = None
    while True:
        rows = await asyncio.to_thread(fetch_yahoo_klines, provider_symbol, timeframe, 3, True)
        if len(rows) >= 2:
            closed = rows[-2]
            stamp = int(closed["timestamp"])
            if stamp > 10**12:
                stamp //= 1000
            if stamp != last_closed:
                last_closed = stamp
                yield _from_row(closed, symbol, timeframe, closed=True)
        if rows:
            yield _from_row(rows[-1], symbol, timeframe, closed=False)
        await asyncio.sleep(5)


def _from_row(row: dict, symbol: str, timeframe: str, closed: bool) -> dict:
    stamp = int(row["timestamp"])
    if stamp > 10**12:
        stamp //= 1000
    return {
        "time": stamp,
        "open": float(row["open"]),
        "high": float(row["high"]),
        "low": float(row["low"]),
        "close": float(row["close"]),
        "volume": float(row.get("volume") or 0),
        "closed": closed,
        "source": "yahoo",
        "symbol": symbol,
        "timeframe": timeframe,
    }


async def _simulate(symbol: str, timeframe: str, iterations: int):
    bar = BAR_SECONDS[timeframe]
    price = 100.0
    candle = None
    for _ in range(iterations):
        now = int(time.time())
        bucket = now // bar * bar
        price = max(0.01, price * (1 + random.uniform(-0.001, 0.001)))
        if candle is None or candle["time"] != bucket:
            if candle is not None:
                yield {**candle, "closed": True}
            candle = _blank(symbol, timeframe, bucket, price)
        else:
            candle["high"] = max(candle["high"], price)
            candle["low"] = min(candle["low"], price)
            candle["close"] = price
        yield dict(candle)
        await asyncio.sleep(1)


def _blank(symbol: str, timeframe: str, bucket: int, price: float) -> dict:
    return {
        "time": bucket,
        "open": price,
        "high": price,
        "low": price,
        "close": price,
        "volume": 0.0,
        "closed": False,
        "source": "simulator",
        "symbol": symbol,
        "timeframe": timeframe,
    }
