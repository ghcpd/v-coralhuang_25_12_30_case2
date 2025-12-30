import os
import time

from tools._shared import DummyTracer, parse_bool, now_bucket, hash_dict, execute_with_client

_CACHE = {}


def run(payload: dict):
    return execute_with_client('c', payload, _CACHE)
