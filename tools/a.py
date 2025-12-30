from tools._client import create_runner

_CACHE = {}
run = create_runner("a", _CACHE, use_tracer_default=True)
