from fastapi import Depends, Header, HTTPException, Request

from DataLair.DatabaseManager.database import get_db
from FastAPiLayer.security import api_key_is_valid
from config.settings import get_settings

__all__ = ["get_db", "require_api_key", "require_database"]


def require_api_key(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> None:
    settings = get_settings()
    if not settings.api_key:
        raise HTTPException(status_code=503, detail="Server authentication is not configured")
    if not api_key_is_valid(x_api_key, settings.api_key):
        raise HTTPException(status_code=401, detail="Unauthorized")


def require_database(request: Request) -> None:
    if not getattr(request.app.state, "db_ok", False):
        raise HTTPException(status_code=503, detail="Database is unavailable")
