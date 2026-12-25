# -*- coding: utf-8 -*-
"""AI 串联开关 — shared Tkinter runtime, tray, and Pillow drawing primitives.

The shipped window is V2App (ailink_v2.py) rendered by ailink_workbench.py.
This module only keeps the common lifecycle/network-proxy behavior plus the
small drawing/font helpers reused by the workbench; it contains no renderer.
"""
from __future__ import annotations

import ctypes
import os
import threading
import time
from pathlib import Path

import tkinter as tk
from PIL import Image, ImageDraw, ImageFont, ImageOps

import ailink_core as core

W, H = 1180, 760
SS = 2


def S(v) -> int:
    return int(round(v * SS))


# ---------------------------------------------------------------------------
# Fonts (Microsoft YaHei UI)
# ---------------------------------------------------------------------------
_FONT_CACHE: dict = {}


def _font_path(bold: bool = False, light: bool = False) -> str:
    fdir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    cands = []
    if bold:
        cands += ["msyhbd.ttc", "msyhbd.ttf", "simhei.ttf"]
    elif light:
        cands += ["msyhl.ttc", "msyh.ttc", "simhei.ttf"]
    else:
        cands += ["msyh.ttc", "msyh.ttf", "simhei.ttf"]
    for c in cands:
        p = fdir / c
        if p.exists():
            return str(p)
    return ""


def F(size: int, bold: bool = False, light: bool = False):
    key = (size, bold, light)
    if key not in _FONT_CACHE:
        path = _font_path(bold, light)
        px = S(size)
        if path:
            try:
                _FONT_CACHE[key] = ImageFont.truetype(path, px)
            except Exception:
                _FONT_CACHE[key] = ImageFont.load_default()
        else:
            _FONT_CACHE[key] = ImageFont.load_default()
    return _FONT_CACHE[key]


# ---------------------------------------------------------------------------
# Drawing helpers
# ---------------------------------------------------------------------------
def _grad(w: int, h: int, c1, c2) -> Image.Image:
    mask = Image.linear_gradient("L").resize((w, h))
    return ImageOps.colorize(mask, c1, c2).convert("RGBA")


def _grad_roundrect(img: Image.Image, x: int, y: int, w: int, h: int, r: int, c1, c2) -> None:
    grad = _grad(w, h, c1, c2)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=255)
    grad.putalpha(mask)
    img.alpha_composite(grad, (x, y))


def _grad_ellipse(img: Image.Image, cx: int, cy: int, radius: int, c1, c2) -> None:
    size = radius * 2
    grad = _grad(size, size, c1, c2)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, size - 1, size - 1], fill=255)
    grad.putalpha(mask)
    img.alpha_composite(grad, (cx - radius, cy - radius))


def _rr(d: ImageDraw.ImageDraw, x, y, w, h, r, **kw):
    d.rounded_rectangle([S(x), S(y), S(x + w) - 1, S(y + h) - 1], radius=S(r), **kw)


def _text(d: ImageDraw.ImageDraw, x, y, txt, font, fill, anchor="la"):
    d.text((S(x), S(y)), txt, font=font, fill=fill, anchor=anchor)


def _textlen(d: ImageDraw.ImageDraw, txt, font) -> float:
    return d.textlength(txt, font=font) / SS


def _draw_brand_icon(d: ImageDraw.ImageDraw, cx: float, cy: float, color=(255, 255, 255)):
    # Two opposite arrows ("switch").
    lw = S(5)
    # top shaft (points right)
    d.rounded_rectangle([S(cx - 12), S(cy - 9), S(cx + 5), S(cy - 3)], radius=S(3), fill=color)
    d.polygon([(S(cx + 3), S(cy - 14)), (S(cx + 3), S(cy + 2)), (S(cx + 14), S(cy - 6))], fill=color)
    # bottom shaft (points left)
    d.rounded_rectangle([S(cx - 5), S(cy + 3), S(cx + 12), S(cy + 9)], radius=S(3), fill=color)
    d.polygon([(S(cx - 3), S(cy - 2)), (S(cx - 3), S(cy + 14)), (S(cx - 14), S(cy + 6))], fill=color)


