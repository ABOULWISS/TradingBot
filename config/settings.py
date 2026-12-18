import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def _csv(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(",") if item.strip())


@dataclass(frozen=True)
class Settings:
    db_user: str
    db_password: str
    db_host: str
    db_port: str
    db_name: str
    api_key: str
    default_symbol: str
    cors_origins: tuple[str, ...]
    structure_interval_seconds: int
    structure_lookback: int
    mt5_account: int | None
    mt5_password: str
    mt5_server: str
    max_order_volume: float
    log_level: str

    @property
    def trading_configured(self) -> bool:
        return bool(self.mt5_account and self.mt5_password and self.mt5_server)


@lru_cache
def get_settings() -> Settings:
    account = os.getenv("MT5_ACCOUNT", "").strip()
    origins = _csv(
        os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        )
    )
    return Settings(
        db_user=os.getenv("DB_USER", ""),
        db_password=os.getenv("DB_PASSWORD", ""),
        db_host=os.getenv("DB_HOST", "localhost"),
        db_port=os.getenv("DB_PORT", "5432"),
        db_name=os.getenv("DB_NAME", ""),
        api_key=os.getenv("API_KEY", "").strip(),
        default_symbol=os.getenv("DEFAULT_SYMBOL", "BTCUSDT").strip().upper() or "BTCUSDT",
        cors_origins=origins,
        structure_interval_seconds=int(os.getenv("STRUCTURE_INTERVAL_SECONDS", "30")),
        structure_lookback=int(os.getenv("STRUCTURE_LOOKBACK", "2")),
        mt5_account=int(account) if account else None,
        mt5_password=os.getenv("MT5_PASSWORD", ""),
        mt5_server=os.getenv("MT5_SERVER", "").strip(),
        max_order_volume=float(os.getenv("MAX_ORDER_VOLUME", "1.0")),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
    )
