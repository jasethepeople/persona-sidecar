"""MOLT Camp 1 writer. Body 5 fields, envelope 9, ASCII-only canonicalization.

ASCII-only is deliberate: the non-ASCII divergence is unresolved and this build does
not get to resolve it. Anything above 0x7e escapes.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time

from . import ed25519

GENESIS = "0" * 64
BODY_FIELDS = ("seq", "ts", "type", "payload", "actor")
ENV_FIELDS = ("seq", "ts", "type", "actor", "payload", "prev_hash", "pub", "sig", "hash")


def canonical(obj: dict) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


class Ledger:
    def __init__(self, path: str, sk: bytes):
        self.path, self.sk = path, sk
        self.pub = ed25519.public_key(sk)
        self._lock = threading.Lock()
        self._seq, self._prev = 0, GENESIS
        if os.path.exists(path):
            self._recover()

    def _recover(self) -> None:
        with open(self.path) as fh:
            for line in fh:
                if line.strip():
                    env = json.loads(line)
                    self._seq, self._prev = env["seq"], env["hash"]

    def append(self, etype: str, payload: dict, actor: str) -> dict:
        with self._lock:
            seq = self._seq + 1
            body = {"seq": seq, "ts": int(time.time() * 1000), "type": etype,
                    "payload": payload, "actor": actor}
            cb = canonical(body)
            digest = hashlib.sha256((self._prev + cb).encode()).digest()
            sig = ed25519.sign(self.sk, digest)
            env = {**body, "prev_hash": self._prev, "pub": self.pub.hex(),
                   "sig": sig.hex(), "hash": digest.hex()}
            assert tuple(env) == ENV_FIELDS or set(env) == set(ENV_FIELDS)
            with open(self.path, "a") as fh:
                fh.write(canonical(env) + "\n")
                fh.flush()
                os.fsync(fh.fileno())
            self._seq, self._prev = seq, digest.hex()
            return env

    def verify_chain(self) -> int:
        prev, n = GENESIS, 0
        with open(self.path) as fh:
            for line in fh:
                if not line.strip():
                    continue
                env = json.loads(line)
                body = {k: env[k] for k in BODY_FIELDS}
                want = hashlib.sha256((prev + canonical(body)).encode()).digest()
                if env["prev_hash"] != prev or env["hash"] != want.hex():
                    raise ValueError(f"chain broken at seq {env['seq']}")
                if not ed25519.verify(bytes.fromhex(env["pub"]), want,
                                      bytes.fromhex(env["sig"])):
                    raise ValueError(f"bad signature at seq {env['seq']}")
                prev, n = env["hash"], n + 1
        return n
