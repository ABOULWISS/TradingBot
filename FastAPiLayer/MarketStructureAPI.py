from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from CoreEngineLair.MarketStructureEngine import MarketStructureService
from CoreEngineLair.timeframes import normalize_timeframe
from FastAPiLayer.deps import get_db, require_api_key, require_database
from config.settings import get_settings

router = APIRouter(
    prefix="/market-structure",
    tags=["Market Structure"],
    dependencies=[Depends(require_api_key), Depends(require_database)],
)


def _symbol(symbol: str | None) -> str:
    return symbol or get_settings().default_symbol


@router.post("/storepertimeframe")
def store_market_structure_pertimeframe(
    timeframe: str,
    symbol: str | None = None,
    db: Session = Depends(get_db),
):
    count = MarketStructureService(db).store_for_timeframe(_symbol(symbol), normalize_timeframe(timeframe))
    return {"status": "ok", "processed_labels": count}


@router.get("/allPertimeframe")
def get_all_labels_per_time(
    timeframe: str,
    symbol: str | None = None,
    limit: int = Query(1000, ge=1, le=5000),
    db: Session = Depends(get_db),
):
    return MarketStructureService(db).list_for_timeframe(
        _symbol(symbol),
        normalize_timeframe(timeframe),
        limit,
    )
