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
from app.services.churn_features import CHURN_FEATURE_COLUMNS, build_membership_features  # noqa: E402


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
    memberships_by_client: dict[int, list[Membership]] = {}
    for membership, client, _membership_type in members:
        memberships_by_client.setdefault(client.id, []).append(membership)
    for client_id, visited_at in visits:
        visits_by_client.setdefault(client_id, []).append(visited_at)

    rows = []
    for membership, client, membership_type in members:
        # The ongoing subscription has no observed renewal outcome yet, so it is not a label.
        if membership.status == "active":
            continue
        snapshot_date = max(membership.start_date, membership.end_date - timedelta(days=30))
        previous_memberships = [
            previous
            for previous in memberships_by_client.get(client.id, [])
            if previous.start_date < membership.start_date
        ]
        features = build_membership_features(
            client=client,
            membership=membership,
            membership_type=membership_type,
            previous_memberships=previous_memberships,
            visit_history=visits_by_client.get(client.id, []),
            as_of=snapshot_date,
        )
        rows.append({
            "client_id": client.id,
            "membership_id": membership.id,
            **features,
            "renewed": int(membership.renewed),
            "churned": int(not membership.renewed),
        })

    frame = pd.DataFrame(rows, columns=["client_id", "membership_id", *CHURN_FEATURE_COLUMNS, "renewed", "churned"])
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
