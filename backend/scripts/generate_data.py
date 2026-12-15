"""Generate a deterministic, realistic demo dataset in the local SQLite DB."""

import argparse
import calendar
import hashlib
import math
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from sqlalchemy import delete

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.database import SessionLocal, create_tables, engine  # noqa: E402
from app.models import (  # noqa: E402
    BodyMetric,
    Client,
    Membership,
    MembershipType,
    Payment,
    Program,
    Task,
    User,
    Visit,
    WorkoutDay,
    WorkoutItem,
    MealPlan,
    Exercise,
)

SEED = 20261215
AS_OF = date(2026, 12, 15)
MONTHS = 24
MEMBERSHIP_OPTIONS = [("Monthly", 30, 3500.0), ("Quarterly", 90, 9000.0), ("Half-year", 180, 16500.0), ("Annual", 365, 30000.0)]
GOALS = ["weight_loss", "muscle_gain", "endurance", "maintenance"]
LEVELS = ["beginner", "intermediate", "advanced"]
FIRST_NAMES = ["Алина", "Айбек", "Мээрим", "Нурбек", "Азамат", "Айжан", "Данияр", "Элина", "Руслан", "Бегайым"]
LAST_NAMES = ["Иванова", "Садыков", "Осмонова", "Токтосунов", "Абдрахманов", "Ким", "Асанова", "Беков", "Жумабекова", "Маматов"]


def password_hash(index: int) -> str:
    salt = f"gym-ai-demo-{index}".encode()
    digest = hashlib.pbkdf2_hmac("sha256", f"demo-password-{index}".encode(), salt, 120_000)
    return f"pbkdf2_sha256$120000${salt.hex()}${digest.hex()}"


def month_start(month_offset: int) -> date:
    year, month0 = divmod((AS_OF.year * 12 + AS_OF.month - 1) + month_offset, 12)
    return date(year, month0 + 1, 1)


def add_months(value: date, count: int) -> date:
    year, month0 = divmod(value.year * 12 + value.month - 1 + count, 12)
    day = min(value.day, calendar.monthrange(year, month0 + 1)[1])
    return date(year, month0 + 1, day)


