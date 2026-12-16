"""Build a daily visits and revenue forecast from database history."""

import json
import math
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
from sklearn.linear_model import LinearRegression
from sqlalchemy.orm import Session

from app.models import Payment, Visit

ARTIFACT_DIR = Path(__file__).resolve().parents[3] / "ml" / "artifacts"
FORECAST_HORIZON_DAYS = 365
MIN_TRAIN_DAYS = 30
MIN_VALIDATION_DAYS = 7


def _date_features(days: list[date], origin: date) -> np.ndarray:
    """Encode trend, month-of-year, and weekday seasonality for each date."""
    rows = []
    for day in days:
        month_angle = 2 * math.pi * (day.month - 1) / 12
        weekday_angle = 2 * math.pi * day.weekday() / 7
        rows.append([
            (day - origin).days,
            math.sin(month_angle),
            math.cos(month_angle),
            math.sin(weekday_angle),
            math.cos(weekday_angle),
        ])
    return np.asarray(rows, dtype=float)


def _evaluate(target: np.ndarray, predicted: np.ndarray) -> dict:
    errors = np.abs(target - predicted)
    nonzero = target != 0
    return {
        "mae": float(errors.mean()),
        # MAPE is evaluated only where actual activity/revenue is nonzero.
        "mape_percent": (
            float((errors[nonzero] / np.abs(target[nonzero])).mean() * 100)
            if nonzero.any()
            else None
        ),
        "mape_nonzero_days": int(nonzero.sum()),
    }


def build_forecast(db: Session, as_of: date | None = None) -> dict:
    today = as_of or date.today()
    end_at = datetime.combine(today + timedelta(days=1), datetime.min.time())
    visits = db.query(Visit.visited_at).filter(Visit.visited_at < end_at).all()
    payments = (
        db.query(Payment.paid_at, Payment.amount)
        .filter(Payment.paid_at < end_at)
        .all()
    )
    if not visits and not payments:
        raise ValueError("No visit or payment history is available for forecasting")

    history_dates = [row[0].date() for row in visits] + [row[0].date() for row in payments]
    start = min(history_dates)
    history_days = (today - start).days + 1
    if history_days < MIN_TRAIN_DAYS + MIN_VALIDATION_DAYS:
        raise ValueError("At least 37 days of visit or payment history are required")

    daily_visits: dict[date, float] = defaultdict(float)
    daily_revenue: dict[date, float] = defaultdict(float)
    for (visited_at,) in visits:
        daily_visits[visited_at.date()] += 1
    for paid_at, amount in payments:
        daily_revenue[paid_at.date()] += float(amount)

    dates = [start + timedelta(days=offset) for offset in range(history_days)]
    visit_values = np.asarray([daily_visits[day] for day in dates], dtype=float)
    revenue_values = np.asarray([daily_revenue[day] for day in dates], dtype=float)
    validation_days = max(MIN_VALIDATION_DAYS, math.ceil(len(dates) * 0.2))
    split = len(dates) - validation_days
    if split < MIN_TRAIN_DAYS:
        raise ValueError("Not enough history for a time-based training and validation split")

    origin = dates[0]
    history_features = _date_features(dates, origin)
    validation = {}
    fitted = {}
    for name, values in (("visits", visit_values), ("revenue", revenue_values)):
        evaluation_model = LinearRegression()
        evaluation_model.fit(history_features[:split], values[:split])
        validation_predictions = np.maximum(
            evaluation_model.predict(history_features[split:]), 0
        )
        validation[name] = _evaluate(values[split:], validation_predictions)

        model = LinearRegression()
        model.fit(history_features, values)
        fitted[name] = model

    forecast_dates = [
        today + timedelta(days=offset)
        for offset in range(1, FORECAST_HORIZON_DAYS + 1)
    ]
    forecast_features = _date_features(forecast_dates, origin)
    predicted_visits = np.maximum(fitted["visits"].predict(forecast_features), 0)
    predicted_revenue = np.maximum(fitted["revenue"].predict(forecast_features), 0)
    points = []
    for index, day in enumerate(forecast_dates):
        points.append({
            "date": day.isoformat(),
            "visits": round(float(predicted_visits[index]), 2),
            "revenue": round(float(predicted_revenue[index]), 2),
        })

    result = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "history_start": start.isoformat(),
        "history_end": today.isoformat(),
        "history_days": len(dates),
        "validation_days": validation_days,
        "metrics": validation,
        "forecast": points,
    }
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    forecast_path = ARTIFACT_DIR / "forecast.json"
    with forecast_path.open("w", encoding="utf-8") as output:
        json.dump(result, output, ensure_ascii=False, indent=2)
        output.write("\n")
    return result
