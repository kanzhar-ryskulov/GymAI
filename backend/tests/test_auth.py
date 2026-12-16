from datetime import datetime

from app.models import Client, User, Visit


def test_registration_succeeds_and_duplicate_email_is_rejected(api_client, register_user):
    response = register_user(email="  Client@Example.com  ")

    assert response.status_code == 201
    assert response.json()["access_token"]
    assert response.json()["token_type"] == "bearer"

    duplicate = register_user(email="client@example.com")
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "An account with this email already exists"


def test_login_rejects_incorrect_password(api_client, register_user):
    register_user()

    response = api_client.post(
        "/auth/login",
        json={"email": "client@example.com", "password": "WrongPassword123"},
    )

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_valid_jwt_authenticates_current_user(api_client, register_user):
    registration = register_user()
    token = registration.json()["access_token"]

    response = api_client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["email"] == "client@example.com"
    assert response.json()["role"] == "client"


def test_invalid_jwt_is_rejected(api_client, register_user):
    token = register_user().json()["access_token"]
    header, payload, signature = token.split(".")
    invalid_token = f"{header}.{payload}.{signature}tampered"

    response = api_client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {invalid_token}"},
    )

    assert response.status_code == 401


def test_client_only_sees_their_own_visits(api_client, register_user, session_factory):
    first = register_user(email="first@example.com", full_name="First Client")
    second = register_user(email="second@example.com", full_name="Second Client")
    db = session_factory()
    try:
        first_client = (
            db.query(Client)
            .join(User)
            .filter(User.email == "first@example.com")
            .one()
        )
        second_client = (
            db.query(Client)
            .join(User)
            .filter(User.email == "second@example.com")
            .one()
        )
        db.add_all([
            Visit(client_id=first_client.id, visited_at=datetime(2025, 1, 1), duration_minutes=45),
            Visit(client_id=second_client.id, visited_at=datetime(2025, 1, 2), duration_minutes=60),
        ])
        db.commit()
        first_client_id = first_client.id
    finally:
        db.close()

    response = api_client.get(
        "/client/visits",
        headers={"Authorization": f"Bearer {first.json()['access_token']}"},
    )

    assert response.status_code == 200
    visits = response.json()
    assert len(visits) == 1
    assert visits[0]["client_id"] == first_client_id


def test_client_cannot_access_admin_data(api_client, register_user):
    token = register_user().json()["access_token"]

    response = api_client.get(
        "/admin/dashboard/summary",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
