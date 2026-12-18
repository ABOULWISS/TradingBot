from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from CoreEngineLair.Strategies.ICT.ICT import ICT
from CoreEngineLair.timeframes import normalize_timeframe
from FastAPiLayer.deps import get_db, require_api_key, require_database
from config.settings import get_settings

router = APIRouter(
    prefix="/strategy",
    tags=["Strategy"],
    dependencies=[Depends(require_api_key), Depends(require_database)],
)


@router.get("/ict")
def ict_signal(
    timeframe: str,
    symbol: str | None = None,
    db: Session = Depends(get_db),
):
    chosen = symbol or get_settings().default_symbol
    return ICT().evaluate(db, chosen, normalize_timeframe(timeframe))
