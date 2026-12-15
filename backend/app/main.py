from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import create_tables
from app.routers.health import router as health_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_tables()
    yield


app = FastAPI(title="GymAI API", version="0.1.0", lifespan=lifespan)
app.include_router(health_router)
