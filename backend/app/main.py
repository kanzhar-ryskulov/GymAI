from contextlib import asynccontextmanager
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import create_tables
from app.errors import install_error_handlers
from app.routers.auth import router as auth_router
from app.routers.analytics_results import router as analytics_results_router
from app.routers.body_metrics import router as body_metrics_router
from app.routers.body_metrics import client_router as client_body_metrics_router
from app.routers.clients import profile_router as client_profile_router
from app.routers.clients import admin_router as admin_clients_router
from app.routers.clients import router as clients_router
from app.routers.dashboard import router as dashboard_router
from app.routers.health import router as health_router
from app.routers.forecast import router as forecast_router
from app.routers.memberships import router as memberships_router
from app.routers.payments import router as payments_router
from app.routers.progress import router as progress_router
from app.routers.programs import router as programs_router
from app.routers.tasks import router as tasks_router
from app.routers.tasks import client_router as client_tasks_router
from app.routers.visits import router as visits_router
from app.routers.visits import client_router as client_visits_router
from app.routers.visits import admin_router as admin_visits_router
from app.routers.workout_tracking import router as workout_tracking_router
from app.routers.trainer import router as trainer_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_tables()
    yield


app = FastAPI(title="GymAI API", version="0.1.0", lifespan=lifespan)
cors_origins = [
    origin.strip()
    for origin in os.getenv(
        "GYMAI_CORS_ORIGINS",
        "http://localhost:5174,http://127.0.0.1:5174",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)
install_error_handlers(app)
app.include_router(health_router)
app.include_router(auth_router)
app.include_router(analytics_results_router)
app.include_router(forecast_router)
app.include_router(clients_router)
app.include_router(admin_clients_router)
app.include_router(dashboard_router)
app.include_router(client_profile_router)
app.include_router(memberships_router)
app.include_router(payments_router)
app.include_router(programs_router)
app.include_router(visits_router)
app.include_router(admin_visits_router)
app.include_router(tasks_router)
app.include_router(client_tasks_router)
app.include_router(workout_tracking_router)
app.include_router(body_metrics_router)
app.include_router(client_body_metrics_router)
app.include_router(client_visits_router)
app.include_router(progress_router)
app.include_router(trainer_router)
