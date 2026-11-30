"""Input, review and command routing with explicit transcript fixtures."""
from typing import get_args
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from backend.app.config import Settings
from backend.app.inference import Engine
from backend.app.main import create_app
from backend.app.normalization import InvalidFact, money, positive_confirmation
from backend.app.short_answers import interpret_short_answer
from backend.app.voice_languages import GUIDES, InputLanguage, reply_language
from conftest import UnavailableModels


class TranscriptFixture(UnavailableModels):
    """The byte payload is a test marker. Recognition quality is tested separately."""
    text = ""
    language = ""

    async def transcribe(self, pcm, language):
        assert pcm == bytes(3200)
        self.language = language
        return self.text


@pytest.mark.parametrize("locale", GUIDES)
def test_localized_voice_review_and_confirm(tmp_path, locale):
    provider = TranscriptFixture()
    app = create_app(Settings(database_path=str(tmp_path / "ledger.sqlite3")), provider)
    with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 1234)) as client:
        boot = client.get("/api/bootstrap").json()
        guide = boot["voice_languages"][locale]
        assert set(boot["voice_languages"]) == set(get_args(InputLanguage))
        headers = {"Origin": "http://localhost", "X-CSRF-Token": boot["csrf_token"]}
        initial = client.post("/api/drafts/manual", headers=headers, json={
            "expected_version": 0, "language": locale, "fields": {
                "customer": "Example", "service": "Repair", "billed": "500", "received": "0"
            }
        }).json()["draft"]
        with client.websocket_connect("ws://localhost/api/voice", headers={"Origin": "http://localhost"}) as ws:
            ws.send_json({"csrf_token": boot["csrf_token"]})
            assert ws.receive_json()["type"] == "ready"

            def say(text, draft):
                provider.text = text
                ws.send_json({"type": "begin", "turn_id": str(uuid4()), "language": locale,
                              "draft_id": draft["id"], "expected_version": draft["version"],
                              "summary_token": draft["summary_token"]})
                ws.send_bytes(bytes(3200))
                ws.send_json({"type": "end"})
                assert ws.receive_json()["type"] == "processing"
                assert ws.receive_json()["text"] == text
                result = ws.receive_json()
                assert result["type"] == "result", result
                assert provider.language == locale
                return result

            corrected = say(guide["correction"] + ".", initial)["draft"]
            assert corrected["data"]["billed_paise"] == 60000
            assert corrected["summary_token"] != initial["summary_token"]
            paid = say(guide["payment"], corrected)["draft"]
            assert paid["data"]["method"] == "cash"
            assert paid["totals"]["outstanding_paise"] == 30000
            reviewed = say(guide["repeat"], paid)["draft"]
            saved = say(guide["confirm"] + "!", reviewed)
            assert saved["operation"]["outstanding_paise"] == 30000
            assert saved["language"] == locale
            assert not positive_confirmation(guide["confirm"] + "?", locale)
            assert not positive_confirmation("no " + guide["confirm"], locale)
        assert len(client.get("/api/state").json()["records"]) == 1
        assert interpret_short_answer(guide["cancel"], {}, locale).intent == "cancel"
        assert interpret_short_answer(guide["dues"] + "?", {}, locale).intent == "query_dues"
        assert reply_language(locale) in ("ta-IN", "en-IN")


def test_recognition_available_during_codec_initialization():
    engine = Engine()
    engine.report("stt", "ready", "verified", 100)
    engine.report("nlu", "ready", "verified", 100)
    engine.report("tts", "ready", "verified", 100)
    engine.require("stt")
    engine.require("nlu")
    assert engine.status["roles"]["tts"]["state"] != "ready"
    engine.report("snac", "ready", "verified", 100)
    engine.require("tts")


@pytest.mark.parametrize("spoken,paise", [
    ("पाँच सौ रुपये", 50000), ("५ लाख", 50000000), ("পাঁচশো টাকা", 50000),
    ("પાંચ સો રૂપિયા", 50000), ("పది", None), ("૫ કદાચ", None),
])
def test_regional_amounts_require_a_complete_number(spoken, paise):
    if paise is None:
        with pytest.raises(InvalidFact):
            money(spoken)
    else:
        assert money(spoken) == paise


@pytest.mark.parametrize("text", [
    "I repaired a fan for Mina. The bill was 500 rupees. She paid 200 in cash.",
    GUIDES["en-IN"].job,
])
def test_explicit_repair_runs_without_interpreter(tmp_path, text):
    provider = UnavailableModels()
    app = create_app(Settings(database_path=str(tmp_path / "ledger.sqlite3")), provider)
    with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 1234)) as client:
        boot = client.get("/api/bootstrap").json()
        response = client.post("/api/turns", headers={"Origin": "http://localhost",
            "X-CSRF-Token": boot["csrf_token"]}, json={"text": text, "language": "en-IN",
            "expected_version": 0, "turn_id": str(uuid4())})
        assert response.status_code == 200
        draft = response.json()["draft"]
        assert draft["state"] == "awaiting_confirmation"
        assert draft["data"]["customer"] in {"Mina", "Meena"}
        assert draft["data"]["billed_paise"] == 50000 and draft["data"]["received_paise"] == 20000
        assert draft["totals"]["outstanding_paise"] == 30000
        assert client.get("/api/state").json()["records"] == []


def test_qualified_job_goes_to_interpreter():
    assert interpret_short_answer(GUIDES["en-IN"].job + " Actually she did not pay.", {}) is None
