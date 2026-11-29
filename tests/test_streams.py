import asyncio
import pytest
from starlette.requests import ClientDisconnect
from backend.app.streams import ManagedStream


@pytest.mark.parametrize("asynchronous", [False, True])
def test_disconnected_playback_releases_stream_resources(asynchronous):
    released = []

    def synchronous_source():
        try:
            yield b"first audio"
            yield b"later audio"
        finally:
            released.append("source")

    async def asynchronous_source():
        try:
            yield b"first audio"
            yield b"later audio"
        finally:
            released.append("source")

    source = asynchronous_source() if asynchronous else synchronous_source()
    response = ManagedStream(source, on_close=lambda: released.append("cancel"))

    async def send(message):
        if message["type"] == "http.response.body" and message.get("body"):
            raise OSError("Client stopped playback")

    async def receive():
        return {"type": "http.disconnect"}

    with pytest.raises(ClientDisconnect):
        asyncio.run(
            response({"type": "http", "asgi": {"spec_version": "2.4"}}, receive, send)
        )
    assert released == ["cancel", "source"]
