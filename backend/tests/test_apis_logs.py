from tests.conftest import register_and_auth


def test_api_crud_and_validation(client):
    _, headers = register_and_auth(client, "Alice", "alice@example.com")

    # Invalid URL scheme rejected
    bad = client.post(
        "/apis",
        json={"name": "Bad", "base_url": "ftp://example.com"},
        headers=headers,
    )
    assert bad.status_code == 422

    # Create
    created = client.post(
        "/apis",
        json={"name": "Orders API", "base_url": "https://orders.example.com", "description": "Orders"},
        headers=headers,
    )
    assert created.status_code == 201
    api_id = created.json()["id"]

    # List
    items = client.get("/apis", headers=headers).json()
    assert len(items) == 1
    assert items[0]["name"] == "Orders API"

    # Update
    updated = client.put(
        f"/apis/{api_id}",
        json={"name": "Orders API v2"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Orders API v2"

    # Delete
    deleted = client.delete(f"/apis/{api_id}", headers=headers)
    assert deleted.status_code == 204
    assert client.get("/apis", headers=headers).json() == []


def test_protected_api_requires_registered_api_no_fk_crash(client):
    _, headers = register_and_auth(client, "NoAPI", "noapi@example.com")
    resp = client.get("/logs/protected-api", headers=headers)
    assert resp.status_code == 400
    assert "Register at least one API" in resp.json()["detail"]


def test_protected_api_logs_real_request_and_csv_export(client):
    _, headers = register_and_auth(client, "Alice", "alice@example.com")
    client.post(
        "/apis",
        json={"name": "Users API", "base_url": "https://users.example.com"},
        headers=headers,
    )

    hit = client.get("/logs/protected-api", headers=headers)
    assert hit.status_code == 200
    body = hit.json()
    assert body["status"] == "ALLOWED"
    assert isinstance(body["response_time_ms"], int)
    assert body["response_time_ms"] >= 1

    logs = client.get("/logs?search=protected-api&status_group=2xx&method=GET", headers=headers).json()
    assert logs["total"] == 1
    assert logs["logs"][0]["is_simulated"] is False

    export = client.get("/logs/export?search=protected-api", headers=headers)
    assert export.status_code == 200
    assert "text/csv" in export.headers["content-type"]
    assert "/logs/protected-api" in export.text


def test_simulate_traffic_marked_as_simulated(client):
    _, headers = register_and_auth(client, "Alice", "alice@example.com")
    client.post(
        "/apis",
        json={"name": "Demo API", "base_url": "https://demo.example.com"},
        headers=headers,
    )
    sim = client.post("/logs/simulate-traffic", headers=headers)
    assert sim.status_code == 200
    assert sim.json()["count"] == 50
    assert sim.json()["simulated"] is True

    logs = client.get("/logs?page=1&page_size=10", headers=headers).json()
    assert logs["total"] == 50
    assert len(logs["logs"]) == 10
    assert all(item["is_simulated"] is True for item in logs["logs"])


def test_settings_validation_and_persistence(client):
    _, headers = register_and_auth(client, "Alice", "alice@example.com")
    bad = client.put("/settings", json={"alert_threshold": 150}, headers=headers)
    assert bad.status_code == 422

    upd = client.put(
        "/settings",
        json={"alert_threshold": 45, "alerts_enabled": False},
        headers=headers,
    )
    assert upd.status_code == 200
    assert upd.json()["alert_threshold"] == 45
    assert upd.json()["alerts_enabled"] is False
