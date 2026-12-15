from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class RegisterRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=200)
    birth_date: date
    gender: str = Field(pattern="^(female|male|other)$")
    height_cm: int = Field(ge=120, le=230)
    goal: str = Field(pattern="^(weight_loss|muscle_gain|endurance|maintenance)$")
    level: str = Field(pattern="^(beginner|intermediate|advanced)$")
    days_per_week: int = Field(ge=1, le=7)


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    role: str
    registered_at: datetime
