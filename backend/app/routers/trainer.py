from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_admin, require_trainer_or_admin
from app.models import BodyMetric, Client, TrainerClientAssignment, User, Visit, WorkoutCompletion
from app.services.auth import hash_password

router = APIRouter(tags=["trainer assistant"])


class TrainerCreate(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    full_name: str = Field(min_length=2, max_length=200)
    password: str = Field(min_length=8, max_length=128)


class AssignmentCreate(BaseModel):
    client_id: int = Field(gt=0)


def _trainer_client(client: Client) -> dict:
    return {"id": client.id, "full_name": client.full_name, "goal": client.goal,
            "level": client.level, "days_per_week": client.days_per_week}


@router.post("/admin/trainers", status_code=status.HTTP_201_CREATED)
def create_trainer(payload: TrainerCreate, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    trainer = User(email=email, password_hash=hash_password(payload.password), role="trainer",
                   display_name=payload.full_name.strip())
    db.add(trainer)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    db.refresh(trainer)
    return {"id": trainer.id, "email": trainer.email, "full_name": trainer.display_name, "role": trainer.role}


@router.get("/admin/trainers")
def list_trainers(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    trainers = db.query(User).filter(User.role == "trainer").order_by(User.display_name, User.id).all()
    return [{"id": trainer.id, "email": trainer.email, "full_name": trainer.display_name,
             "clients": [_trainer_client(assignment.client) for assignment in
                         db.query(TrainerClientAssignment).filter_by(trainer_user_id=trainer.id).all()]}
            for trainer in trainers]


@router.get("/admin/trainers/assignable-clients")
def search_assignable_clients(
    search: str = Query(default="", max_length=200),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    query = db.query(Client).join(User, User.id == Client.user_id)
    term = search.strip()
    if term:
        pattern = f"%{term}%"
        query = query.filter(or_(Client.full_name.ilike(pattern), User.email.ilike(pattern)))
    return [
        {**_trainer_client(client), "email": client.user.email}
        for client in query.order_by(Client.full_name, Client.id).limit(50).all()
    ]


@router.post("/admin/trainers/{trainer_id}/clients", status_code=status.HTTP_201_CREATED)
def assign_client(trainer_id: int, payload: AssignmentCreate, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    trainer = db.get(User, trainer_id)
    client = db.get(Client, payload.client_id)
    if trainer is None or trainer.role != "trainer":
        raise HTTPException(status_code=404, detail="Trainer not found")
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")
    assignment = TrainerClientAssignment(trainer_user_id=trainer_id, client_id=client.id)
    db.add(assignment)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Client is already assigned to this trainer")
    return _trainer_client(client)


@router.delete("/admin/trainers/{trainer_id}/clients/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
def unassign_client(trainer_id: int, client_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    assignment = db.query(TrainerClientAssignment).filter_by(trainer_user_id=trainer_id, client_id=client_id).one_or_none()
    if assignment is None:
        raise HTTPException(status_code=404, detail="Assignment not found")
    db.delete(assignment)
    db.commit()


@router.get("/trainer/clients")
def list_assigned_clients(user: User = Depends(require_trainer_or_admin), db: Session = Depends(get_db)):
    query = db.query(Client).join(TrainerClientAssignment, TrainerClientAssignment.client_id == Client.id)
    if user.role == "trainer":
        query = query.filter(TrainerClientAssignment.trainer_user_id == user.id)
    return [_trainer_client(client) for client in query.order_by(Client.full_name).all()]


@router.get("/trainer/clients/{client_id}/assistant")
def trainer_assistant(client_id: int, user: User = Depends(require_trainer_or_admin), db: Session = Depends(get_db)):
    client = db.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")
    if user.role == "trainer":
        assigned = db.query(TrainerClientAssignment.id).filter_by(trainer_user_id=user.id, client_id=client_id).first()
        if assigned is None:
            raise HTTPException(status_code=403, detail="This client is not assigned to you")

    since = date.today() - timedelta(days=28)
    workouts = db.query(WorkoutCompletion).filter(
        WorkoutCompletion.client_id == client_id, WorkoutCompletion.completed_on >= since
    ).count()
    visits = db.query(Visit).filter(Visit.client_id == client_id, Visit.visited_at >= since).count()
    metrics = db.query(BodyMetric).filter(BodyMetric.client_id == client_id).order_by(
        BodyMetric.measured_at.desc(), BodyMetric.id.desc()).limit(2).all()
    expected = client.days_per_week * 4
    adherence = round(min(100, workouts * 100 / expected)) if expected else 0
    if workouts == 0:
        suggestion = "Свяжитесь с клиентом и уточните, что мешает начать или продолжать тренировки. Предложите согласовать простой план на ближайшую неделю."
        signal = "За последние 28 дней тренировки не отмечены."
    elif adherence < 50:
        suggestion = "Обсудите расписание и возможные препятствия. Вместе выберите реалистичную частоту тренировок на следующую неделю."
        signal = f"Выполнено {workouts} тренировок из ориентировочных {expected} за 28 дней."
    else:
        suggestion = "Отметьте стабильность клиента и обсудите постепенное изменение нагрузки с учётом самочувствия и техники."
        signal = f"Выполнено {workouts} тренировок за 28 дней; посещений зала за этот период: {visits}."
    if not metrics:
        suggestion += " Предложите записать текущий вес, если это соответствует цели клиента."
    return {
        "client": _trainer_client(client), "period_days": 28, "completed_workouts": workouts,
        "expected_workouts": expected, "adherence_percent": adherence, "gym_visits": visits,
        "latest_weight_kg": metrics[0].weight_kg if metrics else None,
        "previous_weight_kg": metrics[1].weight_kg if len(metrics) > 1 else None,
        "signals": [signal], "recommendation": suggestion,
        "disclaimer": "Это подсказка по данным GymAI, а не медицинское заключение. Решение о нагрузке принимает тренер вместе с клиентом.",
    }
