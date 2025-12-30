"""Deterministic, in-repo HTTP transport used by the tools and tests.

This is a small test-double that mimics the real `Transport` API the tools
expect. It intentionally sets a module-level side-effect so tests can
assert that importing this module only happens when expected (DRY_RUN
must avoid importing vendor.http_client).

The Transport can be controlled via environment variables to simulate
timeouts, HTTP errors, and success so tests can validate retry/backoff
behavior without network access.
"""
from __future__ import annotations

import os
from typing import Any, Dict, List

IMPORTED = True  # detectable side-effect for tests


class HTTPError(Exception):
    pass


class Timeout(Exception):
    pass


class Transport:
    """A tiny deterministic transport.

    Controls (via env vars):
      - TRANSPORT_FAIL_SEQUENCE: comma-separated seq of 'timeout','http','ok'
        Example: 'timeout,http,ok' will cause the first call to raise Timeout,
        second to raise HTTPError and third to succeed.

    The successful response echoes the inputs so callers can assert the
    request that would have been sent over the network.
    """

    def __init__(self, *, base_url: str, timeout: float) -> None:
        self.base_url = base_url
        self.timeout = timeout
        seq = os.environ.get("TRANSPORT_FAIL_SEQUENCE", "").strip()
        self._seq: List[str] = [s.strip().lower() for s in seq.split(",") if s.strip()] if seq else []
        # per-instance call counter
        self._calls = 0

    def post(self, path: str, json: Dict[str, Any], headers: Dict[str, str]) -> Dict[str, Any]:
        self._calls += 1
        # follow configured failure sequence if present
        if self._seq:
            step = self._seq.pop(0)
            if step == "timeout":
                raise Timeout("simulated timeout")
            if step in ("http", "httperror"):
                raise HTTPError("simulated http error")
            # any other token treated as 'ok'
        # default successful echo
        return {
            "ok": True,
            "path": path,
            "json": json,
            "headers": dict(headers),
            "base_url": self.base_url,
        }
