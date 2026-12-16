"""Fit customer segments with K-Means and save segment assignments and metrics."""

import argparse
import json
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import joblib
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent
sys.path.insert(0, str(BACKEND_ROOT))

from app.database import SessionLocal  # noqa: E402
from app.models import Client, Membership, Visit  # noqa: E402

FEATURE_COLUMNS = (
    "visits_per_week",
    "average_visit_duration_minutes",
    "days_since_last_visit",
    "client_tenure_days",
    "renewal_count",
)
SEGMENT_NAMES = {
    "regular": "Регулярные",
    "dormant": "Спящие",
    "newcomer": "Новички",
    "at_risk": "В зоне риска",
}


def build_client_features(as_of: date | None = None) -> pd.DataFrame:
    snapshot_date = as_of or date.today()
    window_start = snapshot_date - timedelta(days=90)
    session = SessionLocal()
    try:
        clients = session.query(Client).order_by(Client.id).all()
        visits = session.query(Visit).all()
        memberships = session.query(Membership).all()
    finally:
        session.close()

    visits_by_client = defaultdict(list)
    for visit in visits:
        visited_date = visit.visited_at.date()
        if visited_date < snapshot_date:
            visits_by_client[visit.client_id].append(visit)

    memberships_by_client = defaultdict(list)
    for membership in memberships:
        memberships_by_client[membership.client_id].append(membership)

    rows = []
    for client in clients:
        client_visits = visits_by_client[client.id]
        recent_visits = [
            visit for visit in client_visits
            if window_start <= visit.visited_at.date() < snapshot_date
        ]
        last_visit = max(client_visits, key=lambda visit: visit.visited_at, default=None)
        completed_memberships = [
            membership for membership in memberships_by_client[client.id]
            if membership.end_date <= snapshot_date
        ]
        rows.append({
            "client_id": client.id,
            "visits_per_week": round(len(recent_visits) * 7 / 90, 3),
            "average_visit_duration_minutes": (
                round(sum(visit.duration_minutes for visit in recent_visits) / len(recent_visits), 2)
                if recent_visits else 0.0
            ),
            "days_since_last_visit": (
                (snapshot_date - last_visit.visited_at.date()).days if last_visit else 365
            ),
            "client_tenure_days": max(0, (snapshot_date - client.created_at.date()).days),
            "renewal_count": sum(bool(membership.renewed) for membership in completed_memberships),
        })
    return pd.DataFrame(rows, columns=["client_id", *FEATURE_COLUMNS])


def _label_clusters(model: KMeans) -> dict[int, str]:
    # Use standardized centers so feature units do not dominate segment naming.
    centers = model.cluster_centers_
    remaining = set(range(len(centers)))
    labels: dict[int, str] = {}

    if not remaining:
        return labels

    # Visit rate and renewals raise the regularity score; inactivity lowers it.
    regular_scores = [
        centers[index, 0] + centers[index, 4] - centers[index, 2]
        for index in range(len(centers))
    ]
    regular = max(remaining, key=lambda index: regular_scores[index])
    labels[regular] = SEGMENT_NAMES["regular"]
    remaining.remove(regular)

    if remaining:
        dormant = max(remaining, key=lambda index: centers[index, 2] - centers[index, 0])
        labels[dormant] = SEGMENT_NAMES["dormant"]
        remaining.remove(dormant)
    if remaining:
        newcomer = min(remaining, key=lambda index: centers[index, 3])
        labels[newcomer] = SEGMENT_NAMES["newcomer"]
        remaining.remove(newcomer)
    if remaining:
        at_risk = min(remaining, key=lambda index: centers[index, 0] - centers[index, 2])
        labels[at_risk] = SEGMENT_NAMES["at_risk"]
        remaining.remove(at_risk)

    for extra_number, cluster_id in enumerate(sorted(remaining), start=1):
        labels[cluster_id] = f"Дополнительный сегмент {extra_number}"
    return labels


def segment_clients(output_dir: Path, seed: int, max_k: int) -> dict:
    frame = build_client_features()
    if len(frame) < 3:
        raise RuntimeError("At least three clients are required for K-Means segmentation")

    scaler = StandardScaler()
    scaled_features = scaler.fit_transform(frame.loc[:, FEATURE_COLUMNS])
    k_values = range(2, min(max_k, len(frame) - 1) + 1)
    candidate_metrics = []
    candidate_models = {}
    for k in k_values:
        model = KMeans(n_clusters=k, n_init=20, random_state=seed)
        cluster_ids = model.fit_predict(scaled_features)
        distinct_clusters = len(set(cluster_ids))
        score = (
            float(silhouette_score(scaled_features, cluster_ids))
            if distinct_clusters == k and 1 < distinct_clusters < len(frame)
            else None
        )
        candidate_models[k] = model
        candidate_metrics.append({
            "k": k,
            "effective_clusters": distinct_clusters,
            "inertia": float(model.inertia_),
            "silhouette_score": score,
        })

    valid_candidates = [item for item in candidate_metrics if item["silhouette_score"] is not None]
    if not valid_candidates:
        raise RuntimeError("Could not calculate a silhouette score for any candidate k")
    selected = max(valid_candidates, key=lambda item: (item["silhouette_score"], -item["k"]))
    selected_k = selected["k"]
    model = candidate_models[selected_k]
    cluster_labels = _label_clusters(model)
    cluster_ids = model.labels_

    output = frame.copy()
    output["cluster_id"] = cluster_ids
    output["segment"] = [cluster_labels[int(cluster_id)] for cluster_id in cluster_ids]

    cluster_profiles = []
    centers = scaler.inverse_transform(model.cluster_centers_)
    for cluster_id, center in enumerate(centers):
        cluster_profiles.append({
            "cluster_id": cluster_id,
            "segment": cluster_labels[cluster_id],
            "clients": int((cluster_ids == cluster_id).sum()),
            "center": {feature: float(value) for feature, value in zip(FEATURE_COLUMNS, center)},
        })

    metrics = {
        "seed": seed,
        "features": list(FEATURE_COLUMNS),
        "clients": int(len(frame)),
        "selection_rule": "Highest silhouette score; ties prefer fewer clusters",
        "selected_k": selected_k,
        "selected_silhouette_score": selected["silhouette_score"],
        "candidate_metrics": candidate_metrics,
        "cluster_profiles": cluster_profiles,
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    output.to_csv(output_dir / "client_segments.csv", index=False)
    with (output_dir / "segment_metrics.json").open("w", encoding="utf-8") as metrics_file:
        json.dump(metrics, metrics_file, ensure_ascii=False, indent=2)
        metrics_file.write("\n")
    joblib.dump({
        "scaler": scaler,
        "model": model,
        "feature_columns": list(FEATURE_COLUMNS),
        "segment_labels": cluster_labels,
    }, output_dir / "segment_model.joblib")

    print(f"Clients: {len(frame)} | selected k: {selected_k} | silhouette: {selected['silhouette_score']:.3f}")
    print(f"Saved segments, metrics, and model to {output_dir}")
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "ml" / "artifacts")
    parser.add_argument("--seed", type=int, default=20261215)
    parser.add_argument("--max-k", type=int, default=6)
    args = parser.parse_args()
    if args.max_k < 2:
        parser.error("--max-k must be at least 2")
    segment_clients(args.output_dir, args.seed, args.max_k)
