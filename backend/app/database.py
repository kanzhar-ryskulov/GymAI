import os
from pathlib import Path

from sqlalchemy import create_engine, event, inspect
from sqlalchemy.orm import DeclarativeBase, sessionmaker


DEFAULT_DB_PATH = Path(__file__).resolve().parents[1] / "gym_ai.sqlite3"
DATABASE_URL = os.getenv("GYMAI_DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH}")
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
if DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_tables() -> None:
    # Import registers every model with Base.metadata before create_all.
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    if DATABASE_URL.startswith("sqlite"):
        _migrate_legacy_sqlite()


def _migrate_legacy_sqlite() -> None:
    """Add API-08 fields to local databases created before these models existed."""
    with engine.begin() as connection:
        table_names = set(inspect(connection).get_table_names())
        if "workout_completions" in table_names:
            completion_columns = {
                column["name"] for column in inspect(connection).get_columns("workout_completions")
            }
            if "completed_on" not in completion_columns:
                connection.exec_driver_sql("ALTER TABLE workout_completions ADD COLUMN completed_on DATE")
            if "logged_at" not in completion_columns:
                connection.exec_driver_sql("ALTER TABLE workout_completions ADD COLUMN logged_at DATETIME")
            if "completed_at" in completion_columns:
                connection.exec_driver_sql(
                    "UPDATE workout_completions SET completed_on = date(completed_at) WHERE completed_on IS NULL"
                )
                connection.exec_driver_sql(
                    "UPDATE workout_completions SET logged_at = completed_at WHERE logged_at IS NULL"
                )
            else:
                connection.exec_driver_sql(
                    "UPDATE workout_completions SET completed_on = date('now') WHERE completed_on IS NULL"
                )
                connection.exec_driver_sql(
                    "UPDATE workout_completions SET logged_at = CURRENT_TIMESTAMP WHERE logged_at IS NULL"
                )

        user_columns = {column["name"] for column in inspect(connection).get_columns("users")}
        if "display_name" not in user_columns:
            connection.exec_driver_sql("ALTER TABLE users ADD COLUMN display_name VARCHAR(200) NOT NULL DEFAULT ''")
        if "avatar_data" not in user_columns:
            connection.exec_driver_sql("ALTER TABLE users ADD COLUMN avatar_data TEXT")

        membership_type_columns = {column["name"] for column in inspect(connection).get_columns("membership_types")}
        if "is_active" not in membership_type_columns:
            connection.exec_driver_sql("ALTER TABLE membership_types ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT 1")

        program_columns = {column["name"] for column in inspect(connection).get_columns("programs")}
        if "assigned_by_user_id" not in program_columns:
            connection.exec_driver_sql(
                "ALTER TABLE programs ADD COLUMN assigned_by_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL"
            )

        visit_columns = {column["name"] for column in inspect(connection).get_columns("visits")}
        metric_columns = {column["name"] for column in inspect(connection).get_columns("body_metrics")}
        if "created_by" not in visit_columns:
            connection.exec_driver_sql("ALTER TABLE visits ADD COLUMN created_by INTEGER REFERENCES users(id) ON DELETE SET NULL")
        if "body_fat_percent" not in metric_columns:
            connection.exec_driver_sql("ALTER TABLE body_metrics ADD COLUMN body_fat_percent FLOAT")

        task_columns = {column["name"] for column in inspect(connection).get_columns("tasks")}
        if "program_id" not in task_columns:
            connection.exec_driver_sql("ALTER TABLE tasks ADD COLUMN program_id INTEGER REFERENCES programs(id) ON DELETE CASCADE")
        if "title" not in task_columns:
            connection.exec_driver_sql("ALTER TABLE tasks ADD COLUMN title TEXT NOT NULL DEFAULT ''")
        if "week_number" not in task_columns:
            connection.exec_driver_sql("ALTER TABLE tasks ADD COLUMN week_number INTEGER NOT NULL DEFAULT 1")
        if "is_completed" not in task_columns:
            connection.exec_driver_sql("ALTER TABLE tasks ADD COLUMN is_completed BOOLEAN NOT NULL DEFAULT 0")
        connection.exec_driver_sql("UPDATE tasks SET title = substr(description, 1, 160) WHERE title = ''")
        if "completed" in task_columns:
            connection.exec_driver_sql("UPDATE tasks SET is_completed = completed")
        connection.exec_driver_sql("""
            INSERT INTO programs (client_id, name, goal, fitness_level, version, is_active, created_at)
            SELECT DISTINCT clients.id, 'План тренировок', clients.goal, clients.level, 1, 1, CURRENT_TIMESTAMP
            FROM clients
            JOIN tasks ON tasks.client_id = clients.id AND tasks.program_id IS NULL
            WHERE NOT EXISTS (SELECT 1 FROM programs WHERE programs.client_id = clients.id)
        """)
        connection.exec_driver_sql("""
            UPDATE tasks SET program_id = (
                SELECT programs.id FROM programs WHERE programs.client_id = tasks.client_id ORDER BY programs.id LIMIT 1
            ) WHERE program_id IS NULL
        """)

        connection.exec_driver_sql("""
            CREATE TRIGGER IF NOT EXISTS visits_duration_positive_insert
            BEFORE INSERT ON visits WHEN NEW.duration_minutes <= 0
            BEGIN SELECT RAISE(ABORT, 'duration_minutes must be positive'); END
        """)
        connection.exec_driver_sql("""
            CREATE TRIGGER IF NOT EXISTS visits_duration_positive_update
            BEFORE UPDATE OF duration_minutes ON visits WHEN NEW.duration_minutes <= 0
            BEGIN SELECT RAISE(ABORT, 'duration_minutes must be positive'); END
        """)
        connection.exec_driver_sql("""
            CREATE TRIGGER IF NOT EXISTS body_metrics_weight_positive_insert
            BEFORE INSERT ON body_metrics WHEN NEW.weight_kg <= 0
            BEGIN SELECT RAISE(ABORT, 'weight_kg must be positive'); END
        """)
        connection.exec_driver_sql("""
            CREATE TRIGGER IF NOT EXISTS body_metrics_weight_positive_update
            BEFORE UPDATE OF weight_kg ON body_metrics WHEN NEW.weight_kg <= 0
            BEGIN SELECT RAISE(ABORT, 'weight_kg must be positive'); END
        """)
        connection.exec_driver_sql("""
            CREATE TRIGGER IF NOT EXISTS tasks_week_number_positive_insert
            BEFORE INSERT ON tasks WHEN NEW.week_number <= 0
            BEGIN SELECT RAISE(ABORT, 'week_number must be positive'); END
        """)
        connection.exec_driver_sql("""
            CREATE TRIGGER IF NOT EXISTS tasks_week_number_positive_update
            BEFORE UPDATE OF week_number ON tasks WHEN NEW.week_number <= 0
            BEGIN SELECT RAISE(ABORT, 'week_number must be positive'); END
        """)
        connection.exec_driver_sql("""
            CREATE TRIGGER IF NOT EXISTS tasks_program_required_insert
            BEFORE INSERT ON tasks WHEN NEW.program_id IS NULL
            BEGIN SELECT RAISE(ABORT, 'program_id is required'); END
        """)
        connection.exec_driver_sql("""
            CREATE TRIGGER IF NOT EXISTS tasks_program_required_update
            BEFORE UPDATE OF program_id ON tasks WHEN NEW.program_id IS NULL
            BEGIN SELECT RAISE(ABORT, 'program_id is required'); END
        """)
