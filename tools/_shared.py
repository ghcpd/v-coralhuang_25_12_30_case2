import hashlib
import time


class DummyTracer:
    """No-op tracer that does nothing."""

    def event(self, name: str, payload: dict = None):
        pass


def parse_bool(value, default=False):
    """Parse environment variable string to boolean."""
    if value is None:
        return default
    return value.lower() in ("true", "1", "yes")


def now_bucket(window: int):
    """Get the current time bucket for rate limiting."""
    return int(time.time() // window)


def hash_dict(d: dict):
    """Compute a hash of a dictionary for cache keys."""
    s = str(sorted(d.items()))
    return hashlib.md5(s.encode()).hexdigest()
