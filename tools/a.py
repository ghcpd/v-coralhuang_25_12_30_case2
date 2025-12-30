import os
import time

from tools._shared import DummyTracer, parse_bool, now_bucket, hash_dict
from tools._client import (
    get_tracer,
    read_common_env,
    merge_headers,
    check_rate_limit,
    check_cache_hit,
    do_post_with_retries,
    maybe_cache_set,
)

_CACHE = {}


def run(payload: dict):
    # preserve original env parsing and tracer acquisition semantics
    dry_run = parse_bool(os.environ.get("DRY_RUN"), default=False)
    use_tracer = parse_bool(os.environ.get("USE_TRACER"), default=True)

    tracer = get_tracer(use_tracer)

    base_url, timeout, retries = read_common_env()

    headers = {"User-Agent": "tool-a"}
    headers = merge_headers(headers, payload.get("headers") or {})

    # rate limit (preserve exact key format and behavior)
    limit = int(os.environ.get("RATE_LIMIT", "0"))
    window = int(os.environ.get("RATE_WINDOW", "10"))
    rl = check_rate_limit(_CACHE, prefix="a:", limit=limit, window=window, tracer=tracer, tool_name="a")
    if rl is not None:
        return rl

    # cache check (preserve key prefix and semantics)
    ttl = int(os.environ.get("CACHE_TTL", "0"))
    hit, ck = check_cache_hit(_CACHE, prefix="a:", payload=payload, headers=headers, ttl=ttl, tracer=tracer, tool_name="a")
    if hit is not None:
        return hit

    tracer.event("request_start", {"tool": "a", "dry_run": dry_run})

    if dry_run:
        tracer.event("dry_run", {"tool": "a"})
        return {"ok": True, "dry_run": True}

    val = do_post_with_retries(base_url=base_url, timeout=timeout, retries=retries, tracer=tracer, tool_name="a", payload=payload, headers=headers)

    if ttl > 0:
        maybe_cache_set(_CACHE, ck, val, ttl)

    return val
