# -*- coding: utf-8 -*-
"""Offline checks for the v2 workbench controller's pure data adapters."""
import copy
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ailink_core as core
import ailink_v2 as v2


def _dummy():
    app = v2.V2App.__new__(v2.V2App)
    app.lock = threading.RLock()
    app.page = "home"
    app.hover_action = None
    app.report = None
    app.report_error = ""
    app.report_checking = False
    app._report_thread = None
    app.stats = None
    app._stats_prev = None
    app._stats_prev_buckets = {}
    app._traffic_history = []
    app.gateway_ms = None
    app.events = []
    app._events_stamp = None
    app.enabled = True
    app.busy = False
    app.gateway_state = ("ok", "已连接", "通道畅通")
    app.route_state = ("ok", "已连通", "203.0.113.10")
    app.last_ts = 0
    app.notice = None
    app._notice_seq = 0
    app._setup_test_seq = 0
    app.cfg = core.normalize_config({})
    return app


def test_events_keep_newest_first():
    app = _dummy()
    old = core.get_events
    try:
        core.get_events = lambda limit=50: [{"id": i, "title": "e%d" % i} for i in range(100)][:limit]
        ev = app._events_list()
        assert len(ev) == 60 and ev[0]["id"] == 0 and ev[1]["id"] == 1
    finally:
        core.get_events = old


def test_stats_normalization_by_class_and_route():
    app = _dummy()
    raw = {"uptime": 12, "up_bytes": 100, "down_bytes": 900, "conn_total": 5, "conn_active": 1,
           "by_route": {"upstream": {"conns": 2, "up_bytes": 10, "down_bytes": 20}},
           "by_class": {"ai": {"conns": 2, "up_bytes": 10, "down_bytes": 20},
                        "direct": {"conns": 2, "up_bytes": 30, "down_bytes": 80},
                        "default": {"conns": 1, "up_bytes": 5, "down_bytes": 15}}}
    s = app._normalize_stats({"stats": raw})
    assert s["by_class"]["ai"]["conns"] == 2
    assert s["by_class"]["direct"]["down_bytes"] == 80
    assert s["by_class"]["default"]["conns"] == 1
    assert s["by_route"]["upstream"]["conns"] == 2
    for key in ("upstream", "gateway", "direct"):
        assert key in s["by_route"] and key in s["by_route_bps"]
    for key in ("ai", "default", "direct"):
        assert key in s["by_class"] and key in s["by_class_bps"]
    assert s["up_bytes"] == 100 and s["uptime"] == 12


def test_stats_missing_class_and_garbage_values():
    app = _dummy()
    s = app._normalize_stats({"uptime": 3, "stats": {"up_bytes": "bad", "by_class": {"ai": "4"}}})
    assert s["by_class"]["ai"]["conns"] == 4
    assert s["by_class"]["direct"]["conns"] == 0
    assert s["up_bytes"] == 0 and s["down_bytes"] == 0
    assert app._normalize_stats(None) is None


def test_poll_stats_real_rate_and_reset_when_off():
    app = _dummy()
    old_status = core.relay_status
    try:
        def snapshot(t, up, down, gw_up, gw_down, ai_up, ai_down):
            return {"version": "2.1.1", "stats": {
                "uptime": t, "up_bytes": up, "down_bytes": down,
                "by_route": {"gateway": {"conns": 1, "up_bytes": gw_up, "down_bytes": gw_down}},
                "by_class": {"ai": {"conns": 1, "up_bytes": ai_up, "down_bytes": ai_down}},
            }}

        seq = iter([
            (snapshot(5, 1000, 5000, 100, 200, 800, 4500), True),
            (snapshot(6, 1500, 7000, 150, 400, 1200, 6000), True),
        ])
        core.relay_status = lambda cfg: next(seq)
        app._poll_stats()
        app._stats_prev = (time.monotonic() - 1.0, app.stats["up_bytes"], app.stats["down_bytes"])
        app._poll_stats()
        assert app.stats["up_bps"] > 400 and app.stats["up_bps"] < 650
        assert app.stats["down_bps"] > 1800 and app.stats["down_bps"] < 2200
        rb = app.stats["by_route_bps"]["gateway"]
        cb = app.stats["by_class_bps"]["ai"]
        assert rb["up_bps"] > 35 and rb["up_bps"] < 65
        assert rb["down_bps"] > 150 and rb["down_bps"] < 250
        assert cb["up_bps"] > 300 and cb["up_bps"] < 500
        assert cb["down_bps"] > 1200 and cb["down_bps"] < 1800
        assert len(app._traffic_history) == 2
        last_point = app._traffic_history[-1]
        assert set(last_point) == {"gw_up", "gw_down", "ai_up", "ai_down"}
        assert 35 < last_point["gw_up"] < 65 and 150 < last_point["gw_down"] < 250
        app.enabled = False
        core.relay_status = lambda cfg: ({"stats": {"up_bytes": 1}}, True)
        app._poll_stats()
        assert app.stats is None and app._stats_prev is None
        assert app._stats_prev_buckets == {} and app._traffic_history == []
    finally:
        core.relay_status = old_status


