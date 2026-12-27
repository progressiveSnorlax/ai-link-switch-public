# -*- coding: utf-8 -*-
"""Offline tests for relay live statistics and runtime events.

Only 127.0.0.1 loopback sockets / socketpair are used: no external network, no
real system-proxy or registry writes, no real relay subprocess.
"""
import json
import socket
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ailink_core as c


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def full_cfg(up_port, gw_port, ai_exit="upstream", default_exit="gateway"):
    return c.normalize_config({
        "schema_version": 3,
        "relay": {"listen_host": "127.0.0.1", "listen_port": 17891,
                  "upstream_host": "127.0.0.1", "upstream_port": up_port,
                  "upstream_auth": "user:pass", "rules": ["example-ai.test"]},
        "gateway": {"mixed_port": gw_port},
        "routing": {"ai_exit": ai_exit, "default_exit": default_exit,
                    "direct_domains": ["direct.test"],
                    "ai_domains": ["example-ai.test", "api.openai.com"]},
        "expected_exit_ip": "203.0.113.10",
    })


def _recv_until(sock, marker, timeout=6.0):
    sock.settimeout(timeout)
    out = b""
    while marker not in out:
        d = sock.recv(65536)
        if not d:
            break
        out += d
    return out


def _recv_exact(sock, n, timeout=8.0):
    sock.settimeout(timeout)
    out = b""
    while len(out) < n:
        d = sock.recv(n - len(out))
        if not d:
            break
        out += d
    return out


def _recv_all(sock, timeout=8.0):
    sock.settimeout(timeout)
    out = b""
    while True:
        try:
            d = sock.recv(65536)
        except socket.timeout:
            break
        if not d:
            break
        out += d
    return out


class LoopbackServer:
    """Tiny 127.0.0.1 server; each accepted connection runs handler(conn)."""

    def __init__(self, handler):
        self._handler = handler
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.bind(("127.0.0.1", 0))
        self._sock.listen(64)
        self._sock.settimeout(0.2)
        self.port = self._sock.getsockname()[1]
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._serve, daemon=True)

    def start(self):
        self._thread.start()
        return self

    def _serve(self):
        while not self._stop.is_set():
            try:
                conn, _ = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self._run, args=(conn,), daemon=True).start()

    def _run(self, conn):
        try:
            self._handler(conn)
        except OSError:
            pass
        finally:
            try:
                conn.close()
            except OSError:
                pass

    def stop(self):
        self._stop.set()
        try:
            self._sock.close()
        except OSError:
            pass
        self._thread.join(timeout=3)


def _tunnel_echo_handler(conn):
    """Fake upstream/gateway: answer CONNECT with 200, then echo all bytes."""
    conn.settimeout(10)
    buf = b""
    while b"\r\n\r\n" not in buf:
        d = conn.recv(4096)
        if not d:
            return
        buf += d
    conn.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
    rest = buf.split(b"\r\n\r\n", 1)[1]
    if rest:
        conn.sendall(rest)
    while True:
        d = conn.recv(65536)
        if not d:
            return
        conn.sendall(d)


def _tunnel_roundtrip(server, connect_target, payload, expected_reply):
    """Drive server.handle() over a socketpair as a CONNECT client."""
    a, b = socket.socketpair()
    t = threading.Thread(target=server.handle, args=(b,), daemon=True)
    t.start()
    try:
        req = ("CONNECT %s HTTP/1.1\r\nHost: %s\r\n\r\n" % (connect_target, connect_target)).encode("ascii")
        a.sendall(req)
        head = _recv_until(a, b"\r\n\r\n")
        assert head.startswith(b"HTTP/1.1 200"), head
        a.sendall(payload)
        got = _recv_exact(a, len(expected_reply))
        assert got == expected_reply, (len(got), len(expected_reply))
        try:
            a.shutdown(socket.SHUT_WR)
        except OSError:
            pass
        t.join(10)
        assert not t.is_alive(), "relay handle() did not finish"
    finally:
        a.close()
        try:
            b.close()
        except OSError:
            pass


