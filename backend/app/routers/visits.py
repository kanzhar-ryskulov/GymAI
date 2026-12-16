from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_client, get_current_user, require_admin
from app.models import Client, User, Visit
from app.schemas.gym import VisitCreate, VisitRead

router = APIRouter(prefix="/visits", tags=["visits"])
client_router = APIRouter(prefix="/client", tags=["client progress"])
admin_router = APIRouter(prefix="/admin", tags=["admin visits"])


@router.get("", response_model=list[VisitRead])
def list_visits(
    client_id: int | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Visit)
    if user.role == "admin":
        if client_id is not None:
            query = query.filter(Visit.client_id == client_id)
    else:
        client = db.query(Client).filter(Client.user_id == user.id).one_or_none()
        if client is None:
            return []
        query = query.filter(Visit.client_id == client.id)
    return query.order_by(Visit.visited_at.desc()).limit(limit).all()


@client_router.get("/visits", response_model=list[VisitRead])
def list_my_visits(
    limit: int = Query(default=100, ge=1, le=500),
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    return (
        db.query(Visit)
        .filter(Visit.client_id == client.id)
        .order_by(Visit.visited_at.desc())
        .limit(limit)
        .all()
    )


@admin_router.get("/visits", response_model=list[VisitRead])
def list_admin_visits(
    client_id: int | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    query = db.query(Visit)
    if client_id is not None:
        query = query.filter(Visit.client_id == client_id)
    return query.order_by(Visit.visited_at.desc(), Visit.id.desc()).offset(offset).limit(limit).all()


@admin_router.get("/visits/{client_id}", response_model=list[VisitRead])
def list_admin_client_visits(
    client_id: int,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if db.get(Client, client_id) is None:
        raise HTTPException(status_code=404, detail="Client not found")
    return (
        db.query(Visit)
        .filter(Visit.client_id == client_id)
        .order_by(Visit.visited_at.desc(), Visit.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@admin_router.post("/visits", response_model=VisitRead, status_code=status.HTTP_201_CREATED)
@router.post("", response_model=VisitRead, status_code=status.HTTP_201_CREATED)
def record_visit(payload: VisitCreate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if db.get(Client, payload.client_id) is None:
        raise HTTPException(status_code=404, detail="Client not found")
    visit = Visit(client_id=payload.client_id, duration_minutes=payload.duration_minutes,
                  visited_at=payload.visited_at or datetime.now(), created_by=admin.id)
    db.add(visit)
    db.commit()
    db.refresh(visit)
    return visit
