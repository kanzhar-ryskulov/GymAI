"""Shared churn feature builder for historical training rows and live inference."""

from datetime import date, datetime, time, timedelta

from sqlalchemy.orm import Session, joinedload

from app.models import Client, Membership, MembershipType, Visit

CHURN_FEATURE_COLUMNS = (
    "visits_last_30_days",
    "average_visits_per_week",
    "days_since_last_visit",
    "remaining_membership_days",
    "past_renewals",
    "age",
    "membership_type",
)


def build_membership_features(
    *,
    client: Client,
    membership: Membership,
    membership_type: MembershipType,
    previous_memberships: list[Membership],
    visit_history: list[datetime],
    as_of: date,
) -> dict[str, int | float | str]:
    """Build features as known at the start of `as_of`, without future data."""
    snapshot_start = as_of - timedelta(days=30)
    past_visits = [visit.date() for visit in visit_history if visit.date() < as_of]
    recent_visits = [visit_date for visit_date in past_visits if snapshot_start <= visit_date]
    last_visit = max(past_visits, default=None)
    age = as_of.year - client.birth_date.year - (
        (as_of.month, as_of.day) < (client.birth_date.month, client.birth_date.day)
    )
    features: dict[str, int | float | str] = {
        "visits_last_30_days": len(recent_visits),
        "average_visits_per_week": round(len(recent_visits) * 7 / 30, 3),
        "days_since_last_visit": (as_of - last_visit).days if last_visit else 365,
        "remaining_membership_days": max(0, (membership.end_date - as_of).days),
        "past_renewals": sum(
            1
            for previous in previous_memberships
            if previous.renewed and previous.end_date <= as_of
        ),
        "age": max(0, age),
        "membership_type": membership_type.name,
    }
    return features


def build_current_client_churn_features(
    client_id: int,
    db: Session,
    as_of: date | None = None,
) -> dict[str, int | float | str]:
    """Return the shared feature shape for a client's currently active membership."""
    snapshot_date = as_of or date.today()
    client = db.get(Client, client_id)
    if client is None:
        raise ValueError("Client not found")

    membership = (
        db.query(Membership)
        .options(joinedload(Membership.membership_type))
        .filter(
            Membership.client_id == client_id,
            Membership.status == "active",
            Membership.start_date <= snapshot_date,
            Membership.end_date >= snapshot_date,
        )
        .order_by(Membership.start_date.desc(), Membership.id.desc())
        .first()
    )
    if membership is None:
        raise ValueError("Client has no active membership")

    previous_memberships = (
        db.query(Membership)
        .filter(
            Membership.client_id == client_id,
            Membership.start_date < membership.start_date,
        )
        .all()
    )
    snapshot_start_at = datetime.combine(snapshot_date - timedelta(days=30), time.min)
    snapshot_at = datetime.combine(snapshot_date, time.min)
    recent_visits = [
        row[0]
        for row in db.query(Visit.visited_at)
        .filter(
            Visit.client_id == client_id,
            Visit.visited_at >= snapshot_start_at,
            Visit.visited_at < snapshot_at,
        )
        .all()
    ]
    last_older_visit = (
        db.query(Visit.visited_at)
        .filter(Visit.client_id == client_id, Visit.visited_at < snapshot_start_at)
        .order_by(Visit.visited_at.desc())
        .limit(1)
        .scalar()
    )
    if last_older_visit is not None:
        recent_visits.append(last_older_visit)

    return build_membership_features(
        client=client,
        membership=membership,
        membership_type=membership.membership_type,
        previous_memberships=previous_memberships,
        visit_history=recent_visits,
        as_of=snapshot_date,
    )
