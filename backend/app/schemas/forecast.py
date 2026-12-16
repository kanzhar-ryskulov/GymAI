from datetime import date, datetime

from pydantic import BaseModel, Field


class ForecastPointRead(BaseModel):
    date: date
    visits: float = Field(ge=0)
    revenue: float = Field(ge=0)


class ForecastMetricRead(BaseModel):
    mae: float = Field(ge=0)
    mape_percent: float | None = Field(ge=0)
    mape_nonzero_days: int = Field(ge=0)


class ForecastRead(BaseModel):
    generated_at: datetime
    history_start: date
    history_end: date
    history_days: int
    validation_days: int
    metrics: dict[str, ForecastMetricRead]
    forecast: list[ForecastPointRead]