def test_state_contains_report_error_and_settings():
    app = _dummy()
    app.report_error = "检测异常：TimeoutError"
    app.cfg = core.normalize_config({"ui": {"close_action": "disconnect_exit"}})
    cfg_id = id(app.cfg)
    st = app._build_state()
    assert st["report_error"] == "检测异常：TimeoutError"
    assert st["close_action"] == "disconnect_exit"
    assert st["rules"]["ai"] > 0 and st["rules"]["direct"] > 0
    assert st["theme"] == "light" and st["traffic_history"] == []
    assert "gateway_host" in st and "gateway_ms" in st
    assert not any(k in st for k in ("strict", "ai_extra_enabled"))
    assert id(app.cfg) == cfg_id


def test_headline_speed_matches_smoothed_chart_point():
    app = _dummy()
    old_status = core.relay_status
    try:
        def snapshot(t, up, down, gw_up, gw_down, ai_up, ai_down):
            return {"version": "2.1.1", "stats": {
                "uptime": t, "up_bytes": up, "down_bytes": down,
                "by_route": {"gateway": {"conns": 1, "up_bytes": gw_up, "down_bytes": gw_down}},
                "by_class": {"ai": {"conns": 1, "up_bytes": ai_up, "down_bytes": ai_down}},
            }}

        seq = iter([
            (snapshot(5, 1000, 5000, 100, 200, 800, 4500), True),
            (snapshot(6, 1500, 7000, 150, 400, 1200, 6000), True),
            (snapshot(7, 1500, 7000, 150, 400, 1200, 6000), True),   # quiet second
            (snapshot(8, 1500, 10000, 150, 1000, 1200, 9000), True),  # larger burst returns
        ])
        core.relay_status = lambda cfg: next(seq)
        app._poll_stats()                                             # prime counters
        app._stats_prev = (time.monotonic() - 1.0, app.stats["up_bytes"], app.stats["down_bytes"])
        app._poll_stats()                                             # first real delta
        burst_ai = app.stats["by_class_bps"]["ai"]["down_bps"]
        burst_gw = app.stats["by_route_bps"]["gateway"]["down_bps"]
        assert 1200 < burst_ai < 1800 and 150 < burst_gw < 250
        assert app._traffic_history[-1]["ai_down"] == round(burst_ai, 1)

        app._stats_prev = (time.monotonic() - 1.0, app.stats["up_bytes"], app.stats["down_bytes"])
        app._poll_stats()                                             # quiet: decays, not abrupt zero
        decayed_ai = app.stats["by_class_bps"]["ai"]["down_bps"]
        decayed_gw = app.stats["by_route_bps"]["gateway"]["down_bps"]
        alpha = v2.RATE_SMOOTH_ALPHA
        assert 0 < alpha < 1
        assert abs(decayed_ai - burst_ai * (1 - alpha)) <= burst_ai * 0.06
        assert abs(decayed_gw - burst_gw * (1 - alpha)) <= burst_gw * 0.06
        # The headline reads the bucket rate; the chart's newest point is the
        # rounded value of that same smoothed sample.
        last = app._traffic_history[-1]
        assert last["ai_down"] == round(decayed_ai, 1)
        assert last["gw_down"] == round(decayed_gw, 1)
        assert last["ai_down"] > 0 and last["gw_down"] > 0

        app._stats_prev = (time.monotonic() - 1.0, app.stats["up_bytes"], app.stats["down_bytes"])
        app._poll_stats()                                             # new burst rises smoothly
        rising_ai = app.stats["by_class_bps"]["ai"]["down_bps"]
        assert decayed_ai < rising_ai < 3000
        assert app._traffic_history[-1]["ai_down"] == round(rising_ai, 1)
        assert len(app._traffic_history) == 4
        app.enabled = False
        app._poll_stats()
        assert app._rate_smooth == {} and app._traffic_history == []
    finally:
        core.relay_status = old_status


