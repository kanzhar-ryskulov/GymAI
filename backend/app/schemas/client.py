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


class ClientProfileRead(ClientRead):
    weight_kg: float | None = None


class ClientProfileUpdate(BaseModel):
    height_cm: int | None = Field(default=None, ge=120, le=230)
    weight_kg: float | None = Field(default=None, gt=20, le=400)
    goal: str | None = Field(default=None, pattern="^(weight_loss|muscle_gain|endurance|maintenance)$")
    level: str | None = Field(default=None, pattern="^(beginner|intermediate|advanced)$")
    days_per_week: int | None = Field(default=None, ge=1, le=7)


class AdminMembershipSummary(BaseModel):
    id: int
    name: str
    start_date: date
    end_date: date
    status: str
    renewed: bool


class AdminVisitSummary(BaseModel):
    visited_at: datetime
    duration_minutes: int


class AdminClientRead(ClientRead):
    email: str
    membership: AdminMembershipSummary | None
    last_visit: AdminVisitSummary | None


class AdminClientPage(BaseModel):
    items: list[AdminClientRead]
    total: int
    limit: int
    offset: int


class AdminClientCreate(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=200)
    birth_date: date
    gender: str = Field(pattern="^(female|male|other)$")
    height_cm: int = Field(ge=120, le=230)
    goal: str = Field(pattern="^(weight_loss|muscle_gain|endurance|maintenance)$")
    level: str = Field(pattern="^(beginner|intermediate|advanced)$")
    days_per_week: int = Field(ge=1, le=7)


class AdminClientUpdate(BaseModel):
    email: str | None = Field(default=None, min_length=5, max_length=255)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    birth_date: date | None = None
    gender: str | None = Field(default=None, pattern="^(female|male|other)$")
    height_cm: int | None = Field(default=None, ge=120, le=230)
    goal: str | None = Field(default=None, pattern="^(weight_loss|muscle_gain|endurance|maintenance)$")
    level: str | None = Field(default=None, pattern="^(beginner|intermediate|advanced)$")
    days_per_week: int | None = Field(default=None, ge=1, le=7)
