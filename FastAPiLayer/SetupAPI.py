from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from CoreEngineLair.SetupEngine import SetupService
from CoreEngineLair.timeframes import normalize_timeframe
from FastAPiLayer.deps import get_db, require_api_key, require_database
from config.settings import get_settings

router = APIRouter(
    prefix="/setups",
    tags=["Setups"],
    dependencies=[Depends(require_api_key), Depends(require_database)],
)


@router.get("")
def list_setups(
    timeframe: str,
    symbol: str | None = None,
    db: Session = Depends(get_db),
):
    chosen = symbol or get_settings().default_symbol
    return SetupService(db).list_for_chart(chosen, normalize_timeframe(timeframe))
