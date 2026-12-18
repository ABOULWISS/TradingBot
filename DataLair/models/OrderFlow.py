from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.sql import func

from DataLair.DatabaseManager.database import Base


class OrderFlow(Base):
    __tablename__ = "order_flow"

    OrderFlowID = Column(Integer, primary_key=True, index=True)
    MarketDataID = Column(Integer, ForeignKey("market_data.MarketDataID"), nullable=False)
    TimeFrame = Column(String(10), nullable=False)
    Timestamp = Column(DateTime(timezone=True), nullable=False)
    EndTimestamp = Column(DateTime(timezone=True), nullable=True)

    # bullish means aggressive buying. bearish means aggressive selling.
    Direction = Column(String(10), nullable=False)
    # imbalance or absorption
    Kind = Column(String(20), nullable=False)

    ZoneHigh = Column(Float, nullable=False)
    ZoneLow = Column(Float, nullable=False)
    Delta = Column(Float, nullable=True)
    DeltaRatio = Column(Float, nullable=True)

    IsMitigated = Column(Boolean, default=False)
    IsBroken = Column(Boolean, default=False)
    CreatedAt = Column(DateTime(timezone=True), server_default=func.now())
