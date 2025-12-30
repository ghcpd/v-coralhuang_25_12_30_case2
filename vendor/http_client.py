class Transport:
    def __init__(self, base_url, timeout):
        self.base_url = base_url
        self.timeout = timeout

    def post(self, path, json, headers):
        # Mock response
        return {"result": "mocked", "payload": json, "headers": headers}

class HTTPError(Exception):
    pass

class Timeout(Exception):
    pass
