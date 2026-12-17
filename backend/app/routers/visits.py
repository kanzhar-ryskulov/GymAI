from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_client, get_current_user, require_admin
from app.models import Client, Membership, User, Visit
from app.schemas.checkin import CheckInCodeRead, CheckInRequest
from app.schemas.gym import VisitCreate, VisitRead
from app.services.checkin import create_daily_checkin_code, is_valid_daily_checkin_code

router = APIRouter(prefix="/visits", tags=["visits"])
client_router = APIRouter(prefix="/client", tags=["client progress"])
admin_router = APIRouter(prefix="/admin", tags=["admin visits"])


@admin_router.get("/visits/checkin-qr", response_model=CheckInCodeRead)
def get_daily_checkin_qr(_: User = Depends(require_admin)):
    code, expires_at = create_daily_checkin_code()
    return {"code": code, "expires_at": expires_at}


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


@client_router.post("/visits/check-in", response_model=VisitRead, status_code=status.HTTP_201_CREATED)
def check_in_with_qr(
    payload: CheckInRequest,
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    today = date.today()
    if not is_valid_daily_checkin_code(payload.code, today):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This check-in QR code has expired or is invalid")

    membership = db.query(Membership).filter(
        Membership.client_id == client.id,
        Membership.status == "active",
        Membership.start_date <= today,
        Membership.end_date >= today,
    ).first()
    if membership is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="An active membership is required to check in")

    day_start = datetime.combine(today, time.min)
    next_day = datetime.combine(today + timedelta(days=1), time.min)
    existing_visit = db.query(Visit).filter(
        Visit.client_id == client.id,
        Visit.visited_at >= day_start,
        Visit.visited_at < next_day,
    ).first()
    if existing_visit is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A visit has already been recorded for today")

    visit = Visit(
        client_id=client.id,
        visited_at=datetime.now(),
        duration_minutes=60,
        created_by=None,
    )
    db.add(visit)
    db.commit()
    db.refresh(visit)
    return visit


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
