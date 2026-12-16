"""Train and compare churn classifiers using the shared API-24 feature set."""

import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FEATURES = (
    "visits_last_30_days",
    "average_visits_per_week",
    "days_since_last_visit",
    "remaining_membership_days",
    "past_renewals",
    "age",
    "membership_type",
)
NUMERIC_FEATURES = [feature for feature in FEATURES if feature != "membership_type"]


def _build_pipeline(classifier) -> Pipeline:
    preprocessing = ColumnTransformer(
        transformers=[
            ("numeric", StandardScaler(), NUMERIC_FEATURES),
            ("membership_type", OneHotEncoder(handle_unknown="ignore"), ["membership_type"]),
        ]
    )
    return Pipeline([
        ("preprocessing", preprocessing),
        ("classifier", classifier),
    ])


def _metrics(model: Pipeline, features: pd.DataFrame, target: pd.Series) -> dict:
    predictions = model.predict(features)
    probabilities = model.predict_proba(features)[:, 1]
    return {
        "accuracy": float(accuracy_score(target, predictions)),
        "precision": float(precision_score(target, predictions, zero_division=0)),
        "recall": float(recall_score(target, predictions, zero_division=0)),
        "f1": float(f1_score(target, predictions, zero_division=0)),
        "roc_auc": float(roc_auc_score(target, probabilities)),
        "confusion_matrix": confusion_matrix(target, predictions, labels=[0, 1]).tolist(),
    }


def train(dataset_path: Path, artifact_dir: Path, seed: int) -> dict:
    if not dataset_path.is_file():
        raise FileNotFoundError(
            f"Dataset not found at {dataset_path}. Run prepare_churn_dataset.py first."
        )
    frame = pd.read_csv(dataset_path)
    required_columns = {"client_id", "churned", *FEATURES}
    missing_columns = sorted(required_columns - set(frame.columns))
    if missing_columns:
        raise ValueError(f"Dataset is missing required columns: {', '.join(missing_columns)}")
    if frame.empty:
        raise ValueError("Dataset is empty")

    target = frame["churned"].astype(int)
    if not target.isin([0, 1]).all():
        raise ValueError("Target column 'churned' must contain only 0 and 1")
    clients_per_class = frame.assign(_target=target).groupby("_target")["client_id"].nunique()
    if len(clients_per_class) != 2 or (clients_per_class < 5).any():
        raise ValueError("At least five distinct clients are required for each churn class")

    features = frame.loc[:, FEATURES]
    splitter = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
    train_indices, test_indices = next(splitter.split(features, target, groups=frame["client_id"]))
    x_train, x_test = features.iloc[train_indices], features.iloc[test_indices]
    y_train, y_test = target.iloc[train_indices], target.iloc[test_indices]
    if y_train.nunique() < 2 or y_test.nunique() < 2:
        raise ValueError("The grouped train/test split must contain both churn classes")

    candidates = {
        "logistic_regression": _build_pipeline(
            LogisticRegression(max_iter=2000, class_weight="balanced", random_state=seed)
        ),
        "random_forest": _build_pipeline(
            RandomForestClassifier(
                n_estimators=300,
                class_weight="balanced_subsample",
                random_state=seed,
                n_jobs=-1,
            )
        ),
    }

    results = {}
    for name, model in candidates.items():
        model.fit(x_train, y_train)
        results[name] = _metrics(model, x_test, y_test)

    selected_name = max(
        results,
        key=lambda name: (results[name]["roc_auc"], results[name]["f1"], results[name]["accuracy"]),
    )
    metrics = {
        "target": "churned",
        "positive_class": 1,
        "seed": seed,
        "split": "StratifiedGroupKFold, 5 folds; one held-out fold, grouped by client_id",
        "train_rows": int(len(train_indices)),
        "test_rows": int(len(test_indices)),
        "train_clients": int(frame.iloc[train_indices]["client_id"].nunique()),
        "test_clients": int(frame.iloc[test_indices]["client_id"].nunique()),
        "feature_columns": list(FEATURES),
        "selection_rule": "Highest held-out ROC-AUC; ties are broken by F1, then accuracy",
        "selected_model": selected_name,
        "models": results,
    }

    artifact_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "model": candidates[selected_name],
            "feature_columns": list(FEATURES),
            "target": "churned",
            "selected_model": selected_name,
        },
        artifact_dir / "churn_model.joblib",
    )
    with (artifact_dir / "metrics.json").open("w", encoding="utf-8") as output_file:
        json.dump(metrics, output_file, ensure_ascii=False, indent=2)
        output_file.write("\n")

    print(f"Selected model: {selected_name} (ROC-AUC={results[selected_name]['roc_auc']:.3f})")
    print(f"Saved model and metrics to {artifact_dir}")
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        type=Path,
        default=PROJECT_ROOT / "data" / "generated" / "churn_dataset.csv",
    )
    parser.add_argument("--artifact-dir", type=Path, default=PROJECT_ROOT / "ml" / "artifacts")
    parser.add_argument("--seed", type=int, default=20261215)
    args = parser.parse_args()
    train(args.dataset, args.artifact_dir, args.seed)
