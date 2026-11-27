"""Gateway token check. Fail-closed: no token, no send."""
from __future__ import annotations

import asyncio
import json
import urllib.request


class Gateway:
    def __init__(self, base: str, token: str):
        self.base, self.token = base.rstrip("/"), token

    async def authorize(self, persona_id: str, text: str) -> tuple[bool, str]:
        if not self.token:
            return False, "no-token"

        def _post():
            req = urllib.request.Request(
                f"{self.base}/authorize",
                data=json.dumps({"persona": persona_id, "text": text}).encode(),
                headers={"Authorization": f"Bearer {self.token}",
                         "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=15) as r:
                return json.loads(r.read() or b"{}")
        try:
            body = await asyncio.wait_for(asyncio.to_thread(_post), 20)
            return bool(body.get("ok")), body.get("reason", "")
        except Exception as e:
            return False, f"gateway-error:{type(e).__name__}"
