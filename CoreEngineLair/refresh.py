import logging
import threading

from CoreEngineLair.SetupEngine import SetupService
from CoreEngineLair.ZoneEngine import ZoneService
from CoreEngineLair.timeframes import TIMEFRAME_ORDER
from CoreEngineLair.validate import normalize_symbol
from DataLair.DatabaseManager.database import use_session
from DataLair.MarketData import MarketDataCollector
from DataLair.SymbolData import SymbolRepository
from CoreEngineLair.MarketStructureEngine import MarketStructureService
from config.settings import get_settings

logger = logging.getLogger("tradingbot.refresh")

MIN_BARS = 300
_lock = threading.Lock()


def refresh_market(symbol: str | None = None) -> list[dict]:
    """Download a bounded candle window, then store only new structure labels."""
    if not _lock.acquire(blocking=False):
        logger.info("refresh already running")
        return []
    try:
        settings = get_settings()
        symbol_name = normalize_symbol(symbol or settings.default_symbol)
        summary = []
        with use_session() as session:
            symbol_id = SymbolRepository(session).get_or_create(symbol_name).SymbolID
            collector = MarketDataCollector(session)
            service = MarketStructureService(session, settings.structure_lookback)
            zones = ZoneService(session, settings.structure_lookback)
            setups = SetupService(session, settings.structure_lookback)
            for timeframe in TIMEFRAME_ORDER:
                try:
                    count = collector.count_candles(symbol_id, timeframe)
                    missing_flow = collector.count_missing_flow(symbol_id, timeframe)
                    limit = 500 if count < MIN_BARS or missing_flow > 20 else 3
                    stored = collector.fetch_and_store(symbol_id, symbol_name, timeframe, limit)
                    labels = service.store_for_timeframe(symbol_name, timeframe)
                    zone_counts = zones.store_for_timeframe(symbol_name, timeframe)
                    setup_count = setups.store_for_timeframe(symbol_name, timeframe)
                    summary.append(
                        {
                            "symbol": symbol_name,
                            "timeframe": timeframe,
                            "candles": stored,
                            "labels": labels,
                            "order_blocks": zone_counts["order_blocks"],
                            "order_flow": zone_counts["order_flow"],
                            "setups": setup_count,
                        }
                    )
                except Exception:
                    session.rollback()
                    logger.exception("refresh failed for %s %s", symbol_name, timeframe)
        return summary
    finally:
        _lock.release()
