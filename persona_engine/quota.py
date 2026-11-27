"""Backend governor. Switch at 15% remaining, never let a 429 reach a send."""
from __future__ import annotations

ORDER = ("groq", "gemini", "openrouter")


class Quota:
    def __init__(self, caps: dict[str, int], switch_at: float = 0.15):
        self.caps, self.remaining, self.switch_at = caps, dict(caps), switch_at

    def usable(self) -> list[str]:
        return [b for b in ORDER
                if self.remaining.get(b, 0) > self.caps.get(b, 0) * self.switch_at]

    def take(self, backend: str) -> bool:
        if self.remaining.get(backend, 0) <= 0:
            return False
        self.remaining[backend] -= 1
        return True

    def note_429(self, backend: str) -> None:
        self.remaining[backend] = 0

    def note_failure(self, backend: str) -> None:
        self.remaining[backend] = max(0, self.remaining.get(backend, 0) - 3)

    def dry(self) -> bool:
        return not self.usable()
