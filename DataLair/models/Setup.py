from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.sql import func

from DataLair.DatabaseManager.database import Base


class Setup(Base):
    __tablename__ = "setups"

    SetupID = Column(Integer, primary_key=True, index=True)
    SymbolID = Column(Integer, ForeignKey("symbol.SymbolID"), nullable=False)
    MarketDataID = Column(Integer, ForeignKey("market_data.MarketDataID"), nullable=True)
    TimeFrame = Column(String(10), nullable=False)
    Direction = Column(String(10), nullable=False)
    Status = Column(String(12), nullable=False)

    Timestamp = Column(DateTime(timezone=True), nullable=False)
    EndTimestamp = Column(DateTime(timezone=True), nullable=True)
    OteTimestamp = Column(DateTime(timezone=True), nullable=True)
    SweptTimestamp = Column(DateTime(timezone=True), nullable=True)

    Entry = Column(Float, nullable=False)
    StopLoss = Column(Float, nullable=False)
    TakeProfit = Column(Float, nullable=False)
    OteHigh = Column(Float, nullable=False)
    OteLow = Column(Float, nullable=False)
    Equilibrium = Column(Float, nullable=False)
    FvgHigh = Column(Float, nullable=False)
    FvgLow = Column(Float, nullable=False)
    SweptPrice = Column(Float, nullable=False)
    SweptSide = Column(String(12), nullable=False)
    RewardRisk = Column(Float, nullable=False)

    CreatedAt = Column(DateTime(timezone=True), server_default=func.now())
