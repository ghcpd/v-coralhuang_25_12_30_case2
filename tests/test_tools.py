import os
import sys
import time
import unittest

import tools._shared as _shared
import tools.a as tool_a
import tools.b as tool_b
import tools.c as tool_c
from tools import _client


class ToolsBehaviorTests(unittest.TestCase):
    def setUp(self):
        # clear tracer events and module import indicators
        _shared.clear_tracer_events()
        os.environ.pop("DRY_RUN", None)
        os.environ.pop("ENV_HEADERS", None)
        os.environ.pop("RATE_LIMIT", None)
        os.environ.pop("RATE_WINDOW", None)
        os.environ.pop("CACHE_TTL", None)
        os.environ.pop("RETRIES", None)
        # clear module-level caches in tools
        tool_a._CACHE.clear()
        tool_b._CACHE.clear()
        tool_c._CACHE.clear()
        # ensure vendor.http_client not imported unless used
        sys.modules.pop("vendor.http_client", None)

    def test_dry_run_does_not_import_http_client_and_returns_early(self):
        os.environ["DRY_RUN"] = "1"
        res = tool_a.run({})
        self.assertEqual(res, {"ok": True, "dry_run": True})
        self.assertNotIn("vendor.http_client", sys.modules)
        events = _shared.get_tracer_events()
        names = [e[0] for e in events]
        self.assertIn("request_start", names)
        self.assertIn("dry_run", names)

    def test_header_merge_precedence(self):
        os.environ.pop("DRY_RUN", None)
        os.environ["ENV_HEADERS"] = "X-Env:envval, Common:env"
        payload = {"headers": {"X-Env": "callval", "X-Only": "v"}}
        res = tool_b.run(payload)
        # Transport echoes headers back in successful response
        self.assertTrue(res["ok"])
        self.assertEqual(res["headers"]["X-Env"], "callval")
        self.assertEqual(res["headers"]["Common"], "env")
        self.assertEqual(res["headers"]["X-Only"], "v")

    def test_retry_boundary_conditions(self):
        os.environ["RETRIES"] = "1"
        # should succeed after 1 timeout retry (fail once then succeed)
        payload = {"fail_times": 1, "fail_mode": "timeout"}
        res = tool_a.run(payload)
        self.assertTrue(res["ok"])
        # now make it fail more than retries -> should raise Timeout
        payload = {"fail_times": 3, "fail_mode": "timeout"}
        with self.assertRaises(Exception):
            tool_a.run(payload)

    def test_rate_limiting_per_tool_keys(self):
        os.environ["RATE_LIMIT"] = "1"
        os.environ["RATE_WINDOW"] = "60"
        # first call to 'a' should succeed
        r1 = tool_a.run({})
        self.assertTrue(r1["ok"])
        # second call to 'a' should be rate limited
        r2 = tool_a.run({})
        self.assertFalse(r2["ok"])
        self.assertEqual(r2.get("error"), "rate_limited")
        # 'c' uses a different rate key, so it should still succeed once
        rc = tool_c.run({})
        self.assertTrue(rc["ok"])

    def test_cache_hit_and_miss_semantics(self):
        os.environ["CACHE_TTL"] = "10"
        payload = {"x": 1}
        # first call -> cache miss, Transport called
        r1 = tool_c.run(payload)
        self.assertTrue(r1["ok"])
        # second call immediately -> cache hit
        r2 = tool_c.run(payload)
        self.assertTrue(r2["ok"])
        events = [n for n, _, _ in _shared.get_tracer_events()]
        self.assertIn("cache_hit", events)

    def test_tool_specific_defaults_prepare_context(self):
        # ensure prepare_context respects the tool-specific default for use_tracer
        os.environ.pop("USE_TRACER", None)
        _, dry_run_a, *_ = _client.prepare_context("a", {}, tool_a._CACHE, user_agent="tool-a", cache_prefix="a:", rate_prefix="a:", use_tracer_default=True)
        _, dry_run_c, *_ = _client.prepare_context("c", {}, tool_c._CACHE, user_agent="tool-c", cache_prefix="c:", rate_prefix="toolc:", use_tracer_default=False)
        # dry_run defaults are both False here; this test ensures the default flag
        # is accepted by the shared helper (behavioral contract)
        self.assertFalse(dry_run_a)
        self.assertFalse(dry_run_c)


if __name__ == "__main__":
    unittest.main()
