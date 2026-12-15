"""Create a complete local demo dataset, including an administrator account.

This reuses the synthetic data generator, which replaces existing demo data in
the SQLite database, then adds a small exercise catalog and workout schedules.
"""

import argparse
import getpass
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.database import SessionLocal  # noqa: E402
from app.models import Exercise, Program, User, WorkoutDay, WorkoutItem  # noqa: E402
from app.services.auth import hash_password  # noqa: E402
from scripts.generate_data import SEED, build_dataset  # noqa: E402


EXERCISES = [
    ("Приседание с собственным весом", "Ноги", "beginner", "Держите спину ровно, колени направляйте по линии носков."),
    ("Жим гантелей лёжа", "Грудь", "beginner", "Опускайте гантели подконтрольно, не переразгибайте локти."),
    ("Тяга верхнего блока", "Спина", "beginner", "Тяните рукоять к верхней части груди, сводя лопатки."),
    ("Румынская тяга с гантелями", "Ноги и спина", "intermediate", "Отводите таз назад и сохраняйте нейтральное положение спины."),
    ("Жим гантелей стоя", "Плечи", "intermediate", "Напрягите корпус и не прогибайтесь в пояснице."),
    ("Планка", "Кор", "beginner", "Удерживайте прямую линию тела и дышите ровно."),
]


def add_admin(email: str, password: str) -> None:
    with SessionLocal() as db:
        existing = db.query(User).filter(User.email == email).one_or_none()
        if existing:
            if existing.role != "admin":
                raise ValueError(f"{email} already belongs to a non-admin account")
            existing.password_hash = hash_password(password)
        else:
            db.add(User(email=email, password_hash=hash_password(password), role="admin"))
        db.commit()


def add_workout_catalog() -> int:
    with SessionLocal() as db:
        exercises = [
            Exercise(name=name, muscle_group=group, difficulty=level, description=description)
            for name, group, level, description in EXERCISES
        ]
        db.add_all(exercises)
        db.flush()

        programs = db.query(Program).filter(Program.is_active.is_(True)).all()
        for program in programs:
            schedule = [
                WorkoutDay(program_id=program.id, day_of_week=day, title=title)
                for day, title in ((1, "Тренировка A"), (3, "Тренировка B"), (5, "Тренировка C"))
            ]
            db.add_all(schedule)
            db.flush()
            exercise_order = [0, 1, 2, 3, 4, 5]
            for index, day in enumerate(schedule):
                chosen = exercise_order[index * 2:index * 2 + 2]
                db.add_all([
                    WorkoutItem(
                        workout_day_id=day.id,
                        exercise_id=exercises[exercise_index].id,
                        sets=3,
                        repetitions=12 if exercise_index != 5 else 30,
                        rest_seconds=60,
                    )
                    for exercise_index in chosen
                ])
        db.commit()
        return len(programs)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clients", type=int, default=10)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--admin-email", default="admin@gymai.demo")
    args = parser.parse_args()
    if args.clients < 1:
        parser.error("--clients must be at least 1")

    email = args.admin_email.strip().lower()
    password = getpass.getpass(f"Password for {email} (min 8 characters): ")
    if len(password) < 8:
        parser.error("Password must contain at least 8 characters")

    build_dataset(args.clients, args.seed)
    add_admin(email, password)
    program_count = add_workout_catalog()
    print(f"Seeded administrator {email} and workout schedules for {program_count} programs.")


if __name__ == "__main__":
    main()
