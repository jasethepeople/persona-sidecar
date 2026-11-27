"""Due burst -> assemble -> fastpath or generate -> conform -> sign -> log -> send."""
from __future__ import annotations

import asyncio
import random
import time

from .limits import Limits, Overloaded


class Engine:
    def __init__(self, *, store, personas, humanize, conformance, gateway,
                 ledger, egress, quota, fastpath, limits, generate, adapter, cfg):
        self.s, self.p = store, personas
        self.humanize, self.conformance = humanize, conformance
        self.gw, self.led, self.eg, self.q, self.fp, self.lim = gateway, ledger, egress, quota, fastpath, limits
        self.generate, self.adapter, self.cfg = generate, adapter, cfg
        self.rng = random.Random()
        self.stats = {"sent": 0, "fast": 0, "failed": 0, "collapsed": 0, "rejected": 0}

    async def tick(self) -> None:
        self.lim.watch()
        now = time.time()
        for pid in {r[1] for r in self.s.due(now, 64)}:
            n = self.s.collapse(pid, self.cfg["burst_collapse_after_late_s"])
            if n:
                self.stats["collapsed"] += n
        rows = self.s.due(now)
        if rows:
            await asyncio.gather(*(self._one(r) for r in rows), return_exceptions=True)

    async def _one(self, row) -> None:
        qid, pid, text, fire_at, dedupe = row
        if not self.s.claim(qid):
            return
        p = self.p.get(pid)
        if p is None:
            self.s.requeue(qid)
            return
        try:
            self.lim.admit(pid)
        except Overloaded:
            self.s.requeue(qid)
            self.stats["rejected"] += 1
            return
        async with self.lim.sem:
            started = time.time()
            try:
                body, backend, fast = await self._produce(p, text)
                if body is None:
                    self.s.requeue(qid)
                    return
                ok, why = await self.gw.authorize(pid, body)
                if not ok:
                    self.s.requeue(qid)
                    self.stats["rejected"] += 1
                    return
                ip = await self.eg.observed_ip(self.eg.for_persona(pid))
                self.led.append("persona.send", {
                    "persona": pid, "dedupe": dedupe, "chars": len(body),
                    "conformance": round(self.conformance(body, p), 3),
                    "egress_ip": ip, "backend": backend}, f"persona:{pid}")
                await self.adapter.send(pid, body, dedupe)
                self.s.finish(qid, pid, dedupe, {
                    "burst": body, "delay_s": round(started - fire_at, 2),
                    "conformance": self.conformance(body, p), "egress_ip": ip,
                    "backend": backend, "fast_path": fast})
                self.stats["sent"] += 1
                self.stats["fast"] += int(fast)
            except Exception:
                self.s.requeue(qid)
                self.stats["failed"] += 1

    async def _produce(self, p, intent):
        if self.fp.eligible(intent):
            line = self.fp.draw(p.id, self.rng)
            if line:
                self.fp.record(True)
                return self.humanize(line, p, self.rng), "fastpath", True
        self.fp.record(False)
        if self.q.dry():
            line = self.fp.draw(p.id, self.rng)
            return (self.humanize(line, p, self.rng), "fastpath-fallback", True) if line else (None, "", False)
        best, best_s = None, -1.0
        for _ in range(self.cfg["generation_retries"] + 1):
            backend = (self.q.usable() or [None])[0]
            if backend is None:
                break
            try:
                out = await asyncio.wait_for(
                    self.generate(p, intent, backend),
                    self.cfg["generation_timeout_s"])
            except asyncio.TimeoutError:
                self.q.note_failure(backend)
                continue
            except Exception:
                self.q.note_failure(backend)
                continue
            self.q.take(backend)
            s = self.conformance(out, p)
            if s > best_s:
                best, best_s = out, s
            if s >= self.cfg["conformance_floor"]:
                break
        if best is None:
            return None, "", False
        return self.humanize(best, p, self.rng), "model", False
