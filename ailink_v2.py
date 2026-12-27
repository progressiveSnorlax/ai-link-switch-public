# -*- coding: utf-8 -*-
"""AI Link Switch v2.1 workbench controller.

The Tk window, tray, settings wizard, toggle state machine and background
network checks live in the long-standing App class.  V2App reuses those
battle-tested pieces and adds a multi-page, live-data workbench rendered by
:mod:`ailink_workbench`.
"""
from __future__ import annotations

import copy
import ctypes
import re
import threading
import time
import tkinter as tk
import webbrowser

from PIL import ImageTk

import ailink_core as core
import ailink_ui as legacy
import ailink_workbench as workbench

# The workbench is drawn at the same physical size as the reference desktop
# client: 1526 x 929 logical pixels.  The legacy constructor reads these module
# globals when it centres the window and builds the Canvas.
legacy.W, legacy.H = workbench.W, workbench.H
W, H = workbench.W, workbench.H
PUBLIC_URL = "https://github.com/progressiveSnorlax/ai-link-switch-public"
PAGES = ("home", "checkup", "activity", "settings", "setup", "about")
SETUP_FIELDS = ("upstream_host", "upstream_port", "upstream_user", "upstream_pwd",
                "expected_ip", "gw_host", "gw_port")
NUMERIC_FIELDS = ("upstream_port", "gw_port")


class _SetupError(ValueError):
    def __init__(self, message, field=None):
        super().__init__(message)
        self.field = field


def _to_int(v, default=0):
    try:
        return int(v)
    except Exception:
        return default


def _to_float(v, default=0.0):
    try:
        return float(v)
    except Exception:
        return default


# Displayed speeds and plotted history both use this light smoothing of the
# real per-second counter deltas. Short download bursts therefore decay over
# a few seconds instead of leaving a dead-flat headline next to tall spikes.
RATE_SMOOTH_ALPHA = 0.35


