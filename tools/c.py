from tools._client import create_runner

_CACHE = {}
run = create_runner("c", _CACHE, use_tracer_default=False)
