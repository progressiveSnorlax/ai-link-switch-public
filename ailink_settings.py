# -*- coding: utf-8 -*-
"""Friendly in-app setup wizard for AI Link Switch.

Everything a non-technical user needs can be filled and tested here — no need
to edit config.json by hand.  The wizard only collects settings; applying them
(including restarting an active relay) is delegated to the main window.
"""
from __future__ import annotations

import copy
import re
import threading
import tkinter as tk

import ailink_core as core

# Palette — light lavender theme matching the v1.5 main panel.
BG = "#F4F0FF"
PANEL = "#FFFFFF"
PANEL_HI = "#EFE8FF"
BORDER = "#E4DBF7"
INPUT_BG = "#FAF8FF"
TEXT = "#2D2452"
SUB = "#5F557F"
MUTED = "#8B82A4"
ACCENT = "#6D58F0"
ACCENT_HV = "#5945DE"
GREEN = "#0B9871"
RED = "#D14D6A"
AMBER = "#B07812"
FONT = "Microsoft YaHei UI"

MODES = [
    ("upstream", "使用我自己的专用出口",
     "适合已经有静态住宅 IP、ISP、移动网络等代理的用户：填写服务商给的地址、端口、用户名和密码。"),
    ("gateway", "使用我现有的本地代理",
     "适合已经开着本地代理软件的用户：只要填它的“混合端口”，程序支持 HTTP / SOCKS 混合端口。"),
    ("direct", "本机直接连接（不需要代理）",
     "当前网络本身就能打开 AI 服务时选这个。最省事，不需要填写任何地址和账号。"),
]


def _f(size: int, bold: bool = False):
    return (FONT, size, "bold" if bold else "normal")


def _label(parent, text, *, size=10, bold=False, fg=TEXT, bg=BG, wrap=0, justify="left"):
    return tk.Label(parent, text=text, font=_f(size, bold), fg=fg, bg=bg,
                    wraplength=wrap, justify=justify, anchor="w")


