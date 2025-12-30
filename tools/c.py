import os
import time

from tools._shared import DummyTracer, parse_bool, now_bucket, hash_dict

_CACHE = {}


def run(payload: dict):
    from tools._client import run_tool
    return run_tool(payload, tool="c", user_agent="tool-c", cache=_CACHE, tracer_default_use=False, rate_key_prefix="toolc:")