# ---------------------------------------------------------------------------
# events API
# ---------------------------------------------------------------------------
def test_events_api_and_scrubbing():
    c.clear_events()
    assert c.get_events() == []
    e1 = c.record_event("custom", "第一条事件", "详情", "info")
    e2 = c.record_event("custom", "第二条事件", "detail", "weird-level")
    assert set(e1) == {"id", "session", "ts", "time", "kind", "title", "detail", "level"}
    assert e1["session"] == e2["session"] and e1["session"]
    assert e2["id"] == e1["id"] + 1 and e2["level"] == "info"
    evs = c.get_events(1)
    assert len(evs) == 1 and evs[0]["title"] == "第二条事件"
    assert [e["title"] for e in c.get_events()] == ["第二条事件", "第一条事件"]  # newest first
    assert c.get_events(0) == [] and c.get_events(-3) == []
    assert c.get_events("not-a-number") and c.get_events(2)[0]["title"] == "第二条事件"
    # returned dicts are copies
    evs[0]["title"] = "mutated"
    assert c.get_events(1)[0]["title"] == "第二条事件"
    # credential scrubbing (defense in depth; core never passes auth values)
    ev = c.record_event("x", "Authorization: Bearer abcdef123456",
                        "proxy http://user:pass@example.test:8080 Basic dXNlcjpwYXNz api_key=sk-secret-123456",
                        "info")
    blob = json.dumps(ev)
    for secret in ("abcdef123456", "user:pass", "dXNlcjpwYXNz", "sk-secret-123456"):
        assert secret not in blob, secret
    # length caps
    ev = c.record_event("k" * 100, "t" * 500, "d" * 2000)
    assert len(ev["kind"]) <= 48 and len(ev["title"]) <= 160 and len(ev["detail"]) <= 400
    # ring capacity + clear
    for i in range(c._EVENT_MAX + 35):
        c.record_event("bulk", "bulk %d" % i)
    assert len(c._EVENTS) == c._EVENT_MAX
    assert c.get_events(c._EVENT_MAX)[0]["title"] == "bulk %d" % (c._EVENT_MAX + 34)
    assert len(c.get_events(10000)) == c._EVENT_MAX
    assert c.clear_events() == c._EVENT_MAX
    assert c.get_events() == [] and c.clear_events() == 0


def test_events_thread_safe():
    c.clear_events()
    errors = []

    def worker(idx):
        try:
            for j in range(40):
                c.record_event("t", "t%d-%d" % (idx, j))
                if j % 7 == 0:
                    c.get_events(5)
        except Exception as exc:  # pragma: no cover - only on failure
            errors.append(repr(exc))

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(15)
    assert not errors, errors
    evs = c.get_events(10000)
    assert len(evs) == c._EVENT_MAX  # 8 * 40 = 320 recorded, capped at _EVENT_MAX
    ids = [e["id"] for e in evs]
    assert ids == sorted(ids, reverse=True) and len(set(ids)) == len(ids)
    c.clear_events()


def test_normalize_compat_with_metrics():
    cfg = c.normalize_config({"relay": {"upstream_host": "198.51.100.20", "upstream_port": 7085,
                                        "upstream_auth": "u:p", "rules": ["old-ai.test"]}})
    assert list(cfg.keys()) == ["relay", "expected_exit_ip", "gateway", "routing", "schema_version",
                                "detection", "update", "ui", "probes", "proxy"]
    # telemetry state is runtime-only: never part of the config schema
    assert "stats" not in cfg and "events" not in cfg and "metrics" not in cfg
    c.record_event("custom", "x")
    assert c.normalize_config(cfg) == cfg
    # RelayServer still accepts a normalized config and keeps original attributes
    s = c.RelayServer(cfg)
    assert s.route_for("old-ai.test") == "upstream"
    c.clear_events()


