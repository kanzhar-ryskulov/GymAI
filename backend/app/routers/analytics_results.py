"""Admin endpoints for exposing generated ML artifacts."""

import csv
import io
import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.dependencies import require_admin
from app.models import Client, User
from app.schemas.analytics import ChurnRiskRead
from app.services.churn_features import CHURN_FEATURE_COLUMNS, build_current_client_churn_features
from app.services.retention_agent import build_retention_advice

router = APIRouter(prefix="/admin/analytics", tags=["admin analytics"])
ARTIFACT_DIR = Path(__file__).resolve().parents[3] / "ml" / "artifacts"


def _artifact_error(message: str) -> HTTPException:
    return HTTPException(status_code=503, detail=message)


def _read_json_artifact(filename: str) -> dict | None:
    path = ARTIFACT_DIR / filename
    if not path.is_file():
        return None
    try:
        with path.open(encoding="utf-8") as artifact:
            result = json.load(artifact)
    except (OSError, json.JSONDecodeError) as exc:
        raise _artifact_error(f"Could not read ML artifact '{filename}'") from exc
    if not isinstance(result, dict):
        raise _artifact_error(f"ML artifact '{filename}' has an invalid format")
    return result


def _load_churn_rows(db: Session, limit: int | None = None) -> list[ChurnRiskRead]:
    model_path = ARTIFACT_DIR / "churn_model.joblib"
    if not model_path.is_file():
        raise _artifact_error("Churn model is missing; run backend/scripts/train_churn_model.py")
    try:
        import joblib
        import pandas as pd

        bundle = joblib.load(model_path)
        model = bundle["model"]
        feature_columns = bundle["feature_columns"]
        if list(feature_columns) != list(CHURN_FEATURE_COLUMNS):
            raise ValueError("The saved model feature columns do not match the API feature builder")
        clients = (
            db.query(Client)
            .options(joinedload(Client.user))
            .order_by(Client.id)
            .all()
        )
        rows = []
        for client in clients:
            try:
                features = build_current_client_churn_features(client.id, db)
            except ValueError:
                # A client without a current active membership has no live churn snapshot.
                continue
            rows.append((client, features))
        if not rows:
            return []
        frame = pd.DataFrame([features for _, features in rows], columns=feature_columns)
        probabilities = model.predict_proba(frame)
        classes = list(model.classes_)
        positive_class_index = classes.index(1)
        results = []
        for index, (client, features) in enumerate(rows):
            probability = float(probabilities[index][positive_class_index])
            risk_level, risk_signals, recommendation = build_retention_advice(features, probability)
            results.append(ChurnRiskRead(
                client_id=client.id,
                full_name=client.full_name,
                email=client.user.email,
                churn_probability=probability,
                risk_level=risk_level,
                risk_signals=risk_signals,
                recommendation=recommendation,
            ))
        results.sort(key=lambda result: (-result.churn_probability, result.client_id))
        return results[:limit] if limit is not None else results
    except HTTPException:
        raise
    except (ImportError, OSError, KeyError, TypeError, ValueError, AttributeError) as exc:
        raise _artifact_error("Churn model artifact is invalid or its ML dependencies are unavailable") from exc


@router.get("/churn-risk", response_model=list[ChurnRiskRead])
def read_churn_risk(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
    limit: int = Query(default=100, ge=1, le=1000),
):
    return _load_churn_rows(db, limit)


@router.get("/churn-risk/export.csv", include_in_schema=True)
def export_churn_risk_csv(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    results = _load_churn_rows(db)
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["client_id", "full_name", "email", "churn_probability"])
    writer.writerows(
        [row.client_id, row.full_name, row.email, row.churn_probability]
        for row in results
    )
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=churn-risk.csv"},
    )


@router.get("/segments")
def read_client_segments(
    _: User = Depends(require_admin),
    limit: int = Query(default=1000, ge=1, le=10000),
):
    path = ARTIFACT_DIR / "client_segments.csv"
    if not path.is_file():
        raise _artifact_error("Client segments are missing; run backend/scripts/segment_clients.py")
    try:
        import pandas as pd

        frame = pd.read_csv(path)
        required = {"client_id", "cluster_id", "segment"}
        if not required.issubset(frame.columns):
            raise ValueError("Segment CSV is missing required columns")
        return json.loads(frame.head(limit).to_json(orient="records"))
    except (ImportError, OSError, ValueError) as exc:
        raise _artifact_error("Client segments artifact is invalid or pandas is unavailable") from exc


@router.get("/model-metrics")
def read_model_metrics(_: User = Depends(require_admin)):
    churn_metrics = _read_json_artifact("metrics.json")
    segment_metrics = _read_json_artifact("segment_metrics.json")
    if churn_metrics is None and segment_metrics is None:
        raise _artifact_error("Model metrics are missing; train churn and segment models first")
    return {"churn": churn_metrics, "segmentation": segment_metrics}
