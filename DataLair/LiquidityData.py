from sqlalchemy.orm import Session

from DataLair.models.Liquidity import Liquidity, LiquiditySideType, LiquidityTypeEnum


class LiquidityRepository:
    def __init__(self, session: Session):
        self.session = session

    def add(
        self,
        *,
        market_structure_id: int,
        market_data_id: int | None,
        liquidity_type: str,
        zone_high: float,
        zone_low: float,
        side: str,
    ) -> dict:
        if zone_high < zone_low:
            raise ValueError("Invalid request")
        zone = Liquidity(
            MarketStructureID=market_structure_id,
            MarketDataID=market_data_id,
            LiquidityType=LiquidityTypeEnum(liquidity_type),
            ZoneHigh=zone_high,
            ZoneLow=zone_low,
            LiquiditySide=LiquiditySideType(side),
        )
        self.session.add(zone)
        self.session.commit()
        self.session.refresh(zone)
        return self.public_view(zone)

    def list_open(self, limit: int = 200) -> list[dict]:
        rows = (
            self.session.query(Liquidity)
            .filter(Liquidity.IsTaken.is_(False))
            .order_by(Liquidity.LiquidityID.desc())
            .limit(limit)
            .all()
        )
        return [self.public_view(row) for row in rows]

    def mark_taken(self, liquidity_id: int) -> bool:
        zone = self.session.query(Liquidity).filter(Liquidity.LiquidityID == liquidity_id).first()
        if zone is None:
            return False
        zone.IsTaken = True
        self.session.commit()
        return True

    @staticmethod
    def public_view(zone: Liquidity) -> dict:
        return {
            "liquidity_id": zone.LiquidityID,
            "market_structure_id": zone.MarketStructureID,
            "market_data_id": zone.MarketDataID,
            "type": zone.LiquidityType.value,
            "side": zone.LiquiditySide.value,
            "zone_high": zone.ZoneHigh,
            "zone_low": zone.ZoneLow,
            "is_taken": zone.IsTaken,
        }