def build_dataset(client_count: int, seed: int) -> None:
    rng = random.Random(seed)
    create_tables()
    session = SessionLocal()
    try:
        for model in (Task, MealPlan, WorkoutItem, WorkoutDay, Program, Exercise,
                      BodyMetric, Visit, Payment, Membership, Client, User, MembershipType):
            session.execute(delete(model))
        session.flush()

        types = [MembershipType(name=name, duration_days=days, price=price) for name, days, price in MEMBERSHIP_OPTIONS]
        session.add_all(types)
        session.flush()

        users, clients = [], []
        for idx in range(1, client_count + 1):
            gender = rng.choice(["female", "male"])
            age = rng.randint(18, 65)
            start = month_start(-MONTHS)
            registered = datetime.combine(start + timedelta(days=rng.randrange(28)), datetime.min.time())
            user = User(email=f"client{idx:04d}@gymai.demo", password_hash=password_hash(idx), role="client", registered_at=registered)
            client = Client(
                full_name=f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}",
                birth_date=date(AS_OF.year - age, rng.randint(1, 12), rng.randint(1, 28)),
                gender=gender,
                height_cm=rng.randint(150, 200),
                goal=rng.choice(GOALS),
                level=rng.choice(LEVELS),
                days_per_week=rng.randint(2, 6),
                user=user,
            )
            users.append(user)
            clients.append(client)
        session.add_all(users)
        session.flush()

        programs = [Program(client_id=client.id, name="Personal training plan", goal=client.goal,
                            fitness_level=client.level, version=1, is_active=True) for client in clients]
        session.add_all(programs)
        session.flush()
        program_by_client = {program.client_id: program.id for program in programs}

        memberships, payments, visits, metrics, tasks = [], [], [], [], []
        window_start = add_months(AS_OF, -MONTHS)
        for idx, client in enumerate(clients, start=1):
            # Stable client traits create signal; per-event randomness keeps outcomes imperfect.
            attendance = rng.betavariate(2.2, 2.0)
            retention = min(0.95, max(0.48, 0.62 + attendance * 0.36 + rng.gauss(0, 0.09)))
            start = window_start + timedelta(days=rng.randrange(28))
            active = True
            membership_no = 0
            while active and start < AS_OF:
                membership_type = rng.choices(types, weights=[0.32, 0.36, 0.20, 0.12])[0]
                end = start + timedelta(days=membership_type.duration_days)
                end = min(end, AS_OF)
                renewed = (end < AS_OF and rng.random() < retention)
                record = Membership(client_id=client.id, membership_type_id=membership_type.id,
                                    start_date=start, end_date=end,
                                    status="expired" if end < AS_OF else "active", renewed=renewed)
                memberships.append(record)
                payment_date = datetime.combine(start, datetime.min.time()) + timedelta(hours=rng.randint(8, 20))
                payments.append(Payment(client_id=client.id, amount=membership_type.price * rng.uniform(0.92, 1.08),
                                        paid_at=payment_date, description=f"{membership_type.name} membership"))

                # Visits are weighted toward weekday evenings and January; summer is quieter.
                cursor = start
                while cursor < end:
                    season = 1.22 if cursor.month == 1 else (0.68 if cursor.month in (6, 7, 8) else 1.0)
                    mean_visits = (2.0 + attendance * 10.0) * season
                    count = min(24, max(0, int(rng.gauss(mean_visits, math.sqrt(mean_visits + 1)))))
                    for _ in range(count):
                        day = cursor + timedelta(days=rng.randrange(max(1, (min(add_months(cursor, 1), end) - cursor).days)))
                        if day >= end:
                            continue
                        hour = rng.choices(list(range(6, 23)), weights=[1, 1, 1, 1, 1, 2, 3, 4, 4, 3, 2, 2, 2, 3, 5, 6, 5])[0]
                        if day.weekday() >= 5:
                            hour = rng.choice(range(8, 19))
                        visits.append(Visit(client_id=client.id,
                                            visited_at=datetime.combine(day, datetime.min.time()).replace(hour=hour, minute=rng.randrange(60)),
                                            duration_minutes=max(25, min(150, int(rng.gauss(68, 18))))))
                    cursor = add_months(cursor, 1)

                membership_no += 1
                if not renewed:
                    active = False
                else:
                    start = end

            initial_weight = rng.uniform(52, 105)
            weight = initial_weight
            metric_date = window_start
            while metric_date <= AS_OF:
                weight += rng.gauss(-0.10 if client.goal == "weight_loss" else 0.04, 0.48)
                metrics.append(BodyMetric(client_id=client.id, measured_at=metric_date, weight_kg=round(weight, 1)))
                metric_date += timedelta(days=30)

            for week in range(8):
                week_start = AS_OF - timedelta(days=AS_OF.weekday() + 7 * week)
                completed = rng.random() < min(0.92, 0.28 + attendance * 0.72)
                description = rng.choice(["Complete a workout", "Log body weight", "Reach daily step goal"])
                tasks.append(Task(client_id=client.id, program_id=program_by_client[client.id], title=description, description=description,
                                  week_number=week + 1, week_start=week_start, completed=completed,
                                  completed_at=datetime.combine(week_start + timedelta(days=rng.randrange(7)), datetime.min.time()) if completed else None))

            if idx % 100 == 0:
                print(f"Prepared {idx}/{client_count} clients…")

        # Attach membership IDs to payments after IDs have been assigned, one payment per membership.
        session.add_all(memberships)
        session.flush()
        for membership, payment in zip(memberships, payments):
            payment.membership_id = membership.id
        session.add_all(payments)
        session.bulk_save_objects(visits)
        session.bulk_save_objects(metrics)
        session.bulk_save_objects(tasks)
        session.commit()
        print(f"Generated {client_count} clients, {len(memberships)} memberships, {len(visits)} visits, {len(payments)} payments.")
        print(f"Database: {engine.url} (seed={seed}, history={MONTHS} months, as_of={AS_OF})")
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clients", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    build_dataset(args.clients, args.seed)
