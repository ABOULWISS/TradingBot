"""ICT reads the same swing labels as the rest of the bot. It does not send orders."""

from sqlalchemy.orm import Session

from CoreEngineLair.MarketStructureEngine import MarketStructureService
from CoreEngineLair.validate import normalize_symbol
from CoreEngineLair.timeframes import normalize_timeframe


class ICT:
    name = "ICT"

    def evaluate(self, session: Session, symbol: str, timeframe: str) -> dict:
        symbol_name = normalize_symbol(symbol)
        timeframe_name = normalize_timeframe(timeframe)
        trend, labels = MarketStructureService(session).analyze(symbol_name, timeframe_name)
        last = labels[-1] if labels else None
        return {
            "strategy": self.name,
            "symbol": symbol_name,
            "timeframe": timeframe_name,
            "trend": trend,
            "last_structure": last["structure_type"] if last else None,
            "break_of_structure": bool(last and last["bos"]),
            "change_of_character": bool(last and last["choch"]),
            "label_count": len(labels),
        }
