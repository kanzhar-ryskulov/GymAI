from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_client
from app.models import BodyMetric, Client
from app.schemas.gym import BodyMetricCreate, BodyMetricRead

router = APIRouter(prefix="/body-metrics", tags=["progress"])
client_router = APIRouter(prefix="/client", tags=["client progress"])


@router.get("/me", response_model=list[BodyMetricRead])
def list_my_metrics(client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    return db.query(BodyMetric).filter(BodyMetric.client_id == client.id).order_by(BodyMetric.measured_at).all()


@router.post("/me", response_model=BodyMetricRead, status_code=status.HTTP_201_CREATED)
@client_router.post("/body-metrics", response_model=BodyMetricRead, status_code=status.HTTP_201_CREATED)
def add_my_metric(payload: BodyMetricCreate, client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    metric = BodyMetric(client_id=client.id, **payload.model_dump())
    db.add(metric)
    db.commit()
    db.refresh(metric)
    return metric
