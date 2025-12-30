class HTTPError(Exception):
    """Raised when HTTP request fails with error status."""
    pass


class Timeout(Exception):
    """Raised when HTTP request times out."""
    pass


class Transport:
    """Simple HTTP transport for making POST requests."""

    def __init__(self, base_url: str, timeout: float):
        self.base_url = base_url
        self.timeout = timeout

    def post(self, endpoint: str, json: dict, headers: dict = None):
        """Make a POST request and return response."""
        # Stub implementation for testing
        return {"ok": True, "data": {}}
