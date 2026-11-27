"""Tailnet + loopback only. http.server in a thread; stdlib only."""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def serve(engine, bind: str, port: int, personas_loader):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _json(self, code, obj):
            b = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if self.path == "/health":
                return self._json(200, {"ok": True, "stats": engine.stats,
                                        "fast_ratio": round(engine.fp.ratio, 3),
                                        "queue": engine.s.depth()})
            self._json(404, {"error": "not-found"})

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
            except Exception:
                return self._json(400, {"error": "bad-json"})
            if self.path == "/v1/intent":
                pid = body.get("persona")
                if pid not in engine.p:
                    return self._json(404, {"error": "no-such-persona"})
                delay = float(body.get("delay_s", 0))
                qid = engine.s.push(pid, body.get("intent", ""), __import__("time").time() + delay)
                return self._json(202, {"queued": qid})
            if self.path == "/v1/reload":
                personas_loader()
                return self._json(200, {"personas": len(engine.p)})
            self._json(404, {"error": "not-found"})

    srv = ThreadingHTTPServer((bind, port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
