from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_client
from app.models import Client, ClientTrainingSchedule, Program, WorkoutCompletion, WorkoutDay
from app.schemas.workout import (
    TrainingScheduleRead,
    TrainingScheduleUpdate,
    WorkoutCompletionRead,
    WorkoutCompletionUpdate,
)

router = APIRouter(prefix="/client", tags=["client workout tracking"])


def _local_today() -> date:
    try:
        return datetime.now(ZoneInfo("Asia/Almaty")).date()
    except ZoneInfoNotFoundError:
        return datetime.now(timezone(timedelta(hours=5))).date()


def _default_weekdays(count: int) -> list[int]:
    return [1 + index * 7 // count for index in range(count)] if count else []


@router.get("/training-schedule", response_model=TrainingScheduleRead)
def get_training_schedule(
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    schedule = db.query(ClientTrainingSchedule).filter(ClientTrainingSchedule.client_id == client.id).one_or_none()
    weekdays = sorted(schedule.weekdays) if schedule else []
    weekdays = [day for day in weekdays if 1 <= day <= 7]
    if len(weekdays) != client.days_per_week:
        preferred = weekdays[:client.days_per_week]
        preferred.extend(day for day in _default_weekdays(client.days_per_week) if day not in preferred)
        weekdays = sorted(preferred[:client.days_per_week])
    if schedule is not None and schedule.weekdays != weekdays:
        schedule.weekdays = weekdays
        db.commit()
    return {"weekdays": weekdays, "is_saved": schedule is not None}


@router.put("/training-schedule", response_model=TrainingScheduleRead)
def save_training_schedule(
    payload: TrainingScheduleUpdate,
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    if len(payload.weekdays) != client.days_per_week:
        raise HTTPException(
            status_code=422,
            detail=f"Choose exactly {client.days_per_week} training days",
        )
    schedule = db.query(ClientTrainingSchedule).filter(ClientTrainingSchedule.client_id == client.id).one_or_none()
    if schedule is not None and sorted(schedule.weekdays) != payload.weekdays and _local_today().isoweekday() != 7:
        raise HTTPException(status_code=409, detail="Training schedule can only be changed on Sundays")
    if schedule is None:
        schedule = ClientTrainingSchedule(client_id=client.id, weekdays=payload.weekdays)
        db.add(schedule)
    else:
        schedule.weekdays = payload.weekdays
    db.commit()
    return {"weekdays": payload.weekdays, "is_saved": True}


@router.get("/workout-completions", response_model=list[WorkoutCompletionRead])
def list_workout_completions(
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    return (
        db.query(WorkoutCompletion)
        .filter(WorkoutCompletion.client_id == client.id)
        .order_by(WorkoutCompletion.completed_on.desc(), WorkoutCompletion.id.desc())
        .all()
    )


@router.patch("/workout-days/{workout_day_id}/completion", status_code=204)
def update_workout_completion(
    workout_day_id: int,
    payload: WorkoutCompletionUpdate,
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    workout_day = (
        db.query(WorkoutDay)
        .join(Program, Program.id == WorkoutDay.program_id)
        .filter(
            WorkoutDay.id == workout_day_id,
            Program.client_id == client.id,
            Program.is_active.is_(True),
        )
        .one_or_none()
    )
    if workout_day is None:
        raise HTTPException(status_code=404, detail="Workout day not found")

    today = _local_today()
    if payload.completed_on != today:
        raise HTTPException(status_code=422, detail="A workout can only be marked on its scheduled day")
    if not payload.completed:
        raise HTTPException(status_code=422, detail="A completed workout cannot be unmarked")

    schedule = db.query(ClientTrainingSchedule).filter(ClientTrainingSchedule.client_id == client.id).one_or_none()
    weekdays = sorted(schedule.weekdays) if schedule else []
    if today.isoweekday() not in weekdays:
        raise HTTPException(status_code=422, detail="Today is not in your training schedule")

    program_days = (
        db.query(WorkoutDay)
        .filter(WorkoutDay.program_id == workout_day.program_id)
        .order_by(WorkoutDay.day_of_week, WorkoutDay.id)
        .all()
    )
    scheduled_index = weekdays.index(today.isoweekday())
    if scheduled_index >= len(program_days) or program_days[scheduled_index].id != workout_day.id:
        raise HTTPException(status_code=422, detail="This workout is not scheduled for today")
    today_completion = (
        db.query(WorkoutCompletion)
        .filter(
            WorkoutCompletion.client_id == client.id,
            WorkoutCompletion.workout_day_id == workout_day.id,
            WorkoutCompletion.completed_on == payload.completed_on,
        )
        .order_by(WorkoutCompletion.id.desc())
        .first()
    )

    if today_completion is None:
        db.add(WorkoutCompletion(
            client_id=client.id,
            program_id=workout_day.program_id,
            workout_day_id=workout_day.id,
            completed_on=payload.completed_on,
        ))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            # A repeated request from another tab may have inserted it first.
            existing = db.query(WorkoutCompletion).filter(
                WorkoutCompletion.client_id == client.id,
                WorkoutCompletion.workout_day_id == workout_day.id,
                WorkoutCompletion.completed_on == payload.completed_on,
            ).one_or_none()
            if existing is None:
                raise
    return Response(status_code=204)
