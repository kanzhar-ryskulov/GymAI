"""Create a reproducible train/test dataset from membership history."""

import argparse
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split
from sqlalchemy import select

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent
sys.path.insert(0, str(BACKEND_ROOT))

from app.database import SessionLocal  # noqa: E402
from app.models import Client, Membership, MembershipType, Visit  # noqa: E402


def prepare(output_dir: Path, seed: int) -> None:
    session = SessionLocal()
    try:
        members = session.execute(
            select(Membership, Client, MembershipType)
            .join(Client, Membership.client_id == Client.id)
            .join(MembershipType, Membership.membership_type_id == MembershipType.id)
        ).all()
        visits = session.execute(select(Visit.client_id, Visit.visited_at)).all()
    finally:
        session.close()

    visits_by_client: dict[int, list[datetime]] = {}
    for client_id, visited_at in visits:
        visits_by_client.setdefault(client_id, []).append(visited_at)

    rows = []
    for membership, client, membership_type in members:
        # The ongoing subscription has no observed renewal outcome yet, so it is not a label.
        if membership.status == "active":
            continue
        cutoff = datetime.combine(membership.end_date, datetime.min.time())
        history = visits_by_client.get(client.id, [])
        prior = [visit for visit in history if visit < cutoff]
        recent = [visit for visit in prior if visit >= cutoff - timedelta(days=90)]
        last_visit = max(prior) if prior else None
        rows.append({
            "client_id": client.id,
            "membership_id": membership.id,
            "age": max(0, (membership.end_date - client.birth_date).days // 365),
            "membership_type": membership_type.name,
            "membership_duration_days": membership_type.duration_days,
            "visits_last_90_days": len(recent),
            "visits_per_week": round(len(recent) / 13.0, 3),
            "days_since_last_visit": (membership.end_date - last_visit.date()).days if last_visit else 365,
            "membership_tenure_days": (membership.end_date - membership.start_date).days,
            "renewed": int(membership.renewed),
            "churned": int(not membership.renewed),
        })

    frame = pd.DataFrame(rows)
    if frame.empty:
        raise RuntimeError("No membership records found. Run generate_data.py first.")
    train, test = train_test_split(frame, test_size=0.2, random_state=seed, stratify=frame["churned"])
    output_dir.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output_dir / "churn_dataset.csv", index=False)
    train.to_csv(output_dir / "churn_train.csv", index=False)
    test.to_csv(output_dir / "churn_test.csv", index=False)
    print(f"Rows: {len(frame)} | churn rate: {frame.churned.mean():.1%} | train: {len(train)} | test: {len(test)}")
    print(f"Saved CSV files to {output_dir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "data" / "generated")
    parser.add_argument("--seed", type=int, default=20261215)
    args = parser.parse_args()
    prepare(args.output_dir, args.seed)
