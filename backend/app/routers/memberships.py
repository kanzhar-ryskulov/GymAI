from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_client, get_current_user, require_admin
from app.models import Client, Membership, MembershipType, Payment, User
from app.schemas.gym import MembershipRead, MembershipTypeCreate, MembershipTypeRead, MembershipTypeUpdate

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


@router.post("/memberships/purchase/{membership_type_id}", response_model=MembershipRead, status_code=status.HTTP_201_CREATED)
def purchase_membership(membership_type_id: int, client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    membership_type = db.get(MembershipType, membership_type_id)
    if membership_type is None:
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
