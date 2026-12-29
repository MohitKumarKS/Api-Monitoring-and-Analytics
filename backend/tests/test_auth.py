from app.core.security import hash_api_key
from app.models.user import User
from tests.conftest import register_and_auth


def test_register_login_and_me(client):
    reg, headers = register_and_auth(client, "Alice", "alice@example.com")
    assert reg["user"]["email"] == "alice@example.com"
    assert "password_hash" not in reg["user"]
    assert "api_key" not in reg["user"]
    assert reg["user"]["api_key_prefix"].startswith("aps_")

    me = client.get("/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["name"] == "Alice"

    login = client.post(
        "/auth/login",
        json={"email": "alice@example.com", "password": "StrongPass123!"},
    )
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"


def test_duplicate_email_rejected(client):
    register_and_auth(client, "Alice", "alice@example.com")
    dup = client.post(
        "/auth/register",
        json={"name": "Alice2", "email": "alice@example.com", "password": "StrongPass123!"},
    )
    assert dup.status_code == 400


def test_weak_password_rejected(client):
    resp = client.post(
        "/auth/register",
        json={"name": "Short", "email": "short@example.com", "password": "123"},
    )
    assert resp.status_code == 422


def test_invalid_login_and_bad_tokens(client):
    register_and_auth(client, "Alice", "alice@example.com")
    bad_pw = client.post(
        "/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword!"},
    )
    assert bad_pw.status_code == 401

    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer not-a-jwt"}).status_code == 401


def test_profile_update_and_password_change(client):
    _, headers = register_and_auth(client, "Alice", "alice@example.com")

    upd = client.put("/auth/me", json={"name": "Alice Updated"}, headers=headers)
    assert upd.status_code == 200
    assert upd.json()["name"] == "Alice Updated"

    bad_cp = client.post(
        "/auth/change-password",
        json={"current_password": "wrong", "new_password": "NewStrongPassword!9"},
        headers=headers,
    )
    assert bad_cp.status_code == 400

    good_cp = client.post(
        "/auth/change-password",
        json={"current_password": "StrongPass123!", "new_password": "NewStrongPassword!9"},
        headers=headers,
    )
    assert good_cp.status_code == 200

    assert client.post(
        "/auth/login",
        json={"email": "alice@example.com", "password": "StrongPass123!"},
    ).status_code == 401
    assert client.post(
        "/auth/login",
        json={"email": "alice@example.com", "password": "NewStrongPassword!9"},
    ).status_code == 200


def test_api_key_hashed_storage_and_one_time_reveal(client, db_session):
    reg, headers = register_and_auth(client, "Alice", "alice@example.com")
    rot = client.post("/auth/generate-api-key", headers=headers)
    assert rot.status_code == 200
    raw_key = rot.json()["api_key"]
    prefix = rot.json()["api_key_prefix"]
    assert raw_key.startswith(prefix)

    user = db_session.query(User).filter(User.id == reg["user"]["id"]).first()
    assert user.api_key_hash == hash_api_key(raw_key)
    assert user.api_key_hash != raw_key
    assert user.api_key_prefix == prefix

    me = client.get("/auth/me", headers=headers).json()
    assert "api_key" not in me
    assert me["api_key_prefix"] == prefix