# ---------------------------------------------------------------------------
# route classification / stats shape
# ---------------------------------------------------------------------------
def test_route_classification_and_stats_shape():
    s = c.RelayServer(full_cfg(7085, 65532))
    assert (s.route_for("api.openai.com"), s.classify_for("api.openai.com")) == ("upstream", "ai")
    assert (s.route_for("sub.example-ai.test"), s.classify_for("sub.example-ai.test")) == ("upstream", "ai")
    assert (s.route_for("direct.test"), s.classify_for("direct.test")) == ("direct", "direct")
    assert (s.route_for("github.com"), s.classify_for("github.com")) == ("gateway", "default")
    assert (s.route_for("notopenai.com"), s.classify_for("notopenai.com")) == ("gateway", "default")
    snap = s.stats_snapshot()
    assert snap["uptime"] >= 0 and snap["conn_total"] == 0 and snap["conn_active"] == 0
    assert snap["up_bytes"] == 0 and snap["down_bytes"] == 0 and snap["last_activity"] == 0
    assert set(snap["by_route"]) == {"upstream", "gateway", "direct"}
    assert set(snap["by_class"]) == {"ai", "direct", "default"}
    for bucket in list(snap["by_route"].values()) + list(snap["by_class"].values()):
        assert set(bucket) == {"conns", "up_bytes", "down_bytes"}
    # snapshot is a copy: mutating it must not affect live counters
    snap["by_route"]["direct"]["conns"] = 999
    assert s.stats_snapshot()["by_route"]["direct"]["conns"] == 0
    # other exit modes: route result still equals the actual exit
    s2 = c.RelayServer(full_cfg(7085, 65532, ai_exit="gateway", default_exit="direct"))
    assert s2.route_for("api.openai.com") == "gateway" and s2.classify_for("api.openai.com") == "ai"
    assert s2.route_for("github.com") == "direct" and s2.classify_for("github.com") == "default"
    s3 = c.RelayServer(full_cfg(7085, 65532, ai_exit="direct", default_exit="gateway"))
    assert s3.route_for("api.openai.com") == "direct" and s3.classify_for("api.openai.com") == "ai"


# ---------------------------------------------------------------------------
# /__ailink/status JSON
# ---------------------------------------------------------------------------
def test_status_endpoint_keeps_fields_and_adds_stats():
    s = c.RelayServer(full_cfg(7085, 65532))
    a, b = socket.socketpair()
    try:
        t = threading.Thread(target=s.handle, args=(b,), daemon=True)
        t.start()
        a.sendall(b"GET /__ailink/status HTTP/1.1\r\nHost: relay\r\n\r\n")
        raw = _recv_all(a, timeout=6)
        t.join(6)
        assert not t.is_alive()
    finally:
        a.close()
        try:
            b.close()
        except OSError:
            pass
    head, body = raw.split(b"\r\n\r\n", 1)
    assert head.startswith(b"HTTP/1.1 200")
    j = json.loads(body.decode("utf-8"))
    old_fields = {"service", "version", "pid", "listen", "upstream", "gateway", "expected_exit_ip",
                  "rules", "route_counts", "ai_exit", "default_exit", "uptime"}
    assert old_fields <= set(j), old_fields - set(j)
    assert j["service"] == c.SERVICE_TAG
    stats = j["stats"]
    for key in ("uptime", "up_bytes", "down_bytes", "conn_total", "conn_active",
                "by_route", "by_class", "last_activity"):
        assert key in stats, key
    # local status probes are not proxied traffic
    assert stats["conn_total"] == 0 and stats["conn_active"] == 0
    assert stats["up_bytes"] == 0 and stats["down_bytes"] == 0
    text = json.dumps(j, ensure_ascii=False)
    for secret in ("user:pass", "dXNlcjpwYXNz", "Basic ", "Authorization"):
        assert secret not in text, secret
    assert j["upstream"] == "127.0.0.1:7085"  # host:port only, no credentials
    assert "extra_ai_enabled" not in j and "extra_ai_domains" not in json.dumps(j)
    assert j["route_counts"] == {"ai": 2, "direct": 1, "bypass": 3, "default": "default_exit"}
    assert j["route_mode"] == "smart"
    assert c.relay_stats({"relay": {"listen_host": "127.0.0.1", "listen_port": 0}}) == {}


