from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import and_, case, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.dependencies import get_current_client, require_admin
from app.models import BodyMetric, Client, Membership, User, Visit
from app.schemas.client import (
    AdminClientPage,
    AdminClientRead,
    AdminClientCreate,
    AdminClientUpdate,
    ClientProfileRead,
    ClientProfileUpdate,
    ClientRead,
    ClientUpdate,
)
from app.services.auth import hash_password

router = APIRouter(prefix="/clients", tags=["clients"])
profile_router = APIRouter(prefix="/client", tags=["client profile"])
admin_router = APIRouter(prefix="/admin", tags=["admin clients"])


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


def _admin_client_cards(clients: list[Client], db: Session) -> list[dict]:
    if not clients:
        return []
    client_ids = [client.id for client in clients]
    today = date.today()
    memberships = (
        db.query(Membership)
        .options(joinedload(Membership.membership_type))
        .filter(Membership.client_id.in_(client_ids))
        .order_by(
            case((and_(Membership.status == "active", Membership.start_date <= today, Membership.end_date >= today), 0), else_=1),
            Membership.start_date.desc(),
            Membership.id.desc(),
        )
        .all()
    )
    membership_by_client = {}
    for membership in memberships:
        membership_by_client.setdefault(membership.client_id, membership)

    ranked_visits = (
        db.query(
            Visit.id.label("visit_id"),
            func.row_number().over(
                partition_by=Visit.client_id,
                order_by=(Visit.visited_at.desc(), Visit.id.desc()),
            ).label("visit_rank"),
        )
        .filter(Visit.client_id.in_(client_ids))
        .subquery()
    )
    visits = (
        db.query(Visit)
        .join(ranked_visits, ranked_visits.c.visit_id == Visit.id)
        .filter(ranked_visits.c.visit_rank == 1)
        .all()
    )
    visit_by_client = {}
    for visit in visits:
        visit_by_client.setdefault(visit.client_id, visit)

    cards = []
    for client in clients:
        membership = membership_by_client.get(client.id)
        last_visit = visit_by_client.get(client.id)
        cards.append({
            "id": client.id,
            "user_id": client.user_id,
            "email": client.user.email,
            "full_name": client.full_name,
            "birth_date": client.birth_date,
            "gender": client.gender,
            "height_cm": client.height_cm,
            "goal": client.goal,
            "level": client.level,
            "days_per_week": client.days_per_week,
            "created_at": client.created_at,
            "membership": ({
                "id": membership.id,
                "name": membership.membership_type.name,
                "start_date": membership.start_date,
                "end_date": membership.end_date,
                "status": (
                    "active"
                    if membership.status == "active" and membership.start_date <= today <= membership.end_date
                    else "expired" if membership.status == "active" or membership.end_date < today
                    else membership.status
                ),
                "renewed": membership.renewed,
            } if membership else None),
            "last_visit": ({
                "visited_at": last_visit.visited_at,
                "duration_minutes": last_visit.duration_minutes,
            } if last_visit else None),
        })
    return cards


@admin_router.get("/clients", response_model=AdminClientPage)
def list_admin_clients(
    search: str | None = Query(default=None, max_length=200),
    goal: Literal["weight_loss", "muscle_gain", "endurance", "maintenance"] | None = None,
    level: Literal["beginner", "intermediate", "advanced"] | None = None,
    membership_status: Literal["active", "expired", "none"] | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    query = db.query(Client).join(User).options(joinedload(Client.user))
    if search and search.strip():
        search_term = f"%{search.strip()}%"
        query = query.filter(or_(Client.full_name.ilike(search_term), User.email.ilike(search_term)))
    if goal is not None:
        query = query.filter(Client.goal == goal)
    if level is not None:
        query = query.filter(Client.level == level)

    today = date.today()
    has_membership = db.query(Membership.id).filter(Membership.client_id == Client.id).exists()
    has_active_membership = db.query(Membership.id).filter(
        Membership.client_id == Client.id,
        Membership.status == "active",
        Membership.start_date <= today,
        Membership.end_date >= today,
    ).exists()
    if membership_status == "active":
        query = query.filter(has_active_membership)
    elif membership_status == "expired":
        query = query.filter(has_membership, ~has_active_membership)
    elif membership_status == "none":
        query = query.filter(~has_membership)

    total = query.count()
    clients = query.order_by(Client.id).offset(offset).limit(limit).all()
    return AdminClientPage(
        items=[AdminClientRead.model_validate(card) for card in _admin_client_cards(clients, db)],
        total=total,
        limit=limit,
        offset=offset,
    )


@admin_router.post("/clients", response_model=AdminClientRead, status_code=status.HTTP_201_CREATED)
def create_admin_client(payload: AdminClientCreate, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email.rsplit("@", 1)[-1]:
        raise HTTPException(status_code=422, detail="A valid email address is required")
    user = User(email=email, password_hash=hash_password(payload.password), role="client", display_name=payload.full_name.strip())
    client = Client(
        user=user, full_name=payload.full_name.strip(), birth_date=payload.birth_date,
        gender=payload.gender, height_cm=payload.height_cm, goal=payload.goal,
        level=payload.level, days_per_week=payload.days_per_week,
    )
    db.add(client)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    db.refresh(client)
    return _admin_client_cards([client], db)[0]


@admin_router.patch("/clients/{client_id}", response_model=AdminClientRead)
def update_admin_client(client_id: int, payload: AdminClientUpdate, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    client = db.query(Client).options(joinedload(Client.user)).filter(Client.id == client_id).one_or_none()
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")
    values = payload.model_dump(exclude_unset=True)
    email = values.pop("email", None)
    password = values.pop("password", None)
    if email is not None:
        email = email.strip().lower()
        if "@" not in email or "." not in email.rsplit("@", 1)[-1]:
            raise HTTPException(status_code=422, detail="A valid email address is required")
        client.user.email = email
    if password:
        client.user.password_hash = hash_password(password)
    for field, value in values.items():
        setattr(client, field, value)
    if "full_name" in values:
        client.user.display_name = client.full_name
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    db.refresh(client)
    return _admin_client_cards([client], db)[0]


@admin_router.delete("/clients/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_admin_client(client_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    client = db.query(Client).options(joinedload(Client.user)).filter(Client.id == client_id).one_or_none()
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")
    user = client.user
    # Payments refer to memberships without ON DELETE CASCADE, so clear them first.
    db.query(Payment).filter(Payment.client_id == client.id).delete(synchronize_session=False)
    db.delete(client)
    db.flush()
    db.delete(user)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@admin_router.get("/clients/{client_id}", response_model=AdminClientRead)
def read_admin_client(client_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    client = (
        db.query(Client)
        .options(joinedload(Client.user))
        .filter(Client.id == client_id)
        .one_or_none()
    )
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")
    return _admin_client_cards([client], db)[0]
