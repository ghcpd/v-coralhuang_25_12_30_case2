"""Shared client construction and request helpers for tools/*.py

This module centralizes duplicated logic while preserving the exact
runtime behaviour of each tool. It intentionally does NOT import
`vendor.http_client` until `perform_request_with_retries` is called so
that DRY_RUN paths never cause that import.
"""
import time
from typing import Dict, Tuple

from tools._shared import DummyTracer, parse_bool, now_bucket, hash_dict


def prepare_context(
    tool: str,
    payload: Dict,
    cache: Dict,
    *,
    user_agent: str,
    cache_prefix: str,
    rate_prefix: str,
    use_tracer_default: bool = True,
) -> Tuple[DummyTracer, bool, str, float, int, Dict, int, int, int, str]:
    """Compute common values used by tools without performing side-effects.

    Returns (tracer, dry_run, base_url, timeout, retries, headers,
             limit, window, ttl, cache_key)
    """
    dry_run = parse_bool(__import__("os").environ.get("DRY_RUN"), default=False)
    use_tracer = parse_bool(__import__("os").environ.get("USE_TRACER"), default=use_tracer_default)

    tracer = DummyTracer()
    if use_tracer:
        try:
            import tracer_sdk  # type: ignore

            tracer = tracer_sdk.get()
        except Exception:
            tracer = DummyTracer()

    base_url = __import__("os").environ.get("BASE_URL", "https://api.example.test")
    timeout = float(__import__("os").environ.get("TIMEOUT", "2.5"))
    retries = int(__import__("os").environ.get("RETRIES", "2"))

    headers = {"User-Agent": user_agent}
    env_headers = __import__("os").environ.get("ENV_HEADERS", "")
    if env_headers:
        for kv in env_headers.split(","):
            if ":" in kv:
                k, v = kv.split(":", 1)
                headers[k.strip()] = v.strip()

    call_headers = payload.get("headers") or {}
    for k, v in call_headers.items():
        headers[k] = v

    limit = int(__import__("os").environ.get("RATE_LIMIT", "0"))
    window = int(__import__("os").environ.get("RATE_WINDOW", "10"))

    ttl = int(__import__("os").environ.get("CACHE_TTL", "0"))
    ck = ""
    if ttl > 0:
        ck = cache_prefix + hash_dict({"payload": payload, "headers": headers})

    return tracer, dry_run, base_url, timeout, retries, headers, limit, window, ttl, ck


def perform_request_with_retries(base_url: str, timeout: float, retries: int, payload: Dict, headers: Dict, tracer, tool: str):
    """Perform the POST with the same retry and tracer semantics as the tools.

    This function imports vendor.http_client inside the function body so the
    import only happens on non-DRY_RUN code paths (preserves original behavior).
    """
    from vendor.http_client import Transport, HTTPError, Timeout  # imported lazily

    transport = Transport(base_url=base_url, timeout=timeout)

    attempt = 0
    while True:
        attempt += 1
        try:
            val = transport.post("/v1/do", json=payload, headers=headers)
            tracer.event("request_ok", {"tool": tool, "attempt": attempt})
            break
        except Timeout:
            tracer.event("request_timeout", {"tool": tool, "attempt": attempt})
            if attempt > retries:
                raise
            time.sleep(0.05 * attempt)
        except HTTPError:
            tracer.event("request_error", {"tool": tool, "attempt": attempt})
            if attempt > retries:
                raise
            time.sleep(0.02 * attempt)

    return val
