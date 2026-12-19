from datetime import date, datetime, time, timedelta

import pytest

from app.models import (
    BodyMetric,
    Client,
    Membership,
    MembershipType,
    Payment,
    Program,
    Task,
    User,
    Visit,
)
from app.services.nutrition import calculate_nutrition


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


def _generate_program(api_client, register_user):
    registration = register_user()
    token = registration.json()["access_token"]
    headers = _bearer(token)
    metric = api_client.post(
        "/body-metrics/me",
        headers=headers,
        json={"measured_at": date.today().isoformat(), "weight_kg": 80},
    )
    assert metric.status_code == 201
    program = api_client.post("/client/program/generate", headers=headers)
    assert program.status_code == 201
    return token, program.json()


def test_membership_purchase_sets_expiration_and_records_payment(
    api_client, register_user, session_factory
):
    token = register_user().json()["access_token"]
    db = session_factory()
    try:
        membership_type = MembershipType(name="Monthly", duration_days=30, price=49.99)
        db.add(membership_type)
        db.commit()
        membership_type_id = membership_type.id
    finally:
        db.close()

    response = api_client.post(
        "/client/memberships/purchase",
        headers=_bearer(token),
        json={"membership_type_id": membership_type_id},
    )

    assert response.status_code == 201
    membership = response.json()
    assert membership["start_date"] == date.today().isoformat()
    assert membership["end_date"] == (date.today() + timedelta(days=30)).isoformat()
    assert membership["status"] == "active"

    db = session_factory()
    try:
        payment = db.query(Payment).filter(Payment.membership_id == membership["id"]).one()
        assert payment.amount == pytest.approx(49.99)
        assert payment.client_id == membership["client_id"]
    finally:
        db.close()


def test_admin_can_create_a_visit(api_client, register_user, admin_token, session_factory):
    register_user(email="visit-client@example.com")
    db = session_factory()
    try:
        client = (
            db.query(Client)
            .join(User)
            .filter(User.email == "visit-client@example.com")
            .one()
        )
        client_id = client.id
    finally:
        db.close()

    visited_at = datetime.now().replace(microsecond=0)
    response = api_client.post(
        "/admin/visits",
        headers=_bearer(admin_token),
        json={
            "client_id": client_id,
            "duration_minutes": 55,
            "visited_at": visited_at.isoformat(),
        },
    )

    assert response.status_code == 201
    assert response.json()["client_id"] == client_id
    assert response.json()["duration_minutes"] == 55
    assert response.json()["visited_at"] == visited_at.isoformat()


def test_dashboard_summary_calculates_stats_from_database(
    api_client, register_user, admin_token, session_factory
):
    register_user(email="dashboard-client@example.com")
    today = date.today()
    now = datetime.now().replace(microsecond=0)
    db = session_factory()
    try:
        client = (
            db.query(Client)
            .join(User)
            .filter(User.email == "dashboard-client@example.com")
            .one()
        )
        membership_type = MembershipType(name="Dashboard monthly", duration_days=30, price=49.99)
        db.add(membership_type)
        db.flush()
        membership = Membership(
            client_id=client.id,
            membership_type_id=membership_type.id,
            start_date=today,
            end_date=today + timedelta(days=30),
            status="active",
        )
        db.add(membership)
        db.flush()
        db.add(
            Payment(
                client_id=client.id,
                membership_id=membership.id,
                amount=49.99,
                paid_at=now,
            )
        )
        db.add_all(
            [
                Visit(client_id=client.id, visited_at=now, duration_minutes=45),
                Visit(client_id=client.id, visited_at=now, duration_minutes=60),
            ]
        )
        db.commit()
    finally:
        db.close()

    response = api_client.get("/admin/dashboard/summary", headers=_bearer(admin_token))

    assert response.status_code == 200
    assert response.json() == {
        "active_clients": 1,
        "active_memberships": 1,
        "monthly_revenue": 49.99,
        "average_visits": 2.0,
        "new_clients": 1,
        "renewals": 0,
    }


def test_calorie_and_macro_calculation():
    birth_date = date(1990, 6, 15)
    today = date.today()
    age = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
    bmr = 10 * 70 + 6.25 * 175 - 5 * age + 5
    expected_calories = int(round((bmr * 1.375 * 0.85) / 10) * 10)

    result = calculate_nutrition(
        birth_date=birth_date,
        gender="male",
        height_cm=175,
        weight_kg=70,
        goal="weight_loss",
        days_per_week=3,
    )

    assert result["calories"] == expected_calories
    assert result["protein_grams"] == pytest.approx(126.0)
    assert result["fat_grams"] == pytest.approx(expected_calories * 0.25 / 9, abs=0.1)
    expected_carbs = (expected_calories - 126 * 4 - expected_calories * 0.25) / 4
    assert result["carbs_grams"] == pytest.approx(expected_carbs, abs=0.1)
    with pytest.raises(ValueError, match="Weight must be a positive finite number"):
        calculate_nutrition(
            birth_date=birth_date,
            gender="male",
            height_cm=175,
            weight_kg=0,
            goal="weight_loss",
            days_per_week=3,
        )


def test_program_generation_creates_workouts_and_nutrition(api_client, register_user):
    _, program = _generate_program(api_client, register_user)

    assert program["is_active"] is True
    assert program["version"] == 1
    assert len(program["workout_days"]) == 3
    assert all(day["workout_items"] for day in program["workout_days"])
    assert len(program["meal_plans"]) == 1
    meal_plan = program["meal_plans"][0]
    assert meal_plan["calories"] > 0
    assert meal_plan["protein_grams"] > 0
    assert meal_plan["fat_grams"] > 0
    assert meal_plan["carbs_grams"] >= 0


def test_completing_task_updates_progress_statistics(
    api_client, register_user, session_factory
):
    token, program = _generate_program(api_client, register_user)
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    db = session_factory()
    try:
        client = (
            db.query(Client)
            .join(User)
            .filter(User.email == "client@example.com")
            .one()
        )
        tasks = [
            Task(
                client_id=client.id,
                program_id=program["id"],
                title=f"Task {index}",
                description=f"Complete task {index}",
                week_number=1,
                week_start=week_start,
            )
            for index in (1, 2)
        ]
        db.add_all(tasks)
        db.add_all([
            Visit(
                client_id=client.id,
                visited_at=datetime.combine(week_start - timedelta(days=2), time(hour=12)),
                duration_minutes=45,
            ),
            Visit(
                client_id=client.id,
                visited_at=datetime.combine(today, time(hour=12)),
                duration_minutes=50,
            ),
        ])
        db.commit()
        task_id = tasks[0].id
    finally:
        db.close()

    completion = api_client.patch(
        f"/client/tasks/{task_id}/complete",
        headers=_bearer(token),
    )
    assert completion.status_code == 200
    assert completion.json()["is_completed"] is True
    assert completion.json()["completed_at"] is not None

    progress = api_client.get("/client/progress", headers=_bearer(token))
    assert progress.status_code == 200
    stats = progress.json()
    assert stats["completed_tasks"] == 1
    assert stats["total_tasks"] == 2
    assert stats["task_completion_percent"] == 50.0
    assert stats["visits_count"] == 2
    assert stats["visits_this_week"] == 1
    assert len(stats["weight_history"]) == 1
