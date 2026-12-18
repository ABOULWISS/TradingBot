import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from CoreEngineLair.refresh import refresh_market
from DataLair.DatabaseManager.database import ensure_schema
from FastAPiLayer.ExecutionApiLayer import router as execution_router
from FastAPiLayer.ExecutionApiLayer import shutdown_terminal
from FastAPiLayer.MarketData import StreamSupervisor
from FastAPiLayer.MarketData import router as market_data_router
from FastAPiLayer.MarketStructureAPI import router as market_structure_router
from FastAPiLayer.SetupAPI import router as setup_router
from FastAPiLayer.StrategyAPI import router as strategy_router
from FastAPiLayer.ZoneAPI import router as zone_router
from config.logging_setup import setup_logging
from config.settings import get_settings

logger = logging.getLogger("tradingbot.api")
SAFE_VALUE_ERRORS = {"Invalid symbol", "Invalid timeframe"}
SAFE_RUNTIME_ERRORS = {"Market data source is unavailable"}


async def _maintenance(stop: asyncio.Event) -> None:
    settings = get_settings()
    while not stop.is_set():
        try:
            await asyncio.wait_for(stop.wait(), timeout=settings.structure_interval_seconds)
        except asyncio.TimeoutError:
            if stop.is_set():
                return
            try:
                await asyncio.to_thread(refresh_market)
            except Exception:
                logger.exception("scheduled refresh failed")


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.db_ok = False
    app.state.supervisor = StreamSupervisor()
    stop = asyncio.Event()
    app.state.stop = stop
    try:
        await asyncio.to_thread(ensure_schema)
        app.state.db_ok = True
    except Exception:
        logger.exception("database schema check failed")

    maintenance = asyncio.create_task(_maintenance(stop))
    if app.state.db_ok:
        try:
            await asyncio.wait_for(asyncio.to_thread(refresh_market), timeout=120)
        except Exception:
            logger.exception("initial market refresh failed")
    try:
        yield
    finally:
        stop.set()
        maintenance.cancel()
        await asyncio.gather(maintenance, return_exceptions=True)
        await app.state.supervisor.shutdown()
        shutdown_terminal()


def create_app() -> FastAPI:
    setup_logging()
    settings = get_settings()
    app = FastAPI(title="Trading Bot", version="1.0.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-API-Key"],
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.exception_handler(ValueError)
    async def value_error_handler(_request: Request, exc: ValueError):
        detail = str(exc) if str(exc) in SAFE_VALUE_ERRORS else "Invalid request"
        if detail == "Invalid request":
            logger.exception("rejected request")
        return JSONResponse(status_code=400, content={"detail": detail})

    @app.exception_handler(RuntimeError)
    async def runtime_error_handler(_request: Request, exc: RuntimeError):
        detail = str(exc) if str(exc) in SAFE_RUNTIME_ERRORS else "Internal server error"
        status = 502 if detail in SAFE_RUNTIME_ERRORS else 500
        logger.error("request failed: %s", detail)
        return JSONResponse(status_code=status, content={"detail": detail})

    @app.get("/health")
    def health():
        return {
            "status": "ok",
            "database": bool(getattr(app.state, "db_ok", False)),
            "trading_configured": get_settings().trading_configured,
        }

    app.include_router(market_data_router)
    app.include_router(market_structure_router)
    app.include_router(strategy_router)
    app.include_router(zone_router)
    app.include_router(setup_router)
    app.include_router(execution_router)
    return app


app = create_app()
