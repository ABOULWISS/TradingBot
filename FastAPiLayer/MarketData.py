import asyncio
import json
import logging
from collections import defaultdict

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect

from DataLair.MarketData import MarketDataCollector
from CoreEngineLair.MarketDataEngine import MarketDataEngine, persist_closed_candle
from CoreEngineLair.price_stream import stream_klines
from CoreEngineLair.markets import list_markets
from CoreEngineLair.timeframes import normalize_timeframe
from CoreEngineLair.validate import normalize_symbol
from FastAPiLayer.deps import get_db, require_api_key, require_database
from FastAPiLayer.security import api_key_is_valid
from config.settings import get_settings
from sqlalchemy.orm import Session

logger = logging.getLogger("tradingbot.api.market")

router = APIRouter()
protected = APIRouter(dependencies=[Depends(require_api_key), Depends(require_database)])


class ConnectionManager:
    def __init__(self):
        self.rooms: dict[tuple[str, str], set[WebSocket]] = defaultdict(set)
        self.lock = asyncio.Lock()

    async def add(self, key: tuple[str, str], socket: WebSocket) -> None:
        async with self.lock:
            self.rooms[key].add(socket)

    async def discard(self, key: tuple[str, str], socket: WebSocket) -> bool:
        async with self.lock:
            room = self.rooms.get(key)
            if not room:
                return True
            room.discard(socket)
            if room:
                return False
            self.rooms.pop(key, None)
            return True

    async def broadcast(self, key: tuple[str, str], payload: dict) -> None:
        async with self.lock:
            sockets = list(self.rooms.get(key, ()))
        for socket in sockets:
            try:
                await socket.send_json(payload)
            except Exception:
                await self.discard(key, socket)


class StreamSupervisor:
    def __init__(self):
        self.manager = ConnectionManager()
        self.tasks: dict[tuple[str, str], asyncio.Task] = {}
        self.lock = asyncio.Lock()

    async def subscribe(self, socket: WebSocket, symbol: str, timeframe: str) -> None:
        key = (symbol, timeframe)
        async with self.lock:
            await self.manager.add(key, socket)
            if key not in self.tasks:
                self.tasks[key] = asyncio.create_task(self._run(key))

    async def unsubscribe(self, socket: WebSocket, symbol: str, timeframe: str) -> None:
        key = (symbol, timeframe)
        task = None
        async with self.lock:
            empty = await self.manager.discard(key, socket)
            if empty:
                task = self.tasks.pop(key, None)
        if task:
            task.cancel()

    async def shutdown(self) -> None:
        async with self.lock:
            tasks = list(self.tasks.values())
            self.tasks.clear()
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _run(self, key: tuple[str, str]) -> None:
        symbol, timeframe = key
        try:
            async for candle in stream_klines(symbol, timeframe):
                await self.manager.broadcast(key, candle)
                if candle.get("closed") and candle.get("source") == "binance":
                    await asyncio.to_thread(persist_closed_candle, symbol, timeframe, candle)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("price stream stopped for %s %s", symbol, timeframe)


def _symbol(symbol: str | None) -> str:
    return normalize_symbol(symbol or get_settings().default_symbol)


@protected.get("/markets")
def markets():
    return {"markets": list_markets()}


@protected.get("/collect")
def collect_market_data(
    timeframe: str,
    symbol: str | None = None,
    limit: int = Query(500, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    engine = MarketDataEngine(db, _symbol(symbol), normalize_timeframe(timeframe))
    return engine.collect(limit)


@protected.post("/store")
def store_market_data(
    timeframe: str,
    symbol: str | None = None,
    limit: int = Query(500, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    engine = MarketDataEngine(db, _symbol(symbol), normalize_timeframe(timeframe))
    return engine.store(limit)


@protected.get("/getall")
def get_all_market_data(
    symbol: str | None = None,
    timeframe: str = "1m",
    limit: int = Query(1000, ge=1, le=5000),
    db: Session = Depends(get_db),
):
    engine = MarketDataEngine(db, _symbol(symbol), normalize_timeframe(timeframe))
    return engine.list_candles(limit)


@protected.get("/getbyid/{data_id}")
def get_market_data_by_id(data_id: int, db: Session = Depends(get_db)):
    return MarketDataCollector(db).get_by_id(data_id)


@protected.get("/getallpertf")
def get_all_candles_per_tf(
    tf: str,
    symbol: str | None = None,
    limit: int = Query(3000, ge=1, le=5000),
    db: Session = Depends(get_db),
):
    engine = MarketDataEngine(db, _symbol(symbol), normalize_timeframe(tf))
    return engine.list_candles(limit)


@router.websocket("/ws/price")
async def ws_price(socket: WebSocket):
    await socket.accept()
    symbol = None
    timeframe = None
    app = socket.scope["app"]
    supervisor: StreamSupervisor | None = getattr(app.state, "supervisor", None)
    try:
        origin = socket.headers.get("origin")
        if origin and origin not in get_settings().cors_origins:
            await socket.close(code=1008)
            return
        if supervisor is None:
            await socket.send_json({"error": "unavailable"})
            await socket.close(code=1011)
            return
        raw = await asyncio.wait_for(socket.receive_text(), timeout=5)
        message = json.loads(raw)
        if not api_key_is_valid(message.get("api_key"), get_settings().api_key):
            await socket.send_json({"error": "unauthorized"})
            await socket.close(code=1008)
            return
        symbol = normalize_symbol(message.get("symbol") or get_settings().default_symbol)
        timeframe = normalize_timeframe(message.get("timeframe") or "1m")
        await supervisor.subscribe(socket, symbol, timeframe)
        while True:
            await socket.receive_text()
    except (WebSocketDisconnect, asyncio.TimeoutError):
        pass
    except (ValueError, json.JSONDecodeError):
        await socket.send_json({"error": "invalid"})
        await socket.close(code=1008)
    finally:
        if supervisor and symbol and timeframe:
            await supervisor.unsubscribe(socket, symbol, timeframe)


router.include_router(protected)