class SettingsDialog(tk.Toplevel):
    def __init__(self, parent, cfg: dict, on_save, *, first_run: bool = False):
        super().__init__(parent)
        self.parent = parent
        self.base_cfg = copy.deepcopy(cfg)
        self.on_save = on_save
        self.first_run = first_run
        self._closed = False
        self._test_seq = 0
        self._status_labels = {}
        self._status_vars = {}
        # The main panel is pixel-rendered with Pillow; Tk is only a host window.
        # Pin Tk font scaling so the native widget wizard fits comfortably on
        # high-DPI Windows displays instead of being blown up and clipped.
        try:
            self.tk.call("tk", "scaling", 1.2)
        except Exception:
            pass

        self.title(core.APP_NAME + " · 设置向导")
        self.configure(bg=BG)
        self.resizable(True, False)
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self.bind("<Escape>", lambda _e: self._cancel())

        cfg = self.base_cfg
        relay = cfg.get("relay") or {}
        gateway = cfg.get("gateway") or {}
        routing = cfg.get("routing") or {}
        detection = cfg.get("detection") or {}
        ui_cfg = cfg.get("ui") or {}
        up_user, _, up_pass = str(relay.get("upstream_auth") or "").partition(":")

        self.v_mode = tk.StringVar(value=str(routing.get("ai_exit") or "upstream"))
        self.v_default = tk.StringVar(value=str(routing.get("default_exit") or "gateway"))
        self.v_up_host = tk.StringVar(value=str(relay.get("upstream_host") or ""))
        self.v_up_port = tk.StringVar(value=str(relay.get("upstream_port") or ""))
        self.v_up_user = tk.StringVar(value=up_user)
        self.v_up_pwd = tk.StringVar(value=up_pass)
        self.v_expected = tk.StringVar(value=str(cfg.get("expected_exit_ip") or ""))
        self.v_gw_host = tk.StringVar(value=str(gateway.get("mixed_host") or "127.0.0.1"))
        self.v_gw_port = tk.StringVar(value=str(gateway.get("mixed_port") or ""))
        self.v_strict = tk.BooleanVar(value=bool(detection.get("block_flagged_exit", False)))
        self.v_extra = tk.BooleanVar(value=bool(routing.get("ai_extra_enabled", False)))
        self.v_close = tk.StringVar(value=str(ui_cfg.get("close_action") or "tray"))

        self.outer = tk.Frame(self, bg=BG)
        self.outer.pack(fill="both", expand=True, padx=26, pady=18)

        # ---------- header ----------
        head = tk.Frame(self.outer, bg=BG)
        head.pack(fill="x", pady=(0, 10))
        badge = tk.Label(head, text="设 置", font=_f(10, True), fg="#5B45D8", bg="#EDE7FF",
                         padx=10, pady=3)
        badge.pack(side="left", anchor="n", pady=(6, 0))
        htxt = tk.Frame(head, bg=BG)
        htxt.pack(side="left", padx=(12, 0))
        _label(htxt, "首次使用 · 设置向导" if first_run else "分流设置向导", size=17, bold=True).pack(anchor="w")
        _label(htxt, "跟着三步走，不用改任何文件，也不用懂网络术语。填好点“保存并应用”。",
               size=9, fg=MUTED).pack(anchor="w", pady=(2, 0))

        # ---------- step 1: mode ----------
        self._step_header("第 1 步　选择 AI 流量的出口", "你的 AI 应用（ChatGPT、Claude、Gemini 等）要走哪条路？")
        modes_box = tk.Frame(self.outer, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        modes_box.pack(fill="x", pady=(4, 8))
        self._mode_rows = {}
        for key, title, desc in MODES:
            row = tk.Frame(modes_box, bg=PANEL, highlightthickness=1, highlightbackground=PANEL)
            row.pack(fill="x", padx=4, pady=2)
            rb = tk.Radiobutton(row, text=title, variable=self.v_mode, value=key,
                                command=self._mode_changed, font=_f(11, True), fg=TEXT, bg=PANEL,
                                activebackground=PANEL, activeforeground=TEXT, selectcolor="#6D58F0",
                                highlightthickness=0, bd=0, anchor="w", cursor="hand2")
            rb.pack(anchor="w", padx=10, pady=(6, 0))
            d = tk.Label(row, text=desc, font=_f(9), fg=MUTED, bg=PANEL, anchor="w",
                         justify="left", wraplength=820)
            d.pack(anchor="w", padx=40, pady=(0, 6))
            for w in (row, d):
                w.bind("<Button-1>", lambda _e, k=key: self._pick_mode(k))
            self._mode_rows[key] = row

        # ---------- mode detail container ----------
        self.detail = tk.Frame(self.outer, bg=BG)
        self.detail.pack(fill="x", pady=(0, 8))
        self.detail.grid_columnconfigure(0, weight=1)
        self._frames = {}
        self._build_upstream_frame()
        self._build_gateway_frame()
        self._build_direct_frame()

        # ---------- step 2: default route ----------
        self._step_header("第 2 步　其他上网流量怎么走", "只分流 AI 相关域名，游戏、视频、国内网站等可以保持你原来的习惯。")
        route_box = tk.Frame(self.outer, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        route_box.pack(fill="x", pady=(4, 8))
        self._default_rbs = {}
        for key, title, desc in [
            ("gateway", "继续走我的本地代理（和平时一样）", "需要第 1 步的本地代理端口可用；普通网站经该通道出去。"),
            ("direct", "直接连接，不走代理", "没有本地代理，或希望其他网站直接从本机联网时选这个。"),
        ]:
            rrow = tk.Frame(route_box, bg=PANEL)
            rrow.pack(fill="x", padx=4, pady=2)
            rb = tk.Radiobutton(rrow, text=title, variable=self.v_default, value=key,
                                command=self._default_changed, font=_f(10, True), fg=TEXT, bg=PANEL,
                                activebackground=PANEL, activeforeground=TEXT, selectcolor="#6D58F0",
                                highlightthickness=0, bd=0, anchor="w", cursor="hand2")
            rb.pack(anchor="w", padx=10, pady=(5, 0))
            tk.Label(rrow, text=desc, font=_f(9), fg=MUTED, bg=PANEL, anchor="w").pack(anchor="w", padx=40, pady=(0, 5))
            rrow.bind("<Button-1>", lambda _e, k=key: self._pick_default(k))
            self._default_rbs[key] = rb

        # ---------- step 3: close-window behaviour ----------
        self._step_header("第 3 步　点窗口右上角关闭按钮时怎么办", "两种方式随时可以回来这里修改。")
        close_box = tk.Frame(self.outer, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        close_box.pack(fill="x", pady=(4, 8))
        self._close_rbs = {}
        for key, title, desc in [
            ("tray", "最小化到右下角托盘，继续在后台运行（推荐）",
             "点 × 后只是收起面板，右下角托盘里能看到图标；正在使用的分流不会中断。双击托盘图标可重新打开。"),
            ("disconnect_exit", "直接断开并退出程序",
             "点 × 就立即关闭分流、断开连接并退出，不在后台留任何东西；下次使用需要重新打开并开启。"),
        ]:
            crow = tk.Frame(close_box, bg=PANEL)
            crow.pack(fill="x", padx=4, pady=2)
            rb = tk.Radiobutton(crow, text=title, variable=self.v_close, value=key,
                                font=_f(10, True), fg=TEXT, bg=PANEL,
                                activebackground=PANEL, activeforeground=TEXT, selectcolor="#6D58F0",
                                highlightthickness=0, bd=0, anchor="w", cursor="hand2")
            rb.pack(anchor="w", padx=10, pady=(5, 0))
            tk.Label(crow, text=desc, font=_f(9), fg=MUTED, bg=PANEL, anchor="w",
                     justify="left", wraplength=820).pack(anchor="w", padx=40, pady=(0, 5))
            crow.bind("<Button-1>", lambda _e, k=key: self.v_close.set(k))
            self._close_rbs[key] = rb

        # ---------- optional advanced ----------
        adv = tk.Frame(self.outer, bg=BG)
        adv.pack(fill="x", pady=(0, 10))
        self._adv_title = tk.Label(adv, text="高级选项（一般不用改）", font=_f(9, True), fg=MUTED, bg=BG, cursor="hand2")
        self._adv_title.pack(anchor="w")
        self._adv_body = tk.Frame(adv, bg=BG)
        self._adv_open = False
        cb1 = tk.Checkbutton(self._adv_body, text="同时让扩展站点也走 AI 出口（社交、视频等更多网站，默认关闭）",
                             variable=self.v_extra, font=_f(9), fg=SUB, bg=BG, activebackground=BG,
                             activeforeground=TEXT, selectcolor="#6D58F0", highlightthickness=0, bd=0,
                             anchor="w", cursor="hand2")
        cb1.pack(anchor="w", pady=(4, 0))
        cb2 = tk.Checkbutton(self._adv_body, text="严格模式：被标记为机房/代理的 IP 也拒绝开启（可能误拦高质量出口，不建议）",
                             variable=self.v_strict, font=_f(9), fg=SUB, bg=BG, activebackground=BG,
                             activeforeground=TEXT, selectcolor="#6D58F0", highlightthickness=0, bd=0,
                             anchor="w", cursor="hand2")
        cb2.pack(anchor="w", pady=(2, 0))
        self._adv_title.bind("<Button-1>", lambda _e: self._toggle_adv())

        # ---------- footer ----------
        self._footer_status = tk.Label(self.outer, text="", font=_f(9, True), bg=BG, fg=RED, anchor="w")
        self._footer_status.pack(fill="x", pady=(2, 6))
        foot = tk.Frame(self.outer, bg=BG)
        foot.pack(fill="x")
        self.btn_save = tk.Button(foot, text="保存并应用", command=self._save,
                                  font=_f(11, True), fg="#FFFFFF", bg=ACCENT, activebackground=ACCENT_HV,
                                  activeforeground="#FFFFFF", relief="flat", bd=0, padx=26, pady=9,
                                  cursor="hand2", highlightthickness=0)
        self.btn_save.pack(side="right")
        tk.Button(foot, text="取消", command=self._cancel, font=_f(10), fg=SUB, bg=PANEL_HI,
                  activebackground="#E3D9FF", activeforeground=TEXT, relief="flat", bd=0,
                  padx=18, pady=9, cursor="hand2", highlightthickness=0).pack(side="right", padx=(0, 10))

        self._apply_mode_border()
        self._mode_changed(first=True)
        self.transient(parent)
        self.update_idletasks()
        w = max(980, self.winfo_reqwidth())
        h = self.winfo_reqheight()
        screen_h = self.winfo_screenheight()
        max_h = max(620, screen_h - 130)
        if h > max_h:
            h = max_h
        px, py = parent.winfo_rootx(), parent.winfo_rooty()
        pw, ph = parent.winfo_width(), parent.winfo_height()
        x = max(0, px + (pw - w) // 2)
        y = max(0, min(py + (ph - h) // 2, self.winfo_screenheight() - h - 60))
        self.geometry("%dx%d+%d+%d" % (w, h, x, y))
        self.update_idletasks()
        try:
            import ailink_ui
            ailink_ui.apply_light_titlebar(self)
        except Exception:
            pass
        self.grab_set()
        self.focus_set()

    # ------------------------------------------------------------------ layout
    def _step_header(self, title, hint):
        _label(self.outer, title, size=11, bold=True, fg="#5B45D8").pack(anchor="w", pady=(6, 0))
        _label(self.outer, hint, size=9, fg=MUTED).pack(anchor="w", pady=(1, 0))

    def _entry(self, parent, var, width=24, show=None):
        e = tk.Entry(parent, textvariable=var, width=width, show=show or "",
                     font=_f(10), fg=TEXT, bg=INPUT_BG, insertbackground=TEXT,
                     relief="flat", bd=0, highlightthickness=1,
                     highlightbackground=BORDER, highlightcolor=ACCENT)
        return e

    def _card(self, key):
        fr = tk.Frame(self.detail, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        fr.grid(row=0, column=0, sticky="ew")
        self._frames[key] = fr
        return fr

    def _build_upstream_frame(self):
        fr = self._card("upstream")
        fr.grid_columnconfigure(0, weight=3)
        fr.grid_columnconfigure(1, weight=2)
        _label(fr, "填写你的专用出口信息", size=10, bold=True, fg="#5B45D8", bg=PANEL).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=20, pady=(12, 0))
        _label(fr, "从服务商后台复制即可：地址、端口、用户名和密码（支持任何标准 HTTP 认证代理，不限 IP 类型）。",
               size=9, fg=MUTED, bg=PANEL).grid(row=1, column=0, columnspan=2, sticky="w", padx=20, pady=(2, 4))

        _label(fr, "代理地址（主机或 IP）", size=9, fg=SUB, bg=PANEL).grid(row=2, column=0, sticky="w", padx=20, pady=(6, 2))
        self._entry(fr, self.v_up_host, 30).grid(row=3, column=0, sticky="ew", padx=(20, 12), ipady=5)
        _label(fr, "端口", size=9, fg=SUB, bg=PANEL).grid(row=2, column=1, sticky="w", padx=(0, 20), pady=(6, 2))
        self._entry(fr, self.v_up_port, 10).grid(row=3, column=1, sticky="w", padx=(0, 20), ipady=5)

        _label(fr, "用户名", size=9, fg=SUB, bg=PANEL).grid(row=4, column=0, sticky="w", padx=20, pady=(6, 2))
        self._entry(fr, self.v_up_user, 30).grid(row=5, column=0, sticky="ew", padx=(20, 12), ipady=5)
        _label(fr, "密码", size=9, fg=SUB, bg=PANEL).grid(row=4, column=1, sticky="w", padx=(0, 20), pady=(6, 2))
        pwd_row = tk.Frame(fr, bg=PANEL)
        pwd_row.grid(row=5, column=1, sticky="w", padx=(0, 20))
        self._pwd_entry = self._entry(pwd_row, self.v_up_pwd, 16, show="●")
        self._pwd_entry.pack(side="left", ipady=5)
        self._btn_pwd = tk.Button(pwd_row, text="显示", command=self._toggle_pwd, font=_f(8), fg=SUB,
                                  bg=PANEL_HI, activebackground="#E3D9FF", activeforeground=TEXT,
                                  relief="flat", bd=0, padx=8, pady=4, cursor="hand2", highlightthickness=0)
        self._btn_pwd.pack(side="left", padx=(6, 0))

        _label(fr, "期望出口 IP（可选）", size=9, fg=SUB, bg=PANEL).grid(row=6, column=0, sticky="w", padx=20, pady=(6, 2))
        self._entry(fr, self.v_expected, 22).grid(row=7, column=0, sticky="w", padx=20, ipady=5)
        _label(fr, "填了就会检查实际出口是否一致；不知道就留空，留空不检查。", size=9, fg=MUTED, bg=PANEL).grid(
            row=7, column=1, sticky="w", padx=(0, 20), pady=(6, 0))

        bar = tk.Frame(fr, bg=PANEL)
        bar.grid(row=8, column=0, columnspan=2, sticky="ew", padx=20, pady=(12, 12))
        self._test_btn(bar, "upstream", "测试这个出口").pack(side="left")
        self._status_label(fr, "upstream").grid(row=9, column=0, columnspan=2, sticky="w", padx=20, pady=(0, 12))

    def _build_gateway_frame(self):
        fr = self._card("gateway")
        fr.grid_columnconfigure(0, weight=1)
        _label(fr, "填写本地代理的混合端口", size=10, bold=True, fg="#5B45D8", bg=PANEL).grid(
            row=0, column=0, sticky="w", padx=20, pady=(12, 0))
        _label(fr, "打开你正在用的代理软件，找到“HTTP / SOCKS 混合端口”（有的叫“混合端口”或“局域网共享端口”）。\n"
                    "不知道是多少？点右侧按钮，程序会自动扫描本机常用端口并测试。",
               size=9, fg=MUTED, bg=PANEL, wrap=820).grid(row=1, column=0, sticky="w", padx=20, pady=(2, 6))
        row = tk.Frame(fr, bg=PANEL)
        row.grid(row=2, column=0, sticky="w", padx=20, pady=(4, 2))
        _label(row, "地址", size=9, fg=SUB, bg=PANEL).pack(side="left")
        self._entry(row, self.v_gw_host, 16).pack(side="left", padx=(6, 18), ipady=5)
        _label(row, "混合端口", size=9, fg=SUB, bg=PANEL).pack(side="left")
        self._entry(row, self.v_gw_port, 8).pack(side="left", padx=(6, 14), ipady=5)
        self._btn_autodetect = tk.Button(row, text="自动检测本机端口", command=self._autodetect,
                                         font=_f(9), fg="#5B45D8", bg=PANEL_HI, activebackground="#E3D9FF",
                                         activeforeground=TEXT, relief="flat", bd=0, padx=12, pady=6,
                                         cursor="hand2", highlightthickness=0)
        self._btn_autodetect.pack(side="left")
        bar = tk.Frame(fr, bg=PANEL)
        bar.grid(row=3, column=0, sticky="ew", padx=20, pady=(10, 10))
        self._test_btn(bar, "gateway", "测试这个通道").pack(side="left")
        self._status_label(fr, "gateway").grid(row=4, column=0, sticky="w", padx=20, pady=(0, 12))

    def _build_direct_frame(self):
        fr = self._card("direct")
        fr.grid_columnconfigure(0, weight=1)
        _label(fr, "不需要填写任何地址或账号", size=10, bold=True, fg="#5B45D8", bg=PANEL).grid(
            row=0, column=0, sticky="w", padx=20, pady=(14, 0))
        _label(fr, "AI 应用会直接使用这台电脑当前的网络。只要你能正常打开你想用的 AI 服务，就可以选这个模式。\n"
                    "不确定行不行？点一下“测试直连”看看。", size=9, fg=MUTED, bg=PANEL, wrap=820).grid(
            row=1, column=0, sticky="w", padx=20, pady=(3, 8))
        bar = tk.Frame(fr, bg=PANEL)
        bar.grid(row=2, column=0, sticky="ew", padx=20, pady=(2, 8))
        self._test_btn(bar, "direct", "测试直连").pack(side="left")
        self._status_label(fr, "direct").grid(row=3, column=0, sticky="w", padx=20, pady=(0, 12))

    def _test_btn(self, parent, mode, text):
        return tk.Button(parent, text=text, command=lambda: self._run_test(mode), font=_f(9, True),
                         fg="#5B45D8", bg="#EDE7FF", activebackground="#DCD1FF", activeforeground="#3D2DA8",
                         relief="flat", bd=0, padx=14, pady=6, cursor="hand2", highlightthickness=0)

    def _status_label(self, parent, mode):
        var = tk.StringVar(value="")
        self._status_vars[mode] = var
        lb = tk.Label(parent, textvariable=var, font=_f(9, True), fg=MUTED, bg=PANEL, wraplength=800, justify="left")
        self._status_labels[mode] = lb
        return lb

    # -------------------------------------------------------------- interaction
    def _toggle_adv(self):
        self._adv_open = not self._adv_open
        if self._adv_open:
            self._adv_body.pack(fill="x")
        else:
            self._adv_body.pack_forget()
        self._adv_title.configure(text=("▾ " if self._adv_open else "▸ ") + "高级选项（一般不用改）")
        self.after_idle(self._fit_height)

    def _fit_height(self):
        if self._closed:
            return
        try:
            self.update_idletasks()
            h = self.winfo_reqheight()
            max_h = max(620, self.winfo_screenheight() - 130)
            h = min(h, max_h)
            self.geometry("%dx%d+%d+%d" % (max(980, self.winfo_width()), h, self.winfo_x(), self.winfo_y()))
        except tk.TclError:
            pass

    def _toggle_pwd(self):
        show = "" if self._pwd_entry.cget("show") else "●"
        self._pwd_entry.configure(show=show)
        self._btn_pwd.configure(text="隐藏" if show == "" else "显示")

    def _pick_mode(self, key):
        self.v_mode.set(key)
        self._mode_changed()

    def _pick_default(self, key):
        self.v_default.set(key)
        self._default_changed()

    def _default_changed(self):
        pass

    def _apply_mode_border(self):
        mode = self.v_mode.get()
        for key, row in self._mode_rows.items():
            row.configure(highlightbackground=(ACCENT if key == mode else PANEL),
                          bg=PANEL_HI if key == mode else PANEL)
            for child in row.winfo_children():
                try:
                    child.configure(bg=PANEL_HI if key == mode else PANEL)
                except tk.TclError:
                    pass

    def _mode_changed(self, first=False):
        mode = self.v_mode.get()
        if mode not in self._frames:
            mode = "upstream"
        for key, fr in self._frames.items():
            if key == mode:
                fr.grid()
            else:
                fr.grid_remove()
        self._apply_mode_border()
        if mode == "direct" and not first:
            self.v_default.set("direct")
        if mode != "direct" and not first and self.v_default.get() == "direct":
            self.v_default.set("gateway")
        self._footer_status.configure(text="")
        if not first and not self._closed:
            self.after_idle(self._fit_height)

    def _set_status(self, mode, text, color):
        var = self._status_vars.get(mode)
        if var is not None and not self._closed:
            var.set(text)
        lb = self._status_labels.get(mode)
        if lb is not None and not self._closed:
            lb.configure(fg=color)

    # ------------------------------------------------------------- collect model
    def _collect_config(self, *, for_test=False):
        cfg = copy.deepcopy(self.base_cfg)
        mode = self.v_mode.get()
        if mode not in ("upstream", "gateway", "direct"):
            raise ValueError("请选择一种 AI 流量出口方式。")
        routing = cfg.setdefault("routing", {})
        routing["ai_exit"] = mode
        routing["ai_extra_enabled"] = bool(self.v_extra.get())
        det = cfg.setdefault("detection", {})
        det["block_flagged_exit"] = bool(self.v_strict.get())
        close_action = self.v_close.get()
        if close_action not in ("tray", "disconnect_exit"):
            close_action = "tray"
        cfg["ui"] = {"close_action": close_action}

        # gateway fields ----------------------------------------------------
        gw_port_raw = self.v_gw_port.get().strip()
        gw_port = 0
        if gw_port_raw:
            if not gw_port_raw.isdigit():
                raise ValueError("“混合端口”只能填数字，例如 7890 或 65532。")
            gw_port = int(gw_port_raw)
            if not (1 <= gw_port <= 65535):
                raise ValueError("“混合端口”范围应为 1–65535。")
        gw_host = self.v_gw_host.get().strip() or "127.0.0.1"
        gw = cfg.setdefault("gateway", {})
        gw["mixed_host"] = gw_host
        gw["mixed_port"] = gw_port
        default_exit = self.v_default.get()
        if default_exit not in ("gateway", "direct"):
            default_exit = "direct"
        routing["default_exit"] = default_exit
        needs_gateway = (mode == "gateway") or (default_exit == "gateway")
        if not for_test and needs_gateway and gw_port <= 0:
            raise ValueError("你选择了走本地代理，请先填写本地代理的“混合端口”，或点“自动检测本机端口”。")

        relay = cfg.setdefault("relay", {})
        if mode == "upstream":
            host = self.v_up_host.get().strip()
            if not host:
                raise ValueError("请填写专用出口的“代理地址（主机或 IP）”。")
            p_raw = self.v_up_port.get().strip()
            if not p_raw.isdigit():
                raise ValueError("专用出口的“端口”只能填数字。")
            p = int(p_raw)
            if not (1 <= p <= 65535):
                raise ValueError("专用出口的“端口”范围应为 1–65535。")
            user = self.v_up_user.get().strip()
            if not user:
                raise ValueError("请填写专用出口的“用户名”。")
            if ":" in user:
                raise ValueError("专用出口用户名不能包含英文冒号。")
            pwd = self.v_up_pwd.get()
            if pwd == "":
                raise ValueError("请填写专用出口的“密码”。")
            relay["upstream_host"] = host
            relay["upstream_port"] = p
            relay["upstream_auth"] = user + ":" + pwd
            expected = self.v_expected.get().strip()
            if expected and not re.match(r"^[0-9a-fA-F:.]+$", expected):
                raise ValueError("“期望出口 IP”格式不正确；不确定就留空。")
            cfg["expected_exit_ip"] = expected
        else:
            # Keep any previously entered upstream credentials in the file so
            # flipping back does not lose them; the active exit ignores them.
            cfg["expected_exit_ip"] = ""
        return core.normalize_config(cfg)

    # ------------------------------------------------------------------- actions
    def _cancel(self):
        if self._closed:
            return
        self._closed = True
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()

    def _save(self):
        try:
            new_cfg = self._collect_config(for_test=False)
            self.on_save(new_cfg)
        except ValueError as exc:
            self._footer_status.configure(text=str(exc), fg=RED)
            return
        except Exception as exc:
            self._footer_status.configure(text="保存失败：%s" % str(exc), fg=RED)
            return
        self._cancel()

    def _run_test(self, mode):
        try:
            cand = self._collect_config(for_test=True)
        except ValueError as exc:
            self._set_status(mode, str(exc), RED)
            return
        self._test_seq += 1
        seq = self._test_seq
        self._set_status(mode, "正在测试，请稍候（通常 3–10 秒）…", AMBER)
        for key, lb in self._status_labels.items():
            if key != mode:
                self._status_vars[key].set("")

        def work():
            ok, msg = False, ""
            try:
                if mode == "gateway":
                    code, badge, detail = core.probe_gateway(cand)
                    ok = (code == "ok")
                    msg = ("通道可用：" + detail) if ok else ("通道不可用：" + detail)
                else:
                    rep = core.detect_exit(cand, force=True)
                    code, badge, detail = core.evaluate_exit_state(cand, rep)
                    ok = (code == "ok")
                    msg = ("可用：" + detail) if ok else ("还不可用：" + detail)
            except Exception as exc:
                ok = False
                msg = "测试没有完成：%s" % str(exc)

            def finish():
                if self._closed or seq != self._test_seq:
                    return
                self._set_status(mode, msg, GREEN if ok else RED)
            try:
                self.after(0, finish)
            except Exception:
                pass
        threading.Thread(target=work, daemon=True).start()

    def _autodetect(self):
        self._btn_autodetect.configure(state="disabled", text="正在检测…")
        self._set_status("gateway", "正在扫描本机常用代理端口，请稍候…", AMBER)
        try:
            base_port = int((self.base_cfg.get("relay") or {}).get("listen_port") or 0)
        except (TypeError, ValueError):
            base_port = 0

        def work():
            host = "127.0.0.1"
            candidates = []
            # current field / configured port first
            try:
                cur = int(self.v_gw_port.get().strip())
                candidates.append(cur)
            except Exception:
                pass
            try:
                import winreg
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, core._INTERNET_SETTINGS) as k:
                    srv = str(winreg.QueryValueEx(k, "ProxyServer")[0])
                for part in srv.split(";"):
                    m = re.search(r":(\d+)\s*$", part.strip())
                    if m:
                        candidates.append(int(m.group(1)))
            except Exception:
                pass
            candidates += [7890, 7897, 7891, 65532, 7892, 7893, 7899, 10809, 10808, 1080, 1087,
                           2080, 2081, 8118, 8888, 8080, 20171, 20170]
            seen = set()
            found = None
            first_open = None
            for p in candidates:
                if p in seen or not (1 <= p <= 65535) or p == base_port:
                    continue
                seen.add(p)
                if not core.port_open(host, p, 0.22):
                    continue
                try:
                    info, _ = core.relay_status({"relay": {"listen_host": host, "listen_port": p}})
                    if info is not None:
                        continue  # that's our own relay, not a local proxy client
                except Exception:
                    pass
                if first_open is None:
                    first_open = p
                tmp = copy.deepcopy(self.base_cfg)
                tmp.setdefault("gateway", {})["mixed_host"] = host
                tmp["gateway"]["mixed_port"] = p
                try:
                    code, _, _ = core.probe_gateway(tmp)
                except Exception:
                    code = "fail"
                if code == "ok":
                    found = p
                    break

            def finish():
                if self._closed:
                    return
                self._btn_autodetect.configure(state="normal", text="自动检测本机端口")
                if found:
                    self.v_gw_host.set(host)
                    self.v_gw_port.set(str(found))
                    self._set_status("gateway", "已找到可用的本地代理端口 %d，并自动填入。可以点“测试这个通道”再确认一次。" % found, GREEN)
                elif first_open:
                    self.v_gw_host.set(host)
                    self.v_gw_port.set(str(first_open))
                    self._set_status("gateway", "发现本机端口 %d 正在监听但测试未通过：请确认代理软件已经连接，或者手动填写它显示的混合端口。" % first_open, AMBER)
                else:
                    self._set_status("gateway", "没有自动找到可用的本地代理。请打开你的代理软件并连接，或手动填写它显示的混合端口（如 7890 / 7897 / 65532）。", RED)
            try:
                self.after(0, finish)
            except Exception:
                pass
        threading.Thread(target=work, daemon=True).start()
