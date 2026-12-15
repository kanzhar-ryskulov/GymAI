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
        visit_columns = {column["name"] for column in inspect(connection).get_columns("visits")}
        metric_columns = {column["name"] for column in inspect(connection).get_columns("body_metrics")}
        if "created_by" not in visit_columns:
            connection.exec_driver_sql("ALTER TABLE visits ADD COLUMN created_by INTEGER REFERENCES users(id) ON DELETE SET NULL")
        if "body_fat_percent" not in metric_columns:
            connection.exec_driver_sql("ALTER TABLE body_metrics ADD COLUMN body_fat_percent FLOAT")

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
