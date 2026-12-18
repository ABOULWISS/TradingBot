"""Markets the desk can chart.

Crypto uses Binance. Forex and stocks use Yahoo Finance, because Binance
does not list those prices. Symbols stay short so the rest of the API can
keep its existing symbol rule.
"""

from __future__ import annotations


def _crypto(symbol: str, name: str, decimals: int = 2) -> dict:
    return {
        "symbol": symbol,
        "name": name,
        "asset": "crypto",
        "source": "binance",
        "provider_symbol": symbol,
        "decimals": decimals,
    }


def _forex(symbol: str, name: str) -> dict:
    return {
        "symbol": symbol,
        "name": name,
        "asset": "forex",
        "source": "yahoo",
        "provider_symbol": f"{symbol}=X",
        "decimals": 3 if symbol.endswith("JPY") else 5,
    }


def _stock(symbol: str, name: str) -> dict:
    return {
        "symbol": symbol,
        "name": name,
        "asset": "stock",
        "source": "yahoo",
        "provider_symbol": symbol,
        "decimals": 2,
    }


MARKETS: tuple[dict, ...] = (
    _crypto("BTCUSDT", "Bitcoin"),
    _crypto("ETHUSDT", "Ethereum"),
    _crypto("BNBUSDT", "BNB"),
    _crypto("SOLUSDT", "Solana"),
    _crypto("XRPUSDT", "XRP", 4),
    _crypto("ADAUSDT", "Cardano", 4),
    _crypto("DOGEUSDT", "Dogecoin", 5),
    _crypto("AVAXUSDT", "Avalanche"),
    _crypto("LINKUSDT", "Chainlink"),
    _crypto("DOTUSDT", "Polkadot", 3),
    _crypto("LTCUSDT", "Litecoin"),
    _crypto("BCHUSDT", "Bitcoin Cash"),
    _crypto("TRXUSDT", "TRON", 5),
    _crypto("ATOMUSDT", "Cosmos"),
    _crypto("UNIUSDT", "Uniswap"),
    _crypto("NEARUSDT", "NEAR"),
    _crypto("APTUSDT", "Aptos"),
    _forex("EURUSD", "Euro / US Dollar"),
    _forex("GBPUSD", "British Pound / US Dollar"),
    _forex("USDJPY", "US Dollar / Japanese Yen"),
    _forex("USDCHF", "US Dollar / Swiss Franc"),
    _forex("AUDUSD", "Australian Dollar / US Dollar"),
    _forex("USDCAD", "US Dollar / Canadian Dollar"),
    _forex("NZDUSD", "New Zealand Dollar / US Dollar"),
    _forex("EURGBP", "Euro / British Pound"),
    _forex("EURJPY", "Euro / Japanese Yen"),
    _forex("GBPJPY", "British Pound / Japanese Yen"),
    _forex("AUDJPY", "Australian Dollar / Japanese Yen"),
    _forex("EURAUD", "Euro / Australian Dollar"),
    _forex("EURCAD", "Euro / Canadian Dollar"),
    _forex("GBPCAD", "British Pound / Canadian Dollar"),
    _forex("NZDJPY", "New Zealand Dollar / Japanese Yen"),
    _forex("CADJPY", "Canadian Dollar / Japanese Yen"),
    _stock("AAPL", "Apple"),
    _stock("MSFT", "Microsoft"),
    _stock("NVDA", "NVIDIA"),
    _stock("AMZN", "Amazon"),
    _stock("GOOGL", "Alphabet"),
    _stock("META", "Meta"),
    _stock("TSLA", "Tesla"),
    _stock("JPM", "JPMorgan"),
    _stock("BAC", "Bank of America"),
    _stock("JNJ", "Johnson & Johnson"),
    _stock("WMT", "Walmart"),
    _stock("XOM", "Exxon Mobil"),
    _stock("AVGO", "Broadcom"),
    _stock("LLY", "Eli Lilly"),
    _stock("COST", "Costco"),
    _stock("NFLX", "Netflix"),
)

_BY_SYMBOL = {market["symbol"]: market for market in MARKETS}


def get_market(symbol: str) -> dict | None:
    return _BY_SYMBOL.get((symbol or "").strip().upper())


def list_markets() -> list[dict]:
    return [
        {
            "symbol": market["symbol"],
            "name": market["name"],
            "asset": market["asset"],
            "source": market["source"],
            "decimals": market["decimals"],
        }
        for market in MARKETS
    ]
