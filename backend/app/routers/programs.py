from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.dependencies import get_current_client
from app.models import (
    BodyMetric,
    Client,
    Exercise,
    MealPlan,
    Program,
    WorkoutDay,
    WorkoutItem,
)
from app.schemas.program import MealPlanRead, ProgramRead
from app.services.nutrition import calculate_nutrition

router = APIRouter(prefix="/client/program", tags=["client program"])

EXERCISE_LIBRARY = [
    ("Приседание с собственным весом", "Ноги", "beginner", "Сохраняйте ровную спину и контролируйте движение."),
    ("Отжимания от опоры", "Грудь", "beginner", "Держите корпус прямым и опускайтесь в удобной амплитуде."),
    ("Тяга верхнего блока", "Спина", "beginner", "Тяните рукоять к верхней части груди, сводя лопатки."),
    ("Ягодичный мост", "Ягодицы", "beginner", "Поднимайте таз за счёт ягодичных мышц без прогиба поясницы."),
    ("Планка", "Кор", "beginner", "Удерживайте прямую линию тела и дышите ровно."),
    ("Выпады назад", "Ноги", "intermediate", "Делайте контролируемый шаг назад и держите колено устойчиво."),
    ("Жим гантелей лёжа", "Грудь", "intermediate", "Опускайте гантели подконтрольно, не переразгибая локти."),
    ("Румынская тяга с гантелями", "Ноги и спина", "intermediate", "Отводите таз назад, сохраняя нейтральное положение спины."),
    ("Жим гантелей стоя", "Плечи", "intermediate", "Напрягите корпус и не прогибайтесь в пояснице."),
    ("Болгарские приседания", "Ноги", "advanced", "Опускайтесь плавно и сохраняйте равновесие."),
    ("Тяга гантели в наклоне", "Спина", "advanced", "Тяните локоть к тазу, не разворачивая корпус."),
    ("Жим гантелей на наклонной скамье", "Грудь", "advanced", "Держите лопатки сведёнными и контролируйте вес."),
]

GOAL_NAMES = {
    "weight_loss": "снижение веса",
    "muscle_gain": "набор мышц",
    "endurance": "выносливость",
    "maintenance": "поддержание формы",
}
DAY_EXERCISE_GROUPS = (
    ("Ноги и корпус", {"Ноги", "Ягодицы", "Кор"}),
    ("Грудь и плечи", {"Грудь", "Плечи"}),
    ("Спина и корпус", {"Спина", "Ноги и спина", "Кор"}),
)


def _program_query(db: Session):
    return db.query(Program).options(
        selectinload(Program.workout_days)
        .selectinload(WorkoutDay.workout_items)
        .selectinload(WorkoutItem.exercise),
        selectinload(Program.meal_plans),
    )


def _active_program(db: Session, client_id: int) -> Program | None:
    return (
        _program_query(db)
        .filter(Program.client_id == client_id, Program.is_active.is_(True))
        .order_by(Program.version.desc(), Program.id.desc())
        .first()
    )


def _get_or_create_exercises(db: Session) -> dict[str, Exercise]:
    names = [item[0] for item in EXERCISE_LIBRARY]
    existing = db.query(Exercise).filter(Exercise.name.in_(names)).all()
    by_name = {exercise.name: exercise for exercise in existing}
    for name, group, difficulty, description in EXERCISE_LIBRARY:
        if name not in by_name:
            exercise = Exercise(
                name=name,
                muscle_group=group,
                difficulty=difficulty,
                description=description,
            )
            db.add(exercise)
            by_name[name] = exercise
    db.flush()
    return by_name


def _exercises_for_day(client: Client, group_index: int) -> list[str]:
    _, target_groups = DAY_EXERCISE_GROUPS[group_index % len(DAY_EXERCISE_GROUPS)]
    difficulty_rank = {"beginner": 1, "intermediate": 2, "advanced": 3}
    client_rank = difficulty_rank.get(client.level, 1)
    candidates = [
        item for item in EXERCISE_LIBRARY
        if item[1] in target_groups and difficulty_rank[item[2]] <= client_rank
    ]
    if len(candidates) < 3:
        candidates += [
            item for item in EXERCISE_LIBRARY
            if difficulty_rank[item[2]] <= client_rank and item not in candidates
        ]
    return [item[0] for item in candidates[:4]]


