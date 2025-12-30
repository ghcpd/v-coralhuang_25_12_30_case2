import os
import time


class DummyTracer:
    def event(self, name, payload):
        pass


def parse_bool(value, default=False):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.lower() in ('true', '1', 'yes', 'on')
    return bool(value)


def now_bucket(window):
    return int(time.time() // window)


def hash_dict(d):
    import hashlib
    return hashlib.md5(str(sorted(d.items())).encode()).hexdigest()


def execute_with_client(tool_name, payload, cache_dict):
    dry_run = parse_bool(os.environ.get("DRY_RUN"), default=False)
    use_tracer_default = tool_name != 'c'
    use_tracer = parse_bool(os.environ.get("USE_TRACER"), default=use_tracer_default)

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

    headers = {"User-Agent": f"tool-{tool_name}"}
    env_headers = os.environ.get("ENV_HEADERS", "")
    if env_headers:
        for kv in env_headers.split(","):
            if ":" in kv:
                k, v = kv.split(":", 1)
                headers[k.strip()] = v.strip()

    call_headers = payload.get("headers") or {}
    for k, v in call_headers.items():
        headers[k] = v

    rate_key_prefix = 'toolc' if tool_name == 'c' else tool_name
    limit = int(os.environ.get("RATE_LIMIT", "0"))
    window = int(os.environ.get("RATE_WINDOW", "10"))
    if limit > 0:
        key = f"{rate_key_prefix}:{now_bucket(window)}"
        cache_dict.setdefault(key, 0)
        if cache_dict[key] >= limit:
            tracer.event("rate_limited", {"tool": tool_name, "bucket": key})
            return {"ok": False, "error": "rate_limited"}
        cache_dict[key] += 1

    ttl = int(os.environ.get("CACHE_TTL", "0"))
    if ttl > 0:
        ck = f"{tool_name}:" + hash_dict({"payload": payload, "headers": headers})
        hit = cache_dict.get(ck)
        if hit and (time.time() - hit["ts"]) < ttl:
            tracer.event("cache_hit", {"tool": tool_name})
            return hit["val"]

    tracer.event("request_start", {"tool": tool_name, "dry_run": dry_run})

    if dry_run:
        tracer.event("dry_run", {"tool": tool_name})
        return {"ok": True, "dry_run": True}

    from vendor.http_client import Transport, HTTPError, Timeout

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

    if ttl > 0:
        cache_dict[ck] = {"ts": time.time(), "val": val}

    return val