def _draw_gear(d: ImageDraw.ImageDraw, cx: float, cy: float, color, bg, r: float = 7.0):
    import math as _m
    for i in range(8):
        ang = _m.radians(i * 45)
        x1, y1 = cx + _m.cos(ang) * (r - 1), cy + _m.sin(ang) * (r - 1)
        x2, y2 = cx + _m.cos(ang) * (r + 4.5), cy + _m.sin(ang) * (r + 4.5)
        d.line([S(x1), S(y1), S(x2), S(y2)], fill=color, width=S(4.2))
    d.ellipse([S(cx - r - 1.5), S(cy - r - 1.5), S(cx + r + 1.5), S(cy + r + 1.5)], fill=color)
    d.ellipse([S(cx - r + 3.4), S(cy - r + 3.4), S(cx + r - 3.4), S(cy + r - 3.4)], fill=bg)


def _fit_text(d: ImageDraw.ImageDraw, text: str, font, max_w: float) -> str:
    text = " ".join(str(text or "").split())
    if _textlen(d, text, font) <= max_w:
        return text
    ell = "…"
    while text and _textlen(d, text + ell, font) > max_w:
        text = text[:-1]
    return text.rstrip() + ell




# ---------------------------------------------------------------------------
# Frame renderer
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# GUI application
# ---------------------------------------------------------------------------
_GUI_MUTEX = None


def apply_light_titlebar(window) -> None:
    """Ask DWM for a white/lavender caption to match the light lavender theme."""
    try:
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id()) or window.winfo_id()
        dwm = ctypes.windll.dwmapi
        val = ctypes.c_int(0)
        dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val), ctypes.sizeof(val))
        caption = ctypes.c_int(246 | (242 << 8) | (255 << 16))   # #F6F2FF
        dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))
        textcol = ctypes.c_int(45 | (36 << 8) | (82 << 16))      # #2D2452
        dwm.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(textcol), ctypes.sizeof(textcol))
    except Exception:
        pass


