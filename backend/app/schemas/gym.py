from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MembershipTypeCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    duration_days: int = Field(ge=1, le=3650)
    price: float = Field(gt=0, allow_inf_nan=False)
    is_active: bool = True

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Name must contain at least 2 non-whitespace characters")
        return value


class MembershipTypeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    duration_days: int | None = Field(default=None, ge=1, le=3650)
    price: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Name must contain at least 2 non-whitespace characters")
        return value


class MembershipTypeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    duration_days: int
    price: float
    is_active: bool


class MembershipRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    client_id: int
    membership_type_id: int
    start_date: date
    end_date: date
    status: str
    renewed: bool


class MembershipPurchaseRequest(BaseModel):
    membership_type_id: int = Field(gt=0)


class PaymentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    client_id: int
    membership_id: int | None
    amount: float
    paid_at: datetime
    description: str


class VisitCreate(BaseModel):
    client_id: int
    duration_minutes: int = Field(default=60, ge=1, le=600)
    visited_at: datetime | None = None


class VisitRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    client_id: int
    visited_at: datetime
    duration_minutes: int
    created_by: int | None


class TaskCreate(BaseModel):
    client_id: int
    program_id: int
    title: str | None = Field(default=None, min_length=2, max_length=160)
    description: str = Field(min_length=2, max_length=2000)
    week_number: int = Field(default=1, ge=1)
    week_start: date


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    client_id: int
    program_id: int
    title: str
    description: str
    week_number: int
    week_start: date
    is_completed: bool
    completed: bool
    completed_at: datetime | None


class PersonalTaskCreate(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=2000)
    due_date: date | None = None
    priority: str = Field(default="normal", pattern="^(low|normal|high)$")


class PersonalTaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    due_date: date | None = None
    priority: str | None = Field(default=None, pattern="^(low|normal|high)$")
    is_completed: bool | None = None


class PersonalTaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    client_id: int
    title: str
    description: str
    due_date: date | None
    priority: str
    is_completed: bool
    created_at: datetime
    completed_at: datetime | None


class BodyMetricCreate(BaseModel):
    measured_at: date
    weight_kg: float = Field(gt=20, le=400)
    body_fat_percent: float | None = Field(default=None, ge=0, le=100)


class BodyMetricRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    client_id: int
    measured_at: date
    weight_kg: float
    body_fat_percent: float | None


class ProgressRead(BaseModel):
    weight_history: list[BodyMetricRead]
    completed_tasks: int
    total_tasks: int
    task_completion_percent: float
    visits_count: int
    visits_this_week: int
