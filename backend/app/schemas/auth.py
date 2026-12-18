from datetime import date, datetime

import base64

from pydantic import BaseModel, ConfigDict, Field, field_validator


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
    full_name: str
    avatar_data: str | None = None


class AccountUpdate(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    avatar_data: str | None = Field(default=None, max_length=600_000)
    current_password: str | None = Field(default=None, min_length=8, max_length=128)
    new_password: str | None = Field(default=None, min_length=8, max_length=128)

    @field_validator("avatar_data")
    @classmethod
    def validate_avatar(cls, value: str | None) -> str | None:
        if value is None:
            return value
        try:
            header, encoded = value.split(",", 1)
            if header not in {"data:image/jpeg;base64", "data:image/png;base64", "data:image/webp;base64"}:
                raise ValueError
            decoded = base64.b64decode(encoded, validate=True)
            if not decoded or len(decoded) > 400_000:
                raise ValueError
        except (ValueError, TypeError):
            raise ValueError("Avatar must be a JPEG, PNG, or WebP image up to 400 KB")
        return value
