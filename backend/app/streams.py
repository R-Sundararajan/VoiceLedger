"""Release provider connections and model locks when playback disconnects."""

import time
from anyio import CancelScope
from starlette.concurrency import run_in_threadpool
from starlette.responses import StreamingResponse


class ManagedStream(StreamingResponse):
    def __init__(self, content, *args, on_close=None, **kwargs):
        self.source, self.on_close = content, on_close
        super().__init__(content, *args, **kwargs)

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            if self.on_close:
                self.on_close()
            with CancelScope(shield=True):
                if hasattr(self.source, "aclose"):
                    await self.source.aclose()
                elif hasattr(self.source, "close"):

                    def close():
                        # A cancelled thread-pool iteration may still be completing
                        # its current model token. The stop event makes it exit.
                        while getattr(self.source, "gi_running", False):
                            time.sleep(0.01)
                        self.source.close()

                    await run_in_threadpool(close)
