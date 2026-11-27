"""Egress strategies. Measures the observed IP; never claims separation it lacks."""
from __future__ import annotations

import asyncio
import urllib.request

IP_ECHO = "https://api.ipify.org"


class Direct:
    name = "direct"

    def opener(self, url: str):
        return urllib.request.urlopen(url, timeout=15)


class Proxy:
    def __init__(self, url: str):
        self.url, self.name = url, url.split("://")[0]

    def opener(self, url: str):
        h = urllib.request.ProxyHandler({"http": self.url, "https": self.url})
        return urllib.request.build_opener(h).open(url, timeout=15)


def build(kind: str, url: str | None):
    if kind in ("socks5", "http") and url:
        return Proxy(url)
    return Direct()


async def observed_ip(egress) -> str:
    try:
        def _get():
            with egress.opener(IP_ECHO) as r:
                return r.read(64).decode().strip()
        return await asyncio.wait_for(asyncio.to_thread(_get), 20)
    except Exception:
        return "direct-unmeasured"
