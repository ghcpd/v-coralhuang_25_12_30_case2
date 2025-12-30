import os
import sys
import importlib
import unittest

import tools.a as a_mod
import tools.b as b_mod
import tools.c as c_mod


class InvariantsTest(unittest.TestCase):
    def setUp(self):
        # Ensure clean environment and caches
        os.environ.pop("DRY_RUN", None)
        os.environ.pop("ENV_HEADERS", None)
        os.environ.pop("RATE_LIMIT", None)
        os.environ.pop("RATE_WINDOW", None)
        os.environ.pop("CACHE_TTL", None)
        os.environ.pop("RETRIES", None)
        os.environ.pop("USE_TRACER", None)
        a_mod._CACHE.clear()
        b_mod._CACHE.clear()
        c_mod._CACHE.clear()
        # Remove vendor module if loaded
        if "vendor.http_client" in sys.modules:
            del sys.modules["vendor.http_client"]

    def test_dry_run_no_import(self):
        os.environ["DRY_RUN"] = "1"
        # ensure vendor not imported before
        if "vendor.http_client" in sys.modules:
            del sys.modules["vendor.http_client"]

        res = a_mod.run({})
        self.assertEqual(res, {"ok": True, "dry_run": True})
        self.assertNotIn("vendor.http_client", sys.modules)

    def test_header_merge_precedence(self):
        os.environ.pop("DRY_RUN", None)
        os.environ["ENV_HEADERS"] = "User-Agent:env-ua,X-Env: e"
        # Make transport succeed and return headers
        res = a_mod.run({"headers": {"User-Agent": "call-ua", "X-Call": "c"}})
        # Transport returns with headers in response
        self.assertTrue(isinstance(res, dict) and res.get("headers"))
        returned = res["headers"]
        # Call headers override env headers and defaults
        self.assertEqual(returned.get("User-Agent"), "call-ua")
        self.assertEqual(returned.get("X-Env"), "e")
        self.assertEqual(returned.get("X-Call"), "c")

    def test_retry_success_within_retries(self):
        os.environ["RETRIES"] = "2"
        # Patch Transport to fail twice then succeed
        import vendor.http_client as http
        orig_transport = http.Transport

        def make_transport(*a, **k):
            t = orig_transport(*a, **k)
            t.failures = 2
            t.fail_type = "timeout"
            return t

        http.Transport = make_transport
        res = a_mod.run({})
        self.assertTrue(res.get("ok"))

    def test_retry_exceed_raises(self):
        os.environ["RETRIES"] = "2"
        import vendor.http_client as http
        orig_transport = http.Transport

        def make_transport(*a, **k):
            t = orig_transport(*a, **k)
            t.failures = 3
            t.fail_type = "timeout"
            return t

        http.Transport = make_transport
        with self.assertRaises(Exception):
            a_mod.run({})

    def test_rate_limit_behavior(self):
        os.environ["RATE_LIMIT"] = "2"
        os.environ["RATE_WINDOW"] = "10"
        # two allowed
        r1 = b_mod.run({})
        self.assertTrue(r1.get("ok"))
        r2 = b_mod.run({})
        self.assertTrue(r2.get("ok"))
        r3 = b_mod.run({})
        self.assertEqual(r3, {"ok": False, "error": "rate_limited"})

    def test_cache_hit_miss_semantics(self):
        os.environ["CACHE_TTL"] = "10"
        # first call should import vendor and produce a response
        if "vendor.http_client" in sys.modules:
            del sys.modules["vendor.http_client"]
        r1 = c_mod.run({"payload": 1})
        self.assertTrue(r1.get("ok"))
        # remove vendor from modules to ensure second call does not import it for cache hit
        if "vendor.http_client" in sys.modules:
            del sys.modules["vendor.http_client"]
        r2 = c_mod.run({"payload": 1})
        self.assertTrue(r2.get("ok"))
        # ensure that second call did not require importing vendor.http_client
        self.assertNotIn("vendor.http_client", sys.modules)

    def test_tool_specific_rate_keys(self):
        os.environ["RATE_LIMIT"] = "1"
        os.environ["RATE_WINDOW"] = "10"
        a_mod._CACHE.clear()
        c_mod._CACHE.clear()
        # call a and c once
        a_mod.run({})
        c_mod.run({})
        # look for keys to match prefixes
        a_keys = [k for k in a_mod._CACHE.keys() if k.startswith("a:")]
        c_keys = [k for k in c_mod._CACHE.keys() if k.startswith("toolc:")]
        self.assertTrue(a_keys)
        self.assertTrue(c_keys)


if __name__ == "__main__":
    unittest.main()
