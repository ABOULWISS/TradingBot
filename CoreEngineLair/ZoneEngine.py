import logging

import pandas as pd
from sqlalchemy.orm import Session

from CoreEngineLair.timeframes import normalize_timeframe, timeframes_down_to
from CoreEngineLair.validate import normalize_symbol
from CoreEngineLair.zones import detect_order_blocks, detect_order_flow
from DataLair.MarketData import MarketDataCollector
from DataLair.SymbolData import SymbolRepository
from DataLair.ZoneData import ZoneRepository
from config.settings import get_settings

logger = logging.getLogger("tradingbot.zones")


class ZoneService:
    def __init__(self, session: Session, lookback: int | None = None):
        self.session = session
        self.lookback = lookback or get_settings().structure_lookback
        self.market = MarketDataCollector(session)
        self.symbols = SymbolRepository(session)
        self.zones = ZoneRepository(session)

    def store_for_timeframe(self, symbol: str, timeframe: str) -> dict:
        symbol_name = normalize_symbol(symbol)
        timeframe_name = normalize_timeframe(timeframe)
        symbol_id = self.symbols.get_or_create(symbol_name).SymbolID
        frame = self.market.candles_for_zones(symbol_id, timeframe_name, limit=500)
        candles = _candles(frame)
        blocks = detect_order_blocks(candles, self.lookback)
        flows = detect_order_flow(candles)
        stored = self.zones.replace_timeframe(symbol_id, timeframe_name, blocks, flows)
        logger.info(
            "stored %s order blocks and %s order-flow zones for %s %s",
            stored["order_blocks"],
            stored["order_flow"],
            symbol_name,
            timeframe_name,
        )
        return stored

    def list_for_chart(self, symbol: str, timeframe: str) -> dict:
        symbol_name = normalize_symbol(symbol)
        visible = timeframes_down_to(timeframe)
        symbol_row = self.symbols.get(symbol_name)
        if symbol_row is None:
            return {"order_blocks": [], "order_flow": [], "timeframes": list(visible)}
        payload = self.zones.list_for_chart(symbol_row.SymbolID, visible)
        payload["timeframes"] = list(visible)
        return payload


def _candles(frame) -> list[dict]:
    if frame is None or frame.empty:
        return []
    rows = []
    for _, row in frame.reset_index(drop=True).iterrows():
        taker = row.get("TakerBuyVolume")
        if taker is None or pd.isna(taker):
            taker = None
        else:
            taker = float(taker)
        rows.append(
            {
                "id": int(row["MarketDataID"]),
                "time": row["Timestamp"],
                "open": float(row["Open"]),
                "high": float(row["High"]),
                "low": float(row["Low"]),
                "close": float(row["Close"]),
                "volume": float(row["Volume"] or 0),
                "taker_buy": taker,
            }
        )
    return rows
