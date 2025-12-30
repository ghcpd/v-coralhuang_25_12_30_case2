import os
import time

from tools._shared import now_bucket, hash_dict
from tools._client import prepare_context, perform_request_with_retries

_CACHE = {}


def run(payload: dict):
    # compute shared context (keeps tracer selection, env parsing, header merge)
    (
        tracer,
        dry_run,
        base_url,
        timeout,
        retries,
        headers,
        limit,
        window,
        ttl,
        ck,
    ) = prepare_context("a", payload, _CACHE, user_agent="tool-a", cache_prefix="a:", rate_prefix="a:", use_tracer_default=True)

    # rate limit (preserve exact behaviour & keying)
    if limit > 0:
        key = f"a:{now_bucket(window)}"
        _CACHE.setdefault(key, 0)
        if _CACHE[key] >= limit:
            tracer.event("rate_limited", {"tool": "a", "bucket": key})
            return {"ok": False, "error": "rate_limited"}
        _CACHE[key] += 1

    # cache hit check (preserve semantics)
    if ttl > 0:
        if not ck:
            ck = "a:" + hash_dict({"payload": payload, "headers": headers})
        hit = _CACHE.get(ck)
        if hit and (time.time() - hit["ts"]) < ttl:
            tracer.event("cache_hit", {"tool": "a"})
            return hit["val"]

    tracer.event("request_start", {"tool": "a", "dry_run": dry_run})

    if dry_run:
        tracer.event("dry_run", {"tool": "a"})
        return {"ok": True, "dry_run": True}

    # perform network call (import occurs inside helper to preserve DRY_RUN behaviour)
    val = perform_request_with_retries(base_url, timeout, retries, payload, headers, tracer, "a")

    if ttl > 0:
        _CACHE[ck] = {"ts": time.time(), "val": val}

    return val