class App:
    def __init__(self, root: tk.Tk, cfg: dict):
        self.root = root
        self.cfg = cfg
        self.stop = threading.Event()
        self.lock = threading.Lock()
        self.busy = False
        self.hover = False
        self.enabled = core.read_proxy_state(cfg)["ours"]
        self.gateway_state = ("checking", "检测中…", "正在检测本地代理通道")
        self.gateway_ms = None
        self.route_state = (("checking", "检测中…", "正在启动本地分流服务") if self.enabled
                            else ("checking", "检测中…", "正在检测优选出口与 AI 可用性"))
        self.last_ts = None
        self.dirty = True
        self._shown_time = None
        self._photo = None
        self.ready_event = threading.Event()
        self.relay_failed = False
        self.notice = None
        self._notice_seq = 0
        self.settings_hover = False
        self._settings_dialog = None
        self._tray_icon = None
        self._tray_thread = None
        self._tray_hint_shown = False
        self._closing = False

        root.title(core.APP_NAME)
        root.configure(bg="#F4F0FF")
        root.resizable(False, False)
        self._center()
        self._set_icon()

        self.canvas = tk.Canvas(root, width=W, height=H, highlightthickness=0, bd=0, bg="#F4F0FF")
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Leave>", self._on_leave)
        root.protocol("WM_DELETE_WINDOW", self._on_close)
        root.bind("<Escape>", lambda _e: self._dismiss_notice())

        root.update_idletasks()
        self._dark_titlebar()
        self.render()

        threading.Thread(target=self._bootstrap, daemon=True).start()
        threading.Thread(target=self._gateway_loop, daemon=True).start()
        threading.Thread(target=self._route_loop, daemon=True).start()
        threading.Thread(target=self._registry_loop, daemon=True).start()
        root.after(60, self._tick)

    # ---- window chrome -------------------------------------------------
    def _center(self):
        SW = self.root.winfo_screenwidth()
        SH = self.root.winfo_screenheight()
        x = max(0, (SW - W) // 2)
        y = max(0, (SH - H) // 2 - 20)
        self.root.geometry("%dx%d+%d+%d" % (W, H, x, y))

    def _set_icon(self):
        for cand in (core.bundle_dir() / "assets" / "app.ico", core.data_dir() / "assets" / "app.ico"):
            if cand.exists():
                try:
                    self.root.iconbitmap(default=str(cand))
                    return
                except Exception:
                    pass

    def _dark_titlebar(self):
        # Kept under the historical method name; v1.5 uses a soft light caption.
        apply_light_titlebar(self.root)

    # ---- rendering ------------------------------------------------------


    # ---- background probes ---------------------------------------------
    def _set_state(self, **changes):
        with self.lock:
            for k, v in changes.items():
                setattr(self, k, v)
        self.dirty = True

    def _bootstrap(self):
        try:
            # 按需模式：只有系统代理本来就处于“本程序已开启”的状态时才恢复后台服务。
            # 关闭状态下打开面板不会拉起任何后台进程；服务只在用户点击开启时启动。
            if self.enabled:
                ok = core.ensure_relay(self.cfg)
                if not ok:
                    self.relay_failed = True
                    self._set_state(last_ts=time.time())
        except Exception as exc:
            self.relay_failed = True
            core._append_log(core.log_dir() / "app.log", "bootstrap error: %r" % (exc,))
        finally:
            self.ready_event.set()

    def _gateway_loop(self):
        while not self.stop.is_set():
            routing = self.cfg.get("routing") or {}
            gw_port = int((self.cfg.get("gateway") or {}).get("mixed_port", 0) or 0)
            gateway_needed = gw_port > 0 and (
                routing.get("default_exit") == "gateway" or routing.get("ai_exit") == "gateway")
            latency_ms = None
            if not gateway_needed:
                res = ("idle", "未使用", "当前未使用本地代理通道 · 直连模式")
            else:
                try:
                    t0 = time.monotonic()
                    res = core.probe_gateway(self.cfg)
                    if res[0] == "ok":
                        latency_ms = max(1, int(round((time.monotonic() - t0) * 1000)))
                except Exception:
                    res = ("fail", "未连接", "本地代理通道检测异常，请重试")
            with self.lock:
                self.gateway_state = res
                self.gateway_ms = latency_ms
                self.last_ts = time.time()
            self.dirty = True
            self.stop.wait(2.0)

    def _route_loop(self):
        self.ready_event.wait()
        while not self.stop.is_set():
            with self.lock:
                enabled = self.enabled
                busy = self.busy
                gw_code = self.gateway_state[0]
            if busy:
                self.stop.wait(0.3)
                continue
            if not enabled:
                # 关闭状态也自动检测 AI 出口的可用性（IP 特征 / AI 可用性），
                # 但不为检测而启动 relay 或改系统代理。
                routing = self.cfg.get("routing") or {}
                gateway_needed = routing.get("default_exit") == "gateway" or routing.get("ai_exit") == "gateway"
                if gateway_needed and gw_code == "checking":
                    res = ("checking", "检测中…", "正在检测本地代理通道")
                elif gateway_needed and gw_code == "down":
                    res = ("bad", "未连通", "本地代理通道未连接，无法完成 AI 出口检测")
                elif gateway_needed and gw_code != "ok":
                    res = ("bad", "未连通", "本地代理通道不可用，无法完成 AI 出口检测")
                else:
                    try:
                        rep = core.detect_exit(self.cfg)
                        res = core.evaluate_exit_state(self.cfg, rep)
                        if res[0] == "ok":
                            res = (res[0], "可用", res[2])
                    except Exception:
                        res = ("bad", "未连通", "优选出口检测异常，请稍后重试")
                with self.lock:
                    changed = (not self.enabled) and (not self.busy) and (self.route_state != res)
                    if changed:
                        self.route_state = res
                        self.last_ts = time.time()
                if changed:
                    self.dirty = True
                self.stop.wait(1.2 if res[0] == "checking" else 2.4)
                continue
            if self.relay_failed:
                res = ("bad", "未连通", "本地分流服务启动失败，请查看 logs\\relay.log")
            else:
                try:
                    res = core.probe_route(self.cfg)
                except Exception:
                    res = ("bad", "未连通", "优选出口检测异常，请稍后重试")
            with self.lock:
                if self.enabled and not self.busy:
                    self.route_state = res
                    self.last_ts = time.time()
                    self.dirty = True
            self.stop.wait(1.6)

    def _registry_loop(self):
        while not self.stop.wait(0.45):
            try:
                ours = core.read_proxy_state(self.cfg)["ours"]
            except Exception:
                continue
            with self.lock:
                old = self.enabled
                busy = self.busy
            if ours != old and not busy:
                if ours:
                    self._set_state(enabled=True, route_state=("checking", "检测中…", "正在验证本地分流与优选出口"))
                else:
                    self._set_state(enabled=False, route_state=("checking", "检测中…", "正在重新检测优选出口可用性"))
                self.dirty = True

    # ---- interaction ----------------------------------------------------


    def _dismiss_notice(self):
        with self.lock:
            if self.notice is None:
                return
            self._notice_seq += 1
            self.notice = None
        self.dirty = True

    def _show_notice(self, title: str, detail: str, tone: str = "error", duration: float = 9.0):
        """Show an embedded in-app notification (never a native Windows message box)."""
        with self.lock:
            self._notice_seq += 1
            seq = self._notice_seq
            self.notice = {"title": title, "detail": detail, "tone": tone}
        self.dirty = True
        try:
            self.root.after(int(duration * 1000), lambda s=seq: self._expire_notice(s))
        except Exception:
            pass

    def _expire_notice(self, seq: int):
        with self.lock:
            if self._notice_seq == seq:
                self.notice = None
        self.dirty = True

    @staticmethod
    def _describe_error(target_on: bool, err: str):
        """Map an operation error to (title, detail, tone) for the embedded notice."""
        msg = " ".join((err or "切换失败，请查看日志。").split())
        if "本地代理通道未就绪" in msg:
            rest = msg.replace("前置本地代理通道未就绪：", "").replace("本地代理通道未就绪：", "")
            if "未检测到" in msg:
                return "本地代理通道未连接", rest, "error"
            return "本地代理节点不可用", rest, "error"
        if "可用性检测未通过" in msg:
            return "优选出口服务不可用", msg, "error"
        if "IP 异常" in msg:
            return "优选出口 IP 异常", msg, "error"
        if "可用性无法确认" in msg or "可用性待确认" in msg:
            return "优选出口待验证", msg, "error"
        if "带有标记" in msg:
            return "优选出口有标记", msg, "error"
        if "连接失败" in msg:
            return "优选出口检测失败", msg, "error"
        return ("无法开启分流" if target_on else "无法关闭分流"), msg, "error"

    # ---- settings wizard + tray ----------------------------------------

    def _apply_new_config(self, new_cfg: dict):
        """Called from the settings dialog. Raises on validation/save errors."""
        if self.busy:
            raise ValueError("正在切换分流，请稍候片刻再保存设置。")
        old_cfg = self.cfg
        normalized = core.normalize_config(new_cfg)
        old_net = {k: v for k, v in old_cfg.items() if k not in ("ui", "update")}
        new_net = {k: v for k, v in normalized.items() if k not in ("ui", "update")}
        network_changed = old_net != new_net
        was_enabled = self.enabled or core.read_proxy_state(old_cfg)["ours"]
        if was_enabled and network_changed:
            # Seamless reconfigure: briefly disable proxy + stop old relay, then reconnect with new cfg.
            if not core.set_proxy_enabled(old_cfg, False):
                raise RuntimeError("无法暂时关闭原系统代理")
            if not core.stop_relay(old_cfg):
                raise RuntimeError("无法停止旧的本地分流服务")
            core.save_config(normalized)
            with self.lock:
                self.cfg = normalized
                self.busy = True
                self.enabled = core.read_proxy_state(normalized)["ours"]
                self.gateway_state = ("checking", "检测中…", "正在按新设置检测本地代理通道")
                self.route_state = ("checking", "检测中…", "正在按新设置重新连接分流…")
                self._notice_seq += 1
                self.notice = None
                self.last_ts = time.time()
            self.dirty = True
            threading.Thread(target=self._reapply_config, args=(normalized,), daemon=True).start()
            return
        core.save_config(normalized)
        with self.lock:
            self.cfg = normalized
            self.last_ts = time.time()
            if network_changed:
                self.gateway_state = ("checking", "检测中…", "正在检测本地代理通道")
                self.route_state = ("checking", "检测中…", "正在按新设置检测优选出口与 AI 可用性")
        self.dirty = True
        self._show_notice("设置已保存", "新的设置已生效。", tone="ok", duration=6)

    def _reapply_config(self, cfg: dict):
        ok = False
        err = ""
        started = False
        try:
            ok, err = core.full_precheck(cfg)
            if ok:
                ok = core.ensure_relay(cfg)
                if not ok:
                    err = "本地分流服务启动失败，请查看 logs\\relay.log"
            started = ok
            if ok:
                try:
                    rep = core.detect_exit(cfg)
                    ok, why = core.verify_relay_routes(cfg, rep, force=True)
                    if not ok:
                        err = "分流路由校验失败：%s" % why
                except Exception as exc:
                    ok = False
                    err = "分流路由校验异常：%s" % type(exc).__name__
            if ok:
                ok = core.set_proxy_enabled(cfg, True)
                if not ok:
                    err = "写入系统代理设置失败"
            if not ok and started:
                core.stop_relay(cfg)
        except Exception as exc:
            ok = False
            err = "切换失败：%s" % type(exc).__name__
        self.root.after(0, self._finish_reconfig, ok, err)

    def _finish_reconfig(self, ok: bool, err: str):
        actual = core.read_proxy_state(self.cfg)["ours"]
        with self.lock:
            self.busy = False
            self.enabled = actual
            if actual:
                self.route_state = ("checking", "检测中…", "正在验证本地分流与优选出口")
            else:
                self.route_state = ("checking", "检测中…", "正在重新检测优选出口可用性")
            self.last_ts = time.time()
        self.dirty = True
        if ok and actual:
            self._show_notice("设置已保存并生效", "已按新设置重新连接，分流保持开启。", tone="ok", duration=6)
        else:
            title, detail, _tone = self._describe_error(True, err or "写入系统代理设置失败")
            self._show_notice("设置已保存 · 重新连接失败", "%s：%s" % (title, detail), tone="error", duration=12)

    # ---- system tray ---------------------------------------------------
    def _tray_icon_image(self):
        for cand in (core.bundle_dir() / "assets" / "app_icon.png", core.data_dir() / "assets" / "app_icon.png"):
            try:
                if cand.exists():
                    return Image.open(cand).convert("RGBA").copy()
            except Exception:
                pass
        return Image.new("RGBA", (64, 64), (124, 92, 246, 255))

    def _ensure_tray(self) -> bool:
        if self._tray_icon is not None:
            return True
        try:
            import pystray
            image = self._tray_icon_image()

            def do_show(icon, item):
                try:
                    self.root.after(0, self._restore_from_tray)
                except Exception:
                    pass

            def do_quit(icon, item):
                try:
                    self.root.after(0, self._tray_quit)
                except Exception:
                    pass

            menu = pystray.Menu(
                pystray.MenuItem("显示主界面", do_show, default=True),
                pystray.MenuItem("退出并断开", do_quit),
            )
            icon = pystray.Icon("AILinkSwitch", image, core.APP_NAME, menu)
            icon.run_detached()
            self._tray_icon = icon
            return True
        except Exception as exc:
            core._append_log(core.log_dir() / "app.log", "tray init failed: %r" % (exc,))
            return False

    def _stop_tray(self):
        icon = self._tray_icon
        self._tray_icon = None
        if icon is not None:
            try:
                icon.stop()
            except Exception:
                pass

    def _update_tray_title(self):
        icon = self._tray_icon
        if icon is not None:
            try:
                icon.title = core.APP_NAME + (" · 分流已开启" if self.enabled else " · 分流未开启")
            except Exception:
                pass

    def _hide_to_tray(self):
        if self._closing or self.busy:
            return
        if not self._ensure_tray():
            self._show_notice("无法最小化到托盘", "当前系统不支持托盘图标；可在设置中把关闭行为改为「直接断开并退出」。", tone="error", duration=10)
            return
        try:
            self.root.withdraw()
        except Exception:
            return
        if not self._tray_hint_shown:
            self._tray_hint_shown = True
            try:
                self._tray_icon.notify("已最小化到托盘，分流状态保持不变。右键托盘图标可显示窗口或退出。", core.APP_NAME)
            except Exception:
                pass

    def _restore_from_tray(self):
        try:
            self.root.deiconify()
            self.root.state("normal")
            self.root.lift()
            try:
                self.root.attributes("-topmost", True)
                self.root.after(120, lambda: self.root.attributes("-topmost", False))
            except Exception:
                pass
            self.root.focus_force()
        except Exception:
            pass

    def _tray_quit(self):
        if self.busy:
            self._restore_from_tray()
            self._show_notice("正在切换分流", "请稍候片刻，本次切换完成后再退出。", tone="error", duration=4)
            return
        self._disconnect_and_exit()

    def _disconnect_and_exit(self):
        if self._closing:
            return
        self._closing = True
        self.stop.set()
        try:
            if core.read_proxy_state(self.cfg)["ours"]:
                core.set_proxy_enabled(self.cfg, False)
        except Exception as exc:
            core._append_log(core.log_dir() / "app.log", "exit: disable proxy failed: %r" % (exc,))
        try:
            core.stop_relay(self.cfg)
        except Exception as exc:
            core._append_log(core.log_dir() / "app.log", "exit: stop relay failed: %r" % (exc,))
        self._stop_tray()
        try:
            self.root.destroy()
        except Exception:
            pass


    def _do_toggle(self, target_on: bool):
        ok = False
        err = ""
        try:
            if target_on:
                # 前置检测：本地代理通道 / 出口可用性 / IP 特征 / AI 可用性任一不通过都拒绝开启，
                # 此时不写注册表、不启动 relay。
                ok, err = core.full_precheck(self.cfg)
                if ok:
                    ok = core.ensure_relay(self.cfg)
                    if not ok:
                        err = "本地分流服务启动失败，请查看 logs\\relay.log"
                started = ok
                if ok:
                    # 真正走一遍本地分流再改系统代理，避免“检测通过但本地转发不通”。
                    try:
                        rep = core.detect_exit(self.cfg)
                        ok, why = core.verify_relay_routes(self.cfg, rep, force=True)
                        if not ok:
                            err = "分流路由校验失败：%s" % why
                    except Exception as exc:
                        ok = False
                        err = "分流路由校验异常：%s" % type(exc).__name__
                if ok:
                    ok = core.set_proxy_enabled(self.cfg, True)
                    if not ok:
                        err = "写入系统代理设置失败"
                if not ok and started:
                    core.stop_relay(self.cfg)
            else:
                ok = core.set_proxy_enabled(self.cfg, False)
                if not ok:
                    err = "写入系统代理设置失败"
                elif not core.stop_relay(self.cfg):
                    # 代理已经关闭，功能上已停用；后台进程未能确认退出只记日志，不误报开启失败。
                    core._append_log(core.log_dir() / "app.log",
                                     "relay stop not confirmed after switch off")
        except Exception as exc:
            ok = False
            err = "切换失败：%s" % type(exc).__name__
        self.root.after(0, self._finish_toggle, target_on, ok, err)

    def _finish_toggle(self, target_on: bool, ok: bool, err: str):
        actual = core.read_proxy_state(self.cfg)["ours"]
        with self.lock:
            self.busy = False
            self.enabled = actual
            if target_on and ok and actual:
                self.route_state = ("checking", "检测中…", "正在验证本地分流与优选出口")
            elif not target_on and ok and not actual:
                self.route_state = ("checking", "检测中…", "正在重新检测优选出口可用性")
            elif not ok:
                self.route_state = ("checking", "检测中…", "正在重新检测当前可用性…")
            self.last_ts = time.time()
        self.dirty = True
        if not ok:
            title, detail, tone = self._describe_error(target_on, err)
            self._show_notice(title, detail, tone)

    def _on_close(self):
        if self._closing:
            return
        action = str((self.cfg.get("ui") or {}).get("close_action", "tray"))
        if action == "disconnect_exit":
            if self.busy:
                self._show_notice("正在切换分流", "请稍候片刻，本次切换完成后再关闭。", tone="error", duration=4)
                return
            self._disconnect_and_exit()
        else:
            self._hide_to_tray()


def _acquire_mutex():
    global _GUI_MUTEX
    try:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
        k32.CreateMutexW.restype = ctypes.c_void_p
        h = k32.CreateMutexW(None, False, "Local\\AILinkSwitchGUI_v1")
        err = ctypes.get_last_error()
        _GUI_MUTEX = h
        return err != 183  # ERROR_ALREADY_EXISTS
    except Exception:
        return True


def _focus_existing():
    try:
        u32 = ctypes.windll.user32
        hwnd = u32.FindWindowW(None, core.APP_NAME)
        if hwnd:
            u32.ShowWindowAsync(hwnd, 9)
            u32.SetForegroundWindow(hwnd)
    except Exception:
        pass