class V2App(legacy.App):
    def __init__(self, root: tk.Tk, cfg: dict):
        # These fields must exist before the base __init__ calls self.render().
        self.page = "home"
        self.hover_action = None
        self.report = None
        self.report_checking = False
        self.report_error = ""
        self._report_thread = None
        self.stats = None
        self._stats_prev = None  # (monotonic, up_bytes, down_bytes)
        self._stats_prev_buckets = {}
        self._rate_smooth = {}   # bucket -> (smoothed up bps, smoothed down bps)
        self._traffic_history = []
        self.gateway_ms = None
        self.events = []
        self._events_stamp = None
        self._setup_first_run = False
        self._setup_form = {k: "" for k in SETUP_FIELDS}
        self._setup_active_field = None
        self._setup_hints = {}
        self._setup_replace = True
        self._setup_testing = False
        self._setup_test_seq = 0
        self._setup_test_note = ""
        self._setup_test_tone = "warn"
        self.setup_cfg = None
        super().__init__(root, cfg)
        # v2 handles keyboard input and Escape itself; the wizard is embedded in
        # the main window, so the legacy Toplevel bindings must not be used.
        try:
            root.bind("<Escape>", self._on_escape)
            root.bind("<Key>", self._on_key)
        except Exception:
            pass
        threading.Thread(target=self._v2_loop, daemon=True).start()
        try:
            core.record_event("app", "控制台已就绪",
                              "首页、网络体检、运行记录、设置向导均已就绪", "info")
        except Exception:
            pass

    # ------------------------------------------------------------------
    # state collection / rendering
    # ------------------------------------------------------------------
    def _events_list(self):
        try:
            getter = getattr(core, "get_events", None)
            if callable(getter):
                ev = getter(60)
                if isinstance(ev, list):
                    # core.get_events() returns newest first; the workbench shows
                    # that order directly, so keep the newest 60 entries.
                    return ev[:60]
        except Exception:
            pass
        return []

    def _normalize_stats(self, info):
        """Convert relay status stats to the workbench shape; real data only."""
        if not isinstance(info, dict):
            return None
        raw = info.get("stats") if isinstance(info.get("stats"), dict) else None
        if raw is None:
            # Older relay: still expose real uptime, without inventing counters.
            uptime = _to_float(info.get("uptime"), 0.0)
            raw = {"uptime": uptime, "up_bytes": 0, "down_bytes": 0,
                   "conn_total": 0, "conn_active": 0, "by_route": {}}
        stats = dict(raw)
        stats["uptime"] = _to_float(stats.get("uptime", info.get("uptime", 0.0)), 0.0)
        stats["up_bytes"] = max(0, _to_int(stats.get("up_bytes", 0)))
        stats["down_bytes"] = max(0, _to_int(stats.get("down_bytes", 0)))
        stats["conn_total"] = max(0, _to_int(stats.get("conn_total", 0)))
        stats["conn_active"] = max(0, _to_int(stats.get("conn_active", 0)))
        by_route = stats.get("by_route")
        by_route = by_route if isinstance(by_route, dict) else {}
        clean_route = {}
        for key in ("upstream", "gateway", "direct"):
            item = by_route.get(key)
            if isinstance(item, dict):
                clean_route[key] = {
                    "conns": max(0, _to_int(item.get("conns", 0))),
                    "up_bytes": max(0, _to_int(item.get("up_bytes", 0))),
                    "down_bytes": max(0, _to_int(item.get("down_bytes", 0))),
                }
            else:
                clean_route[key] = {"conns": 0, "up_bytes": 0, "down_bytes": 0}
        stats["by_route"] = clean_route
        # Traffic breakdown by logical class (AI / direct / other).  The real
        # relay reports this separately from the physical exit (by_route).
        raw_class = stats.get("by_class")
        by_class = {}
        if isinstance(raw_class, dict):
            for key in ("ai", "direct", "default"):
                item = raw_class.get(key)
                if isinstance(item, dict):
                    by_class[key] = {
                        "conns": max(0, _to_int(item.get("conns", 0))),
                        "up_bytes": max(0, _to_int(item.get("up_bytes", 0))),
                        "down_bytes": max(0, _to_int(item.get("down_bytes", 0))),
                    }
                else:
                    by_class[key] = {"conns": max(0, _to_int(item, 0)),
                                     "up_bytes": 0, "down_bytes": 0}
        stats["by_class"] = by_class
        stats["by_route_bps"] = {k: {"up_bps": 0.0, "down_bps": 0.0} for k in ("upstream", "gateway", "direct")}
        stats["by_class_bps"] = {k: {"up_bps": 0.0, "down_bps": 0.0} for k in ("ai", "direct", "default")}
        return stats

    def _poll_stats(self):
        """Read real relay status + derive upload/download rates from counters."""
        try:
            info, is_open = core.relay_status(self.cfg)
        except Exception:
            info, is_open = None, False
        now = time.monotonic()
        with self.lock:
            enabled = self.enabled
        if not enabled or not is_open or not isinstance(info, dict):
            with self.lock:
                self._stats_prev = None
                self._stats_prev_buckets = {}
                self._rate_smooth = {}
                self._traffic_history = []
                self.stats = None
            return
        stats = self._normalize_stats(info)
        if stats is None:
            self.stats = None
            return
        up = stats["up_bytes"]
        down = stats["down_bytes"]
        up_bps = _to_float(stats.get("up_bps"), -1.0)
        down_bps = _to_float(stats.get("down_bps"), -1.0)
        prev = self._stats_prev
        if prev is not None:
            dt = now - prev[0]
            if dt > 0.05:
                if up_bps < 0:
                    up_bps = max(0.0, (up - prev[1]) / dt)
                if down_bps < 0:
                    down_bps = max(0.0, (down - prev[2]) / dt)
            elif up_bps < 0:
                up_bps = 0.0
                down_bps = 0.0 if down_bps < 0 else down_bps
        elif up_bps < 0:
            up_bps = 0.0
        if down_bps < 0:
            down_bps = 0.0
        stats["up_bps"] = max(0.0, up_bps)
        stats["down_bps"] = max(0.0, down_bps)
        # Per-route / per-class rates from real counter deltas, lightly
        # smoothed so the headline number and the last chart point always
        # tell the same story. First real delta is shown directly; a counter
        # reset is smoothed toward zero.
        prev_buckets = getattr(self, "_stats_prev_buckets", {}) or {}
        prev_smooth = getattr(self, "_rate_smooth", {}) or {}
        next_smooth = {}
        new_buckets = {}
        for kind, out_key in (("by_route", "by_route_bps"), ("by_class", "by_class_bps")):
            for key, item in (stats.get(kind) or {}).items():
                cur_up, cur_down = int(item.get("up_bytes", 0)), int(item.get("down_bytes", 0))
                bucket_key = kind + ":" + key
                new_buckets[bucket_key] = (cur_up, cur_down)
                rate_up = rate_down = 0.0
                old = prev_buckets.get(bucket_key)
                if prev is not None and old is not None:
                    dt = now - prev[0]
                    if dt > 0.05:
                        d_up, d_down = cur_up - old[0], cur_down - old[1]
                        if d_up >= 0:
                            rate_up = d_up / dt
                        if d_down >= 0:
                            rate_down = d_down / dt
                raw_up, raw_down = max(0.0, rate_up), max(0.0, rate_down)
                if prev is None or old is None:
                    smooth_up, smooth_down = 0.0, 0.0
                else:
                    old_s = prev_smooth.get(bucket_key)
                    if old_s is None:
                        # First usable delta: no artificial ramp-up delay.
                        smooth_up, smooth_down = raw_up, raw_down
                    else:
                        smooth_up = old_s[0] + RATE_SMOOTH_ALPHA * (raw_up - old_s[0])
                        smooth_down = old_s[1] + RATE_SMOOTH_ALPHA * (raw_down - old_s[1])
                    next_smooth[bucket_key] = (smooth_up, smooth_down)
                stats[out_key][key] = {"up_bps": max(0.0, smooth_up), "down_bps": max(0.0, smooth_down)}
        self._stats_prev_buckets = new_buckets
        self._rate_smooth = next_smooth
        self._stats_prev = (now, up, down)
        # Keep ~60 s of 1 Hz samples for the dashboard sparklines. These are
        # the exact same smoothed rates shown by the large headline numbers.
        route_bps = stats["by_route_bps"]
        class_bps = stats["by_class_bps"]
        sample = {
            "gw_up": round(route_bps.get("gateway", {}).get("up_bps", 0.0), 1),
            "gw_down": round(route_bps.get("gateway", {}).get("down_bps", 0.0), 1),
            "ai_up": round(class_bps.get("ai", {}).get("up_bps", 0.0), 1),
            "ai_down": round(class_bps.get("ai", {}).get("down_bps", 0.0), 1),
        }
        with self.lock:
            if prev is None:
                self._traffic_history = []
            self._traffic_history.append(sample)
            if len(self._traffic_history) > 60:
                del self._traffic_history[:-60]
            self.stats = stats

    def _build_state(self):
        with self.lock:
            gateway = self.gateway_state
            route = self.route_state
            busy = self.busy
            enabled = self.enabled
            hover = self.hover_action
            notice = dict(self.notice) if self.notice else None
            report = copy.deepcopy(self.report) if isinstance(self.report, dict) else None
            stats = copy.deepcopy(self.stats) if isinstance(self.stats, dict) else None
            traffic_history = list(getattr(self, "_traffic_history", []) or [])
            gateway_ms = getattr(self, "gateway_ms", None)
            checking = self.report_checking
            setup_form = dict(getattr(self, "_setup_form", {}) or {})
            setup_active = getattr(self, "_setup_active_field", None)
            setup_hints = dict(getattr(self, "_setup_hints", {}) or {})
        cfg = self.cfg or {}
        # While the embedded wizard is open, the sidebar and selected controls
        # show the in-progress draft.  Other pages always show the saved config.
        draft = getattr(self, "setup_cfg", None)
        shown = draft if self.page == "setup" and isinstance(draft, dict) else cfg
        routing = shown.get("routing") if isinstance(shown.get("routing"), dict) else {}
        det = shown.get("detection") if isinstance(shown.get("detection"), dict) else {}
        ui = shown.get("ui") if isinstance(shown.get("ui"), dict) else {}
        gw = shown.get("gateway") if isinstance(shown.get("gateway"), dict) else {}

        def _cnt(key):
            val = routing.get(key)
            return len(val) if isinstance(val, (list, tuple)) else 0

        rules = {
            "ai": _cnt("ai_domains"),
            "direct": _cnt("direct_domains"),
        }
        mode = str(routing.get("ai_exit") or "upstream")
        events = self._events_list()
        return {
            "page": self.page,
            "enabled": bool(enabled),
            "busy": bool(busy),
            "hover": hover,
            "gateway_state": tuple(gateway) if gateway else ("checking", "检测中…", "正在检测本地代理通道"),
            "route_state": tuple(route) if route else ("checking", "检测中…", "正在检测优选出口"),
            "last_ts": self.last_ts,
            "port": _to_int((cfg.get("relay") or {}).get("listen_port"), 0),
            "gateway_host": str(gw.get("mixed_host") or "127.0.0.1"),
            "gateway_ms": gateway_ms if isinstance(gateway_ms, int) else None,
            "traffic_history": traffic_history,
            "ai_exit_mode": mode,
            "route_mode": str(routing.get("mode") or "smart"),
            "routing": {"ai_exit": mode, "default_exit": str(routing.get("default_exit") or "gateway")},
            "rules": rules,
            "stats": stats,
            "events": events,
            "report": report,
            "report_error": self.report_error,
            "checking": bool(checking),
            "notice": notice,
            "close_action": str(ui.get("close_action") or "tray"),
            "gateway_port": _to_int(gw.get("mixed_port"), 0),
            "theme": "light",
            "setup_form": setup_form,
            "setup_active_field": setup_active,
            "setup_hints": setup_hints,
        }

    def render(self):
        try:
            state = self._build_state()
            frame = workbench.render_page(self.page, state)
            photo = ImageTk.PhotoImage(frame)
            self._photo = photo
            self.canvas.delete("all")
            self.canvas.create_image(0, 0, anchor="nw", image=photo)
        except Exception as exc:
            try:
                core._append_log(core.log_dir() / "app.log", "render error: %r" % (exc,))
            except Exception:
                pass

    def _tick(self):
        # Keep the main loop responsive; redraw only when something changed.
        if self.dirty:
            self.dirty = False
            self.render()
        if not self.stop.is_set():
            try:
                self.root.after(90, self._tick)
            except Exception:
                pass

    # ------------------------------------------------------------------
    # background loops
    # ------------------------------------------------------------------
    def _v2_loop(self):
        """Poll in-memory events and real relay stats (1 Hz) for the workbench."""
        self.stop.wait(0.4)
        while not self.stop.is_set():
            before_stats = repr(self.stats)
            before_events = len(self.events)
            self._poll_stats()
            ev = self._events_list()
            self.events = ev
            self.dirty = True
            self.stop.wait(1.0)

    def _run_checkup_worker(self, cfg_snapshot):
        t0 = time.time()
        rep = None
        err = ""
        try:
            rep = core.detect_exit(cfg_snapshot)
            if not isinstance(rep, dict):
                rep = None
                err = "检测未返回有效结果"
        except Exception as exc:
            err = "检测异常：%s" % type(exc).__name__
            core._append_log(core.log_dir() / "app.log", "checkup error: %r" % (exc,))
        with self.lock:
            if rep is not None:
                self.report = rep
                self.report_error = ""
            else:
                self.report_error = err
            self.report_checking = False
            self.last_ts = time.time()
            self._report_thread = None
        self.dirty = True

    def _start_checkup(self, force=False):
        with self.lock:
            if self._report_thread is not None and self._report_thread.is_alive():
                return
            if self.report is not None and not force and not self.report_checking:
                return
            self.report_checking = True
            self.report_error = ""
            cfg_snapshot = copy.deepcopy(self.cfg)
            th = threading.Thread(target=self._run_checkup_worker, args=(cfg_snapshot,), daemon=True)
            self._report_thread = th
        self.dirty = True
        th.start()

    # ------------------------------------------------------------------
    # embedded settings wizard (never opens a second window)
    # ------------------------------------------------------------------
    def _form_from_cfg(self, cfg):
        relay = cfg.get("relay") if isinstance(cfg.get("relay"), dict) else {}
        gw = cfg.get("gateway") if isinstance(cfg.get("gateway"), dict) else {}
        auth = str(relay.get("upstream_auth") or "")
        user, sep, pwd = auth.partition(":")
        if not sep:
            pwd = ""
        up_port = _to_int(relay.get("upstream_port"), 0)
        gw_port = _to_int(gw.get("mixed_port"), 0)
        return {
            "upstream_host": str(relay.get("upstream_host") or ""),
            "upstream_port": str(up_port) if up_port > 0 else "",
            "upstream_user": user,
            "upstream_pwd": pwd,
            "expected_ip": str(cfg.get("expected_exit_ip") or ""),
            "gw_host": str(gw.get("mixed_host") or "127.0.0.1"),
            "gw_port": str(gw_port) if gw_port > 0 else "",
        }

    def open_settings(self, first_run: bool = False):
        """Open the full wizard as an in-window page, never as a Toplevel."""
        if self.busy:
            self._show_notice("正在切换分流", "请稍候片刻再打开设置。", tone="warn", duration=5)
            return
        self._setup_first_run = bool(first_run)
        self.setup_cfg = core.normalize_config(copy.deepcopy(self.cfg))
        self._setup_form = self._form_from_cfg(self.setup_cfg)
        self._setup_active_field = None
        self._setup_hints = {}
        self._setup_replace = True
        self._setup_testing = False
        self._setup_test_seq += 1
        self._setup_test_note = ""
        with self.lock:
            self._notice_seq += 1
            self.notice = None
        self.page = "setup"
        self.hover_action = None
        try:
            self.root.config(cursor="")
        except Exception:
            pass
        self.dirty = True

    def _discard_setup_draft(self):
        self._setup_active_field = None
        self._setup_hints = {}
        self._setup_replace = True
        self._setup_testing = False
        self._setup_test_seq += 1
        self._setup_test_note = ""
        self._setup_first_run = False
        self.setup_cfg = None

    def _cancel_setup(self):
        if self.busy:
            self._show_notice("正在切换分流", "请等待本次连接操作完成。", tone="warn", duration=5)
            return
        self._discard_setup_draft()
        self.page = "home"
        self.hover_action = None
        try:
            self.root.config(cursor="")
        except Exception:
            pass
        self.dirty = True

    def _on_escape(self, _event=None):
        if self.page == "setup":
            if self._setup_active_field:
                self._setup_active_field = None
                self.dirty = True
            else:
                self._cancel_setup()
            return "break"
        if self.notice:
            self._dismiss_notice()
            return "break"

    def _setup_visible_fields(self):
        mode = str(((self.setup_cfg or {}).get("routing") or {}).get("ai_exit") or "upstream")
        if mode == "upstream":
            return ["upstream_host", "upstream_port", "upstream_user", "upstream_pwd", "expected_ip"]
        if mode == "gateway":
            return ["gw_host", "gw_port"]
        return []

    def _setup_field_changed(self, fid):
        self._setup_hints.pop(fid, None)
        self._setup_testing = False
        self._setup_test_seq += 1
        self._setup_test_note = ""
        self.dirty = True

    def _setup_type_text(self, text):
        fid = self._setup_active_field
        if not fid or self.page != "setup":
            return
        text = "".join(ch for ch in str(text or "") if ch.isprintable() and ch not in "\r\n\t")
        if fid in NUMERIC_FIELDS:
            text = "".join(ch for ch in text if ch.isdigit())
        if not text:
            return
        cur = "" if self._setup_replace else str(self._setup_form.get(fid, ""))
        self._setup_form[fid] = (cur + text)[:512]
        self._setup_replace = False
        self._setup_field_changed(fid)

    def _on_key(self, event):
        if self.page != "setup" or not self._setup_active_field:
            return None
        fid = self._setup_active_field
        state = int(getattr(event, "state", 0) or 0)
        ctrl = bool(state & 0x4)
        shift = bool(state & 0x1)
        key = str(getattr(event, "keysym", ""))
        if key == "Escape":
            return None
        if ctrl:
            if key.lower() == "v":
                try:
                    self._setup_type_text(self.root.clipboard_get())
                except Exception:
                    pass
                return "break"
            if key.lower() == "a":
                self._setup_replace = True
                self.dirty = True
                return "break"
            return "break"
        if key == "BackSpace":
            if self._setup_replace:
                self._setup_form[fid] = ""
            else:
                self._setup_form[fid] = str(self._setup_form.get(fid, ""))[:-1]
            self._setup_replace = False
            self._setup_field_changed(fid)
            return "break"
        if key == "Delete":
            self._setup_form[fid] = ""
            self._setup_replace = False
            self._setup_field_changed(fid)
            return "break"
        if key == "Tab":
            fields = self._setup_visible_fields()
            if fields and fid in fields:
                idx = fields.index(fid) + (-1 if shift else 1)
                self._setup_active_field = fields[idx % len(fields)]
            self._setup_replace = True
            self.dirty = True
            return "break"
        if key in ("Return", "KP_Enter"):
            self._setup_active_field = None
            self.dirty = True
            return "break"
        ch = str(getattr(event, "char", ""))
        if ch and ch.isprintable() and ch not in "\x00":
            self._setup_type_text(ch)
            return "break"
        return None

    def _collect_setup_config(self, *, for_test=False):
        """Validate the embedded form and build a complete normalized config."""
        draft = self.setup_cfg if isinstance(self.setup_cfg, dict) else copy.deepcopy(self.cfg)
        cfg = copy.deepcopy(self.cfg)
        form = dict(self._setup_form)
        mode = str((draft.get("routing") or {}).get("ai_exit") or "upstream")
        if mode not in ("upstream", "gateway", "direct"):
            raise _SetupError("请选择一种 AI 流量出口方式。")
        routing = cfg.setdefault("routing", {})
        routing["ai_exit"] = mode
        det = cfg.setdefault("detection", {})
        det["block_flagged_exit"] = bool((draft.get("detection") or {}).get("block_flagged_exit", False))
        close_action = str((draft.get("ui") or {}).get("close_action") or "tray")
        if close_action not in ("tray", "disconnect_exit"):
            close_action = "tray"
        cfg["ui"] = {"close_action": close_action}

        gw_raw = str(form.get("gw_port", "")).strip()
        gw_port = 0
        if gw_raw:
            if not gw_raw.isdigit():
                raise _SetupError("“混合端口”只能填数字，例如 7890 或 65532。", "gw_port")
            gw_port = int(gw_raw)
            if not (1 <= gw_port <= 65535):
                raise _SetupError("“混合端口”范围应为 1–65535。", "gw_port")
        gw_host = str(form.get("gw_host", "")).strip() or "127.0.0.1"
        gw = cfg.setdefault("gateway", {})
        gw["mixed_host"] = gw_host
        gw["mixed_port"] = gw_port
        default_exit = str((draft.get("routing") or {}).get("default_exit") or "direct")
        if default_exit not in ("gateway", "direct"):
            default_exit = "direct"
        routing["default_exit"] = default_exit
        needs_gateway = (mode == "gateway") or (default_exit == "gateway")
        if (mode == "gateway" or (not for_test and needs_gateway)) and gw_port <= 0:
            raise _SetupError("你选择了走本地代理，请先填写本地代理的“混合端口”。", "gw_port")

        relay = cfg.setdefault("relay", {})
        if mode == "upstream":
            host = str(form.get("upstream_host", "")).strip()
            if not host:
                raise _SetupError("请填写专用出口的“上游地址（主机或 IP）”。", "upstream_host")
            p_raw = str(form.get("upstream_port", "")).strip()
            if not p_raw.isdigit():
                raise _SetupError("专用出口的“端口”只能填数字。", "upstream_port")
            p = int(p_raw)
            if not (1 <= p <= 65535):
                raise _SetupError("专用出口的“端口”范围应为 1–65535。", "upstream_port")
            user = str(form.get("upstream_user", "")).strip()
            if not user:
                raise _SetupError("请填写专用出口的“用户名”。", "upstream_user")
            if ":" in user:
                raise _SetupError("专用出口用户名不能包含英文冒号。", "upstream_user")
            pwd = str(form.get("upstream_pwd", ""))
            if pwd == "":
                raise _SetupError("请填写专用出口的“密码”。", "upstream_pwd")
            relay["upstream_host"] = host
            relay["upstream_port"] = p
            relay["upstream_auth"] = user + ":" + pwd
            expected = str(form.get("expected_ip", "")).strip()
            if expected and not re.match(r"^[0-9a-fA-F:.]+$", expected):
                raise _SetupError("“期望出口 IP”格式不正确；不确定就留空。", "expected_ip")
            cfg["expected_exit_ip"] = expected
        else:
            # Preserve previously entered upstream credentials on disk when the
            # active mode does not use them (same behaviour as v1 settings).
            cfg["expected_exit_ip"] = ""
        return core.normalize_config(cfg)

    def _setup_fail(self, exc):
        msg = str(exc)
        fid = getattr(exc, "field", None)
        self._setup_active_field = None
        self._setup_hints = {fid: msg} if fid else {}
        self._show_notice("设置未保存", msg, tone="error", duration=10)
        self.dirty = True

    def _save_setup(self):
        if self.busy:
            self._show_notice("正在切换分流", "请等待本次操作完成后再保存。", tone="warn", duration=5)
            return
        try:
            new_cfg = self._collect_setup_config(for_test=False)
        except _SetupError as exc:
            self._setup_fail(exc)
            return
        except Exception as exc:
            self._setup_fail(_SetupError("保存失败：%s" % str(exc)))
            return
        self._setup_active_field = None
        self._setup_testing = False
        self._setup_test_seq += 1
        try:
            self._apply_new_config(new_cfg)
        except Exception as exc:
            self._setup_fail(_SetupError(str(exc)))
            return
        self._setup_first_run = False
        self.setup_cfg = copy.deepcopy(new_cfg)
        self._setup_form = self._form_from_cfg(self.setup_cfg)
        self._setup_hints = {}
        self.dirty = True

    def _start_setup_test(self, mode):
        if self._setup_testing:
            return
        try:
            cand = self._collect_setup_config(for_test=True)
        except _SetupError as exc:
            self._setup_fail(exc)
            return
        self._setup_test_seq += 1
        seq = self._setup_test_seq
        self._setup_testing = True
        self._setup_active_field = None
        self._setup_hints = {}
        label = {"upstream": "专用出口", "gateway": "本地代理通道", "direct": "本机直连"}.get(mode, "所选出口")
        self._show_notice("正在测试" + label, "正在验证连通性与可用性，请稍候（通常 3–10 秒）…", tone="warn", duration=15)
        threading.Thread(target=self._run_setup_test, args=(seq, mode, cand), daemon=True).start()

    def _run_setup_test(self, seq, mode, cand):
        ok, msg = False, ""
        try:
            if mode == "gateway":
                code, _badge, detail = core.probe_gateway(cand)
                ok = code == "ok"
                msg = ("通道可用：" + detail) if ok else ("通道不可用：" + detail)
            else:
                rep = core.detect_exit(cand, force=True)
                code, _badge, detail = core.evaluate_exit_state(cand, rep)
                ok = code == "ok"
                msg = ("可用：" + detail) if ok else ("还不可用：" + detail)
        except Exception as exc:
            ok, msg = False, "测试没有完成：%s" % type(exc).__name__
        try:
            self.root.after(0, lambda: self._finish_setup_test(seq, ok, msg))
        except Exception:
            pass

    def _finish_setup_test(self, seq, ok, msg):
        if seq != self._setup_test_seq:
            return
        self._setup_testing = False
        if self.page != "setup":
            return
        self._show_notice("测试通过" if ok else "测试未通过", msg, tone="ok" if ok else "error",
                          duration=9 if ok else 12)

    def _handle_setup_action(self, action):
        if action.startswith("field:"):
            fid = action.split(":", 1)[1]
            if fid in SETUP_FIELDS:
                self._setup_active_field = fid
                self._setup_replace = True
                self._setup_hints.pop(fid, None)
                self.dirty = True
            return
        if action.startswith("pick_mode:"):
            mode = action.split(":", 1)[1]
            if mode in ("upstream", "gateway", "direct") and isinstance(self.setup_cfg, dict):
                routing = self.setup_cfg.setdefault("routing", {})
                routing["ai_exit"] = mode
                if mode == "direct":
                    routing["default_exit"] = "direct"
                elif routing.get("default_exit") == "direct":
                    routing["default_exit"] = "gateway"
                self._setup_active_field = None
                self._setup_hints = {}
                self._setup_testing = False
                self._setup_test_seq += 1
                self.dirty = True
            return
        if action.startswith("pick_default:"):
            key = action.split(":", 1)[1]
            if key in ("gateway", "direct") and isinstance(self.setup_cfg, dict):
                self.setup_cfg.setdefault("routing", {})["default_exit"] = key
                self._setup_active_field = None
                self._setup_hints.pop("gw_port", None)
                self._setup_testing = False
                self._setup_test_seq += 1
                self.dirty = True
            return
        if action.startswith("pick_close:"):
            key = action.split(":", 1)[1]
            if key in ("tray", "disconnect_exit") and isinstance(self.setup_cfg, dict):
                self.setup_cfg.setdefault("ui", {})["close_action"] = key
                self._setup_active_field = None
                self.dirty = True
            return
        if action in ("test_upstream", "test_gateway", "test_direct"):
            self._start_setup_test(action.split("_", 1)[1])
            return
        if action == "save_settings":
            self._save_setup()
            return
        if action == "cancel_settings":
            self._cancel_setup()
            return

    # ------------------------------------------------------------------
    # navigation + actions
    # ------------------------------------------------------------------
    def _navigate(self, page):
        if page not in PAGES:
            return
        if page == "setup":
            if self.page != "setup":
                self.open_settings(first_run=False)
            return
        if self.page == "setup" and page != "setup":
            self._discard_setup_draft()
        self.page = page
        self.hover_action = None
        try:
            self.root.config(cursor="")
        except Exception:
            pass
        self.dirty = True
        if page == "checkup":
            self._start_checkup(force=False)

    def _toggle_setting(self, key):
        if self.busy:
            return
        try:
            normalized = copy.deepcopy(self.cfg)
            if key == "close_action":
                cur = str(((normalized.get("ui") or {}).get("close_action") or "tray"))
                normalized.setdefault("ui", {})["close_action"] = (
                    "disconnect_exit" if cur == "tray" else "tray")
            elif key == "route_mode":
                normalized = core.normalize_config(normalized)
                cur = str((normalized.get("routing") or {}).get("mode") or "smart")
                if cur == "smart" and str((normalized.get("routing") or {}).get("ai_exit")) != "upstream":
                    self._show_notice("无法开启身份保护", "请先在「设置向导」中配置独立的优选出口，再开启未知外网默认走优选出口。",
                                      tone="warn", duration=10)
                    return
                normalized["routing"]["mode"] = "identity" if cur == "smart" else "smart"
            else:
                return
            self._apply_new_config(normalized)
        except Exception as exc:
            self._show_notice("设置保存失败", str(exc), tone="error", duration=10)

    def _on_motion(self, event):
        state = self._build_state()
        action = workbench.hit_action(self.page, event.x, event.y, state)
        try:
            self.root.config(cursor="hand2" if action else "")
        except Exception:
            pass
        if action != self.hover_action:
            self.hover_action = action
            self.dirty = True

    def _on_leave(self, _event):
        if self.hover_action is not None:
            self.hover_action = None
            self.dirty = True
        try:
            self.root.config(cursor="")
        except Exception:
            pass

    def _on_click(self, event):
        state = self._build_state()
        action = workbench.hit_action(self.page, event.x, event.y, state)
        if not action:
            if self.page == "setup" and self._setup_active_field:
                self._setup_active_field = None
                self.dirty = True
            return
        if action == "dismiss_notice":
            self._dismiss_notice()
            return
        if action.startswith("nav:"):
            self._navigate(action.split(":", 1)[1])
            return
        if self.page == "setup":
            self._handle_setup_action(action)
            return
        if action == "power":
            if self.busy:
                return
            target_on = not self.enabled
            with self.lock:
                self.busy = True
                self._notice_seq += 1
                self.notice = None
                if target_on:
                    self.route_state = ("checking", "检测中…", "正在检查本地通道、优选出口与 AI 可用性…")
            self.dirty = True
            threading.Thread(target=self._do_toggle, args=(target_on,), daemon=True).start()
            return
        if action == "retest":
            self._start_checkup(force=True)
            return
        if action == "open_settings":
            # Used by both the About shortcut and the callout on Settings.
            self.open_settings(first_run=False)
            return
        if action == "open_github_public":
            try:
                webbrowser.open(PUBLIC_URL)
            except Exception:
                pass
            return
        if action == "toggle_close_action":
            self._toggle_setting("close_action")
            return
        if action == "settings_mode":
            self._toggle_setting("route_mode")
            return


def run_gui(cfg: dict, first_run: bool = False) -> int:
    try:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass
        if not legacy._acquire_mutex():
            legacy._focus_existing()
            return 0
        root = tk.Tk()
        app = V2App(root, cfg)
        if first_run:
            root.after(500, lambda: app.open_settings(first_run=True))
        root.mainloop()
        return 0
    except Exception as exc:
        try:
            core._append_log(core.log_dir() / "app.log", "gui fatal: %r" % (exc,))
        except Exception:
            pass
        try:
            ctypes.windll.user32.MessageBoxW(0, "启动失败：%r" % (exc,), core.APP_NAME, 0x10)
        except Exception:
            pass
        return 1
