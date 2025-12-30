import time
import json


class DummyTracer:
    def __init__(self):
        self.events = []

    def event(self, name, payload=None):
        self.events.append((name, payload))


def parse_bool(val, default=False):
    if val is None:
        return default
    v = str(val).lower()
    if v in ("1", "true", "yes", "on"):
        return True
    if v in ("0", "false", "no", "off"):
        return False
    return default


def now_bucket(window):
    return int(time.time()) // int(window)


def hash_dict(obj):
    # deterministic JSON-based hashing for small dicts
    return str(abs(hash(json.dumps(obj, sort_keys=True))))
