import pytest
from fastapi.testclient import TestClient
from backend.app.config import Settings
from backend.app.main import create_app


def test_storage_ready_without_models_or_keys(client):
    assert client.get("/health/ready").status_code == 200
    bootstrap = client.get("/api/bootstrap")
    assert bootstrap.status_code == 200
    assert bootstrap.json()["local"]["state"] == "initializing"
    assert bootstrap.json()["records"] == []
    assert "HttpOnly" in bootstrap.headers["set-cookie"]


def test_missing_provider_honest_and_no_write(client):
    bootstrap = client.get("/api/bootstrap").json()
    response = client.post(
        "/api/turns",
        json={"text": "A new job", "turn_id": "unique-turn-1", "expected_version": 0},
        headers={"Origin": "http://localhost", "X-CSRF-Token": bootstrap["csrf_token"]},
    )
    assert response.status_code == 503
    assert client.get("/api/state").json()["records"] == []


def test_missing_auth_or_csrf_and_spoofed_owner_are_rejected(client):
    assert client.get("/api/state").status_code == 401
    bootstrap = client.get("/api/bootstrap").json()
    assert (
        client.post(
            "/api/turns",
            json={"text": "hello", "turn_id": "unique-turn-1", "expected_version": 0},
        ).status_code
        == 403
    )
    response = client.post(
        "/api/turns",
        json={
            "text": "hello",
            "turn_id": "unique-turn-1",
            "expected_version": 0,
            "business_id": "other",
        },
        headers={"Origin": "http://localhost", "X-CSRF-Token": bootstrap["csrf_token"]},
    )
    assert response.status_code == 422


def test_hosted_mode_never_defaults_to_unauthenticated_owner(database_options):
    app = create_app(
        Settings(
            **database_options,
            app_mode="hosted",
            public_origin="https://ledger.example",
            stt_provider="sarvam",
            nlu_provider="sarvam",
            tts_provider="sarvam",
        ),
    )
    with TestClient(
        app, base_url="https://ledger.example", client=("10.0.0.2", 5000)
    ) as client:
        assert client.get("/api/bootstrap").json()["login_required"]
        assert client.get("/api/state").status_code == 401
        assert (
            client.post(
                "/api/login",
                json={"token": ""},
                headers={"Origin": "https://ledger.example"},
            ).status_code
            == 401
        )


def test_local_mode_rejects_remote_clients(database_options):
    app = create_app(Settings(**database_options))
    with TestClient(
        app, base_url="http://localhost", client=("192.168.1.2", 5000)
    ) as client:
        assert client.get("/api/bootstrap").status_code == 403


def test_websocket_rejects_cross_origin(client):
    client.get("/api/bootstrap")
    from starlette.websockets import WebSocketDisconnect

    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(
            "/api/voice", headers={"Origin": "https://attacker.example"}
        ):
            pass


def test_json_body_is_bounded_before_interpretation(client):
    response = client.post(
        "/api/turns",
        content=b"x" * 32769,
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 413
    assert response.json()["code"] == "request_too_large"
