import logging
import threading

from fastapi import APIRouter, Depends, HTTPException

from CoreEngineLair.validate import normalize_symbol
from ExecutionLair.MT5Connector import MT5Connector
from FastAPiLayer.deps import require_api_key
from FastAPiLayer.limiter import RateLimiter
from FastAPiLayer.schemas import CloseRequest, OrderRequest
from config.settings import get_settings

logger = logging.getLogger("tradingbot.execution")

router = APIRouter(
    prefix="/execution",
    tags=["Execution"],
    dependencies=[Depends(require_api_key)],
)

_connector: MT5Connector | None = None
_guard = threading.Lock()
_orders = RateLimiter(limit=5, window_seconds=60)


def _terminal() -> MT5Connector:
    global _connector
    settings = get_settings()
    if not settings.trading_configured:
        raise HTTPException(status_code=503, detail="Trading terminal is not configured")
    with _guard:
        if _connector is None:
            try:
                _connector = MT5Connector(
                    account=settings.mt5_account,
                    password=settings.mt5_password,
                    server=settings.mt5_server,
                )
            except Exception:
                logger.exception("terminal login failed")
                raise HTTPException(status_code=503, detail="Terminal login failed")
        return _connector


def shutdown_terminal() -> None:
    global _connector
    with _guard:
        if _connector is not None:
            _connector.shutdown()
            _connector = None


@router.post("/order")
def place_order(body: OrderRequest):
    if not _orders.allow():
        raise HTTPException(status_code=429, detail="Too many orders")
    settings = get_settings()
    if body.volume > settings.max_order_volume:
        raise HTTPException(status_code=400, detail="Volume exceeds the configured maximum")
    symbol = normalize_symbol(body.symbol)
    result = _terminal().send_market_order(
        symbol,
        body.side,
        body.volume,
        sl=body.stop_loss,
        tp=body.take_profit,
    )
    if not result.get("ok"):
        raise HTTPException(status_code=502, detail="Order was rejected")
    return {"status": "ok", "retcode": result["retcode"], "symbol": symbol, "side": body.side}


@router.post("/close")
def close_positions(body: CloseRequest):
    if not _orders.allow():
        raise HTTPException(status_code=429, detail="Too many orders")
    symbol = normalize_symbol(body.symbol) if body.symbol else None
    closed = _terminal().close_all_positions(symbol)
    return {"status": "ok", "closed": closed}
