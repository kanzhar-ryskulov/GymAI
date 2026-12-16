from datetime import date, datetime, time

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_admin
from app.models import Client, Membership, Payment, User, Visit
from app.schemas.analytics import DashboardSummaryRead

router = APIRouter(prefix="/admin/dashboard", tags=["admin dashboard"])


@router.get("/summary", response_model=DashboardSummaryRead)
def read_dashboard_summary(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    today = date.today()
    month_start = date(today.year, today.month, 1)
    next_month_start = (
        date(today.year + 1, 1, 1)
        if today.month == 12
        else date(today.year, today.month + 1, 1)
    )
    month_start_at = datetime.combine(month_start, time.min)
    next_month_start_at = datetime.combine(next_month_start, time.min)

    active_membership_filter = (
        Membership.status == "active",
        Membership.start_date <= today,
        Membership.end_date >= today,
    )
    active_memberships = (
        db.query(func.count(Membership.id))
        .filter(*active_membership_filter)
        .scalar()
        or 0
    )
    active_clients = (
        db.query(func.count(func.distinct(Membership.client_id)))
        .filter(*active_membership_filter)
        .scalar()
        or 0
    )
    monthly_revenue = (
        db.query(func.coalesce(func.sum(Payment.amount), 0.0))
        .filter(
            Payment.paid_at >= month_start_at,
            Payment.paid_at < next_month_start_at,
        )
        .scalar()
    )
    monthly_visits = (
        db.query(func.count(Visit.id))
        .filter(
            Visit.visited_at >= month_start_at,
            Visit.visited_at < next_month_start_at,
        )
        .scalar()
        or 0
    )
    new_clients = (
        db.query(func.count(Client.id))
        .filter(
            Client.created_at >= month_start_at,
            Client.created_at < next_month_start_at,
        )
        .scalar()
        or 0
    )
    renewals = (
        db.query(func.count(Membership.id))
        .filter(
            Membership.renewed.is_(True),
            Membership.end_date >= month_start,
            Membership.end_date < next_month_start,
        )
        .scalar()
        or 0
    )

    return DashboardSummaryRead(
        active_clients=active_clients,
        active_memberships=active_memberships,
        monthly_revenue=float(monthly_revenue or 0),
        average_visits=round(monthly_visits / active_clients, 2) if active_clients else 0.0,
        new_clients=new_clients,
        renewals=renewals,
    )
