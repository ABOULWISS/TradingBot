import logging

from sqlalchemy.orm import Session

from CoreEngineLair.setups import detect_setup
from CoreEngineLair.timeframes import normalize_timeframe, timeframes_down_to
from CoreEngineLair.validate import normalize_symbol
from DataLair.MarketData import MarketDataCollector
from DataLair.SetupData import SetupRepository
from DataLair.SymbolData import SymbolRepository
from config.settings import get_settings

logger = logging.getLogger("tradingbot.setups")


class SetupService:
    def __init__(self, session: Session, lookback: int | None = None):
        self.session = session
        self.lookback = lookback or get_settings().structure_lookback
        self.market = MarketDataCollector(session)
        self.symbols = SymbolRepository(session)
        self.setups = SetupRepository(session)

    def store_for_timeframe(self, symbol: str, timeframe: str) -> int:
        symbol_name = normalize_symbol(symbol)
        timeframe_name = normalize_timeframe(timeframe)
        symbol_id = self.symbols.get_or_create(symbol_name).SymbolID
        candles = _candles(self.market.candles_for_zones(symbol_id, timeframe_name, limit=500))
        setup = detect_setup(candles, self.lookback)
        stored = self.setups.replace_timeframe(symbol_id, timeframe_name, setup)
        logger.info("stored %s setup for %s %s", stored, symbol_name, timeframe_name)
        return stored

    def list_for_chart(self, symbol: str, timeframe: str) -> dict:
        symbol_name = normalize_symbol(symbol)
        visible = timeframes_down_to(timeframe)
        symbol_row = self.symbols.get(symbol_name)
        if symbol_row is None:
            return {"setups": [], "timeframes": list(visible)}
        return {
            "setups": self.setups.list_for_chart(symbol_row.SymbolID, visible),
            "timeframes": list(visible),
        }


def _candles(frame) -> list[dict]:
    if frame is None or frame.empty:
        return []
    rows = []
    for _, row in frame.reset_index(drop=True).iterrows():
        rows.append(
            {
                "id": int(row["MarketDataID"]),
                "time": row["Timestamp"],
                "open": float(row["Open"]),
                "high": float(row["High"]),
                "low": float(row["Low"]),
                "close": float(row["Close"]),
            }
        )
    return rows
