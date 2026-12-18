from sqlalchemy.orm import Session

from DataLair.models.Setup import Setup
from DataLair.timeutil import to_unix_seconds, to_utc_datetime


class SetupRepository:
    def __init__(self, session: Session):
        self.session = session

    def replace_timeframe(self, symbol_id: int, timeframe: str, setup: dict | None) -> int:
        self.session.query(Setup).filter(
            Setup.SymbolID == symbol_id,
            Setup.TimeFrame == timeframe,
        ).delete(synchronize_session=False)
        if setup is not None:
            self.session.add(
                Setup(
                    SymbolID=symbol_id,
                    MarketDataID=setup.get("market_data_id"),
                    TimeFrame=timeframe,
                    Direction=setup["direction"],
                    Status=setup["status"],
                    Timestamp=to_utc_datetime(setup["time"]),
                    EndTimestamp=to_utc_datetime(setup["end_time"]) if setup.get("end_time") else None,
                    OteTimestamp=to_utc_datetime(setup["ote_time"]) if setup.get("ote_time") else None,
                    SweptTimestamp=to_utc_datetime(setup["swept_time"]) if setup.get("swept_time") else None,
                    Entry=setup["entry"],
                    StopLoss=setup["stop"],
                    TakeProfit=setup["target"],
                    OteHigh=setup["ote_high"],
                    OteLow=setup["ote_low"],
                    Equilibrium=setup["equilibrium"],
                    FvgHigh=setup["fvg_high"],
                    FvgLow=setup["fvg_low"],
                    SweptPrice=setup["swept_price"],
                    SweptSide=setup["swept_side"],
                    RewardRisk=setup["reward_risk"],
                )
            )
        self.session.commit()
        return 0 if setup is None else 1

    def list_for_chart(self, symbol_id: int, timeframes: tuple[str, ...]) -> list[dict]:
        rows = (
            self.session.query(Setup)
            .filter(Setup.SymbolID == symbol_id, Setup.TimeFrame.in_(timeframes))
            .order_by(Setup.Timestamp.asc())
            .all()
        )
        return [self._public(row) for row in rows]

    @staticmethod
    def _public(row: Setup) -> dict:
        return {
            "id": row.SetupID,
            "timeframe": row.TimeFrame,
            "direction": row.Direction,
            "status": row.Status,
            "time": to_unix_seconds(row.Timestamp),
            "end_time": to_unix_seconds(row.EndTimestamp) if row.EndTimestamp else None,
            "ote_time": to_unix_seconds(row.OteTimestamp) if row.OteTimestamp else None,
            "swept_time": to_unix_seconds(row.SweptTimestamp) if row.SweptTimestamp else None,
            "entry": row.Entry,
            "stop": row.StopLoss,
            "target": row.TakeProfit,
            "ote_high": row.OteHigh,
            "ote_low": row.OteLow,
            "equilibrium": row.Equilibrium,
            "fvg_high": row.FvgHigh,
            "fvg_low": row.FvgLow,
            "swept_price": row.SweptPrice,
            "swept_side": row.SweptSide,
            "reward_risk": row.RewardRisk,
        }
