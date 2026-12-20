from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ExerciseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    muscle_group: str
    difficulty: str
    description: str


class WorkoutItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sets: int
    repetitions: int
    rest_seconds: int
    exercise: ExerciseRead


class WorkoutDayRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    day_of_week: int
    title: str
    workout_items: list[WorkoutItemRead]


class MealPlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    calories: int
    protein_grams: float
    fat_grams: float
    carbs_grams: float
    menu_example: str


class ProgramRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    client_id: int
    name: str
    goal: str
    fitness_level: str
    version: int
    is_active: bool
    assigned_by_user_id: int | None = None
    created_at: datetime
    workout_days: list[WorkoutDayRead]
    meal_plans: list[MealPlanRead]