def test_action_hit_on_rendered_home():
    app = _dummy()
    st = app._build_state()
    img = v2.workbench.render_page("home", st)
    assert img.size == (1526, 929) and (v2.W, v2.H) == (1526, 929)
    px, py = v2.workbench.POWER_CENTER
    assert v2.workbench.hit_action("home", px, py, st) == "power"
    # Regression: sidebar cards must sit inside the tinted sidebar strip with
    # symmetric left/right margins (they used to be shifted right by PAD_X).
    sb = v2.workbench.SIDEBAR_W * v2.workbench.KX
    bx, by, bw, bh = v2.workbench.POWER_RECT
    assert bx > 0 and bx + bw < sb
    assert abs(bx - (sb - (bx + bw))) <= 1.0
    assert abs(px - (bx + bw / 2.0)) <= 1.0
    nx, ny, nw, nh = v2.workbench.NAV_RECTS["activity"]
    assert abs(nx - (sb - (nx + nw))) <= 1.0
    assert v2.workbench.hit_action("home", nx + nw // 2, ny + nh // 2, st) == "nav:activity"
    assert v2.workbench.hit_action("home", px, py, dict(st, busy=True)) is None
    assert v2.workbench.hit_action("garbage", None, float("nan"), {}) is None


def _setup_app(mode="upstream"):
    app = _dummy()
    if mode == "upstream":
        app.cfg = core.normalize_config({
            "relay": {"upstream_host": "203.0.113.5", "upstream_port": 8080, "upstream_auth": "demo:secret"}})
    app.open_settings()
    if mode != "upstream":
        app._handle_setup_action("pick_mode:" + mode)
    if mode == "gateway":
        app._setup_form["gw_port"] = "65532"
    return app


def test_setup_draft_choices_do_not_mutate_saved_config():
    app = _setup_app("gateway")
    assert app.page == "setup" and app.setup_cfg is not None
    app._handle_setup_action("pick_mode:direct")
    assert app.setup_cfg["routing"]["ai_exit"] == "direct"
    assert app.setup_cfg["routing"]["default_exit"] == "direct"
    assert app.cfg["routing"]["ai_exit"] in ("upstream", "gateway")  # saved config untouched
    st = app._build_state()
    assert st["ai_exit_mode"] == "direct"
    app._handle_setup_action("pick_default:gateway")
    assert app.setup_cfg["routing"]["default_exit"] == "gateway"
    app._handle_setup_action("pick_mode:upstream")
    assert app.setup_cfg["routing"]["default_exit"] == "gateway"
    app._handle_setup_action("pick_close:disconnect_exit")
    assert app.setup_cfg["ui"]["close_action"] == "disconnect_exit"
    st = app._build_state()
    assert st["close_action"] == "disconnect_exit"
    assert not any(k in st for k in ("strict", "ai_extra_enabled"))
    app._navigate("home")
    assert app.page == "home" and app.setup_cfg is None
    assert app.cfg["routing"]["ai_exit"] != "direct"


def test_setup_is_a_real_page_not_a_second_window():
    app = _dummy()
    app.cfg = core.normalize_config({
        "relay": {"upstream_host": "203.0.113.5", "upstream_port": 7085, "upstream_auth": "demo:secret"},
        "gateway": {"mixed_port": 65532}})
    app._navigate("setup")
    assert app.page == "setup" and app.setup_cfg is not None
    st = app._build_state()
    assert st["page"] == "setup" and st["gateway_host"] == "127.0.0.1"
    assert "routes" not in v2.PAGES and v2.PAGES == (
        "home", "checkup", "activity", "settings", "setup", "about")
    # Direct navigation to setup first ensures a clean draft from saved config.
    app.setup_cfg["routing"]["ai_exit"] = "gateway"
    app._navigate("home")
    assert app.setup_cfg is None
    app._navigate("setup")
    assert app.setup_cfg["routing"]["ai_exit"] == "upstream"
    app._navigate("checkup")
    assert app.page == "checkup" and app.setup_cfg is None


def test_gateway_latency_is_integer_ms_or_none():
    # The adapter never invents a latency when no successful probe was recorded.
    app = _dummy()
    assert app._build_state()["gateway_ms"] is None
    app.gateway_ms = 42
    assert app._build_state()["gateway_ms"] == 42


def test_setup_text_editing_and_hints():
    app = _setup_app("gateway")
    app._handle_setup_action("field:gw_port")
    class Ev:
        keysym = "7"; char = "7"; state = 0
    app._on_key(Ev())
    assert app._setup_form["gw_port"] == "7" and not app._setup_replace
    Ev.keysym = "x"; Ev.char = "x"
    app._on_key(Ev())
    assert app._setup_form["gw_port"] == "7"  # numeric only
    class Back:
        keysym = "BackSpace"; char = ""; state = 0
    app._on_key(Back())
    assert app._setup_form["gw_port"] == ""
    class Tab:
        keysym = "Tab"; char = ""; state = 0
    app._handle_setup_action("field:gw_host")
    app._on_key(Tab())
    assert app._setup_active_field == "gw_port"
    app._handle_setup_action("pick_mode:upstream")
    app._setup_form["upstream_host"] = ""
    app._setup_form["gw_port"] = "65532"
    caught = None
    try:
        app._collect_setup_config()
        raise AssertionError("missing host should fail")
    except v2._SetupError as err:
        caught = err
        assert caught.field == "upstream_host"
    app._setup_fail(caught)
    assert "upstream_host" in app._setup_hints and app.notice["tone"] == "error"
    app._setup_form["upstream_host"] = "203.0.113.5"
    app._setup_form["upstream_port"] = "8080"
    app._setup_form["upstream_user"] = "demo"
    app._setup_form["upstream_pwd"] = "secret"
    cfg = app._collect_setup_config()
    assert cfg["relay"]["upstream_auth"] == "demo:secret"
    assert cfg["relay"]["upstream_host"] == "203.0.113.5" and cfg["relay"]["upstream_port"] == 8080
    assert cfg["ui"]["close_action"] == "tray" and "ui" in cfg


def test_setup_first_run_direct_save_is_valid():
    app = _dummy()
    app.cfg = core.normalize_config({})
    app.cfg["routing"]["ai_exit"] = "direct"; app.cfg["routing"]["default_exit"] = "direct"
    app.open_settings(first_run=True)
    new = app._collect_setup_config()
    assert new["routing"]["ai_exit"] == "direct" and new["routing"]["default_exit"] == "direct"
    # gateway needs a port; error attaches to the field
    app._handle_setup_action("pick_mode:gateway")
    app._setup_form["gw_port"] = ""
    try:
        app._collect_setup_config()
        raise AssertionError("missing gateway port should fail")
    except v2._SetupError as exc:
        assert exc.field == "gw_port" and "混合端口" in str(exc)


def test_identity_mode_toggle_and_settings_action():
    app = _dummy()
    app.cfg = core.normalize_config({"relay": {"upstream_host": "203.0.113.20", "upstream_port": 8080,
                                                "upstream_auth": "demo:secret"}})
    applied = []
    app._apply_new_config = lambda cfg: applied.append(core.normalize_config(cfg))
    app._show_notice = lambda *a, **k: applied.append(("notice", a, k))
    st = app._build_state()
    assert st["route_mode"] == "smart"
    assert "settings_mode" in v2.workbench.action_rects("settings", st)
    x, y, w, h = v2.workbench.SETTINGS_MODE_RECT
    assert v2.workbench.hit_action("settings", x + w // 2, y + h // 2, st) == "settings_mode"
    app._toggle_setting("route_mode")
    assert applied[-1]["routing"]["mode"] == "identity"
    app.cfg = applied[-1]
    st = app._build_state()
    assert st["route_mode"] == "identity"
    assert v2.workbench._ctx(st)["route_label"] == "身份保护"
    app._toggle_setting("route_mode")
    assert applied[-1]["routing"]["mode"] == "smart"
    # Refuse enabling without a premium upstream and explain why.
    app.cfg = core.normalize_config({})
    before = len(applied)
    app._toggle_setting("route_mode")
    assert len(applied) == before + 1 and applied[-1][0] == "notice"
    assert app.cfg["routing"]["mode"] == "smart"


def run_all():
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("PASS", name)
    print("ALL %d V2 CONTROLLER TESTS PASSED" % len(tests))


if __name__ == "__main__":
    run_all()
