from fastapi.testclient import TestClient
from backend.app.main import create_app
from backend.app.config import Settings
from backend.app.schemas import Proposal


class TestInference:
    __test__ = False

    def __init__(self):
        self.audio = None

    async def capabilities(self):
        return {"integrations": {}, "local": {"state": "ready"}}

    async def transcribe(self, audio, language):
        self.audio = audio
        return "Customer Nila appliance repair 700"

    async def interpret(self, text, context, language):
        return Proposal(
            intent="new_job",
            changes=[
                {"field": key, "value": value, "evidence": value}
                for key, value in [
                    ("customer", "Nila"),
                    ("service", "appliance repair"),
                    ("billed", "700"),
                ]
            ],
        )


def test_authenticated_pcm_socket_produces_only_unconfirmed_draft(tmp_path):
    inference = TestInference()
    app = create_app(
        Settings(database_path=str(tmp_path / "socket.sqlite3")), inference
    )
    with TestClient(
        app, base_url="http://localhost", client=("127.0.0.1", 5000)
    ) as client:
        boot = client.get("/api/bootstrap").json()
        with client.websocket_connect(
            "ws://localhost/api/voice", headers={"Origin": "http://localhost"}
        ) as socket:
            socket.send_json({"csrf_token": boot["csrf_token"]})
            assert socket.receive_json()["type"] == "ready"
            socket.send_json(
                {
                    "type": "begin",
                    "turn_id": "voice-test-turn",
                    "expected_version": 0,
                    "language": "en-IN",
                    "summary_token": None,
                }
            )
            socket.send_bytes(b"\0\0" * 4000)
            socket.send_bytes(b"\0\0" * 4000)
            socket.send_json({"type": "end"})
            assert socket.receive_json()["type"] == "processing"
            assert socket.receive_json()["text"] == "Customer Nila appliance repair 700"
            result = socket.receive_json()
            assert result["type"] == "result"
            assert result["draft"]["data"]["billed_paise"] == 70000
            assert result["draft"]["state"] == "clarifying"
        assert inference.audio == b"\0\0" * 8000
        assert client.get("/api/state").json()["records"] == []
