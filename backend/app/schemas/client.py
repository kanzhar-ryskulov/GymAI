from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class ClientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    full_name: str
    birth_date: date
    gender: str
    height_cm: int
    goal: str
    level: str
    days_per_week: int
    created_at: datetime


class ClientUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    birth_date: date | None = None
    gender: str | None = Field(default=None, pattern="^(female|male|other)$")
    height_cm: int | None = Field(default=None, ge=120, le=230)
    goal: str | None = Field(default=None, pattern="^(weight_loss|muscle_gain|endurance|maintenance)$")
    level: str | None = Field(default=None, pattern="^(beginner|intermediate|advanced)$")
    days_per_week: int | None = Field(default=None, ge=1, le=7)