def test_relay_status_and_stats_helper_over_loopback():
    cfg = full_cfg(7085, 65532)
    srv = c.RelayServer(cfg)
    lst = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    lst.bind(("127.0.0.1", 0))
    lst.listen(8)
    lst.settimeout(0.2)
    port = lst.getsockname()[1]
    cfg2 = full_cfg(7085, 65532)
    cfg2["relay"]["listen_port"] = port
    stop = threading.Event()

    def serve():
        while not stop.is_set():
            try:
                conn, _ = lst.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=srv.handle, args=(conn,), daemon=True).start()

    t = threading.Thread(target=serve, daemon=True)
    t.start()
    try:
        info, open_ = c.relay_status(cfg2, timeout=2.0)
        assert open_ is True and isinstance(info, dict), info
        assert info["service"] == c.SERVICE_TAG
        stats = info.get("stats")
        assert stats and stats["conn_total"] == 0 and stats["by_route"]["upstream"]["conns"] == 0
        helper = c.relay_stats(cfg2, timeout=2.0)
        assert helper["up_bytes"] == 0 and helper["conn_active"] == 0
        assert set(helper["by_route"]) == {"upstream", "gateway", "direct"}
        # contract of relay_status() unchanged for a closed port
        assert c.relay_status({"relay": {"listen_host": "127.0.0.1", "listen_port": 0}}) == (None, False)
    finally:
        stop.set()
        try:
            lst.close()
        except OSError:
            pass
        t.join(3)


# ---------------------------------------------------------------------------
# real loopback traffic through RelayServer.handle()
# ---------------------------------------------------------------------------
def test_connect_tunnel_stats_upstream_and_gateway():
    up_srv = LoopbackServer(_tunnel_echo_handler).start()
    gw_srv = LoopbackServer(_tunnel_echo_handler).start()
    try:
        s = c.RelayServer(full_cfg(up_srv.port, gw_srv.port))
        payload = b"GET /v1/chat/completions HTTP/1.1\r\nHost: api.openai.com\r\n\r\n" + b"u" * 5000
        _tunnel_roundtrip(s, "api.openai.com:443", payload, payload)
        snap = s.stats_snapshot()
        assert snap["conn_total"] == 1 and snap["conn_active"] == 0
        assert snap["up_bytes"] == len(payload) and snap["down_bytes"] == len(payload)
        assert snap["by_route"]["upstream"] == {"conns": 1, "up_bytes": len(payload), "down_bytes": len(payload)}
        assert snap["by_route"]["gateway"] == {"conns": 0, "up_bytes": 0, "down_bytes": 0}
        assert snap["by_class"]["ai"] == snap["by_route"]["upstream"]
        assert snap["by_class"]["default"]["conns"] == 0
        assert snap["last_activity"] > 0
        # non-listed host -> gateway route via _connect_via_gateway()
        payload2 = b"g" * 1234
        _tunnel_roundtrip(s, "example.org:443", payload2, payload2)
        snap = s.stats_snapshot()
        assert snap["conn_total"] == 2 and snap["conn_active"] == 0
        assert snap["up_bytes"] == len(payload) + len(payload2)
        assert snap["down_bytes"] == len(payload) + len(payload2)
        assert snap["by_route"]["gateway"] == {"conns": 1, "up_bytes": len(payload2), "down_bytes": len(payload2)}
        assert snap["by_class"]["default"] == snap["by_route"]["gateway"]
        assert snap["by_class"]["ai"]["conns"] == 1
    finally:
        up_srv.stop()
        gw_srv.stop()


