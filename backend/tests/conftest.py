import asyncio
import sys
from pathlib import Path

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app import models  # noqa: E402,F401
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.services.auth import create_access_token, hash_password  # noqa: E402


@pytest.fixture
def session_factory(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'auth-tests.sqlite3'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    try:
        yield factory
    finally:
        engine.dispose()


@pytest.fixture
def api_client(session_factory):
    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    class APIClient:
        @staticmethod
        def request(method, path, **kwargs):
            async def send_request():
                transport = httpx.ASGITransport(app=app)
                async with httpx.AsyncClient(
                    transport=transport,
                    base_url="http://testserver",
                ) as client:
                    return await client.request(method, path, **kwargs)

            return asyncio.run(send_request())

        def get(self, path, **kwargs):
            return self.request("GET", path, **kwargs)

        def post(self, path, **kwargs):
            return self.request("POST", path, **kwargs)

        def patch(self, path, **kwargs):
            return self.request("PATCH", path, **kwargs)

    client = APIClient()
    try:
        yield client
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def register_user(api_client):
    def register(email="client@example.com", password="StrongPass123", full_name="Test Client"):
        return api_client.post(
            "/auth/register",
            json={
                "email": email,
                "password": password,
                "full_name": full_name,
                "birth_date": "1995-04-12",
                "gender": "other",
                "height_cm": 175,
                "goal": "maintenance",
                "level": "beginner",
                "days_per_week": 3,
            },
        )

    return register


@pytest.fixture
def admin_token(session_factory):
    db = session_factory()
    try:
        admin = User(
            email="admin@example.com",
            password_hash=hash_password("StrongAdminPass123"),
            role="admin",
        )
        db.add(admin)
        db.commit()
        return create_access_token(admin.id, admin.role)
    finally:
        db.close()
