from sqlalchemy.orm import Session

from DataLair.models.Fibonachi import Fibonacci


class FibonacciRepository:
    def __init__(self, session: Session):
        self.session = session

    def add(self, *, market_structure_id: int, liquidity_id: int, is_valid: bool = False) -> dict:
        row = Fibonacci(
            MarketStructureID=market_structure_id,
            LiquidityID=liquidity_id,
            IsValid=is_valid,
        )
        self.session.add(row)
        self.session.commit()
        self.session.refresh(row)
        return self.public_view(row)

    def list_for_structure(self, market_structure_id: int) -> list[dict]:
        rows = (
            self.session.query(Fibonacci)
            .filter(Fibonacci.MarketStructureID == market_structure_id)
            .order_by(Fibonacci.FibonacciID.asc())
            .all()
        )
        return [self.public_view(row) for row in rows]

    def set_valid(self, fibonacci_id: int, is_valid: bool) -> bool:
        row = self.session.query(Fibonacci).filter(Fibonacci.FibonacciID == fibonacci_id).first()
        if row is None:
            return False
        row.IsValid = is_valid
        self.session.commit()
        return True

    @staticmethod
    def public_view(row: Fibonacci) -> dict:
        return {
            "fibonacci_id": row.FibonacciID,
            "market_structure_id": row.MarketStructureID,
            "liquidity_id": row.LiquidityID,
            "is_valid": row.IsValid,
        }
