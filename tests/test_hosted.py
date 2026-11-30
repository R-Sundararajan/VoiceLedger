from contextlib import closing
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app
from backend.app.providers import client as provider_client


def test_hosted_manual_entry_without_inference(database_options, monkeypatch):
    def unexpected_ai_client(*args, **kwargs):
        raise AssertionError(
            "A keyless, cloud-only deployment attempted to contact an inference provider"
        )

    monkeypatch.setattr(provider_client.httpx, "AsyncClient", unexpected_ai_client)
    origin = "https://ledger.example"
    settings = Settings(
        **database_options,
        app_mode="hosted",
        public_origin=origin,
        stt_provider="sarvam",
        nlu_provider="sarvam",
        tts_provider="sarvam",
    )
    app = create_app(settings)
    with TestClient(app, base_url=origin) as client:
        assert client.get("/health/live").status_code == 200
        assert client.get("/health/ready").status_code == 200
        if app.state.db.postgres:

            def unexpected_health_session(*args, **kwargs):
                raise AssertionError("Readiness probes must not wake hosted PostgreSQL")

            with monkeypatch.context() as readiness:
                readiness.setattr(app.state.db, "session", unexpected_health_session)
                assert client.get("/health/ready").json() == {"status": "ready"}
        for headers in (
            {"Origin": "https://other.example"},
            {"Sec-Fetch-Site": "cross-site"},
        ):
            rejected = client.get("/api/bootstrap", headers=headers)
            assert rejected.status_code == 403
            assert "set-cookie" not in rejected.headers
        opening = client.get("/api/bootstrap")
        assert opening.status_code == 200
        assert all(
            flag in opening.headers["set-cookie"].lower()
            for flag in ("httponly", "secure", "samesite=strict")
        )
        boot = opening.json()
        assert boot["public_demo"]
        reopened = client.get("/api/bootstrap")
        assert reopened.json()["csrf_token"] == boot["csrf_token"]
        assert "set-cookie" not in reopened.headers
        assert boot["local"]["state"] == "disabled"
        assert {
            role: state["state"] for role, state in boot["integrations"].items()
        } == {
            "stt": "missing_key",
            "nlu": "missing_key",
            "tts": "missing_key",
        }
        assert client.get("/api/state").status_code == 200
        headers = {"Origin": origin, "X-CSRF-Token": boot["csrf_token"]}
        assert client.get("/api/capabilities").json()["local"]["state"] == "disabled"

        with client.websocket_connect(
            "wss://ledger.example/api/voice", headers={"Origin": origin}
        ) as voice:
            voice.send_json({"csrf_token": headers["X-CSRF-Token"]})
            assert voice.receive_json()["code"] == "missing_key"
        turn = client.post(
            "/api/turns",
            headers=headers,
            json={
                "text": "Finished a repair for Meena",
                "turn_id": str(uuid4()),
                "expected_version": 0,
            },
        )
        assert turn.status_code == 503 and turn.json()["code"] == "missing_key"
        assert client.get("/api/speech/unavailable").json()["code"] == "missing_key"
        transcription = client.post(
            "/api/transcriptions?language=ta-IN",
            headers={**headers, "Content-Type": "application/octet-stream"},
            content=b"\0\0" * 4000,
        )
        assert (
            transcription.status_code == 503
            and transcription.json()["code"] == "missing_key"
        )

        entry = {
            "expected_version": 0,
            "fields": {
                "customer": "Demo Workshop",
                "service": "Filter repair",
                "billed": "800.50",
                "received": "500",
                "method": "cash",
                "material": "125",
            },
        }
        rejected = client.post(
            "/api/drafts/manual",
            headers={**headers, "Origin": "https://other.example"},
            json=entry,
        )
        assert rejected.status_code == 403
        review = client.post("/api/drafts/manual", headers=headers, json=entry)
        assert review.status_code == 200, review.text
        reviewed = review.json()
        assert reviewed["speech_id"] is None
        assert client.get("/api/state").json()["records"] == []
        draft = reviewed["draft"]
        confirm_path = f"/api/drafts/{draft['id']}/confirm"
        body = {
            "expected_version": draft["version"],
            "summary_token": draft["summary_token"],
            "idempotency_key": str(uuid4()),
        }
        with closing(TestClient(app, base_url=origin)) as visitor:
            fresh = visitor.get("/api/bootstrap").json()
            assert fresh["public_demo"] and fresh["draft"] is None
            visitor_headers = {"Origin": origin, "X-CSRF-Token": fresh["csrf_token"]}
            assert (
                visitor.post(confirm_path, headers=headers, json=body).status_code
                == 403
            )
            assert (
                visitor.post(
                    confirm_path, headers=visitor_headers, json=body
                ).status_code
                == 404
            )
            confirmed = client.post(confirm_path, headers=headers, json=body)
            assert confirmed.status_code == 200, confirmed.text
            operation = confirmed.json()["operation"]
            assert operation["outstanding_paise"] == 30050
            invoice = operation["invoice_id"]
            assert visitor.get(f"/api/invoices/{invoice}").status_code == 200
            assert (
                visitor.get(f"/api/operations/{body['idempotency_key']}").status_code
                == 404
            )
            payment = visitor.post(
                "/api/drafts/manual",
                headers=visitor_headers,
                json={
                    "expected_version": 0,
                    "invoice_id": invoice,
                    "fields": {"received": "300.50", "method": "upi"},
                },
            )
            assert payment.status_code == 200, payment.text
            receipt = payment.json()["draft"]
            saved = visitor.post(
                f"/api/drafts/{receipt['id']}/confirm",
                headers=visitor_headers,
                json={
                    "expected_version": receipt["version"],
                    "summary_token": receipt["summary_token"],
                    "idempotency_key": str(uuid4()),
                },
            )
            assert saved.status_code == 200, saved.text
            detail = client.get(f"/api/invoices/{invoice}").json()
            assert detail["outstanding_paise"] == 0
            assert sorted(p["amount_paise"] for p in detail["payments"]) == [
                30050,
                50000,
            ]

        settings.sarvam_api_key = "server-only-test-value"
        configured = client.get("/api/bootstrap")
        assert configured.status_code == 200
        assert configured.json()["integrations"]["stt"]["state"] == "configured"
        assert settings.sarvam_api_key not in configured.text


def test_render_external_origin_is_used_only_as_fallback(monkeypatch):
    monkeypatch.setenv("APP_MODE", "hosted")
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://demo.onrender.com")
    monkeypatch.delenv("PUBLIC_ORIGIN", raising=False)
    assert Settings.from_env().public_origin == "https://demo.onrender.com"
    monkeypatch.setenv("PUBLIC_ORIGIN", "https://ledger.example")
    assert Settings.from_env().public_origin == "https://ledger.example"


def test_legacy_owner_setting_is_ignored(monkeypatch):
    monkeypatch.setenv("OWNER_ACCESS_TOKEN", "previous-render-setting")
    assert "owner_access_token" not in vars(Settings.from_env())
