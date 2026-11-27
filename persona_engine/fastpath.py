"""Reactive pool. Target ratio 0.40; under that, warn."""
from __future__ import annotations

import random


class FastPath:
    def __init__(self, pool: dict[str, list[str]], target: float = 0.40):
        self.pool, self.target = pool, target
        self.hits = self.calls = 0

    def eligible(self, intent_tag: str) -> bool:
        return intent_tag == "reactive" and bool(self.pool)

    def draw(self, persona_id: str, rng: random.Random) -> str | None:
        lines = self.pool.get(persona_id) or []
        return rng.choice(lines) if lines else None

    def record(self, hit: bool) -> None:
        self.calls += 1
        self.hits += int(hit)

    @property
    def ratio(self) -> float:
        return self.hits / self.calls if self.calls else 0.0
