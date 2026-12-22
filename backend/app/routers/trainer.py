from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy import or_
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.dependencies import require_admin, require_trainer_or_admin
from app.models import (
    BodyMetric, Client, ClientTrainingSchedule, Exercise, MealPlan, Program, Task,
    TrainerClientAssignment, User, Visit, WorkoutCompletion, WorkoutDay, WorkoutItem,
)
from app.schemas.program import MealPlanRead, ProgramRead
from app.services.auth import hash_password
from app.services.trainer_assistant import OLLAMA_MODEL, generate_trainer_recommendation

router = APIRouter(tags=["trainer assistant"])


class TrainerCreate(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    full_name: str = Field(min_length=2, max_length=200)
    password: str = Field(min_length=8, max_length=128)


class AssignmentCreate(BaseModel):
    client_id: int = Field(gt=0)


class WorkoutExerciseAssignment(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    muscle_group: str = Field(default="Общее", min_length=2, max_length=80)
    description: str = Field(default="", max_length=1000)
    sets: int = Field(default=3, ge=1, le=20)
    repetitions: int = Field(default=10, ge=1, le=100)
    rest_seconds: int = Field(default=60, ge=0, le=900)

    @field_validator("name", "muscle_group")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value


class WorkoutDayAssignment(BaseModel):
    day_of_week: int = Field(ge=1, le=7)
    title: str = Field(min_length=2, max_length=120)
    exercises: list[WorkoutExerciseAssignment] = Field(min_length=1, max_length=20)

    @field_validator("title")
    @classmethod
    def strip_day_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Workout title cannot be blank")
        return value


class TrainerWorkoutPlan(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    days: list[WorkoutDayAssignment] = Field(min_length=1, max_length=7)

    @field_validator("name")
    @classmethod
    def strip_plan_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Plan name cannot be blank")
        return value

    @model_validator(mode="after")
    def unique_weekdays(self):
        weekdays = [day.day_of_week for day in self.days]
        if len(set(weekdays)) != len(weekdays):
            raise ValueError("A workout can only be assigned once per weekday")
        return self


class TrainerMealPlan(BaseModel):
    calories: int = Field(ge=500, le=10000)
    protein_grams: float = Field(ge=0, le=500)
    fat_grams: float = Field(ge=0, le=500)
    carbs_grams: float = Field(ge=0, le=1000)
    menu_example: str = Field(min_length=3, max_length=5000)

    @field_validator("menu_example")
    @classmethod
    def strip_menu(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Menu cannot be blank")
        return value


def _trainer_client(client: Client) -> dict:
    return {"id": client.id, "full_name": client.full_name, "goal": client.goal,
            "level": client.level, "days_per_week": client.days_per_week}


def _require_assigned_client(client_id: int, user: User, db: Session) -> Client:
    client = db.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")
    if user.role == "trainer":
        assignment = db.query(TrainerClientAssignment.id).filter_by(
            trainer_user_id=user.id, client_id=client_id
        ).first()
        if assignment is None:
            raise HTTPException(status_code=403, detail="This client is not assigned to you")
    return client


def _active_program_query(db: Session):
    return db.query(Program).options(
        selectinload(Program.workout_days)
        .selectinload(WorkoutDay.workout_items)
        .selectinload(WorkoutItem.exercise),
        selectinload(Program.meal_plans),
    )


def _active_client_program(db: Session, client_id: int) -> Program | None:
    return (_active_program_query(db)
            .filter(Program.client_id == client_id, Program.is_active.is_(True))
            .order_by(Program.version.desc(), Program.id.desc()).first())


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
    tasks = db.query(Task).filter(
        Task.client_id == client_id,
        Task.week_start >= since,
        Task.week_start <= date.today(),
    ).all()
    expected = client.days_per_week * 4
    adherence = round(min(100, workouts * 100 / expected)) if expected else 0
    completed_tasks = sum(task.is_completed for task in tasks)
    task_adherence = round(completed_tasks * 100 / len(tasks)) if tasks else None
    weight_change = (
        round(metrics[0].weight_kg - metrics[1].weight_kg, 1)
        if len(metrics) > 1
        else None
    )
    if workouts == 0:
        suggestion = "Свяжитесь с клиентом и уточните, что мешает начать или продолжать тренировки. Предложите согласовать простой план на ближайшую неделю."
        signal = "За последние 28 дней тренировки не отмечены."
    elif adherence < 50:
        suggestion = "Обсудите расписание и возможные препятствия. Вместе выберите реалистичную частоту тренировок на следующую неделю."
        signal = f"Выполнено {workouts} тренировок из ориентировочных {expected} за 28 дней."
    else:
        suggestion = "Отметьте стабильность клиента и обсудите постепенное изменение нагрузки с учётом самочувствия и техники."
        signal = f"Выполнено {workouts} тренировок за 28 дней; посещений зала за этот период: {visits}."
    signals = [signal]
    if tasks:
        signals.append(f"Выполнено заданий: {completed_tasks} из {len(tasks)} за последние 28 дней.")
        if task_adherence is not None and task_adherence < 50:
            suggestion += " Уточните, посильны ли текущие задания и удобно ли клиенту их выполнять."
    else:
        signals.append("За последние 28 дней назначенных заданий не найдено.")
    if weight_change is not None:
        direction = "увеличился" if weight_change > 0 else "уменьшился" if weight_change < 0 else "не изменился"
        signals.append(f"Вес {direction} на {abs(weight_change):.1f} кг между последними замерами.")
    if not metrics:
        suggestion += " Предложите записать текущий вес, если это соответствует цели клиента."
    elif len(metrics) == 1:
        suggestion += " Для оценки динамики можно добавить следующий замер веса, если это соответствует цели клиента."

    context = {
        "goal": client.goal,
        "fitness_level": client.level,
        "weekly_workout_target": client.days_per_week,
        "completed_workouts_last_28_days": workouts,
        "expected_workouts_last_28_days": expected,
        "workout_adherence_percent": adherence,
        "gym_visits_last_28_days": visits,
        "assigned_tasks_last_28_days": len(tasks),
        "completed_tasks_last_28_days": completed_tasks,
        "task_adherence_percent": task_adherence,
        "latest_weight_kg": metrics[0].weight_kg if metrics else None,
        "previous_weight_kg": metrics[1].weight_kg if len(metrics) > 1 else None,
        "weight_change_since_previous_measurement_kg": weight_change,
    }
    ai_advice = generate_trainer_recommendation(context)
    return {
        "client": _trainer_client(client), "period_days": 28, "completed_workouts": workouts,
        "expected_workouts": expected, "adherence_percent": adherence, "gym_visits": visits,
        "latest_weight_kg": metrics[0].weight_kg if metrics else None,
        "previous_weight_kg": metrics[1].weight_kg if len(metrics) > 1 else None,
        "weight_change_kg": weight_change,
        "assigned_tasks": len(tasks), "completed_tasks": completed_tasks,
        "task_adherence_percent": task_adherence,
        "signals": ai_advice.signals if ai_advice else signals,
        "recommendation": ai_advice.recommendation if ai_advice else suggestion,
        "assistant_source": "ollama" if ai_advice else "rules",
        "assistant_model": OLLAMA_MODEL if ai_advice else None,
        "disclaimer": "Это подсказка по данным GymAI, а не медицинское заключение. Решение о нагрузке принимает тренер вместе с клиентом.",
    }


@router.get("/trainer/clients/{client_id}/plan", response_model=ProgramRead | None)
def get_trainer_client_plan(
    client_id: int,
    user: User = Depends(require_trainer_or_admin),
    db: Session = Depends(get_db),
):
    _require_assigned_client(client_id, user, db)
    return _active_client_program(db, client_id)


@router.put("/trainer/clients/{client_id}/workout-plan", response_model=ProgramRead)
def assign_workout_plan(
    client_id: int,
    payload: TrainerWorkoutPlan,
    user: User = Depends(require_trainer_or_admin),
    db: Session = Depends(get_db),
):
    client = _require_assigned_client(client_id, user, db)
    previous_programs = db.query(Program).filter(Program.client_id == client_id).all()
    version = max((program.version for program in previous_programs), default=0) + 1
    preserved_meals = []
    for previous in previous_programs:
        if previous.is_active:
            previous.is_active = False
            preserved_meals.extend(
                (meal.calories, meal.protein_grams, meal.fat_grams, meal.carbs_grams, meal.menu_example)
                for meal in db.query(MealPlan).filter(MealPlan.program_id == previous.id).all()
            )

    program = Program(
        client_id=client.id,
        name=payload.name,
        goal=client.goal,
        fitness_level=client.level,
        version=version,
        is_active=True,
        assigned_by_user_id=user.id,
    )
    db.add(program)
    db.flush()
    for day in sorted(payload.days, key=lambda item: item.day_of_week):
        workout_day = WorkoutDay(program_id=program.id, day_of_week=day.day_of_week, title=day.title.strip())
        db.add(workout_day)
        db.flush()
        for item in day.exercises:
            exercise_name = item.name.strip()
            exercise = db.query(Exercise).filter(Exercise.name == exercise_name).first()
            if exercise is None:
                exercise = Exercise(
                    name=exercise_name,
                    muscle_group=item.muscle_group.strip(),
                    difficulty=client.level,
                    description=item.description.strip(),
                )
                db.add(exercise)
                db.flush()
            db.add(WorkoutItem(
                workout_day_id=workout_day.id,
                exercise_id=exercise.id,
                sets=item.sets,
                repetitions=item.repetitions,
                rest_seconds=item.rest_seconds,
            ))
    for calories, protein, fat, carbs, menu in preserved_meals:
        db.add(MealPlan(
            program_id=program.id, calories=calories, protein_grams=protein,
            fat_grams=fat, carbs_grams=carbs, menu_example=menu,
        ))

    # Training days and the client's weekly target stay in sync with the assigned plan.
    client.days_per_week = len(payload.days)
    weekdays = sorted(day.day_of_week for day in payload.days)
    schedule = db.query(ClientTrainingSchedule).filter_by(client_id=client_id).one_or_none()
    if schedule is None:
        db.add(ClientTrainingSchedule(client_id=client_id, weekdays=weekdays))
    else:
        schedule.weekdays = weekdays
    db.commit()
    return _active_client_program(db, client_id)


@router.put("/trainer/clients/{client_id}/meal-plan", response_model=MealPlanRead)
def assign_meal_plan(
    client_id: int,
    payload: TrainerMealPlan,
    user: User = Depends(require_trainer_or_admin),
    db: Session = Depends(get_db),
):
    client = _require_assigned_client(client_id, user, db)
    program = _active_client_program(db, client_id)
    if program is None:
        latest = db.query(Program).filter(Program.client_id == client_id).order_by(Program.version.desc()).first()
        program = Program(
            client_id=client_id,
            name="План тренера",
            goal=client.goal,
            fitness_level=client.level,
            version=(latest.version + 1) if latest else 1,
            is_active=True,
            assigned_by_user_id=user.id,
        )
        db.add(program)
        db.flush()
    else:
        program.assigned_by_user_id = user.id

    meal = (db.query(MealPlan).filter(MealPlan.program_id == program.id)
            .order_by(MealPlan.id.desc()).first())
    if meal is None:
        meal = MealPlan(program_id=program.id, **payload.model_dump())
        db.add(meal)
    else:
        for field, value in payload.model_dump().items():
            setattr(meal, field, value)
    db.commit()
    db.refresh(meal)
    return meal
