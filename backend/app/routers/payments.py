from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user, require_admin
from app.models import Client, Payment, User
from app.schemas.gym import PaymentRead

router = APIRouter(prefix="/payments", tags=["payments"])


@router.get("", response_model=list[PaymentRead])
def list_payments(
    client_id: int | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Payment)
    if user.role == "admin":
        if client_id is not None:
            query = query.filter(Payment.client_id == client_id)
    else:
        client = db.query(Client).filter(Client.user_id == user.id).one_or_none()
        if client is None:
            return []
        query = query.filter(Payment.client_id == client.id)
    return query.order_by(Payment.paid_at.desc()).limit(500).all()