def test_plain_http_direct_stats():
    seen = {"req": b""}

    def origin(conn):
        conn.settimeout(6)
        buf = b""
        while b"\r\n\r\n" not in buf:
            d = conn.recv(4096)
            if not d:
                return
            buf += d
        head, rest = buf.split(b"\r\n\r\n", 1)
        clen = 0
        for ln in head.split(b"\r\n")[1:]:
            if ln.lower().startswith(b"content-length:"):
                clen = int(ln.split(b":", 1)[1].strip())
        while len(rest) < clen:
            d = conn.recv(4096)
            if not d:
                break
            rest += d
        seen["req"] = head + b"\r\n\r\n" + rest
        body = b"hello-from-origin" * 50
        conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: "
                     + str(len(body)).encode("ascii") + b"\r\nConnection: close\r\n\r\n" + body)

    origin_srv = LoopbackServer(origin).start()
    cfg = c.normalize_config({
        "relay": {"listen_host": "127.0.0.1", "listen_port": 17891,
                  "upstream_host": "", "upstream_port": 0, "upstream_auth": ""},
        "gateway": {"mixed_port": 0},
        "routing": {"ai_exit": "direct", "default_exit": "direct",
                    "direct_domains": ["127.0.0.1"], "ai_domains": ["api.openai.com"]},
    })
    s = c.RelayServer(cfg)
    a, b = socket.socketpair()
    try:
        t = threading.Thread(target=s.handle, args=(b,), daemon=True)
        t.start()
        body_out = b"ping-body"
        req = (b"POST http://127.0.0.1:%d/echo HTTP/1.1\r\nHost: 127.0.0.1:%d\r\n"
               b"Content-Length: %d\r\nProxy-Connection: keep-alive\r\n\r\n"
               % (origin_srv.port, origin_srv.port, len(body_out))) + body_out
        a.sendall(req)
        resp = _recv_all(a, timeout=8)
        t.join(10)
        assert not t.is_alive()
    finally:
        a.close()
        try:
            b.close()
        except OSError:
            pass
        origin_srv.stop()
    assert resp.startswith(b"HTTP/1.1 200 OK") and resp.endswith(b"hello-from-origin" * 50), resp[:80]
    # the origin received the rewritten, credential-free request
    assert seen["req"].startswith(b"POST /echo HTTP/1.1\r\n")
    assert b"proxy-connection" not in seen["req"].lower()
    assert body_out in seen["req"]
    snap = s.stats_snapshot()
    assert snap["conn_total"] == 1 and snap["conn_active"] == 0
    assert snap["up_bytes"] == len(seen["req"]) and snap["down_bytes"] == len(resp)
    expected = {"conns": 1, "up_bytes": len(seen["req"]), "down_bytes": len(resp)}
    assert snap["by_route"]["direct"] == expected
    assert snap["by_class"]["direct"] == expected
    assert snap["by_route"]["upstream"]["conns"] == 0 and snap["by_route"]["gateway"]["conns"] == 0


def test_failed_connect_counts_and_releases_active():
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    probe.bind(("127.0.0.1", 0))
    dead_port = probe.getsockname()[1]
    probe.close()
    s = c.RelayServer(full_cfg(dead_port, 1))
    a, b = socket.socketpair()
    try:
        t = threading.Thread(target=s.handle, args=(b,), daemon=True)
        t.start()
        a.sendall(b"CONNECT api.openai.com:443 HTTP/1.1\r\nHost: api.openai.com:443\r\n\r\n")
        resp = _recv_all(a, timeout=8)
        t.join(10)
        assert not t.is_alive()
    finally:
        a.close()
        try:
            b.close()
        except OSError:
            pass
    assert resp.startswith(b"HTTP/1.1 502"), resp[:60]
    snap = s.stats_snapshot()
    assert snap["conn_total"] == 1 and snap["conn_active"] == 0
    assert snap["up_bytes"] == 0 and snap["down_bytes"] == 0
    assert snap["by_route"]["upstream"]["conns"] == 1
    assert snap["by_class"]["ai"]["conns"] == 1


