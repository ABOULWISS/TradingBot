from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from CoreEngineLair.ZoneEngine import ZoneService
from CoreEngineLair.timeframes import normalize_timeframe
from FastAPiLayer.deps import get_db, require_api_key, require_database
from config.settings import get_settings

router = APIRouter(
    prefix="/zones",
    tags=["Zones"],
    dependencies=[Depends(require_api_key), Depends(require_database)],
)


@router.get("")
def list_zones(
    timeframe: str,
    symbol: str | None = None,
    db: Session = Depends(get_db),
):
    chosen = symbol or get_settings().default_symbol
    return ZoneService(db).list_for_chart(chosen, normalize_timeframe(timeframe))
