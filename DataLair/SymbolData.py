from sqlalchemy.orm import Session

from DataLair.models.Symbol import Symbol


class SymbolRepository:
    def __init__(self, session: Session):
        self.session = session

    def get(self, name: str) -> Symbol | None:
        return self.session.query(Symbol).filter_by(Name=name).first()

    def get_or_create(self, name: str) -> Symbol:
        if not name:
            raise ValueError("Invalid symbol")
        symbol = self.get(name)
        if symbol:
            return symbol
        symbol = Symbol(Name=name)
        self.session.add(symbol)
        self.session.commit()
        self.session.refresh(symbol)
        return symbol

    def list_names(self) -> list[str]:
        rows = self.session.query(Symbol).order_by(Symbol.Name.asc()).all()
        return [row.Name for row in rows]


class SymbolData(SymbolRepository):
    """Name kept for existing imports."""
