from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, field_validator


class TrainingScheduleRead(BaseModel):
    weekdays: list[int]
    is_saved: bool


class TrainingScheduleUpdate(BaseModel):
    weekdays: list[int]

    @field_validator("weekdays")
    @classmethod
    def validate_weekdays(cls, value: list[int]) -> list[int]:
        if any(day < 1 or day > 7 for day in value):
            raise ValueError("Weekdays must be between 1 and 7")
        if len(set(value)) != len(value):
            raise ValueError("Weekdays must be unique")
        return sorted(value)


class WorkoutCompletionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    client_id: int
    program_id: int
    workout_day_id: int
    completed_on: date
    logged_at: datetime


class WorkoutCompletionUpdate(BaseModel):
    completed: bool
    completed_on: date
