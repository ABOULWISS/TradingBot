from typing import Literal

from pydantic import BaseModel, Field


class OrderRequest(BaseModel):
    symbol: str = Field(min_length=3, max_length=20)
    side: Literal["buy", "sell"]
    volume: float = Field(gt=0)
    stop_loss: float | None = Field(default=None, gt=0)
    take_profit: float | None = Field(default=None, gt=0)


class CloseRequest(BaseModel):
    symbol: str | None = Field(default=None, min_length=3, max_length=20)
