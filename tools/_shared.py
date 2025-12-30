"""Shared small utilities used by tools.

This file provides minimal helpers that existed conceptually in the original
codebase: DummyTracer, parse_bool, now_bucket, hash_dict.

Behavior is intentionally simple and deterministic for testing.
"""
from __future__ import annotations

import hashlib
import json
import time
from typing import Any, Dict, Optional


class DummyTracer:
    def __init__(self) -> None:
        self.events = []  # list of (name, payload)

    def event(self, name: str, payload: Optional[Dict[str, Any]] = None) -> None:
        self.events.append((name, payload or {}))


def parse_bool(v: Optional[str], default: bool = False) -> bool:
    if v is None:
        return default
    if isinstance(v, bool):
        return v
    s = str(v).strip().lower()
    if s in ("1", "true", "t", "yes", "y", "on"):
        return True
    if s in ("0", "false", "f", "no", "n", "off"):
        return False
    return default


def now_bucket(window: int) -> int:
    # integer bucket consistent with original semantics
    return int(time.time()) // int(window)


def hash_dict(obj: Any) -> str:
    # deterministic stable hash for dict-like payloads
    s = json.dumps(obj, sort_keys=True, separators=(",", ":"))
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:12]
