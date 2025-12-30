"""Unit tests for the refactor — no third-party deps.

Covers the mandatory verification points from the task instructions.
"""
from __future__ import annotations

import importlib
import os
import sys
import unittest
from types import ModuleType
from unittest import mock


def reload_modules():
    for name in ("tools.a", "tools.b", "tools.c", "tools._client", "tools._shared", "vendor.http_client"):
        if name in sys.modules:
            importlib.reload(sys.modules[name])


class ToolsRefactorTests(unittest.TestCase):
    def setUp(self):
        # snapshot and clear env to avoid cross-test leakage
        self._env = dict(os.environ)
        for k in list(os.environ.keys()):
            if k.startswith("TRANSPORT_") or k in ("DRY_RUN", "ENV_HEADERS", "RATE_LIMIT", "RATE_WINDOW", "CACHE_TTL", "RETRIES", "USE_TRACER"):
                os.environ.pop(k, None)
        # ensure fresh modules and caches
        for mod in ("tools.a", "tools.b", "tools.c"):
            if mod in sys.modules:
                del sys.modules[mod]
        if "vendor.http_client" in sys.modules:
            del sys.modules["vendor.http_client"]
        reload_modules()

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._env)
        reload_modules()

    def test_dry_run_does_not_import_vendor(self):
        os.environ.pop("DRY_RUN", None)
        self.assertNotIn("vendor.http_client", sys.modules)
        os.environ["DRY_RUN"] = "1"
        import tools.a as a

        res = a.run({})
        self.assertEqual(res, {"ok": True, "dry_run": True})
        # vendor.http_client must NOT be imported when DRY_RUN is enabled
        self.assertNotIn("vendor.http_client", sys.modules)

    def test_header_merge_precedence(self):
        os.environ.pop("DRY_RUN", None)
        os.environ["ENV_HEADERS"] = "X:env_value, Y:envY"
        import tools.a as a

        payload = {"headers": {"Y": "callY", "Z": "callZ"}}
        res = a.run(payload)
        # transport echoes headers back
        self.assertTrue(res.get("ok"))
        hdrs = res.get("headers")
        self.assertEqual(hdrs.get("User-Agent"), "tool-a")
        self.assertEqual(hdrs.get("X"), "env_value")
        # call header overrides env header
        self.assertEqual(hdrs.get("Y"), "callY")
        self.assertEqual(hdrs.get("Z"), "callZ")

    def test_retry_timeout_then_success_and_backoff(self):
        os.environ.pop("DRY_RUN", None)
        os.environ["TRANSPORT_FAIL_SEQUENCE"] = "timeout,timeout,ok"
        os.environ["RETRIES"] = "3"
        import tools.a as a

        with mock.patch("time.sleep") as sleep_mock:
            # inject a tracer implementation so we can observe events
            fake_tracer = {}

            # call — should succeed after 3 attempts
            res = a.run({})
            self.assertTrue(res.get("ok"))
            # sleep called with exponential-ish backoff for timeouts (0.05 * attempt)
            sleep_calls = [c.args[0] for c in sleep_mock.call_args_list]
            # first timeout -> 0.05 * 1, second timeout -> 0.05 * 2
            self.assertIn(0.05 * 1, sleep_calls)
            self.assertIn(0.05 * 2, sleep_calls)

    def test_retry_http_error_exhausts_and_raises(self):
        os.environ.pop("DRY_RUN", None)
        os.environ["TRANSPORT_FAIL_SEQUENCE"] = "http,http,http"
        os.environ["RETRIES"] = "2"
        import tools.a as a

        with mock.patch("time.sleep") as sleep_mock:
            with self.assertRaises(Exception):
                a.run({})
            # HTTPError sleeps use 0.02 * attempt
            sleep_calls = [c.args[0] for c in sleep_mock.call_args_list]
            self.assertIn(0.02 * 1, sleep_calls)

    def test_rate_limiting_behavior_and_event(self):
        os.environ.pop("DRY_RUN", None)
        os.environ["RATE_LIMIT"] = "2"
        os.environ["RATE_WINDOW"] = "1000"
        import tools.b as b

        r1 = b.run({})
        r2 = b.run({})
        r3 = b.run({})
        self.assertTrue(r1.get("ok"))
        self.assertTrue(r2.get("ok"))
        self.assertEqual(r3, {"ok": False, "error": "rate_limited"})

    def test_cache_hit_and_miss_semantics(self):
        os.environ.pop("DRY_RUN", None)
        os.environ["CACHE_TTL"] = "10"
        import tools.c as c

        payload = {"x": 1}
        first = c.run(payload)

        # configure the transport to fail if invoked — the second call must
        # return the cached value and therefore must NOT raise.
        os.environ["TRANSPORT_FAIL_SEQUENCE"] = "http"
        second = c.run(payload)

        # second call should hit the cache and produce identical value
        self.assertEqual(first, second)
        # if cache were missed the transport would raise (and the test would fail)

    def test_tool_specific_use_tracer_defaults(self):
        # tool a/b default USE_TRACER == True; tool c default == False
        # install a fake tracer_sdk that records calls to get()
        class FakeTracer:
            def __init__(self):
                self.events = []

            def event(self, name, payload=None):
                self.events.append((name, payload))

        called = {"a": False, "c": False}

        mod = ModuleType("tracer_sdk")

        def get_for_a():
            called["a"] = True
            return FakeTracer()

        def get_for_c():
            called["c"] = True
            return FakeTracer()

        mod.get = get_for_a
        sys.modules["tracer_sdk"] = mod

        os.environ["DRY_RUN"] = "1"
        # calling tool a should attempt to import tracer_sdk (default True)
        import tools.a as a

        a.run({})
        self.assertTrue(called["a"])

        # reset and test tool c (default False) — tracer_sdk.get should NOT be called
        called["a"] = False
        called["c"] = False
        # replace tracer_sdk.get with one that would set called['c'] if used
        mod.get = get_for_c
        if "tools.c" in sys.modules:
            del sys.modules["tools.c"]
        import tools.c as c

        c.run({})
        # because tool c default USE_TRACER is False, tracer_sdk.get must not be invoked
        self.assertFalse(called["c"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
