from datetime import date, datetime

from sqlalchemy import JSON, Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship, synonym

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(256))
    role: Mapped[str] = mapped_column(String(32), default="client")
    display_name: Mapped[str] = mapped_column(String(200), default="")
    avatar_data: Mapped[str | None] = mapped_column(Text, nullable=True)
    registered_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    client: Mapped["Client"] = relationship(back_populates="user", uselist=False)


class Client(Base):
    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    full_name: Mapped[str] = mapped_column(String(200))
    birth_date: Mapped[date] = mapped_column(Date)
    gender: Mapped[str] = mapped_column(String(16))
    height_cm: Mapped[int] = mapped_column(Integer)
    goal: Mapped[str] = mapped_column(String(32))
    level: Mapped[str] = mapped_column(String(32))
    days_per_week: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    user: Mapped[User] = relationship(back_populates="client")
    memberships: Mapped[list["Membership"]] = relationship(back_populates="client")


class TrainerClientAssignment(Base):
    __tablename__ = "trainer_client_assignments"
    __table_args__ = (UniqueConstraint("trainer_user_id", "client_id", name="uq_trainer_client_assignment"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trainer_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    client: Mapped[Client] = relationship()


class MembershipType(Base):
    __tablename__ = "membership_types"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    duration_days: Mapped[int] = mapped_column(Integer)
    price: Mapped[float] = mapped_column(Float)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Membership(Base):
    __tablename__ = "memberships"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), index=True)
    membership_type_id: Mapped[int] = mapped_column(ForeignKey("membership_types.id"))
    start_date: Mapped[date] = mapped_column(Date, index=True)
    end_date: Mapped[date] = mapped_column(Date, index=True)
    status: Mapped[str] = mapped_column(String(24), default="active")
    renewed: Mapped[bool] = mapped_column(Boolean, default=False)
    client: Mapped[Client] = relationship(back_populates="memberships")
    membership_type: Mapped[MembershipType] = relationship()


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), index=True)
    membership_id: Mapped[int | None] = mapped_column(ForeignKey("memberships.id"), nullable=True)
    amount: Mapped[float] = mapped_column(Float)
    paid_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    description: Mapped[str] = mapped_column(String(160), default="Membership")


class Visit(Base):
    __tablename__ = "visits"
    __table_args__ = (CheckConstraint("duration_minutes > 0", name="ck_visits_duration_positive"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), index=True)
    visited_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    duration_minutes: Mapped[int] = mapped_column(Integer)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class BodyMetric(Base):
    __tablename__ = "body_metrics"
    __table_args__ = (
        CheckConstraint("weight_kg > 0", name="ck_body_metrics_weight_positive"),
        CheckConstraint("body_fat_percent IS NULL OR (body_fat_percent >= 0 AND body_fat_percent <= 100)", name="ck_body_metrics_body_fat_percent_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), index=True)
    measured_at: Mapped[date] = mapped_column(Date, index=True)
    weight_kg: Mapped[float] = mapped_column(Float)
    body_fat_percent: Mapped[float | None] = mapped_column(Float, nullable=True)


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (CheckConstraint("week_number > 0", name="ck_tasks_week_number_positive"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), index=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(160), default="Weekly task")
    description: Mapped[str] = mapped_column(Text)
    week_number: Mapped[int] = mapped_column(Integer, default=1)
    week_start: Mapped[date] = mapped_column(Date, default=date.today, index=True)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    completed = synonym("is_completed")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    program: Mapped["Program"] = relationship(back_populates="tasks")


class PersonalTask(Base):
    __tablename__ = "personal_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text, default="")
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    priority: Mapped[str] = mapped_column(String(16), default="normal")
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class MealPlan(Base):
    __tablename__ = "meal_plans"
    __table_args__ = (
        CheckConstraint("calories > 0", name="ck_meal_plans_calories_positive"),
        CheckConstraint("protein_grams >= 0", name="ck_meal_plans_protein_nonnegative"),
        CheckConstraint("fat_grams >= 0", name="ck_meal_plans_fat_nonnegative"),
        CheckConstraint("carbs_grams >= 0", name="ck_meal_plans_carbs_nonnegative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"), index=True)
    calories: Mapped[int] = mapped_column(Integer)
    protein_grams: Mapped[float] = mapped_column(Float)
    fat_grams: Mapped[float] = mapped_column(Float)
    carbs_grams: Mapped[float] = mapped_column(Float)
    menu_example: Mapped[str] = mapped_column(Text)
    program: Mapped["Program"] = relationship(back_populates="meal_plans")


class Program(Base):
    __tablename__ = "programs"
    __table_args__ = (CheckConstraint("version >= 1", name="ck_programs_version_positive"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    goal: Mapped[str] = mapped_column(String(32))
    fitness_level: Mapped[str] = mapped_column(String(32))
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    assigned_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    client: Mapped[Client] = relationship()
    workout_days: Mapped[list["WorkoutDay"]] = relationship(back_populates="program", cascade="all, delete-orphan")
    meal_plans: Mapped[list["MealPlan"]] = relationship(back_populates="program", cascade="all, delete-orphan")
    tasks: Mapped[list[Task]] = relationship(back_populates="program")


class WorkoutDay(Base):
    __tablename__ = "workout_days"
    __table_args__ = (CheckConstraint("day_of_week >= 1 AND day_of_week <= 7", name="ck_workout_days_weekday_range"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"), index=True)
    day_of_week: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(120))
    program: Mapped[Program] = relationship(back_populates="workout_days")
    workout_items: Mapped[list["WorkoutItem"]] = relationship(back_populates="workout_day", cascade="all, delete-orphan")


class Exercise(Base):
    __tablename__ = "exercises"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), index=True)
    muscle_group: Mapped[str] = mapped_column(String(80), index=True)
    difficulty: Mapped[str] = mapped_column(String(32))
    description: Mapped[str] = mapped_column(Text)


class WorkoutItem(Base):
    __tablename__ = "workout_items"
    __table_args__ = (
        CheckConstraint("sets > 0", name="ck_workout_items_sets_positive"),
        CheckConstraint("repetitions > 0", name="ck_workout_items_repetitions_positive"),
        CheckConstraint("rest_seconds >= 0", name="ck_workout_items_rest_nonnegative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workout_day_id: Mapped[int] = mapped_column(ForeignKey("workout_days.id", ondelete="CASCADE"), index=True)
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercises.id", ondelete="RESTRICT"), index=True)
    sets: Mapped[int] = mapped_column(Integer)
    repetitions: Mapped[int] = mapped_column(Integer)
    rest_seconds: Mapped[int] = mapped_column(Integer, default=60)
    workout_day: Mapped[WorkoutDay] = relationship(back_populates="workout_items")
    exercise: Mapped[Exercise] = relationship()


class WorkoutCompletion(Base):
    __tablename__ = "workout_completions"
    __table_args__ = (UniqueConstraint("client_id", "workout_day_id", "completed_on", name="uq_workout_completion_day"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), index=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"), index=True)
    workout_day_id: Mapped[int] = mapped_column(ForeignKey("workout_days.id", ondelete="CASCADE"), index=True)
    # Keep populating the original NOT NULL column in existing SQLite databases.
    completed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    completed_on: Mapped[date] = mapped_column(Date, index=True)
    logged_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class ClientTrainingSchedule(Base):
    __tablename__ = "client_training_schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), unique=True, index=True)
    weekdays: Mapped[list[int]] = mapped_column(JSON, default=list)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)
