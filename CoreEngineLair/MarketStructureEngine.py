import logging
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from CoreEngineLair.structure import labels_from_frame
from CoreEngineLair.timeframes import BAR_SECONDS, normalize_timeframe
from CoreEngineLair.validate import normalize_symbol
from DataLair.MarketData import MarketDataCollector
from DataLair.MarketStructureData import MarketStructureCollector
from DataLair.SymbolData import SymbolRepository
from config.settings import get_settings

logger = logging.getLogger("tradingbot.structure")


class MarketStructureService:
    def __init__(self, session: Session, lookback: int | None = None):
        self.session = session
        self.lookback = lookback or get_settings().structure_lookback
        self.market = MarketDataCollector(session)
        self.structures = MarketStructureCollector(session)
        self.symbols = SymbolRepository(session)

    def analyze(self, symbol: str, timeframe: str) -> tuple[str, list[dict]]:
        symbol = normalize_symbol(symbol)
        timeframe = normalize_timeframe(timeframe)
        symbol_id = self.symbols.get_or_create(symbol).SymbolID
        frame = self._load(symbol_id, timeframe, incremental=False)
        return labels_from_frame(frame, self.lookback, timeframe)

    def store_for_timeframe(self, symbol: str, timeframe: str) -> int:
        symbol = normalize_symbol(symbol)
        timeframe = normalize_timeframe(timeframe)
        symbol_id = self.symbols.get_or_create(symbol).SymbolID
        frame = self._load(symbol_id, timeframe, incremental=True)
        rows, _trend = labels_from_frame(frame, self.lookback, timeframe)
        last = self.structures.latest_timestamp(symbol_id, timeframe)
        if last is not None:
            rows = [row for row in rows if _as_utc(row["timestamp"]) > _as_utc(last)]
        stored = self.structures.store_rows(rows)
        logger.info("stored %s %s labels for %s", stored, timeframe, symbol)
        return stored

    def list_for_timeframe(self, symbol: str, timeframe: str, limit: int = 1000) -> list[dict]:
        symbol = normalize_symbol(symbol)
        timeframe = normalize_timeframe(timeframe)
        symbol_row = self.symbols.get(symbol)
        if symbol_row is None:
            return []
        return self.structures.list_for_chart(symbol_row.SymbolID, timeframe, limit)

    def _load(self, symbol_id: int, timeframe: str, incremental: bool):
        since = None
        if incremental:
            last = self.structures.latest_timestamp(symbol_id, timeframe)
            if last is not None:
                window = BAR_SECONDS[timeframe] * max(self.lookback * 40, 200)
                since = _as_utc(last) - timedelta(seconds=window)
        return self.market.candles_frame(
            symbol_id,
            timeframe,
            limit=max(self.lookback * 40, 500),
            since=since,
        )


def _as_utc(value: datetime):
    from DataLair.timeutil import to_utc_datetime

    return to_utc_datetime(value)
