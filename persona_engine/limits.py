"""Load ceiling. Enforced, not documented."""
from __future__ import annotations

import asyncio
import os
import resource
import time


class Overloaded(Exception):
    pass


class Limits:
    def __init__(self, cfg: dict, queue_depth):
        self.cfg = cfg
        self._queue_depth = queue_depth
        self.sem = asyncio.Semaphore(cfg["max_concurrent_generations"])
        self.paused_until = 0.0
        self._minute: list[float] = []
        self._per_persona: dict[str, list[float]] = {}

    def rss_mb(self) -> float:
        with open("/proc/self/statm") as fh:
            return int(fh.read().split()[1]) * resource.getpagesize() / 1e6

    def admit(self, persona_id: str) -> None:
        if time.time() < self.paused_until:
            raise Overloaded("paused")
        if self._queue_depth() >= self.cfg["max_queue_depth"]:
            raise Overloaded("queue-full")
        now = time.time()
        self._minute = [t for t in self._minute if now - t < 60]
        if len(self._minute) >= self.cfg["generations_per_minute"]:
            raise Overloaded("global-rate")
        pp = [t for t in self._per_persona.get(persona_id, []) if now - t < 60]
        if len(pp) >= self.cfg["generations_per_minute_per_persona"]:
            raise Overloaded("persona-rate")
        self._minute.append(now)
        self._per_persona[persona_id] = pp + [now]

    def watch(self) -> None:
        rss = self.rss_mb()
        if rss >= self.cfg["rss_hard_mb"]:
            self.paused_until = time.time() + 30
            os.write(2, f"limits: rss {rss:.0f}MB hard, pausing 30s\n".encode())
        elif rss >= self.cfg["rss_soft_mb"]:
            os.write(2, f"limits: rss {rss:.0f}MB soft, collapsing\n".encode())
