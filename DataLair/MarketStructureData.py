from datetime import datetime

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from DataLair.models.MarketDataModel import MarketData
from DataLair.models.MarketStructure import DirectionType, MarketStructure, StructureType
from DataLair.timeutil import to_unix_seconds, to_utc_datetime


class MarketStructureCollector:
    def __init__(self, session: Session):
        self.session = session

    def latest_timestamp(self, symbol_id: int, timeframe: str) -> datetime | None:
        return (
            self.session.query(func.max(MarketStructure.Timestamp))
            .join(MarketData, MarketStructure.MarketDataID == MarketData.MarketDataID)
            .filter(
                MarketData.SymbolID == symbol_id,
                MarketStructure.TimeFrame == timeframe,
            )
            .scalar()
        )

    def store_rows(self, rows: list[dict]) -> int:
        if not rows:
            return 0
        payload = []
        for row in rows:
            payload.append(
                {
                    "MarketDataID": int(row["market_data_id"]),
                    "Type": StructureType(row["structure_type"]),
                    "Direction": DirectionType(row["direction"]) if row["direction"] else None,
                    "BOS": bool(row["bos"]),
                    "CHOCH": bool(row["choch"]),
                    "TimeFrame": row["timeframe"],
                    "Timestamp": to_utc_datetime(row["timestamp"]),
                }
            )
        statement = insert(MarketStructure).values(payload)
        statement = statement.on_conflict_do_nothing(
            index_elements=["MarketDataID", "TimeFrame", "Type"]
        )
        try:
            result = self.session.execute(statement)
            self.session.commit()
            return int(result.rowcount or 0)
        except Exception:
            self.session.rollback()
            raise

    def list_for_chart(self, symbol_id: int, timeframe: str, limit: int = 1000) -> list[dict]:
        pairs = (
            self.session.query(MarketStructure, MarketData)
            .join(MarketStructure.market_data)
            .filter(
                MarketData.SymbolID == symbol_id,
                MarketStructure.TimeFrame == timeframe,
            )
            .order_by(MarketStructure.Timestamp.desc())
            .limit(limit)
            .all()
        )
        result = []
        for structure, candle in reversed(pairs):
            stamp = to_unix_seconds(structure.Timestamp)
            candle_stamp = to_unix_seconds(candle.Timestamp)
            result.append(
                {
                    "id": structure.MarketStructureID,
                    "market_data_id": structure.MarketDataID,
                    "type": structure.Type.value,
                    "direction": structure.Direction.value if structure.Direction else None,
                    "bos": structure.BOS,
                    "choch": structure.CHOCH,
                    "timeframe": structure.TimeFrame,
                    "time": stamp,
                    "time_stamp": candle_stamp,
                    "open": candle.Open,
                    "high": candle.High,
                    "low": candle.Low,
                    "close": candle.Close,
                }
            )
        return result
