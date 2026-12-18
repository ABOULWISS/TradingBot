import logging

from sqlalchemy.orm import Session

from CoreEngineLair.timeframes import normalize_timeframe
from CoreEngineLair.validate import normalize_symbol
from DataLair.DatabaseManager.database import use_session
from DataLair.MarketData import MarketDataCollector
from DataLair.SymbolData import SymbolRepository
from DataLair.timeutil import to_utc_datetime

logger = logging.getLogger("tradingbot.engine")


class MarketDataEngine:
    def __init__(self, session: Session, symbol: str, timeframe: str):
        self.session = session
        self.symbol = normalize_symbol(symbol)
        self.timeframe = normalize_timeframe(timeframe)
        self.collector = MarketDataCollector(session)
        self.symbols = SymbolRepository(session)

    def symbol_id(self) -> int:
        return self.symbols.get_or_create(self.symbol).SymbolID

    def collect(self, limit: int = 500) -> list[dict]:
        records = self.collector.fetch_klines(self.symbol, self.timeframe, limit)
        return records

    def store(self, limit: int = 500) -> dict:
        stored = self.collector.fetch_and_store(
            self.symbol_id(),
            self.symbol,
            self.timeframe,
            limit,
        )
        return {
            "status": "ok",
            "stored": stored,
            "symbol": self.symbol,
            "timeframe": self.timeframe,
        }

    def list_candles(self, limit: int = 3000) -> list[dict]:
        symbol = self.symbols.get(self.symbol)
        if symbol is None:
            return []
        return self.collector.chart_candles(symbol.SymbolID, self.timeframe, limit)

    def get_by_id(self, data_id: int) -> list[dict]:
        return self.collector.get_by_id(data_id)


def persist_closed_candle(symbol: str, timeframe: str, candle: dict) -> None:
    if candle.get("source") != "binance" or not candle.get("closed"):
        return
    try:
        with use_session() as session:
            symbol_name = normalize_symbol(symbol)
            timeframe_name = normalize_timeframe(timeframe)
            symbol_id = SymbolRepository(session).get_or_create(symbol_name).SymbolID
            MarketDataCollector(session).upsert_candles(
                symbol_id,
                [
                    {
                        "timestamp": to_utc_datetime(candle["time"]),
                        "timeframe": timeframe_name,
                        "open": candle["open"],
                        "high": candle["high"],
                        "low": candle["low"],
                        "close": candle["close"],
                        "volume": candle.get("volume") or 0,
                        "source": "Binance",
                    }
                ],
            )
    except Exception:
        logger.exception("failed to persist closed candle for %s %s", symbol, timeframe)
