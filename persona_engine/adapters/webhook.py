"""Reference adapter. Carries the dedupe key; the receiver must honour it."""
from __future__ import annotations

import asyncio
import json
import urllib.request


class Webhook:
    def __init__(self, url: str, token: str = ""):
        self.url, self.token, self.owner = url, token, "webhook"

    async def send(self, persona_id: str, text: str, dedupe: str) -> None:
        def _post():
            req = urllib.request.Request(
                self.url, data=json.dumps(
                    {"persona": persona_id, "text": text, "dedupe": dedupe}).encode(),
                headers={"Content-Type": "application/json",
                         "X-Dedupe": dedupe,
                         **({"Authorization": f"Bearer {self.token}"} if self.token else {})})
            urllib.request.urlopen(req, timeout=20).read()
        await asyncio.to_thread(_post)
