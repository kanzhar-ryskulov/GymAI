"""Turn churn scores and current client signals into staff-facing advice."""

from typing import Literal

RiskLevel = Literal["low", "medium", "high"]


def build_retention_advice(
    features: dict[str, int | float | str],
    churn_probability: float,
) -> tuple[RiskLevel, list[str], str]:
    """Build a small, explainable action plan from model score and live features.

    Signals describe observable client data. They are not model feature attribution.
    """
    risk_level: RiskLevel = "high" if churn_probability >= 0.7 else "medium" if churn_probability >= 0.4 else "low"
    days_since_visit = int(features["days_since_last_visit"])
    visits_last_30_days = int(features["visits_last_30_days"])
    remaining_days = int(features["remaining_membership_days"])

    signals: list[str] = []
    if days_since_visit >= 14:
        signals.append(f"Не было посещений {days_since_visit} дней")
    if visits_last_30_days <= 3:
        signals.append(f"Всего {visits_last_30_days} посещений за последние 30 дней")
    if remaining_days <= 14:
        signals.append(f"Абонемент заканчивается через {remaining_days} дней")

    if days_since_visit >= 14:
        recommendation = "Свяжитесь с клиентом, узнайте, что мешает посещать зал, и предложите подобрать удобное время."
    elif remaining_days <= 14:
        recommendation = "Напомните об окончании абонемента и предложите подходящие варианты продления."
    elif visits_last_30_days <= 3:
        recommendation = "Уточните удобный график клиента и предложите короткий план возвращения к тренировкам."
    elif risk_level == "high":
        recommendation = "Запланируйте персональный контакт и проверьте, подходят ли клиенту текущий график и программа."
    elif risk_level == "medium":
        recommendation = "Добавьте клиента в список наблюдения и проверьте его посещения на следующей неделе."
    else:
        recommendation = "Продолжайте обычное сопровождение и пересмотрите оценку при следующем обновлении данных."

    if not signals:
        signals.append("Посещения и срок абонемента не показывают явного повода для срочного контакта")

    return risk_level, signals, recommendation