def test_concurrent_tunnels_stats_thread_safe():
    echo_srv = LoopbackServer(_tunnel_echo_handler).start()
    try:
        # both upstream and gateway point at the same loopback echo server
        s = c.RelayServer(full_cfg(echo_srv.port, echo_srv.port))
        n = 8
        sizes = [1000 * (i + 1) + 17 for i in range(n)]
        errors = []

        def worker(i):
            try:
                payload = b"x" * sizes[i]
                target = "api.openai.com:443" if i % 2 == 0 else "example.org:443"
                _tunnel_roundtrip(s, target, payload, payload)
            except Exception as exc:  # pragma: no cover - only on failure
                errors.append((i, repr(exc)))

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(40)
        assert all(not t.is_alive() for t in threads)
        assert not errors, errors
        snap = s.stats_snapshot()
        total = sum(sizes)
        ai_total = sum(sizes[i] for i in range(0, n, 2))
        gw_total = sum(sizes[i] for i in range(1, n, 2))
        assert snap["conn_total"] == n and snap["conn_active"] == 0
        assert snap["up_bytes"] == total and snap["down_bytes"] == total
        assert snap["by_route"]["upstream"] == {"conns": n // 2, "up_bytes": ai_total, "down_bytes": ai_total}
        assert snap["by_route"]["gateway"] == {"conns": n // 2, "up_bytes": gw_total, "down_bytes": gw_total}
        assert snap["by_route"]["direct"]["conns"] == 0
        assert snap["by_class"]["ai"] == snap["by_route"]["upstream"]
        assert snap["by_class"]["default"] == snap["by_route"]["gateway"]
    finally:
        echo_srv.stop()


# ---------------------------------------------------------------------------
# automatic events from core actions (no real registry / network)
# ---------------------------------------------------------------------------
class _FakeRegKey:
    def __init__(self, values):
        self.values = values

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _FakeWinreg:
    HKEY_CURRENT_USER = object()
    KEY_SET_VALUE = 2
    REG_SZ = 1
    REG_DWORD = 4

    def __init__(self):
        self.values = {}

    def OpenKey(self, *args, **kwargs):
        return _FakeRegKey(self.values)

    def SetValueEx(self, key, name, reserved, typ, value):
        key.values[name] = value


def test_proxy_and_split_events_without_registry():
    cfg = full_cfg(7085, 65532)
    fake = _FakeWinreg()
    orig_mod = sys.modules.get("winreg")
    orig_wininet = c._wininet_changed
    c._wininet_changed = lambda: None
    sys.modules["winreg"] = fake
    c.clear_events()
    try:
        assert c.set_proxy_enabled(cfg, True) is True
        assert fake.values["ProxyEnable"] == 1
        assert fake.values["ProxyServer"] == "127.0.0.1:17891"
        kinds = [e["kind"] for e in c.get_events()]
        assert kinds[:2] == ["split_on", "proxy_on"], kinds
        blob = json.dumps(c.get_events(), ensure_ascii=False)
        for secret in ("user:pass", "dXNlcjpwYXNz", "Basic "):
            assert secret not in blob, secret
        assert c.set_proxy_enabled(cfg, False) is True
        assert fake.values["ProxyEnable"] == 0
        kinds = [e["kind"] for e in c.get_events()]
        assert kinds[:2] == ["split_off", "proxy_off"], kinds
    finally:
        c._wininet_changed = orig_wininet
        if orig_mod is not None:
            sys.modules["winreg"] = orig_mod
        else:
            sys.modules.pop("winreg", None)

    class _BrokenWinreg:
        HKEY_CURRENT_USER = object()
        KEY_SET_VALUE = 2
        REG_SZ = 1
        REG_DWORD = 4

        def OpenKey(self, *args, **kwargs):
            raise OSError("denied")

    sys.modules["winreg"] = _BrokenWinreg
    c.clear_events()
    try:
        assert c.set_proxy_enabled(cfg, True) is False
        evs = c.get_events()
        assert [e["kind"] for e in evs] == ["proxy_error"] and evs[0]["level"] == "error"
    finally:
        if orig_mod is not None:
            sys.modules["winreg"] = orig_mod
        else:
            sys.modules.pop("winreg", None)
        c.clear_events()


def test_detect_events_summary_and_dedupe():
    cfg = full_cfg(7085, 65532)
    orig = (c._cloudflare_trace, c._ip_api_lookup, c.probe_ai_services,
            dict(c._DETECT_CACHE), c._LAST_DETECT_EVENT["sig"])
    good_trace = {"ok": True, "ip": "203.0.113.10", "loc": "ZZ", "colo": "ZZZ", "warp": "off", "http": "http/2"}
    good_geo = {"ok": True, "country": "", "country_code": "ZZ", "region": "", "city": "", "isp": "ISP",
                "org": "", "as": "", "proxy": False, "hosting": False, "mobile": False, "query": "203.0.113.10"}
    good_ai = {"gemini": {"state": "supported", "name": "Gemini"},
               "openai": {"state": "supported", "name": "ChatGPT"}}
    c.clear_events()
    try:
        c._cloudflare_trace = lambda url, timeout=10.0: dict(good_trace)
        c._ip_api_lookup = lambda ip, proxy_url, timeout=8.0: dict(good_geo)
        c.probe_ai_services = lambda url, timeout=9.0: dict(good_ai)
        c._DETECT_CACHE.update(ts=0.0, key="", report=None)
        rep = c.detect_exit(cfg, force=True)
        assert rep["ok"] is True and rep["ip"] == "203.0.113.10"
        det = [e for e in c.get_events() if e["kind"] == "detect"]
        assert len(det) == 1 and det[0]["level"] == "ok" and "通过" in det[0]["title"]
        assert "203.0.113.10" in det[0]["detail"]
        blob = json.dumps(c.get_events(), ensure_ascii=False)
        for secret in ("user:pass", "dXNlcjpwYXNz", "Basic ", "Authorization"):
            assert secret not in blob, secret
        # cached repeat records nothing
        c.detect_exit(cfg, force=False)
        assert len([e for e in c.get_events() if e["kind"] == "detect"]) == 1
        # identical fresh result is deduplicated (background polling does not flood)
        c._DETECT_CACHE.update(ts=0.0, key="", report=None)
        c.detect_exit(cfg, force=True)
        assert len([e for e in c.get_events() if e["kind"] == "detect"]) == 1
        # changed result gets a new event (failure)
        c._cloudflare_trace = lambda url, timeout=10.0: {"ok": False, "error": "ConnectError"}
        c._DETECT_CACHE.update(ts=0.0, key="", report=None)
        rep2 = c.detect_exit(cfg, force=True)
        assert rep2["ok"] is False
        det = [e for e in c.get_events() if e["kind"] == "detect"]
        assert len(det) == 2 and det[0]["level"] == "error" and "未通过" in det[0]["title"]
        assert "连接失败" in det[0]["detail"]
        assert "ConnectError" not in det[0]["detail"]  # raw error strings are not dumped
        # clear resets the dedupe state so the next fresh result is recorded again
        c.clear_events()
        c._cloudflare_trace = lambda url, timeout=10.0: dict(good_trace)
        c._DETECT_CACHE.update(ts=0.0, key="", report=None)
        c.detect_exit(cfg, force=True)
        assert len([e for e in c.get_events() if e["kind"] == "detect"]) == 1
    finally:
        c._cloudflare_trace, c._ip_api_lookup, c.probe_ai_services = orig[0], orig[1], orig[2]
        c._DETECT_CACHE.update(orig[3])
        c._LAST_DETECT_EVENT["sig"] = orig[4]
        c.clear_events()


def test_relay_start_error_event():
    blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    blocker.bind(("127.0.0.1", 0))
    blocker.listen(1)
    port = blocker.getsockname()[1]
    cfg = full_cfg(7085, 65532)
    cfg["relay"]["listen_port"] = port
    orig_append = c._append_log
    orig_log_dir = c.log_dir
    c._append_log = lambda path, msg: None
    c.log_dir = lambda: Path(port and ".")
    c.clear_events()
    try:
        rc = c.run_relay(cfg)
        assert rc == 1
        evs = c.get_events()
        assert evs and evs[0]["kind"] == "relay_error" and evs[0]["level"] == "error"
        blob = json.dumps(evs, ensure_ascii=False)
        for secret in ("user:pass", "dXNlcjpwYXNz", "Basic "):
            assert secret not in blob, secret
    finally:
        c._append_log = orig_append
        c.log_dir = orig_log_dir
        blocker.close()
        c.clear_events()


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("PASS", fn.__name__)
    print("ALL %d TESTS PASSED" % len(tests))


if __name__ == "__main__":
    main()
