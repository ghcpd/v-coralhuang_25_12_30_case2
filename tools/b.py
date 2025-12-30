import os
import time

from tools._shared import now_bucket, hash_dict
from tools._client import prepare_context, perform_request_with_retries

_CACHE = {}


def run(payload: dict):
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
    ) = prepare_context("b", payload, _CACHE, user_agent="tool-b", cache_prefix="b:", rate_prefix="b:", use_tracer_default=True)

    if limit > 0:
        key = f"b:{now_bucket(window)}"
        _CACHE.setdefault(key, 0)
        if _CACHE[key] >= limit:
            tracer.event("rate_limited", {"tool": "b", "bucket": key})
            return {"ok": False, "error": "rate_limited"}
        _CACHE[key] += 1

    if ttl > 0:
        if not ck:
            ck = "b:" + hash_dict({"payload": payload, "headers": headers})
        hit = _CACHE.get(ck)
        if hit and (time.time() - hit["ts"]) < ttl:
            tracer.event("cache_hit", {"tool": "b"})
            return hit["val"]

    tracer.event("request_start", {"tool": "b", "dry_run": dry_run})

    if dry_run:
        tracer.event("dry_run", {"tool": "b"})
        return {"ok": True, "dry_run": True}

    val = perform_request_with_retries(base_url, timeout, retries, payload, headers, tracer, "b")

    if ttl > 0:
        _CACHE[ck] = {"ts": time.time(), "val": val}

    return val
