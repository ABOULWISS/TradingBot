from sqlalchemy.orm import Session

from DataLair.models.MarketDataModel import MarketData
from DataLair.models.OrderBlock import DirectionType, OrderBlock
from DataLair.models.OrderFlow import OrderFlow
from DataLair.timeutil import to_unix_seconds, to_utc_datetime


class ZoneRepository:
    def __init__(self, session: Session):
        self.session = session

    def replace_timeframe(self, symbol_id: int, timeframe: str, blocks: list[dict], flows: list[dict]) -> dict:
        candle_ids = [
            row[0]
            for row in self.session.query(MarketData.MarketDataID)
            .filter(MarketData.SymbolID == symbol_id, MarketData.TimeFrame == timeframe)
            .all()
        ]
        if candle_ids:
            self.session.query(OrderBlock).filter(OrderBlock.MarketDataID.in_(candle_ids)).delete(
                synchronize_session=False
            )
            self.session.query(OrderFlow).filter(OrderFlow.MarketDataID.in_(candle_ids)).delete(
                synchronize_session=False
            )

        for block in blocks:
            self.session.add(
                OrderBlock(
                    MarketDataID=int(block["market_data_id"]),
                    TimeFrame=timeframe,
                    Timestamp=to_utc_datetime(block["time"]),
                    EndTimestamp=to_utc_datetime(block["end_time"]) if block.get("end_time") else None,
                    OpenAt=block["open"],
                    CloseAt=block["close"],
                    High=block["high"],
                    Low=block["low"],
                    ZoneHigh=block["zone_high"],
                    ZoneLow=block["zone_low"],
                    Direction=DirectionType(block["direction"]),
                    IsMitigated=bool(block["mitigated"]),
                    IsBroken=bool(block["broken"]),
                    IsValid=not block["broken"],
                )
            )
        for flow in flows:
            self.session.add(
                OrderFlow(
                    MarketDataID=int(flow["market_data_id"]),
                    TimeFrame=timeframe,
                    Timestamp=to_utc_datetime(flow["time"]),
                    EndTimestamp=to_utc_datetime(flow["end_time"]) if flow.get("end_time") else None,
                    Direction=flow["direction"],
                    Kind=flow["kind"],
                    ZoneHigh=flow["zone_high"],
                    ZoneLow=flow["zone_low"],
                    Delta=flow.get("delta"),
                    DeltaRatio=flow.get("ratio"),
                    IsMitigated=bool(flow["mitigated"]),
                    IsBroken=bool(flow["broken"]),
                )
            )
        self.session.commit()
        return {"order_blocks": len(blocks), "order_flow": len(flows)}

    def list_for_chart(self, symbol_id: int, timeframes: tuple[str, ...], limit: int = 48) -> dict:
        blocks = (
            self.session.query(OrderBlock)
            .join(MarketData, OrderBlock.MarketDataID == MarketData.MarketDataID)
            .filter(
                MarketData.SymbolID == symbol_id,
                OrderBlock.TimeFrame.in_(timeframes),
                OrderBlock.IsBroken.is_(False),
                OrderBlock.IsValid.is_(True),
            )
            .order_by(OrderBlock.Timestamp.desc())
            .limit(limit)
            .all()
        )
        flows = (
            self.session.query(OrderFlow)
            .join(MarketData, OrderFlow.MarketDataID == MarketData.MarketDataID)
            .filter(
                MarketData.SymbolID == symbol_id,
                OrderFlow.TimeFrame.in_(timeframes),
                OrderFlow.IsBroken.is_(False),
            )
            .order_by(OrderFlow.Timestamp.desc())
            .limit(limit)
            .all()
        )
        return {
            "order_blocks": [self._block(row) for row in reversed(blocks)],
            "order_flow": [self._flow(row) for row in reversed(flows)],
        }

    @staticmethod
    def _block(row: OrderBlock) -> dict:
        return {
            "id": row.OrderBlockID,
            "kind": "order_block",
            "timeframe": row.TimeFrame,
            "direction": row.Direction.value if row.Direction else None,
            "time": to_unix_seconds(row.Timestamp),
            "end_time": to_unix_seconds(row.EndTimestamp) if row.EndTimestamp else None,
            "high": row.ZoneHigh if row.ZoneHigh is not None else row.High,
            "low": row.ZoneLow if row.ZoneLow is not None else row.Low,
            "mitigated": bool(row.IsMitigated),
        }

    @staticmethod
    def _flow(row: OrderFlow) -> dict:
        return {
            "id": row.OrderFlowID,
            "kind": "order_flow",
            "flow": row.Kind,
            "timeframe": row.TimeFrame,
            "direction": row.Direction,
            "time": to_unix_seconds(row.Timestamp),
            "end_time": to_unix_seconds(row.EndTimestamp) if row.EndTimestamp else None,
            "high": row.ZoneHigh,
            "low": row.ZoneLow,
            "mitigated": bool(row.IsMitigated),
        }