def _create_program(client: Client, db: Session) -> Program:
    nutrition = _calculate_client_nutrition(client, db)
    previous = db.query(Program).filter(Program.client_id == client.id).all()
    next_version = max((program.version for program in previous), default=0) + 1
    for program in previous:
        if program.is_active:
            program.is_active = False

    program = Program(
        client_id=client.id,
        name=f"Персональный план: {GOAL_NAMES.get(client.goal, client.goal)}",
        goal=client.goal,
        fitness_level=client.level,
        version=next_version,
        is_active=True,
    )
    db.add(program)
    db.flush()

    exercises = _get_or_create_exercises(db)
    sets_by_level = {"beginner": 2, "intermediate": 3, "advanced": 4}
    if client.goal == "muscle_gain":
        repetitions_by_level = {"beginner": 12, "intermediate": 10, "advanced": 8}
        rest_seconds = 90
    elif client.goal in {"weight_loss", "endurance"}:
        repetitions_by_level = {"beginner": 15, "intermediate": 14, "advanced": 12}
        rest_seconds = 45
    else:
        repetitions_by_level = {"beginner": 12, "intermediate": 10, "advanced": 10}
        rest_seconds = 60
    for index in range(client.days_per_week):
        weekday = 1 + (index * 7 // client.days_per_week)
        title = DAY_EXERCISE_GROUPS[index % len(DAY_EXERCISE_GROUPS)][0]
        workout_day = WorkoutDay(program_id=program.id, day_of_week=weekday, title=title)
        db.add(workout_day)
        db.flush()
        for exercise_name in _exercises_for_day(client, index):
            db.add(WorkoutItem(
                workout_day_id=workout_day.id,
                exercise_id=exercises[exercise_name].id,
                sets=sets_by_level.get(client.level, 2),
                repetitions=repetitions_by_level.get(client.level, 12),
                rest_seconds=rest_seconds,
            ))

    db.add(MealPlan(
        program_id=program.id,
        **nutrition,
        menu_example=(
            "Пример на день: овсянка с йогуртом и фруктами; "
            "курица с гречкой и овощами; творог; рыба с картофелем и салатом."
        ),
    ))
    db.commit()
    return _program_query(db).filter(Program.id == program.id).one()


def _calculate_client_nutrition(client: Client, db: Session) -> dict[str, int | float]:
    latest_metric = (
        db.query(BodyMetric)
        .filter(BodyMetric.client_id == client.id, BodyMetric.measured_at <= datetime.now().date())
        .order_by(BodyMetric.measured_at.desc(), BodyMetric.id.desc())
        .first()
    )
    if latest_metric is None:
        raise HTTPException(status_code=422, detail="Add a current body weight before generating a nutrition plan")
    try:
        return calculate_nutrition(
            birth_date=client.birth_date,
            gender=client.gender,
            height_cm=client.height_cm,
            weight_kg=latest_metric.weight_kg,
            goal=client.goal,
            days_per_week=client.days_per_week,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("", response_model=ProgramRead)
def get_my_program(client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    program = _active_program(db, client.id)
    if program is None:
        raise HTTPException(status_code=404, detail="Active program not found")
    return program


@router.post("/generate", response_model=ProgramRead, status_code=status.HTTP_201_CREATED)
def generate_my_program(client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    if _active_program(db, client.id) is not None:
        raise HTTPException(status_code=409, detail="An active program already exists; use recalculate")
    return _create_program(client, db)


@router.post("/recalculate", response_model=ProgramRead, status_code=status.HTTP_201_CREATED)
def recalculate_my_program(client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    return _create_program(client, db)


@router.post("/nutrition/recalculate", response_model=MealPlanRead)
def recalculate_my_nutrition_plan(
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    program = _active_program(db, client.id)
    if program is None:
        raise HTTPException(status_code=404, detail="Active program not found")
    nutrition = _calculate_client_nutrition(client, db)
    meal_plan = (
        db.query(MealPlan)
        .filter(MealPlan.program_id == program.id)
        .order_by(MealPlan.id.desc())
        .first()
    )
    if meal_plan is None:
        meal_plan = MealPlan(
            program_id=program.id,
            menu_example=(
                "Пример на день: овсянка с йогуртом и фруктами; "
                "курица с гречкой и овощами; творог; рыба с картофелем и салатом."
            ),
            **nutrition,
        )
        db.add(meal_plan)
    else:
        for field, value in nutrition.items():
            setattr(meal_plan, field, value)
    db.commit()
    db.refresh(meal_plan)
    return meal_plan


@router.get("/{program_id}", response_model=ProgramRead)
def get_program(program_id: int, client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    program = (
        _program_query(db)
        .filter(Program.id == program_id, Program.client_id == client.id)
        .one_or_none()
    )
    if program is None:
        raise HTTPException(status_code=404, detail="Program not found")
    return program
