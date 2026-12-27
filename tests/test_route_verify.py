# -*- coding: utf-8 -*-
"""Offline regression tests for post-start relay route verification."""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import ailink_core as core


class _Resp:
    def __init__(self, text="", status_code=200):
        self.text, self.status_code = text, status_code


class _FakeClient:
    def __init__(self, *a, **kw):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get(self, url, **kw):
        if "cloudflare" in url:
            return _Resp("ip=%s\n" % self.ip)
        return _Resp(status_code=200)


def _verify(mode, default_exit, trace_ip, report_ip, gateway_ip="198.51.100.20"):
    cfg = core.normalize_config({
        "relay": {"listen_host": "127.0.0.1", "listen_port": 18999,
                  "upstream_host": "203.0.113.30", "upstream_port": 8080,
                  "upstream_auth": "demo:secret"},
        "expected_exit_ip": "203.0.113.10",
        "routing": {"ai_exit": "upstream" if mode == "identity" else "direct",
                    "default_exit": default_exit, "mode": mode},
    })
    report = {"ts": 12345, "pid": 777, "ip": report_ip,
              "gateway": {"ip": gateway_ip}}
    Fake = type("C", (_FakeClient,), {"ip": trace_ip})
    core._ROUTE_VERIFY_CACHE.clear()
    info = {"pid": 777, "uptime": 99}
    with patch.object(core, "relay_status", return_value=(info, True)), \
         patch.object(core, "_probe_ai_service", return_value={"state": "supported"}), \
         patch("httpx.Client", Fake):
        return core.verify_relay_routes(cfg, report, force=True)


def test_identity_unknown_uses_premium_exit_not_gateway():
    ok, msg = _verify("identity", "gateway", "203.0.113.10", "203.0.113.10")
    assert ok, msg


def test_identity_rejects_unknown_leaking_to_gateway():
    ok, msg = _verify("identity", "gateway", "198.51.100.20", "203.0.113.10")
    assert not ok and "未知公网流量未走优选出口" in msg


def test_smart_default_gateway_still_requires_gateway_ip():
    ok, msg = _verify("smart", "gateway", "198.51.100.20", "203.0.113.10")
    assert ok, msg
    ok, msg = _verify("smart", "gateway", "203.0.113.10", "203.0.113.10")
    assert not ok and "不一致" in msg


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("PASS", name)
    print("ALL ROUTE VERIFY TESTS PASSED")
