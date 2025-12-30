"""Centralized client-construction and runtime helpers.

This module only consolidates duplicated logic from tools/a.py, b.py, c.py.
All helpers are implemented to preserve the original runtime behavior and
observable side-effects (tracer events, env var precedence, retry timings,
cache keys, rate-limit keys, etc.).

Do NOT add new semantics here; keep helpers small so the original control
flow in the per-tool entrypoints is easy to read and obviously equivalent.
"""
from __future__ import annotations

import os
import time
from typing import Any, Dict, Optional, Tuple

from ._shared import DummyTracer, hash_dict, now_bucket, parse_bool


def get_tracer(use_tracer: bool) -> DummyTracer:
    """Return a tracer instance while preserving original import-try semantics.

    - If use_tracer is truthy the code will attempt `import tracer_sdk` and
      call `tracer_sdk.get()`; exceptions fall back to `DummyTracer()`.
    - If use_tracer is falsy returns `DummyTracer()` and does not attempt
      to import `tracer_sdk`.
    """
    tracer = DummyTracer()
    if use_tracer:
        try:
            import tracer_sdk  # type: ignore

            tracer = tracer_sdk.get()
        except Exception:
            tracer = DummyTracer()
    return tracer


def read_common_env() -> Tuple[str, float, int]:
    base_url = os.environ.get("BASE_URL", "https://api.example.test")
    timeout = float(os.environ.get("TIMEOUT", "2.5"))
    retries = int(os.environ.get("RETRIES", "2"))
    return base_url, timeout, retries


def merge_headers(base: Dict[str, str], call_headers: Dict[str, str]) -> Dict[str, str]:
    """Apply ENV_HEADERS then call-specific headers (call overrides env).

    Preserves the original parsing and precedence rules.
    """
    out = dict(base)
    env_headers = os.environ.get("ENV_HEADERS", "")
    if env_headers:
        for kv in env_headers.split(","):
            if ":" in kv:
                k, v = kv.split(":", 1)
                out[k.strip()] = v.strip()
    for k, v in (call_headers or {}).items():
        out[k] = v
    return out


def check_rate_limit(cache: Dict[str, Any], prefix: str, limit: int, window: int, tracer: DummyTracer, tool_name: str) -> Optional[Dict[str, Any]]:
    if limit <= 0:
        return None
    key = f"{prefix}{now_bucket(window)}"
    cache.setdefault(key, 0)
    if cache[key] >= limit:
        tracer.event("rate_limited", {"tool": tool_name, "bucket": key})
        return {"ok": False, "error": "rate_limited"}
    cache[key] += 1
    return None


def check_cache_hit(cache: Dict[str, Any], prefix: str, payload: Dict[str, Any], headers: Dict[str, str], ttl: int, tracer: DummyTracer, tool_name: str) -> Tuple[Optional[Any], str]:
    ck = prefix + hash_dict({"payload": payload, "headers": headers})
    if ttl <= 0:
        return None, ck
    hit = cache.get(ck)
    if hit and (time.time() - hit["ts"]) < ttl:
        tracer.event("cache_hit", {"tool": tool_name})
        return hit["val"], ck
    return None, ck


def maybe_cache_set(cache: Dict[str, Any], ck: str, val: Any, ttl: int) -> None:
    if ttl <= 0:
        return
    cache[ck] = {"ts": time.time(), "val": val}


def do_post_with_retries(*, base_url: str, timeout: float, retries: int, tracer: DummyTracer, tool_name: str, payload: Dict[str, Any], headers: Dict[str, str]) -> Any:
    """Perform the POST with the exact retry/backoff semantics from the tools.

    This function imports `vendor.http_client` lazily (inside the function)
    so that DRY_RUN callers do not import vendor.* (preserving the original
    side-effect-free DRY_RUN guarantee).
    """
    from vendor.http_client import Transport, HTTPError, Timeout  # local import on-purpose

    transport = Transport(base_url=base_url, timeout=timeout)

    attempt = 0
    while True:
        attempt += 1
        try:
            val = transport.post("/v1/do", json=payload, headers=headers)
            tracer.event("request_ok", {"tool": tool_name, "attempt": attempt})
            break
        except Timeout:
            tracer.event("request_timeout", {"tool": tool_name, "attempt": attempt})
            if attempt > retries:
                raise
            time.sleep(0.05 * attempt)
        except HTTPError:
            tracer.event("request_error", {"tool": tool_name, "attempt": attempt})
            if attempt > retries:
                raise
            time.sleep(0.02 * attempt)

    return val
