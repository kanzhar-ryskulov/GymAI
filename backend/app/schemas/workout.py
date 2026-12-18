from datetime import datetime

from pydantic import BaseModel, ConfigDict


class WorkoutCompletionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    client_id: int
    program_id: int
    workout_day_id: int
    completed_at: datetime


class WorkoutCompletionUpdate(BaseModel):
    completed: bool
