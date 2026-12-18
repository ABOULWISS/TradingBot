import logging
from datetime import datetime, timedelta, timezone

import pandas as pd
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from CoreEngineLair.markets import get_market
from CoreEngineLair.resample import resample_candles
from CoreEngineLair.timeframes import BAR_SECONDS, binance_symbol_supported, normalize_timeframe
from DataLair.YahooData import fetch_yahoo_klines
from DataLair.models.MarketDataModel import MarketData
from DataLair.timeutil import to_unix_seconds, to_utc_datetime

logger = logging.getLogger("tradingbot.marketdata")

_client = None


def binance_client():
    global _client
    if _client is None:
        from binance.client import Client

        _client = Client(requests_params={"timeout": 10})
    return _client


class MarketDataCollector:
    def __init__(self, session: Session):
        self.session = session

    def count_candles(self, symbol_id: int, timeframe: str) -> int:
        timeframe = normalize_timeframe(timeframe)
        total = (
            self.session.query(MarketData)
            .filter(MarketData.SymbolID == symbol_id, MarketData.TimeFrame == timeframe)
            .count()
        )
        return int(total or 0)

    def fetch_klines(self, symbol: str, timeframe: str, limit: int = 500) -> list[dict]:
        timeframe = normalize_timeframe(timeframe)
        market = get_market(symbol)
        try:
            if market and market["source"] == "yahoo":
                records = fetch_yahoo_klines(market["provider_symbol"], timeframe, limit)
            elif market or binance_symbol_supported(symbol):
                raw = binance_client().get_klines(symbol=symbol, interval=timeframe, limit=limit)
                records = self._parse_klines(raw, timeframe)
            else:
                raise ValueError("Invalid symbol")
        except RuntimeError:
            raise
        except ValueError:
            raise
        except Exception as exc:
            logger.exception("candle download failed for %s %s", symbol, timeframe)
            raise RuntimeError("Market data source is unavailable") from exc
        return self._drop_open_candle(records, timeframe)

    def fetch_and_store(self, symbol_id: int, symbol: str, timeframe: str, limit: int = 500) -> int:
        records = self.fetch_klines(symbol, timeframe, limit)
        return self.upsert_candles(symbol_id, records)

    def upsert_candles(self, symbol_id: int, records: list[dict]) -> int:
        if not records:
            return 0
        payload = []
        for row in records:
            payload.append(
                {
                    "SymbolID": symbol_id,
                    "Timestamp": to_utc_datetime(row["timestamp"]),
                    "TimeFrame": row["timeframe"],
                    "Open": float(row["open"]),
                    "High": float(row["high"]),
                    "Low": float(row["low"]),
                    "Close": float(row["close"]),
                    "Volume": float(row["volume"]),
                    "TakerBuyVolume": None if row.get("taker_buy") is None else float(row["taker_buy"]),
                    "Source": row.get("source", "Binance"),
                }
            )
        stored = 0
        try:
            for start in range(0, len(payload), 500):
                chunk = payload[start : start + 500]
                statement = insert(MarketData).values(chunk)
                statement = statement.on_conflict_do_update(
                    index_elements=["SymbolID", "TimeFrame", "Timestamp"],
                    set_={
                        "Open": statement.excluded.Open,
                        "High": statement.excluded.High,
                        "Low": statement.excluded.Low,
                        "Close": statement.excluded.Close,
                        "Volume": statement.excluded.Volume,
                        "TakerBuyVolume": func.coalesce(
                            statement.excluded.TakerBuyVolume,
                            MarketData.TakerBuyVolume,
                        ),
                        "Source": statement.excluded.Source,
                    },
                )
                self.session.execute(statement)
                stored += len(chunk)
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return stored

    def count_missing_flow(self, symbol_id: int, timeframe: str) -> int:
        timeframe = normalize_timeframe(timeframe)
        total = (
            self.session.query(MarketData)
            .filter(
                MarketData.SymbolID == symbol_id,
                MarketData.TimeFrame == timeframe,
                MarketData.TakerBuyVolume.is_(None),
            )
            .count()
        )
        return int(total or 0)

    def candles_for_zones(self, symbol_id: int, timeframe: str, limit: int = 500) -> pd.DataFrame:
        return self._read_frame(symbol_id, normalize_timeframe(timeframe), limit=limit, since=None)

    def candles_frame(
        self,
        symbol_id: int,
        timeframe: str,
        limit: int = 3000,
        since: datetime | None = None,
    ) -> pd.DataFrame:
        timeframe = normalize_timeframe(timeframe)
        native = self._read_frame(symbol_id, timeframe, limit=limit, since=since)
        if not native.empty or timeframe == "1m":
            return native

        logger.info("no %s candles stored; resampling from 1m", timeframe)
        ratio = max(1, BAR_SECONDS[timeframe] // BAR_SECONDS["1m"])
        base_limit = min(limit * ratio, 100_000)
        base = self._read_frame(symbol_id, "1m", limit=base_limit, since=since)
        if base.empty:
            return native
        resampled = resample_candles(base, timeframe)
        if limit and len(resampled) > limit:
            resampled = resampled.tail(limit).reset_index(drop=True)
        return resampled

    def chart_candles(self, symbol_id: int, timeframe: str, limit: int = 3000) -> list[dict]:
        frame = self.candles_frame(symbol_id, timeframe, limit=limit)
        return [self._chart_row(row) for _, row in frame.iterrows()]

    def get_by_id(self, data_id: int) -> list[dict]:
        candle = (
            self.session.query(MarketData)
            .filter(MarketData.MarketDataID == data_id)
            .first()
        )
        if candle is None:
            return []
        return [self._chart_row_model(candle)]

    def _read_frame(
        self,
        symbol_id: int,
        timeframe: str,
        limit: int,
        since: datetime | None,
    ) -> pd.DataFrame:
        query = self.session.query(
            MarketData.MarketDataID,
            MarketData.Timestamp,
            MarketData.Open,
            MarketData.High,
            MarketData.Low,
            MarketData.Close,
            MarketData.Volume,
            MarketData.TakerBuyVolume,
            MarketData.TimeFrame,
        ).filter(MarketData.SymbolID == symbol_id, MarketData.TimeFrame == timeframe)
        if since is not None:
            query = query.filter(MarketData.Timestamp >= since).order_by(MarketData.Timestamp.asc())
            rows = query.all()
        else:
            rows = query.order_by(MarketData.Timestamp.desc()).limit(limit).all()
            rows = list(reversed(rows))

        if not rows:
            return pd.DataFrame(
                columns=[
                    "MarketDataID",
                    "Timestamp",
                    "Open",
                    "High",
                    "Low",
                    "Close",
                    "Volume",
                    "TakerBuyVolume",
                    "TimeFrame",
                ]
            )
        return pd.DataFrame([dict(row._mapping) for row in rows])

    def _parse_klines(self, klines, timeframe: str) -> list[dict]:
        records = []
        for candle in klines:
            records.append(
                {
                    "timestamp": int(candle[0]),
                    "timeframe": timeframe,
                    "open": float(candle[1]),
                    "high": float(candle[2]),
                    "low": float(candle[3]),
                    "close": float(candle[4]),
                    "volume": float(candle[5]),
                    "taker_buy": float(candle[9]) if len(candle) > 9 else None,
                    "source": "Binance",
                }
            )
        return records

    def _drop_open_candle(self, records: list[dict], timeframe: str) -> list[dict]:
        if not records:
            return records
        opened = to_utc_datetime(records[-1]["timestamp"])
        closes_at = opened + timedelta(seconds=BAR_SECONDS[timeframe])
        if closes_at > datetime.now(timezone.utc):
            return records[:-1]
        return records

    def _chart_row(self, row) -> dict:
        stamp = to_unix_seconds(row["Timestamp"])
        return {
            "MarketDataID": int(row["MarketDataID"]),
            "id": int(row["MarketDataID"]),
            "Timestamp": stamp,
            "time": stamp,
            "Open": float(row["Open"]),
            "High": float(row["High"]),
            "Low": float(row["Low"]),
            "Close": float(row["Close"]),
            "Volume": float(row["Volume"] or 0),
            "open": float(row["Open"]),
            "high": float(row["High"]),
            "low": float(row["Low"]),
            "close": float(row["Close"]),
            "TimeFrame": row["TimeFrame"],
        }

    def _chart_row_model(self, candle: MarketData) -> dict:
        stamp = to_unix_seconds(candle.Timestamp)
        return {
            "MarketDataID": candle.MarketDataID,
            "id": candle.MarketDataID,
            "Timestamp": stamp,
            "time": stamp,
            "Open": candle.Open,
            "High": candle.High,
            "Low": candle.Low,
            "Close": candle.Close,
            "Volume": candle.Volume or 0,
            "open": candle.Open,
            "high": candle.High,
            "low": candle.Low,
            "close": candle.Close,
            "TimeFrame": candle.TimeFrame,
        }
