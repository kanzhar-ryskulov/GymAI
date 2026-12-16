from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_client, get_current_user, require_admin
from app.models import Client, Membership, MembershipType, Payment, User
from app.schemas.gym import (
    MembershipPurchaseRequest,
    MembershipRead,
    MembershipTypeCreate,
    MembershipTypeRead,
    MembershipTypeUpdate,
)

router = APIRouter(tags=["memberships"])


@router.get("/membership-types", response_model=list[MembershipTypeRead])
def list_membership_types(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    query = db.query(MembershipType)
    if user.role != "admin":
        query = query.filter(MembershipType.is_active.is_(True))
    return query.order_by(MembershipType.duration_days).all()


@router.post("/admin/membership-types", response_model=MembershipTypeRead, status_code=status.HTTP_201_CREATED)
@router.post("/membership-types", response_model=MembershipTypeRead, status_code=status.HTTP_201_CREATED)
def create_membership_type(payload: MembershipTypeCreate, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    membership_type = MembershipType(**payload.model_dump())
    db.add(membership_type)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A membership type with this name already exists")
    db.refresh(membership_type)
    return membership_type


@router.put("/admin/membership-types/{membership_type_id}", response_model=MembershipTypeRead)
def update_membership_type(
    membership_type_id: int,
    payload: MembershipTypeUpdate,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    membership_type = db.get(MembershipType, membership_type_id)
    if membership_type is None:
        raise HTTPException(status_code=404, detail="Membership type not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        if value is None:
            continue
        setattr(membership_type, field, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A membership type with this name already exists")
    db.refresh(membership_type)
    return membership_type


@router.get("/memberships/me", response_model=list[MembershipRead])
def list_my_memberships(client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    return db.query(Membership).filter(Membership.client_id == client.id).order_by(Membership.start_date.desc()).all()


@router.get("/client/memberships/current", response_model=MembershipRead | None)
def get_current_membership(client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    return (
        db.query(Membership)
        .filter(
            Membership.client_id == client.id,
            Membership.status == "active",
            Membership.end_date >= date.today(),
        )
        .order_by(Membership.start_date.desc(), Membership.id.desc())
        .first()
    )


@router.get("/client/memberships/history", response_model=list[MembershipRead])
def get_membership_history(client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    today = date.today()
    return (
        db.query(Membership)
        .filter(
            Membership.client_id == client.id,
            or_(Membership.status != "active", Membership.end_date < today),
        )
        .order_by(Membership.start_date.desc(), Membership.id.desc())
        .all()
    )


@router.get("/memberships", response_model=list[MembershipRead])
def list_memberships(
    client_id: int | None = None,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    query = db.query(Membership)
    if client_id is not None:
        query = query.filter(Membership.client_id == client_id)
    return query.order_by(Membership.start_date.desc()).limit(500).all()


def _purchase_membership(membership_type_id: int, client: Client, db: Session) -> Membership:
    membership_type = db.get(MembershipType, membership_type_id)
    if membership_type is None or not membership_type.is_active:
        raise HTTPException(status_code=404, detail="Membership type not found")
    today = date.today()
    active = db.query(Membership).filter(
        Membership.client_id == client.id,
        Membership.status == "active",
        Membership.end_date >= today,
    ).first()
    if active:
        raise HTTPException(status_code=409, detail="An active membership already exists")
    membership = Membership(
        client_id=client.id,
        membership_type_id=membership_type.id,
        start_date=today,
        end_date=today + timedelta(days=membership_type.duration_days),
        status="active",
    )
    db.add(membership)
    db.flush()
    db.add(Payment(
        client_id=client.id,
        membership_id=membership.id,
        amount=membership_type.price,
        paid_at=datetime.now(),
        description=f"Simulated purchase: {membership_type.name}",
    ))
    db.commit()
    db.refresh(membership)
    return membership


@router.post(
    "/client/memberships/purchase",
    response_model=MembershipRead,
    status_code=status.HTTP_201_CREATED,
)
def purchase_client_membership(
    payload: MembershipPurchaseRequest,
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    return _purchase_membership(payload.membership_type_id, client, db)


@router.post(
    "/memberships/purchase/{membership_type_id}",
    response_model=MembershipRead,
    status_code=status.HTTP_201_CREATED,
)
def purchase_membership(
    membership_type_id: int,
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    return _purchase_membership(membership_type_id, client, db)
