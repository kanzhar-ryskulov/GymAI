from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_client, require_admin
from app.models import Client, User
from app.schemas.client import ClientRead, ClientUpdate

router = APIRouter(prefix="/clients", tags=["clients"])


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
