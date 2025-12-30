import time
import hashlib
from typing import Any, Dict, List, Tuple

# Simple tracer event collector used by DummyTracer and tests
_TRACE_EVENTS: List[Tuple[str, Dict[str, Any], float]] = []


def clear_tracer_events() -> None:
    _TRACE_EVENTS.clear()


def get_tracer_events() -> List[Tuple[str, Dict[str, Any], float]]:
    return list(_TRACE_EVENTS)


class DummyTracer:
    def event(self, name: str, payload: Dict[str, Any]) -> None:
        # record timestamped events so tests can assert ordering/contents
        _TRACE_EVENTS.append((name, dict(payload or {}), time.time()))


def parse_bool(v, default: bool = False) -> bool:
    if v is None:
        return default
    if isinstance(v, bool):
        return v
    s = str(v).strip().lower()
    return s in ("1", "true", "yes", "on")


def now_bucket(window: int) -> int:
    if window <= 0:
        return 0
    return int(time.time() // window)


def hash_dict(d: Dict) -> str:
    # stable, deterministic hash suitable for cache keys
    dumped = _stable_serialize(d)
    return hashlib.sha256(dumped.encode("utf-8")).hexdigest()


def _stable_serialize(obj) -> str:
    # very small deterministic serializer for simple dict/list structures
    if obj is None:
        return "null"
    if isinstance(obj, (int, float)):
        return str(obj)
    if isinstance(obj, str):
        return repr(obj)
    if isinstance(obj, dict):
        items = sorted((k, _stable_serialize(v)) for k, v in obj.items())
        return "{" + ",".join(f"{repr(k)}:{v}" for k, v in items) + "}"
    if isinstance(obj, (list, tuple)):
        return "[" + ",".join(_stable_serialize(x) for x in obj) + "]"
    return repr(obj)
