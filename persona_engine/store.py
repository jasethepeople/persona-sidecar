"""Queue, telemetry, recovery, dedupe. Send-log and telemetry share a transaction."""
from __future__ import annotations

import json
import sqlite3
import time
import uuid

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS queue(
  id TEXT PRIMARY KEY, persona_id TEXT, text TEXT, fire_at REAL,
  state TEXT DEFAULT 'pending', dedupe TEXT UNIQUE, created REAL);
CREATE TABLE IF NOT EXISTS telemetry(
  id INTEGER PRIMARY KEY, persona_id TEXT, burst TEXT, delay_s REAL,
  conformance REAL, egress_ip TEXT, backend TEXT, fast_path INT, at REAL);
CREATE TABLE IF NOT EXISTS sent(
  id TEXT PRIMARY KEY, persona_id TEXT, dedupe TEXT, at REAL);
CREATE TABLE IF NOT EXISTS quota(backend TEXT PRIMARY KEY, remaining INT);
CREATE INDEX IF NOT EXISTS queue_due ON queue(state, fire_at);
"""


class Store:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.executescript(SCHEMA)

    def recover(self) -> int:
        cur = self.db.execute(
            "UPDATE queue SET state='pending' WHERE state='inflight'")
        return cur.rowcount

    def depth(self) -> int:
        return self.db.execute(
            "SELECT COUNT(*) FROM queue WHERE state IN ('pending','inflight')"
        ).fetchone()[0]

    def push(self, persona_id: str, text: str, fire_at: float) -> str:
        qid, dedupe = str(uuid.uuid4()), str(uuid.uuid4())
        self.db.execute(
            "INSERT INTO queue(id,persona_id,text,fire_at,dedupe,created)"
            " VALUES(?,?,?,?,?,?)", (qid, persona_id, text, fire_at, dedupe, time.time()))
        return qid

    def due(self, now: float, limit: int = 32) -> list[tuple]:
        return self.db.execute(
            "SELECT id,persona_id,text,fire_at,dedupe FROM queue"
            " WHERE state='pending' AND fire_at<=? ORDER BY fire_at LIMIT ?",
            (now, limit)).fetchall()

    def claim(self, qid: str) -> bool:
        return self.db.execute(
            "UPDATE queue SET state='inflight' WHERE id=? AND state='pending'",
            (qid,)).rowcount == 1

    def collapse(self, persona_id: str, late_s: float) -> int:
        rows = self.db.execute(
            "SELECT id,text,fire_at FROM queue WHERE persona_id=? AND state='pending'"
            " AND fire_at<=?", (persona_id, time.time() - late_s)).fetchall()
        if len(rows) < 2:
            return 0
        keep = rows[0][0]
        merged = " ".join(r[1] for r in rows)
        self.db.execute("UPDATE queue SET text=? WHERE id=?", (merged, keep))
        for r in rows[1:]:
            self.db.execute("DELETE FROM queue WHERE id=?", (r[0],))
        return len(rows) - 1

    def finish(self, qid: str, persona_id: str, dedupe: str, telem: dict) -> None:
        self.db.execute("BEGIN")
        try:
            self.db.execute("DELETE FROM queue WHERE id=?", (qid,))
            self.db.execute("INSERT INTO sent VALUES(?,?,?,?)",
                            (qid, persona_id, dedupe, time.time()))
            self.db.execute(
                "INSERT INTO telemetry(persona_id,burst,delay_s,conformance,egress_ip,"
                "backend,fast_path,at) VALUES(?,?,?,?,?,?,?,?)",
                (persona_id, telem["burst"], telem["delay_s"], telem["conformance"],
                 telem["egress_ip"], telem["backend"], int(telem["fast_path"]),
                 time.time()))
            self.db.execute("COMMIT")
        except Exception:
            self.db.execute("ROLLBACK")
            raise

    def requeue(self, qid: str) -> None:
        self.db.execute("UPDATE queue SET state='pending' WHERE id=?", (qid,))
