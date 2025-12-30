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
    ) = prepare_context("c", payload, _CACHE, user_agent="tool-c", cache_prefix="c:", rate_prefix="toolc:", use_tracer_default=False)

    if limit > 0:
        key = f"toolc:{now_bucket(window)}"
        _CACHE.setdefault(key, 0)
        if _CACHE[key] >= limit:
            tracer.event("rate_limited", {"tool": "c", "bucket": key})
            return {"ok": False, "error": "rate_limited"}
        _CACHE[key] += 1

    if ttl > 0:
        if not ck:
            ck = "c:" + hash_dict({"payload": payload, "headers": headers})
        hit = _CACHE.get(ck)
        if hit and (time.time() - hit["ts"]) < ttl:
            tracer.event("cache_hit", {"tool": "c"})
            return hit["val"]

    tracer.event("request_start", {"tool": "c", "dry_run": dry_run})

    if dry_run:
        tracer.event("dry_run", {"tool": "c"})
        return {"ok": True, "dry_run": True}

    val = perform_request_with_retries(base_url, timeout, retries, payload, headers, tracer, "c")

    if ttl > 0:
        _CACHE[ck] = {"ts": time.time(), "val": val}

    return val
