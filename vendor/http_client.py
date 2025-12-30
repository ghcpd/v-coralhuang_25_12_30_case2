# Minimal HTTP client stub used by tools and tests.
# Importing this module has a detectable side-effect (set IMPORTED) so tests
# can assert DRY_RUN paths do not import it.
IMPORTED = True


class Timeout(Exception):
    pass


class HTTPError(Exception):
    pass


class Transport:
    def __init__(self, base_url: str, timeout: float = 2.5):
        self.base_url = base_url
        self.timeout = timeout
        self._call_count = 0

    def post(self, path: str, json: dict = None, headers: dict | None = None):
        """Simulate network calls for tests.

        Behaviour controlled via `json` payload fields so tests can trigger
        retries and different error conditions without external dependencies.
        - if json.get('fail_mode') == 'timeout' -> raise Timeout for the
          first `fail_times` calls
        - if json.get('fail_mode') == 'http' -> raise HTTPError for the
          first `fail_times` calls
        - otherwise return a dict echoing the inputs
        """
        self._call_count += 1
        payload = json or {}
        fail_times = int(payload.get("fail_times", 0))
        mode = payload.get("fail_mode")

        if self._call_count <= fail_times:
            if mode == "timeout":
                raise Timeout("simulated timeout")
            if mode == "http":
                raise HTTPError("simulated http error")

        # successful response: echo inputs so tests can assert headers/payload
        return {"ok": True, "payload": payload, "headers": dict(headers or {}), "_calls": self._call_count}
