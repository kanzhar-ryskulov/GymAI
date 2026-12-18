from datetime import datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_client
from app.models import Client, Program, WorkoutCompletion, WorkoutDay
from app.schemas.workout import WorkoutCompletionRead, WorkoutCompletionUpdate

router = APIRouter(prefix="/client", tags=["client workout tracking"])


@router.get("/workout-completions", response_model=list[WorkoutCompletionRead])
def list_workout_completions(
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    return (
        db.query(WorkoutCompletion)
        .filter(WorkoutCompletion.client_id == client.id)
        .order_by(WorkoutCompletion.completed_at.desc(), WorkoutCompletion.id.desc())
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

    today_start = datetime.combine(datetime.now().date(), time.min)
    tomorrow_start = today_start + timedelta(days=1)
    today_completion = (
        db.query(WorkoutCompletion)
        .filter(
            WorkoutCompletion.client_id == client.id,
            WorkoutCompletion.workout_day_id == workout_day.id,
            WorkoutCompletion.completed_at >= today_start,
            WorkoutCompletion.completed_at < tomorrow_start,
        )
        .order_by(WorkoutCompletion.id.desc())
        .first()
    )

    if payload.completed and today_completion is None:
        db.add(WorkoutCompletion(
            client_id=client.id,
            program_id=workout_day.program_id,
            workout_day_id=workout_day.id,
        ))
    elif not payload.completed and today_completion is not None:
        db.delete(today_completion)

    db.commit()
    return Response(status_code=204)
