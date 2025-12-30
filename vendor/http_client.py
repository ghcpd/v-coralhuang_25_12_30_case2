# Minimal HTTP client stub used by tools. Designed to be side-effect-observable in tests.
IMPORTED = True


class Timeout(Exception):
    pass


class HTTPError(Exception):
    pass


class Transport:
    def __init__(self, base_url=None, timeout=2.5):
        self.base_url = base_url
        self.timeout = timeout
        # Controls for tests: number of times to fail before succeeding
        # If set to an int >0 and fail_type set, post will raise that exception until count reaches 0
        self.failures = 0
        self.fail_type = None

    def post(self, path, json=None, headers=None):
        if self.failures > 0:
            self.failures -= 1
            if self.fail_type == "timeout":
                raise Timeout()
            raise HTTPError()
        return {"ok": True, "path": path, "json": json, "headers": headers}
