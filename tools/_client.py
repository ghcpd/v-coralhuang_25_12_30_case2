import os
import time

from tools._shared import DummyTracer, parse_bool, now_bucket, hash_dict


def run_tool(payload: dict, *, tool: str, user_agent: str, cache: dict, tracer_default_use: bool, rate_key_prefix: str):
    # Preserve environment parsing and defaults
    dry_run = parse_bool(os.environ.get("DRY_RUN"), default=False)
    use_tracer = parse_bool(os.environ.get("USE_TRACER"), default=tracer_default_use)

    tracer = DummyTracer()
    if use_tracer:
        try:
            import tracer_sdk

            tracer = tracer_sdk.get()
        except Exception:
            tracer = DummyTracer()

    base_url = os.environ.get("BASE_URL", "https://api.example.test")
    timeout = float(os.environ.get("TIMEOUT", "2.5"))
    retries = int(os.environ.get("RETRIES", "2"))

    headers = {"User-Agent": user_agent}
    env_headers = os.environ.get("ENV_HEADERS", "")
    if env_headers:
        for kv in env_headers.split(","):
            if ":" in kv:
                k, v = kv.split(":", 1)
                headers[k.strip()] = v.strip()

    call_headers = payload.get("headers") or {}
    for k, v in call_headers.items():
        headers[k] = v

    limit = int(os.environ.get("RATE_LIMIT", "0"))
    window = int(os.environ.get("RATE_WINDOW", "10"))
    if limit > 0:
        key = f"{rate_key_prefix}{now_bucket(window)}"
        cache.setdefault(key, 0)
        if cache[key] >= limit:
            tracer.event("rate_limited", {"tool": tool, "bucket": key})
            return {"ok": False, "error": "rate_limited"}
        cache[key] += 1

    ttl = int(os.environ.get("CACHE_TTL", "0"))
    if ttl > 0:
        ck = f"{tool}:" + hash_dict({"payload": payload, "headers": headers})
        hit = cache.get(ck)
        if hit and (time.time() - hit["ts"]) < ttl:
            tracer.event("cache_hit", {"tool": tool})
            return hit["val"]

    tracer.event("request_start", {"tool": tool, "dry_run": dry_run})

    if dry_run:
        tracer.event("dry_run", {"tool": tool})
        return {"ok": True, "dry_run": True}

    # Import transport only when actually making a network call (preserve side-effect behavior)
    from vendor.http_client import Transport, HTTPError, Timeout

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

    if ttl > 0:
        cache[ck] = {"ts": time.time(), "val": val}

    return val
