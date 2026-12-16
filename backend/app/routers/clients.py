from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_client, require_admin
from app.models import BodyMetric, Client, User
from app.schemas.client import ClientProfileRead, ClientProfileUpdate, ClientRead, ClientUpdate

router = APIRouter(prefix="/clients", tags=["clients"])
profile_router = APIRouter(prefix="/client", tags=["client profile"])


def _profile_response(client: Client, db: Session) -> dict:
    latest_metric = (
        db.query(BodyMetric)
        .filter(BodyMetric.client_id == client.id)
        .order_by(BodyMetric.measured_at.desc(), BodyMetric.id.desc())
        .first()
    )
    return {
        "id": client.id,
        "user_id": client.user_id,
        "full_name": client.full_name,
        "birth_date": client.birth_date,
        "gender": client.gender,
        "height_cm": client.height_cm,
        "goal": client.goal,
        "level": client.level,
        "days_per_week": client.days_per_week,
        "created_at": client.created_at,
        "weight_kg": latest_metric.weight_kg if latest_metric else None,
    }


@profile_router.get("/profile", response_model=ClientProfileRead)
def read_client_profile(client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    return _profile_response(client, db)


@profile_router.put("/profile", response_model=ClientProfileRead)
def update_client_profile(
    payload: ClientProfileUpdate,
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    values = payload.model_dump(exclude_unset=True)
    weight_kg = values.pop("weight_kg", None)
    for field, value in values.items():
        setattr(client, field, value)
    if weight_kg is not None:
        db.add(BodyMetric(client_id=client.id, measured_at=date.today(), weight_kg=weight_kg))
    db.commit()
    db.refresh(client)
    return _profile_response(client, db)


@router.get("/me", response_model=ClientRead)
def read_my_profile(client: Client = Depends(get_current_client)):
    return client


@router.patch("/me", response_model=ClientRead)
def update_my_profile(payload: ClientUpdate, client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(client, field, value)
    db.commit()
    db.refresh(client)
    return client


@router.get("", response_model=list[ClientRead])
def list_clients(
    search: str | None = None,
    limit: int = 100,
    offset: int = 0,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    query = db.query(Client)
    if search:
        query = query.filter(Client.full_name.ilike(f"%{search.strip()}%"))
    return query.order_by(Client.id).offset(offset).limit(min(max(limit, 1), 200)).all()


@router.get("/{client_id}", response_model=ClientRead)
def read_client(client_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    client = db.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")
    return client
