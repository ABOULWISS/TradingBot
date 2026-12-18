BAR_SECONDS = {
    "1m": 60,
    "5m": 300,
    "15m": 900,
    "1h": 3600,
    "4h": 14400,
    "1d": 86400,
}

# Pandas offset aliases. "min" is the current spelling of a minute.
TIMEFRAME_RULES = {
    "1m": "1min",
    "5m": "5min",
    "15m": "15min",
    "1h": "1h",
    "4h": "4h",
    "1d": "1D",
}

# Higher timeframes first. A chart shows every timeframe from 1d down to its own.
TIMEFRAME_ORDER = ("1d", "4h", "1h", "15m", "5m", "1m")


def normalize_timeframe(timeframe: str) -> str:
    value = (timeframe or "").strip()
    if value not in TIMEFRAME_RULES:
        raise ValueError("Invalid timeframe")
    return value


def timeframes_down_to(timeframe: str) -> tuple[str, ...]:
    """1d through the requested timeframe, inclusive."""
    value = normalize_timeframe(timeframe)
    index = TIMEFRAME_ORDER.index(value)
    return TIMEFRAME_ORDER[: index + 1]


def binance_symbol_supported(symbol: str) -> bool:
    return symbol.endswith(("USDT", "BUSD", "USDC", "FDUSD", "BTC", "ETH", "BNB"))
