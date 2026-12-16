from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_client
from app.models import BodyMetric, Client, Task, Visit
from app.schemas.gym import BodyMetricRead, ProgressRead

router = APIRouter(prefix="/client", tags=["client progress"])


@router.get("/progress", response_model=ProgressRead)
def get_my_progress(client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    week_start_at = datetime.combine(week_start, time.min)
    next_week_start_at = week_start_at + timedelta(days=7)
    week_tasks = db.query(Task).filter(
        Task.client_id == client.id,
        Task.week_start == week_start,
    )
    total_tasks = week_tasks.count()
    completed_tasks = week_tasks.filter(Task.is_completed.is_(True)).count()
    weight_history = (
        db.query(BodyMetric)
        .filter(BodyMetric.client_id == client.id)
        .order_by(BodyMetric.measured_at, BodyMetric.id)
        .all()
    )
    visits_count = db.query(Visit).filter(Visit.client_id == client.id).count()
    visits_this_week = db.query(Visit).filter(
        Visit.client_id == client.id,
        Visit.visited_at >= week_start_at,
        Visit.visited_at < next_week_start_at,
    ).count()

    return ProgressRead(
        weight_history=[BodyMetricRead.model_validate(metric) for metric in weight_history],
        completed_tasks=completed_tasks,
        total_tasks=total_tasks,
        task_completion_percent=round(completed_tasks / total_tasks * 100, 1) if total_tasks else 0.0,
        visits_count=visits_count,
        visits_this_week=visits_this_week,
    )
