# -*- coding: utf-8 -*-
"""AI 串联开关 v2.1 多页工作台渲染模块（纯 Pillow，无网络/磁盘/线程副作用）。

视觉方向
--------
浅色暮光紫的现代网络仪表盘：浅紫白底、柔和光斑、白色玻璃圆角卡片、紫色渐变
主按钮/选中态、pastel 图标块、胶囊状态标签、充足留白与细腻阴影。仅表达 AI
串联开关自己的本地分流功能，不含任何第三方客户端品牌或商业功能文案。

画布
----
最终输出固定 1526x929（W x H），供主窗口客户区使用。页面在 1180x760 设计坐标
中绘制，放在 1248x760 扩展画幅中央（左右各 34 设计像素同款背景），再等比
LANCZOS 放大（KX=1526/1248≈1.2228, KY=929/760≈1.2224）。字体统一用
ailink_ui.F，与现有窗口 DPI 缩放一致。

页面（NAV_ORDER 顺序 = 侧栏顺序）
--------------------------------
home 首页 / checkup 网络体检 / activity 运行记录 / settings 设置 /
setup 设置向导 / about 帮助与关于。``setup`` 是内嵌在主窗口里的完整设置页，
不新建任何窗口；进入它时侧栏高亮「设置向导」。

公开 API（全部为 1526x929 画布像素坐标，Tk Canvas 的 event.x / event.y 可直接使用）
----------------------------------------------------------------------------------
W, H : int
    1526, 929。
NAV_RECTS : dict[str, tuple[int, int, int, int]]
    侧栏 6 个导航项 (x, y, w, h)，点击命中返回 "nav:<id>"。
POWER_CENTER : tuple[int, int]; POWER_HIT_R : int; POWER_RECT : tuple[int, int, int, int]
    首页「开关卡片」：整块左上品牌/状态卡即分流开关。POWER_RECT 是卡片矩形，
    POWER_CENTER/POWER_HIT_R 为卡片中心与参考半径（保留供 controller 参考，精确
    命中以 POWER_RECT 为准）。点击返回 "power"；其它页面该卡片仅展示状态。
HELP_CENTER / HELP_HIT_R
    首页右上「?」按钮，命中返回 "nav:about"。
NOTICE_RECT / NOTICE_BUTTON_RECT
    底部通知条与「知道了」按钮（存在 notice 时所有页面都会显示），点击按钮返回
    "dismiss_notice"。
BRAND_RECT, HOME_CARD_RECTS, RETEST_RECT, SETTINGS_CLOSE_RECT,
ABOUT_SETTINGS_RECT, ABOUT_GITHUB_RECT
    常用目标矩形（画布坐标）。
render_page(page, state) -> PIL.Image.Image
    返回 (1526, 929) RGB 图像。page 为 None/"" 时读取 state["page"]；未知页面
    回退 home。纯函数；state 可为任意对象，非 dict 视为 {}。
hit_action(page, x, y, state) -> str | None
    命中优先级：通知按钮 -> 侧栏导航 -> 页面目标。返回值：
      "dismiss_notice" | "nav:<id>" | "power" | "retest" | "toggle_close_action" |
      "open_settings" | "open_github_public" | "field:<id>" | "pick_mode:<mode>" |
      "pick_default:<key>" | "pick_close:<key>" | "test_upstream" | "test_gateway" |
      "test_direct" | "save_settings" | "cancel_settings" | None
    busy=True 时首页开关卡片不返回 "power"；checking=True 时 "retest" 返回 None。
action_rects(page, state) -> dict[str, tuple[int, int, int, int]]
    当前页面可点击目标的画布矩形（含存在时的 dismiss_notice；不含侧栏导航）。
setup_field_rects(state) -> dict[str, tuple[int, int, int, int]]
    setup 页当前可见输入框的矩形（画布坐标），供 Tk Entry 对齐。
to_canvas_rect / to_logical
    设计坐标 <-> 画布坐标换算。

state 字段（全部可选、全部容错；缺失/None/错误类型均不会抛异常）
----------------------------------------------------------------
enabled, busy, hover, gateway_state(code,title,detail), route_state(code,title,detail),
last_ts, port, ai_exit_mode("upstream"|"gateway"|"direct"),
routing{ai_exit, default_exit}, rules{ai, direct},
gateway_host, gateway_port, gateway_ms(int|None),
stats{uptime, up_bytes, down_bytes, up_bps, down_bps, conn_total, conn_active,
      by_route{gateway:{conns, up_bytes, down_bytes}, ...},
      by_class{ai:{conns, up_bytes, down_bytes}, direct, default},
      by_route_bps{gateway:{down_bps, up_bps}, ...},
      by_class_bps{ai:{down_bps, up_bps}, ...}},
traffic_history[{"gw_up","gw_down","ai_up","ai_down"}]（oldest->newest，最多取末 60 点）,
report{ip, country_code, country_name, city, region, isp, org, asn, quality,
       quality_label, risk_flags, ai{key:{name,state,ms}}, gateway{ip,loc,colo}, errors},
report_error, checking, notice{tone,title,detail}, close_action("tray"|"disconnect_exit"),
setup_form{upstream_host, upstream_port, upstream_user, upstream_pwd, expected_ip,
           gw_host, gw_port}, setup_active_field, setup_hints{field: message}, theme / ui{theme}。

* 首页左卡「本地代理通道」读取 gateway_state / gateway_ms / gateway_host / gateway_port /
  stats.by_route_bps.gateway / stats.by_route.gateway / traffic_history.gw_*；
  右卡「优选出口」读取 route_state / report / stats.by_class_bps.ai /
  stats.by_class.ai / traffic_history.ai_*。enabled 为 False 时速率、流量与连接数
  一律显示 0，但健康状态、延迟与 report 照常展示。
* hover：controller 传入的悬停目标（"power" / "nav:<id>" / "open_settings" /
  "retest" / "dismiss_notice" / "settings_close" / "save_settings" /
  "cancel_settings" / "pick_mode:<m>" / "pick_default:<k>" / "pick_close:<k>" /
  "test_*" / "field:<id>" / "open_github_public" 等），仅用于轻微高亮。
"""
from __future__ import annotations

import math
import time

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import ailink_core as core
import ailink_ui as B

__all__ = [
    "W", "H", "DESIGN_W", "DESIGN_H", "NAV_RECTS", "POWER_CENTER", "POWER_HIT_R", "POWER_RECT",
    "HELP_CENTER", "HELP_HIT_R", "NOTICE_RECT", "NOTICE_BUTTON_RECT", "BRAND_RECT",
    "HOME_CARD_RECTS", "RETEST_RECT", "SETTINGS_CLOSE_RECT", "SETTINGS_MODE_RECT", "SETTINGS_GUIDE_RECT", "ABOUT_SETTINGS_RECT",
    "ABOUT_GITHUB_RECT", "SETUP_FIELD_IDS", "setup_field_rects", "render_page", "hit_action",
    "action_rects", "to_canvas_rect", "to_logical",
]

# 对外画布（主窗口客户区 / Tk Canvas）与内部设计画幅
W, H = 1526, 929
DESIGN_W, DESIGN_H = 1180, 760
PAD_X = 34.0                      # 设计坐标下左右留白
FRAME_W = DESIGN_W + 2 * PAD_X    # 1248 设计宽，等比放大到 1526
KX = W / FRAME_W                  # 1526 / 1248 ≈ 1.222756
KY = H / DESIGN_H                 # 929 / 760  ≈ 1.222368

S = B.S
F = B.F
_text = B._text
_textlen = B._textlen
_rr = B._rr

# ---------------------------------------------------------------------------
# Geometry (logical 1180x760)
# ---------------------------------------------------------------------------
SIDEBAR_W = 242
CONTENT_X = 270
CONTENT_R = 1150
CONTENT_CX = 710

HELP_CENTER_L = (1127, 58)
HELP_HIT_R_L = 22
HELP_RECT_L = (HELP_CENTER_L[0] - HELP_HIT_R_L, HELP_CENTER_L[1] - HELP_HIT_R_L,
               HELP_HIT_R_L * 2, HELP_HIT_R_L * 2)

BRAND_RECT_L = (20, 20, 202, 142)
# Home: the whole brand/status card is the on/off switch for traffic sharing.
POWER_RECT_L = BRAND_RECT_L
POWER_CENTER_L = (BRAND_RECT_L[0] + BRAND_RECT_L[2] // 2, BRAND_RECT_L[1] + BRAND_RECT_L[3] // 2)
POWER_HIT_R_L = 96

NAV_ORDER = ("home", "checkup", "activity", "settings", "setup", "about")
NAV_LABELS = {
    "home": "首页",
    "checkup": "网络体检",
    "activity": "运行记录",
    "settings": "设置",
    "setup": "设置向导",
    "about": "帮助与关于",
}
NAV_RECTS_L = {nid: (20, 176 + i * 55, 202, 48) for i, nid in enumerate(NAV_ORDER)}

NOTICE_RECT_L = (270, 668, 880, 72)
NOTICE_BUTTON_RECT_L = (270 + 880 - 16 - 96, 668 + (72 - 36) // 2, 96, 36)
FOOTER_Y = 712

RETEST_RECT_L = (1012, 38, 138, 40)
# Settings page: centred column (x 330..1070) and its clickable close-behaviour row.
SETTINGS_COL_X, SETTINGS_COL_W = 330, 760
SETTINGS_MODE_RECT_L = (SETTINGS_COL_X, 320, SETTINGS_COL_W, 62)
SETTINGS_CLOSE_RECT_L = (SETTINGS_COL_X, 506, SETTINGS_COL_W, 62)
SETTINGS_GUIDE_RECT_L = (SETTINGS_COL_X, 598, SETTINGS_COL_W, 66)
ABOUT_SETTINGS_RECT_L = (270, 614, 172, 44)
ABOUT_GITHUB_RECT_L = (452, 614, 172, 44)

# Home console: two equal-height monitoring panels side by side.
HOME_CARD_Y, HOME_CARD_H = 96, 552
HOME_CARD_X1, HOME_CARD_X2, HOME_CARD_W = 270, 719, 431

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
WHITE = (255, 255, 255)
INK = (45, 36, 82)
INK_SOFT = (96, 86, 128)
MUTED = (139, 130, 162)
VIOLET = (116, 94, 242)
CARD_LINE = (237, 232, 251)

TONES = {
    "ok": dict(fg=(12, 143, 103), bg=(223, 247, 237), border=(177, 233, 212),
               tile=(228, 247, 240), icon=(24, 166, 123), dot=(21, 184, 132)),
    "checking": dict(fg=(156, 101, 8), bg=(255, 242, 214), border=(249, 220, 160),
                     tile=(255, 245, 224), icon=(226, 157, 44), dot=(235, 170, 54)),
    "idle": dict(fg=(99, 91, 133), bg=(237, 233, 248), border=(222, 215, 242),
                 tile=(239, 235, 251), icon=(134, 111, 220), dot=(155, 142, 199)),
    "bad": dict(fg=(196, 62, 82), bg=(255, 232, 236), border=(249, 198, 207),
                tile=(255, 234, 238), icon=(224, 86, 104), dot=(226, 84, 103)),
}
CODE_TITLES = {
    "ok": "正常", "checking": "检测中", "idle": "未检测", "down": "不可用",
    "fail": "失败", "failed": "失败", "bad": "异常", "off": "已关闭", "error": "异常",
}
NAV_TILES = {
    "home": ((238, 233, 255), (124, 102, 236)),
    "checkup": ((222, 247, 238), (20, 162, 126)),
    "activity": ((255, 240, 220), (222, 144, 42)),
    "settings": ((250, 231, 244), (146, 108, 226)),
    "setup": ((226, 240, 255), (70, 130, 232)),
    "about": ((228, 240, 252), (84, 126, 210)),
}
AI_NAME_MAP = {
    "gemini": "Gemini", "openai": "ChatGPT", "anthropic": "Claude",
    "perplexity": "Perplexity", "grok": "Grok", "copilot": "Copilot",
    "cursor": "Cursor", "deepseek": "DeepSeek", "mistral": "Mistral",
}
EVENT_COLORS = {
    "info": ((124, 102, 240), (236, 232, 255)),
    "ok": ((22, 170, 128), (222, 247, 237)),
    "warn": ((228, 156, 48), (255, 242, 220)),
    "error": ((224, 86, 104), (255, 233, 237)),
}
NOTICE_STYLES = {
    "error": dict(bg=(255, 244, 246), border=(247, 196, 208), accent=(228, 92, 119),
                  tile=(255, 229, 235), icon=(201, 63, 89), title=(106, 36, 56),
                  detail=(135, 71, 89), btn=(228, 98, 125), shadow=(226, 92, 119, 46), kind="warn"),
    "warn": dict(bg=(255, 249, 238), border=(245, 219, 170), accent=(224, 158, 48),
                 tile=(255, 237, 208), icon=(190, 121, 20), title=(91, 62, 12),
                 detail=(127, 92, 38), btn=(224, 158, 48), shadow=(224, 158, 48, 42), kind="warn"),
    "ok": dict(bg=(240, 252, 247), border=(180, 233, 214), accent=(26, 174, 130),
               tile=(220, 247, 236), icon=(12, 143, 103), title=(16, 82, 64),
               detail=(52, 104, 88), btn=(26, 174, 130), shadow=(26, 174, 130, 40), kind="check"),
}

# ---------------------------------------------------------------------------
# Small value / state helpers (never raise)
# ---------------------------------------------------------------------------


def _dict(v):
    return v if isinstance(v, dict) else {}


def _list(v):
    return v if isinstance(v, (list, tuple)) else []


def _num(v, d=0.0):
    try:
        if v is None or isinstance(v, bool):
            return d
        f = float(v)
        return f if math.isfinite(f) else d
    except Exception:
        return d


def _int(v, d=0):
    try:
        if v is None or isinstance(v, bool):
            return d
        f = float(v)
        return int(f) if math.isfinite(f) else d
    except Exception:
        return d


def _truthy(v):
    """Lenient boolean for config-like values ("false"/"0"/"off" count as False)."""
    if isinstance(v, str):
        return v.strip().lower() not in ("", "0", "false", "no", "off", "none", "null")
    return bool(v)


def _str(v, d=""):
    try:
        return d if v is None else str(v)
    except Exception:
        return d


def _fit(d, text, font, max_w):
    return B._fit_text(d, _str(text), font, max_w)


def _tx(d, x, y, text, font, fill, anchor="lm", max_w=None):
    s = _str(text)
    if max_w is not None:
        s = _fit(d, s, font, max_w)
    _text(d, x, y, s, font, fill, anchor)
    return s


def _darken(col, amt):
    return tuple(max(0, min(255, int(c) - amt)) for c in col[:3])


# ---------------------------------------------------------------------------
# Number / time formatting
# ---------------------------------------------------------------------------


def _fmt_uptime(seconds):
    """Seconds -> ``HH:MM:SS``; None / negative / invalid -> ``--:--:--``."""
    if seconds is None or isinstance(seconds, bool):
        return "--:--:--"
    v = _num(seconds, -1.0)
    if v < 0:
        return "--:--:--"
    sec = int(v)
    return "%02d:%02d:%02d" % (sec // 3600, (sec % 3600) // 60, sec % 60)


def _fmt_bps(v):
    """bytes/s -> human string, e.g. ``0 B/s`` / ``12.4 KB/s`` / ``1.28 MB/s``."""
    bps = max(0.0, _num(v, 0.0))
    if bps < 1024:
        return "%d B/s" % int(round(bps))
    if bps < 1024 ** 2:
        return "%.1f KB/s" % (bps / 1024.0)
    if bps < 1024 ** 3:
        return "%.2f MB/s" % (bps / 1024.0 ** 2)
    return "%.2f GB/s" % (bps / 1024.0 ** 3)


def _fmt_bytes(v):
    """bytes -> human string, e.g. ``0 B`` / ``13.1 MB`` / ``1.28 GB``."""
    n = max(0.0, _num(v, 0.0))
    if n < 1024:
        return "%d B" % int(round(n))
    if n < 1024 ** 2:
        return "%.1f KB" % (n / 1024.0)
    if n < 1024 ** 3:
        return "%.2f MB" % (n / 1024.0 ** 2)
    if n < 1024 ** 4:
        return "%.2f GB" % (n / 1024.0 ** 3)
    return "%.2f TB" % (n / 1024.0 ** 4)


def _fmt_clock(ts):
    """Epoch seconds / numeric string / ``HH:MM:SS`` -> ``HH:MM:SS`` or ``--:--:--``."""
    if ts is None or isinstance(ts, bool):
        return "--:--:--"
    if isinstance(ts, str):
        s = ts.strip()
        if not s:
            return "--:--:--"
        try:
            ts = float(s)
        except Exception:
            if len(s) >= 8 and s[2] == ":" and s[5] == ":":
                return s[:8]
            return "--:--:--"
    try:
        f = float(ts)
        if not math.isfinite(f) or f <= 0:
            return "--:--:--"
        return time.strftime("%H:%M:%S", time.localtime(f))
    except Exception:
        return "--:--:--"


def _mode_labels(ai_exit_mode, route_mode="smart"):
    """(short label, eyebrow, subtitle-when-on) for the current AI exit mode."""
    m = _str(ai_exit_mode, "upstream")
    labels = {
        "upstream": ("优选出口", "优选出口 · 智能分流", "AI 流量已走优选出口，其余流量按规则分流"),
        "gateway": ("本地代理通道", "本地代理通道 · 智能分流", "AI 流量已走本地代理通道，其余流量按规则分流"),
        "direct": ("本机直连", "AI 直连 · 智能分流", "AI 流量本地直连（当前网络可直接访问）"),
    }
    short, eyebrow, subtitle = labels.get(m, labels["upstream"])
    if route_mode == "identity":
        eyebrow = eyebrow.replace("智能分流", "身份保护")
        subtitle = "身份相关与未知外网默认走优选出口，纯媒体绕行与直连保留"
    return short, eyebrow, subtitle


def _tone_key(code):
    code = _str(code, "").strip().lower()
    if code == "ok":
        return "ok"
    if code in ("checking", "busy", "check"):
        return "checking"
    if code in ("down", "fail", "failed", "bad", "error", "off", "blocked"):
        return "bad"
    return "idle"


def _tone(code):
    return TONES[_tone_key(code)]


def _norm_triple(v, default):
    """Normalise a (code, title, detail) trio from tuple/list/dict."""
    code, title, detail = default
    if isinstance(v, (tuple, list)):
        if len(v) >= 1:
            code = _str(v[0], default[0]) or default[0]
        if len(v) >= 2:
            title = _str(v[1], "")
        if len(v) >= 3:
            detail = _str(v[2], "")
        elif len(v) == 2:
            detail = ""
    elif isinstance(v, dict):
        code = _str(v.get("code"), default[0]) or default[0]
        title = _str(v.get("title") if v.get("title") is not None else v.get("label"), "")
        detail = _str(v.get("detail") if v.get("detail") is not None else v.get("message"), "")
    if not title:
        title = CODE_TITLES.get(code.strip().lower(), default[1])
    return (code, title, detail)


def _norm_notice(v):
    if not isinstance(v, dict):
        return None
    title = _str(v.get("title"), "").strip()
    detail = _str(v.get("detail"), "").strip()
    if not title and not detail:
        return None
    tone = _str(v.get("tone"), "error").strip().lower()
    if tone not in NOTICE_STYLES:
        tone = "error"
    return {"tone": tone, "title": title or "提示", "detail": detail}


def _ai_items(rep):
    """report['ai'] -> ordered list of {key,name,state,ms}; tolerant of junk."""
    out = []
    ai = _dict(_dict(rep).get("ai"))
    for key, val in ai.items():
        k = _str(key).strip()
        if isinstance(val, dict):
            state = _str(val.get("state"), "unknown").strip().lower() or "unknown"
            name = _str(val.get("name"), "").strip() or AI_NAME_MAP.get(k.lower(), k)
            ms = _int(val.get("ms"), 0)
        else:
            state = _str(val, "unknown").strip().lower() or "unknown"
            name = AI_NAME_MAP.get(k.lower(), k)
            ms = 0
        out.append({"key": k, "name": name, "state": state, "ms": ms})
    return out


def _ctx(state):
    """Normalise the whole state dict once; used by every renderer and hit tester."""
    st = state if isinstance(state, dict) else {}
    c = {"raw": st}
    hover = st.get("hover")
    c["hover"] = hover if isinstance(hover, str) else None
    c["enabled"] = _truthy(st.get("enabled", False))
    c["busy"] = _truthy(st.get("busy", False))

    routing = _dict(st.get("routing"))
    c["routing"] = routing
    ai_mode = st.get("ai_exit_mode")
    if ai_mode not in ("upstream", "gateway", "direct"):
        r_ai = routing.get("ai_exit")
        ai_mode = r_ai if r_ai in ("upstream", "gateway", "direct") else "upstream"
    c["ai_mode"] = ai_mode
    rm = st.get("route_mode")
    if rm not in ("smart", "identity"):
        rm = routing.get("mode")
    c["route_mode"] = rm if rm in ("smart", "identity") else "smart"
    c["route_label"] = "身份保护" if c["route_mode"] == "identity" else "智能分流"
    r_def = routing.get("default_exit")
    c["routing_default"] = r_def if r_def in ("gateway", "direct") else None

    c["gateway_state"] = _norm_triple(st.get("gateway_state"), ("idle", "未检测", "尚未检测本地代理通道"))
    c["route_state"] = _norm_triple(st.get("route_state"), ("idle", "未检测", "尚未检测优选出口"))
    c["gateway_code"] = _str(c["gateway_state"][0]).strip().lower()
    c["route_code"] = _str(c["route_state"][0]).strip().lower()

    # Other traffic: routing (if given) is authoritative, otherwise fall back to
    # the legacy rule "gateway probe idle => nothing uses the gateway => direct".
    if c["routing_default"] == "gateway":
        other = "本地代理"
    elif c["routing_default"] == "direct":
        other = "本机直连"
    else:
        other = "本机直连" if c["gateway_code"] == "idle" else "本地代理"
    # In identity-protection mode MATCH goes to the premium exit, not to the
    # gateway.  Keep the gateway healthy as a media-bypass hop, but do not
    # describe it as the destination of ordinary/unknown traffic.
    c["other_label"] = "优选出口（默认）" if c["route_mode"] == "identity" else other
    c["gateway_used"] = False if c["route_mode"] == "identity" else (other == "本地代理")
    c["mode_short"], c["eyebrow_on"], c["subtitle_on"] = _mode_labels(ai_mode, c["route_mode"])

    last_ts = _num(st.get("last_ts"), 0.0)
    c["last_ts"] = last_ts if last_ts > 0 else None
    c["port"] = _int(st.get("port"), 0)
    c["gateway_port"] = _int(st.get("gateway_port"), 0)
    gh = st.get("gateway_host")
    c["gateway_host"] = gh.strip() if isinstance(gh, str) and gh.strip() else "127.0.0.1"
    c["gw_port"] = min(65535, c["gateway_port"]) if c["gateway_port"] > 0 else 65532
    ms_raw = st.get("gateway_ms")
    ms_val = _int(ms_raw, -1) if not isinstance(ms_raw, bool) else -1
    c["gateway_ms"] = ms_val if ms_val >= 0 else None

    # realtime chart samples (oldest -> newest, at most 60 points)
    hist = []
    for item in _list(st.get("traffic_history"))[-60:]:
        item = item if isinstance(item, dict) else {}
        hist.append({
            "gw_up": max(0.0, _num(item.get("gw_up"), 0.0)),
            "gw_down": max(0.0, _num(item.get("gw_down"), 0.0)),
            "ai_up": max(0.0, _num(item.get("ai_up"), 0.0)),
            "ai_down": max(0.0, _num(item.get("ai_down"), 0.0)),
        })
    c["history"] = hist
    c["panel"] = _panel_ctx(st, c["enabled"])

    c["rules"] = _dict(st.get("rules"))

    stats_raw = st.get("stats")
    c["has_stats"] = isinstance(stats_raw, dict)
    c["stats"] = stats_raw if isinstance(stats_raw, dict) else {}

    c["events"] = [e for e in _list(st.get("events")) if isinstance(e, dict)]

    report_error = st.get("report_error")
    report_error = _str(report_error, "").strip() if report_error is not None else ""
    c["report_error"] = report_error
    rep = st.get("report")
    # A fresh report_error invalidates any stale report kept by the controller.
    c["report"] = rep if (isinstance(rep, dict) and rep and not report_error) else None

    c["checking"] = _truthy(st.get("checking", False))
    c["notice"] = _norm_notice(st.get("notice"))
    close = st.get("close_action")
    if close not in ("tray", "disconnect_exit"):
        close = "tray"
    c["close_action"] = close
    theme = st.get("theme")
    if not isinstance(theme, str) or not theme.strip():
        theme = _dict(st.get("ui")).get("theme")
    c["theme"] = theme if isinstance(theme, str) and theme.strip() else "light"

    # ---- embedded setup page (form values are plain strings, never raise) ----
    form_raw = _dict(st.get("setup_form"))
    c["setup_form"] = {k: _str(form_raw.get(k, ""), "") for k in SETUP_FIELD_IDS}
    af = st.get("setup_active_field")
    c["setup_field"] = af if isinstance(af, str) and af in SETUP_FIELD_IDS else None
    hints_raw = _dict(st.get("setup_hints"))
    c["setup_hints"] = {}
    for k, v in hints_raw.items():
        if isinstance(k, str) and isinstance(v, (str, int, float)):
            msg = _str(v, "").strip()
            if msg:
                c["setup_hints"][k] = msg
    return c


def _panel_ctx(st, enabled):
    """Realtime numbers for the two home panels; zeroed while sharing is off."""
    stats = _dict(st.get("stats"))
    bps_r = _dict(stats.get("by_route_bps"))
    bps_c = _dict(stats.get("by_class_bps"))
    routes = _dict(st.get("routing"))
    identity = _str(routes.get("mode"), "smart").lower() == "identity"
    gw_bps = _dict(bps_r.get("gateway"))
    if identity:
        # Right card is the whole premium branch: known AI + unknown public +
        # OAuth/CDN.  by_class.ai alone would hide identity-protected sites.
        ai_bps = _dict(bps_r.get("upstream"))
    else:
        ai_bps = _dict(bps_c.get("ai"))
        if not ai_bps:
            ai_bps = _dict(bps_r.get("upstream"))
    by_route = _dict(stats.get("by_route"))
    by_class = _dict(stats.get("by_class"))
    gw = by_route.get("gateway")
    if identity:
        ai = by_route.get("upstream")
    else:
        ai = by_class.get("ai")
        if ai is None:
            ai = by_route.get("ai")
        if ai is None:
            ai = by_route.get("upstream")
    gwd = gw if isinstance(gw, dict) else {}
    aid = ai if isinstance(ai, dict) else {}
    live = bool(enabled)
    return {
        "gw_down_bps": max(0.0, _num(gw_bps.get("down_bps"), 0.0)) if live else 0.0,
        "gw_up_bps": max(0.0, _num(gw_bps.get("up_bps"), 0.0)) if live else 0.0,
        "ai_down_bps": max(0.0, _num(ai_bps.get("down_bps"), 0.0)) if live else 0.0,
        "ai_up_bps": max(0.0, _num(ai_bps.get("up_bps"), 0.0)) if live else 0.0,
        "gw_up_bytes": max(0.0, _num(gwd.get("up_bytes"), 0.0)) if live else 0.0,
        "gw_down_bytes": max(0.0, _num(gwd.get("down_bytes"), 0.0)) if live else 0.0,
        "gw_conns": _conns_of(gw) if live else 0,
        "ai_up_bytes": max(0.0, _num(aid.get("up_bytes"), 0.0)) if live else 0.0,
        "ai_down_bytes": max(0.0, _num(aid.get("down_bytes"), 0.0)) if live else 0.0,
        "ai_conns": _conns_of(ai) if live else 0,
    }


def _stat_ctx(c):
    stats = c["stats"]
    return {
        "uptime": _num(stats.get("uptime"), 0.0),
        "up_bytes": _num(stats.get("up_bytes"), 0.0),
        "down_bytes": _num(stats.get("down_bytes"), 0.0),
        "up_bps": _num(stats.get("up_bps"), 0.0),
        "down_bps": _num(stats.get("down_bps"), 0.0),
        "conn_total": max(0, _int(stats.get("conn_total"), 0)),
        "conn_active": max(0, _int(stats.get("conn_active"), 0)),
    }


def _conns_of(v):
    """Normalise a by_class / by_route entry (int or dict with conns) to a count."""
    if isinstance(v, bool) or v is None:
        return 0
    if isinstance(v, dict):
        for k in ("conns", "connections", "count", "total"):
            if k in v:
                return max(0, _int(v.get(k), 0))
        return 0
    return max(0, _int(v, 0))


def _class_conns(c, key):
    """Connections for a traffic class.

    key: "ai" | "default" | "direct". Prefers stats["by_class"] (controller
    normalised: ai / direct / default), then falls back to stats["by_route"]
    (upstream->ai, direct->direct, gateway/default->default, plus legacy
    ai/direct/gateway keys).
    """
    stats = c["stats"]
    by_class = stats.get("by_class")
    by_route = stats.get("by_route")
    val = None
    if isinstance(by_class, dict):
        val = by_class.get(key)
        if val is None and key == "default":
            val = by_class.get("gateway")
        if val is None and key == "ai":
            val = by_class.get("upstream")
    if val is None and isinstance(by_route, dict):
        if key == "ai":
            val = by_route.get("ai")
            if val is None:
                val = by_route.get("upstream")
        elif key == "direct":
            val = by_route.get("direct")
        else:
            val = by_route.get("default")
            if val is None:
                val = by_route.get("gateway")
    return _conns_of(val)


def _theme_label(theme):
    t = _str(theme, "light").strip().lower()
    if "lavender" in t or "薰衣草" in t:
        return "浅色 · 薰衣草"
    return "浅色 · 暮光紫"


# ---------------------------------------------------------------------------
# Low-level compositing / drawing helpers
# ---------------------------------------------------------------------------


def _blend(img, layer, dx, dy):
    """Alpha-composite an RGBA layer at logical offset (dx, dy) with clipping."""
    x, y = S(dx), S(dy)
    sx, sy = max(0, -x), max(0, -y)
    tx, ty = max(0, x), max(0, y)
    w = min(layer.width - sx, img.width - tx)
    h = min(layer.height - sy, img.height - ty)
    if w <= 0 or h <= 0:
        return
    img.alpha_composite(layer.crop((sx, sy, sx + w, sy + h)), (tx, ty))


def _shadow_rr(img, x, y, w, h, r, color, blur, dy=0.0):
    """Soft rounded-rect shadow composited in a local region (cheap)."""
    pad = float(blur) * 2.6 + 6.0
    lw, lh = int(S(w + 2 * pad)), int(S(h + 2 * pad))
    if lw <= 0 or lh <= 0:
        return
    layer = Image.new("RGBA", (lw, lh), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.rounded_rectangle([S(pad), S(pad + dy), S(pad + w) - 1, S(pad + h + dy) - 1],
                         radius=max(1, S(r)), fill=color)
    layer = layer.filter(ImageFilter.GaussianBlur(S(blur)))
    _blend(img, layer, x - pad, y - pad)


def _soft_ellipse(img, cx, cy, rx, ry, color, blur):
    """Blurred colour ellipse (glow / blob) with clipping at canvas edges."""
    pad = float(max(rx, ry)) + float(blur) * 3.0 + 4.0
    size = max(2, int(S(pad * 2)))
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.ellipse([S(pad) - S(rx), S(pad) - S(ry), S(pad) + S(rx), S(pad) + S(ry)], fill=color)
    layer = layer.filter(ImageFilter.GaussianBlur(S(blur)))
    _blend(img, layer, cx - pad, cy - pad)


def _grad_rr(img, x, y, w, h, r, c1, c2):
    """Vertical gradient rounded rect; returns a fresh ImageDraw for img."""
    B._grad_roundrect(img, S(x), S(y), S(w), S(h), S(r), c1, c2)
    return ImageDraw.Draw(img, "RGBA")


def _grad_circle(img, cx, cy, r, c1, c2):
    """Vertical gradient disc; returns a fresh ImageDraw for img."""
    B._grad_ellipse(img, S(cx), S(cy), max(1, S(r)), c1, c2)
    return ImageDraw.Draw(img, "RGBA")


def _glass(img, x, y, w, h, r, spots):
    """Translucent white highlight blobs clipped to a rounded card."""
    lw, lh = S(w), S(h)
    if lw <= 0 or lh <= 0:
        return
    layer = Image.new("RGBA", (lw, lh), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    for cx, cy, rad, alpha in spots:
        ld.ellipse([S(cx - rad), S(cy - rad), S(cx + rad), S(cy + rad)], fill=(255, 255, 255, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(S(3)))
    mask = Image.new("L", (lw, lh), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, lw - 1, lh - 1], radius=max(1, S(r)), fill=255)
    alpha = ImageChops.multiply(layer.getchannel("A"), mask)
    layer.putalpha(alpha)
    img.alpha_composite(layer, (S(x), S(y)))


def _card(img, x, y, w, h, r=22, fill=(255, 255, 255, 248), outline=CARD_LINE,
          shadow=22, blur=14, dy=6, shadow_color=(116, 100, 180)):
    """White glass card with soft shadow; returns a fresh ImageDraw for img."""
    if shadow:
        _shadow_rr(img, x, y, w, h, r, tuple(shadow_color[:3]) + (int(shadow),), blur, dy)
    d = ImageDraw.Draw(img, "RGBA")
    _rr(d, x, y, w, h, r, fill=fill, outline=outline, width=S(1.2))
    return d


def _gfcard(img, x, y, w, h, r, c1, c2, outline=(255, 255, 255, 220),
            shadow=26, blur=16, dy=7, shadow_color=(124, 102, 224)):
    """Gradient card with shadow; returns a fresh ImageDraw for img."""
    if shadow:
        _shadow_rr(img, x, y, w, h, r, tuple(shadow_color[:3]) + (int(shadow),), blur, dy)
    d = _grad_rr(img, x, y, w, h, r, c1, c2)
    if outline:
        _rr(d, x, y, w, h, r, outline=outline, width=S(1.2))
    return d


# ---- pills / switches / buttons -------------------------------------------

def _pill_at(d, x, cy, text, font, fg, bg, border=None, pad_x=12, h=26, dot=None):
    s = _str(text)
    extra = 14 if dot is not None else 0
    pw = _textlen(d, s, font) + extra + pad_x * 2
    _rr(d, x, cy - h / 2.0, pw, h, h / 2.0, fill=bg, outline=border or bg, width=S(1.2))
    if dot is not None:
        dr = 3.2
        dcx = x + pad_x + dr
        d.ellipse([S(dcx - dr), S(cy - dr), S(dcx + dr), S(cy + dr)], fill=dot)
        _tx(d, dcx + dr + 6, cy - 0.5, s, font, fg, "lm")
    else:
        _tx(d, x + pw / 2.0, cy - 0.5, s, font, fg, "mm")
    return pw


def _right_pill(d, right_x, cy, text, font, fg, bg, border=None, pad_x=12, h=26, dot=None):
    s = _str(text)
    extra = 14 if dot is not None else 0
    pw = _textlen(d, s, font) + extra + pad_x * 2
    return _pill_at(d, right_x - pw, cy, s, font, fg, bg, border, pad_x, h, dot)


def _state_pill_right(d, right_x, cy, triple, pad_x=12, h=26, max_text_w=None, dot=True):
    code, title, _detail = triple
    tone = _tone(code)
    f = F(11.5, bold=True)
    t = _fit(d, title, f, max_text_w) if max_text_w else _str(title)
    return _right_pill(d, right_x, cy, t, f, tone["fg"], tone["bg"], border=tone["border"],
                       pad_x=pad_x, h=h, dot=tone["dot"] if dot else None)


def _switch(d, right_x, cy, on):
    w, h = 46, 26
    x = right_x - w
    if on:
        _rr(d, x, cy - h / 2.0, w, h, h / 2.0, fill=(116, 94, 242))
        _rr(d, x + 3, cy - h / 2.0 + 3, w - 6, h - 6, (h - 6) / 2.0, outline=(146, 126, 250, 255),
            width=S(1.0))
        kx = x + w - 13
    else:
        _rr(d, x, cy - h / 2.0, w, h, h / 2.0, fill=(216, 211, 230))
        kx = x + 13
    d.ellipse([S(kx - 10), S(cy - 10), S(kx + 10), S(cy + 10)], fill=(255, 255, 255))
    d.ellipse([S(kx - 10), S(cy - 10), S(kx + 10), S(cy + 10)], outline=(80, 60, 150, 26), width=S(1.0))


def _arrow(d, x1, y, x2, color, lw=2.0, head=7.0):
    if x2 <= x1:
        return
    hx = max(x1, x2 - head)
    d.line([(S(x1), S(y)), (S(hx), S(y))], fill=color, width=max(1, S(lw)))
    d.polygon([(S(x2), S(y)), (S(x2 - head), S(y - head * 0.6)), (S(x2 - head), S(y + head * 0.6))], fill=color)


def _spinner(d, cx, cy, r, col, track, start=30.0, span=230.0, lw=2.2):
    d.ellipse([S(cx - r), S(cy - r), S(cx + r), S(cy + r)], outline=track, width=S(lw))
    d.arc([S(cx - r), S(cy - r), S(cx + r), S(cy + r)], start=start, end=start + span,
          fill=col, width=S(lw))


def _btn_primary(img, x, y, w, h, label, hovered=False, font_size=14.0, icon=None, max_label_w=None):
    _shadow_rr(img, x, y, w, h, h / 2.0, (112, 92, 236, 96 if hovered else 64), 10, 5)
    c1, c2 = ((150, 130, 255), (98, 76, 242)) if hovered else ((160, 140, 255), (108, 86, 244))
    d = _grad_rr(img, x, y, w, h, h / 2.0, c1, c2)
    _rr(d, x, y, w, h, h / 2.0, outline=(255, 255, 255, 86), width=S(1.2))
    f = F(font_size, bold=True)
    text = label if max_label_w is None else _fit(d, label, f, max_label_w)
    tw = _textlen(d, text, f)
    iw = 17 if icon == "arrow" else 0
    tx = x + (w - tw - iw) / 2.0
    _tx(d, tx, y + h / 2.0 - 0.6, text, f, WHITE, "lm")
    if icon == "arrow":
        _arrow(d, tx + tw + 6, y + h / 2.0, tx + tw + 6 + 11, WHITE, lw=2.0, head=6.5)
    return d


def _btn_ghost(d, x, y, w, h, label, hovered=False, font_size=14.0, icon=None):
    bg = (246, 242, 255, 255) if hovered else (255, 255, 255, 255)
    bd = (190, 174, 248, 255) if hovered else (223, 215, 246, 255)
    _rr(d, x, y, w, h, h / 2.0, fill=bg, outline=bd, width=S(1.3))
    f = F(font_size, bold=True)
    tw = _textlen(d, label, f)
    iw = 18 if icon == "ext" else 0
    tx = x + (w - tw - iw) / 2.0
    _tx(d, tx, y + h / 2.0 - 0.6, label, f, (86, 68, 200), "lm")
    if icon == "ext":
        _ic_ext_link(d, tx + tw + 12, y + h / 2.0, (86, 68, 200))
    return d


def _btn_busy(d, x, y, w, h, label):
    _rr(d, x, y, w, h, h / 2.0, fill=(255, 247, 233), outline=(244, 219, 172), width=S(1.2))
    f = F(13.5, bold=True)
    tw = _textlen(d, label, f)
    total = 14 + 6 + tw
    sx = x + (w - total) / 2.0
    _spinner(d, sx + 7, y + h / 2.0, 6.0, (214, 146, 36), (244, 214, 164), start=30, span=240, lw=2.0)
    _tx(d, sx + 20, y + h / 2.0 - 0.6, label, f, (152, 96, 16), "lm")
    return d


# ---------------------------------------------------------------------------
# Vector icons (all scale with k; cx/cy are the icon centre in logical px)
# ---------------------------------------------------------------------------

def _ln(d, pts, color, w):
    d.line([(S(x), S(y)) for x, y in pts], fill=color, width=max(1, S(w)), joint="curve")


def _ic_home(d, cx, cy, col, k=1.0):
    _ln(d, [(cx - 9.6 * k, cy - 0.4 * k), (cx, cy - 9.6 * k), (cx + 9.6 * k, cy - 0.4 * k)], col, 2.3 * k)
    d.rounded_rectangle([S(cx - 6.4 * k), S(cy - 1.4 * k), S(cx + 6.4 * k), S(cy + 9.4 * k)],
                        radius=S(2.2 * k), outline=col, width=max(1, S(2.3 * k)))
    _rr(d, cx - 1.9 * k, cy + 3.0 * k, 3.8 * k, 6.4 * k, 1.6 * k, fill=col)


def _ic_sliders(d, cx, cy, col, k=1.0):
    """Setup wizard glyph: three horizontal sliders with knobs."""
    for yy, kx in ((-6.0, -3.2), (0.0, 3.4), (6.0, -0.8)):
        _ln(d, [(cx - 8.4 * k, cy + yy * k), (cx + 8.4 * k, cy + yy * k)], col, 1.9 * k)
        d.ellipse([S(cx + (kx - 2.7) * k), S(cy + (yy - 2.7) * k),
                   S(cx + (kx + 2.7) * k), S(cy + (yy + 2.7) * k)], fill=col)
        d.ellipse([S(cx + (kx - 1.1) * k), S(cy + (yy - 1.1) * k),
                   S(cx + (kx + 1.1) * k), S(cy + (yy + 1.1) * k)], fill=WHITE)


def _ic_checkup(d, cx, cy, col, k=1.0):
    r = 9.4 * k
    d.ellipse([S(cx - r), S(cy - r), S(cx + r), S(cy + r)], outline=col, width=max(1, S(2.0 * k)))
    _ln(d, [(cx - 5.8 * k, cy + 0.4 * k), (cx - 2.4 * k, cy + 0.4 * k), (cx - 0.8 * k, cy - 3.8 * k),
            (cx + 1.6 * k, cy + 4.4 * k), (cx + 3.2 * k, cy + 0.4 * k), (cx + 5.8 * k, cy + 0.4 * k)], col, 1.8 * k)


def _ic_activity(d, cx, cy, col, k=1.0):
    for dx, hh in ((-5.4, 8.0), (0.0, 15.4), (5.4, 11.2)):
        _rr(d, cx + (dx - 2.0) * k, cy + (8.2 - hh) * k, 4.0 * k, hh * k, 2.0 * k, fill=col)


def _ic_help(d, cx, cy, col, k=1.0):
    r = 9.2 * k
    d.ellipse([S(cx - r), S(cy - r), S(cx + r), S(cy + r)], outline=col, width=max(1, S(2.0 * k)))
    _text(d, S(cx), S(cy + 0.5 * k), "?", font=F(11.5, bold=True), fill=col, anchor="mm")


def _ic_clock(d, cx, cy, col, k=1.0):
    r = 9.0 * k
    d.ellipse([S(cx - r), S(cy - r), S(cx + r), S(cy + r)], outline=col, width=max(1, S(2.0 * k)))
    _ln(d, [(cx, cy - 5.2 * k), (cx, cy), (cx + 3.8 * k, cy + 2.2 * k)], col, 1.9 * k)


def _ic_sparkle(d, cx, cy, col, k=1.0):
    def star(sx, sy, s):
        pts = [(sx, sy - 10 * s), (sx + 2.7 * s, sy - 2.7 * s), (sx + 10 * s, sy),
               (sx + 2.7 * s, sy + 2.7 * s), (sx, sy + 10 * s), (sx - 2.7 * s, sy + 2.7 * s),
               (sx - 10 * s, sy), (sx - 2.7 * s, sy - 2.7 * s)]
        d.polygon([(S(px), S(py)) for px, py in pts], fill=col)
    star(cx - 1.0 * k, cy - 0.8 * k, 0.86 * k)
    star(cx + 7.4 * k, cy + 6.8 * k, 0.36 * k)


def _ic_globe(d, cx, cy, col, k=1.0):
    r = 9.2 * k
    d.ellipse([S(cx - r), S(cy - r), S(cx + r), S(cy + r)], outline=col, width=max(1, S(2.0 * k)))
    d.ellipse([S(cx - r * 0.46), S(cy - r), S(cx + r * 0.46), S(cy + r)], outline=col, width=max(1, S(1.7 * k)))
    _ln(d, [(cx - r, cy), (cx + r, cy)], col, 1.7 * k)
    _ln(d, [(cx - r * 0.82, cy - r * 0.5), (cx + r * 0.82, cy - r * 0.5)], col, 1.5 * k)
    _ln(d, [(cx - r * 0.82, cy + r * 0.5), (cx + r * 0.82, cy + r * 0.5)], col, 1.5 * k)


def _ic_bolt(d, cx, cy, col, k=1.0):
    pts = [(cx + 3.4 * k, cy - 9.8 * k), (cx - 6.8 * k, cy + 1.4 * k), (cx - 1.0 * k, cy + 1.4 * k),
           (cx - 3.2 * k, cy + 9.8 * k), (cx + 6.8 * k, cy - 2.0 * k), (cx + 1.0 * k, cy - 2.0 * k)]
    d.polygon([(S(px), S(py)) for px, py in pts], fill=col)


def _ic_hash(d, cx, cy, col, k=1.0):
    _ln(d, [(cx - 3.2 * k, cy - 9 * k), (cx - 4.8 * k, cy + 9 * k)], col, 2.0 * k)
    _ln(d, [(cx + 3.2 * k, cy - 9 * k), (cx + 1.6 * k, cy + 9 * k)], col, 2.0 * k)
    _ln(d, [(cx - 8.6 * k, cy - 3.2 * k), (cx + 8.6 * k, cy - 3.2 * k)], col, 2.0 * k)
    _ln(d, [(cx - 8.6 * k, cy + 3.2 * k), (cx + 8.6 * k, cy + 3.2 * k)], col, 2.0 * k)


def _ic_shield(d, cx, cy, col, bg, k=1.0):
    pts = [(cx, cy - 9.8 * k), (cx + 8.2 * k, cy - 6.2 * k), (cx + 8.2 * k, cy + 0.6 * k),
           (cx + 6.0 * k, cy + 5.6 * k), (cx, cy + 9.8 * k), (cx - 6.0 * k, cy + 5.6 * k),
           (cx - 8.2 * k, cy + 0.6 * k), (cx - 8.2 * k, cy - 6.2 * k)]
    d.polygon([(S(px), S(py)) for px, py in pts], fill=col)
    _ln(d, [(cx - 3.6 * k, cy + 0.2 * k), (cx - 0.9 * k, cy + 2.8 * k), (cx + 4.0 * k, cy - 2.6 * k)], bg, 2.2 * k)


def _ic_window(d, cx, cy, col, k=1.0):
    _rr(d, cx - 8.6 * k, cy - 7.2 * k, 17.2 * k, 14.4 * k, 3.0 * k, outline=col, width=S(2.0 * k))
    _ln(d, [(cx - 8.0 * k, cy - 2.2 * k), (cx + 8.0 * k, cy - 2.2 * k)], col, 1.8 * k)
    d.ellipse([S(cx - 5.4 * k), S(cy - 5.4 * k), S(cx - 3.2 * k), S(cy - 3.2 * k)], fill=col)


def _ic_moon(d, cx, cy, col, bg, k=1.0):
    r = 8.8 * k
    d.ellipse([S(cx - r), S(cy - r), S(cx + r), S(cy + r)], fill=col)
    r2 = r * 0.82
    d.ellipse([S(cx - r2 + r * 0.55), S(cy - r2 - r * 0.35), S(cx + r2 + r * 0.55), S(cy + r2 - r * 0.35)], fill=bg)


def _ic_arrow(d, cx, cy, col, k=1.0, down=False):
    s = -1.0 if down else 1.0
    _ln(d, [(cx, cy + 6.0 * k * s), (cx, cy - 5.4 * k * s)], col, 2.1 * k)
    d.polygon([(S(cx), S(cy - 8.8 * k * s)), (S(cx - 5.0 * k), S(cy - 2.8 * k * s)),
               (S(cx + 5.0 * k), S(cy - 2.8 * k * s))], fill=col)


def _ic_list(d, cx, cy, col, k=1.0):
    for dy in (-5.6 * k, 0.0, 5.6 * k):
        d.ellipse([S(cx - 7.6 * k), S(cy + dy - 1.7 * k), S(cx - 4.2 * k), S(cy + dy + 1.7 * k)], fill=col)
        _rr(d, cx - 1.6 * k, cy + dy - 1.6 * k, 9.6 * k, 3.2 * k, 1.6 * k, fill=col)


def _ic_info(d, cx, cy, col, bg, k=1.0):
    r = 9.2 * k
    d.ellipse([S(cx - r), S(cy - r), S(cx + r), S(cy + r)], fill=col)
    d.ellipse([S(cx - 1.6 * k), S(cy - 5.8 * k), S(cx + 1.6 * k), S(cy - 2.6 * k)], fill=bg)
    _rr(d, cx - 1.6 * k, cy - 1.4 * k, 3.2 * k, 7.4 * k, 1.6 * k, fill=bg)


def _icon_bang(d, cx, cy, col, k=1.0):
    _rr(d, cx - 2.1 * k, cy - 9.6 * k, 4.2 * k, 12.2 * k, 2.1 * k, fill=col)
    d.ellipse([S(cx - 2.5 * k), S(cy + 5.4 * k), S(cx + 2.5 * k), S(cy + 10.4 * k)], fill=col)


def _ic_check_mark(d, cx, cy, col, k=1.0, lw=3.0):
    _ln(d, [(cx - 5.4 * k, cy + 0.2 * k), (cx - 1.4 * k, cy + 4.2 * k), (cx + 5.8 * k, cy - 4.4 * k)], col, lw * k)


def _ic_ext_link(d, cx, cy, col):
    lw = max(1, S(1.8))
    d.line([(S(cx - 2), S(cy - 7.5)), (S(cx - 7.5), S(cy - 7.5)), (S(cx - 7.5), S(cy + 6)),
            (S(cx + 6), S(cy + 6)), (S(cx + 6), S(cy + 0.5))], fill=col, width=lw, joint="curve")
    d.line([(S(cx - 1), S(cy - 1)), (S(cx + 6.5), S(cy - 8.5))], fill=col, width=lw)
    d.polygon([(S(cx + 8), S(cy - 10)), (S(cx + 1.5), S(cy - 10)), (S(cx + 8), S(cy - 3.5))], fill=col)


def _draw_nav_icon(d, nid, cx, cy, col, tile_bg):
    k = 0.92
    if nid == "home":
        _ic_home(d, cx, cy, col, 0.98)
    elif nid == "setup":
        _ic_sliders(d, cx, cy, col, k * 0.98)
    elif nid == "checkup":
        _ic_checkup(d, cx, cy, col, k)
    elif nid == "activity":
        _ic_activity(d, cx, cy, col, 0.88)
    elif nid == "settings":
        B._draw_gear(d, cx, cy, col, tile_bg, r=5.5)
    else:
        _ic_help(d, cx, cy, col, 0.92)


def _chevron(d, cx, cy, color):
    d.line([(S(cx - 2.6), S(cy - 5.4)), (S(cx + 3.0), S(cy)), (S(cx - 2.6), S(cy + 5.4))],
           fill=color, width=S(2.1), joint="curve")


# ---------------------------------------------------------------------------
# Static background (cached per supersampling scale)
# ---------------------------------------------------------------------------
_BG_CACHE = None
_BG_KEY = None


def _blob(img, cx, cy, rx, ry, color, blur):
    _soft_ellipse(img, cx, cy, rx, ry, color, blur)


def _build_background():
    # Full frame = sidebar + [PAD_X] + 1180 page + [PAD_X]; pages are pasted into
    # the centre so the 1526x929 canvas scales uniformly without any seam.
    img = B._grad(S(FRAME_W), S(DESIGN_H), (252, 250, 255), (241, 237, 255)).convert("RGBA")
    ox = PAD_X

    # airy pastel chroma in the content area (lavender / blue / pink)
    _blob(img, 860 + ox, 0, 330, 190, (202, 188, 255, 100), 58)
    _blob(img, 1130 + ox, 160, 190, 150, (206, 223, 255, 92), 52)
    _blob(img, 640 + ox, 430, 300, 160, (232, 214, 255, 70), 60)
    _blob(img, 1100 + ox, 720, 230, 170, (255, 224, 242, 104), 54)
    _blob(img, 830 + ox, 790, 220, 120, (204, 234, 255, 72), 48)
    _blob(img, 1195 + ox, 470, 130, 160, (214, 222, 255, 76), 46)
    _blob(img, 380 + ox, 800, 220, 130, (218, 208, 255, 70), 50)
    # extra chroma in the two side bands so the outer 34px never looks flat
    _blob(img, 1238, 120, 90, 150, (208, 196, 255, 84), 40)
    _blob(img, 1240, 690, 100, 170, (255, 224, 242, 96), 42)
    _blob(img, 8, 620, 70, 160, (255, 255, 255, 80), 40)

    # sidebar tint
    side = B._grad(S(SIDEBAR_W), S(DESIGN_H), (235, 225, 255), (248, 243, 255)).convert("RGBA")
    side.putalpha(238)
    img.alpha_composite(side, (0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    d.line([(S(SIDEBAR_W), 0), (S(SIDEBAR_W), S(DESIGN_H))], fill=(228, 221, 248, 255), width=S(1.2))

    # soft glass shapes at the bottom-left of the sidebar
    glass = Image.new("RGBA", (S(SIDEBAR_W), S(DESIGN_H)), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glass)
    gd.ellipse([S(-85), S(560), S(120), S(760)], fill=(255, 255, 255, 62))
    gd.ellipse([S(96), S(640), S(275), S(815)], fill=(255, 255, 255, 44))
    gd.ellipse([S(120), S(30), S(300), S(210)], fill=(222, 208, 255, 66))
    glass = glass.filter(ImageFilter.GaussianBlur(S(12)))
    img.alpha_composite(glass, (0, 0))

    # faint wave lines near the bottom of the sidebar
    d = ImageDraw.Draw(img, "RGBA")
    for k, (y0, col) in enumerate(((744.0, (255, 255, 255, 130)), (757.0, (255, 255, 255, 84)))):
        pts = [(S(x), S(y0 + 13.0 * math.sin((x + 70) / 68.0 + k * 0.9))) for x in range(-6, 250, 4)]
        d.line(pts, fill=col, width=S(2.0), joint="curve")
    return img


def _background():
    global _BG_CACHE, _BG_KEY
    key = (int(B.SS), S(FRAME_W), S(DESIGN_H))
    if _BG_CACHE is None or _BG_KEY != key or _BG_CACHE.size != (S(FRAME_W), S(DESIGN_H)):
        _BG_CACHE = _build_background()
        _BG_KEY = key
    return _BG_CACHE


# ---------------------------------------------------------------------------
# Shared chrome: header, footer, notice
# ---------------------------------------------------------------------------


def _draw_header(d, title, subtitle):
    _tx(d, CONTENT_X, 48, title, F(23, bold=True), INK, "lm")
    _tx(d, CONTENT_X, 77, subtitle, F(12.2), MUTED, "lm", max_w=700)


def _draw_footer(d, text, c, right_clock=False):
    if right_clock:
        _tx(d, 700, FOOTER_Y, text, F(12.2), MUTED, "mm", max_w=620)
        lt = "上次检测  " + _fmt_clock(c["last_ts"] if c["last_ts"] else None)
        _tx(d, CONTENT_R, FOOTER_Y, lt, F(12.2), MUTED, "rm")
    else:
        _tx(d, CONTENT_CX, FOOTER_Y, text, F(12.2), MUTED, "mm", max_w=840)


def _draw_notice(img, notice, hover):
    tone_name = notice.get("tone") if notice.get("tone") in NOTICE_STYLES else "error"
    st = NOTICE_STYLES[tone_name]
    x, y, w, h = NOTICE_RECT_L
    _shadow_rr(img, x, y, w, h, 22, st["shadow"], 14, 5)
    d = ImageDraw.Draw(img, "RGBA")
    _rr(d, x, y, w, h, 22, fill=st["bg"], outline=st["border"], width=S(1.3))
    _rr(d, x + 17, y + 19, 4, h - 38, 2, fill=st["accent"])
    ts = 42
    tx, ty = x + 34, y + (h - ts) / 2.0
    _rr(d, tx, ty, ts, ts, 13, fill=st["tile"])
    if st["kind"] == "check":
        _ic_check_mark(d, tx + ts / 2.0, ty + ts / 2.0, st["icon"], 1.0, 3.0)
    else:
        _icon_bang(d, tx + ts / 2.0, ty + ts / 2.0, st["icon"], 1.25)
    txt_x = x + 90
    bx, by, bw, bh = NOTICE_BUTTON_RECT_L
    max_w = bx - 22 - txt_x
    _tx(d, txt_x, y + 25, notice.get("title") or "提示", F(15.5, bold=True), st["title"], "lm", max_w=max_w)
    _tx(d, txt_x, y + 49, notice.get("detail") or "", F(13.2), st["detail"], "lm", max_w=max_w)
    btn = _darken(st["btn"], 14) if hover == "dismiss_notice" else st["btn"]
    _rr(d, bx, by, bw, bh, bh / 2.0, fill=btn)
    _tx(d, bx + bw / 2.0, by + bh / 2.0 - 0.6, "知道了", F(13, bold=True), WHITE, "mm")


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------


def _status_big(c):
    if c["busy"]:
        return "正在关闭…" if c["enabled"] else "正在开启…"
    return "分流已开启" if c["enabled"] else "分流已关闭"


def _draw_nav_item(img, d, nid, rect, selected, hovered):
    x, y, w, h = rect
    cy = y + h / 2.0
    label = NAV_LABELS[nid]
    if selected:
        _shadow_rr(img, x, y, w, h, h / 2.0, (118, 96, 238, 78), 12, 6)
        d = _grad_rr(img, x, y, w, h, h / 2.0, (160, 140, 255), (106, 84, 244))
        _rr(d, x, y, w, h, h / 2.0, outline=(255, 255, 255, 70), width=S(1.2))
        # solid pre-blended tint: ImageDraw does not alpha-blend on an RGBA canvas
        d.ellipse([S(x + 13), S(cy - 15), S(x + 43), S(cy + 15)], fill=(178, 160, 255))
        _draw_nav_icon(d, nid, x + 28, cy, WHITE, (158, 138, 255))
        _tx(d, x + 52, cy - 0.5, label, F(15.2, bold=True), WHITE, "lm")
        _chevron(d, x + w - 24, cy, (242, 238, 255))
    else:
        bg = (255, 255, 255, 240) if hovered else (255, 255, 255, 156)
        bd = (214, 202, 250, 255) if hovered else (255, 255, 255, 205)
        _rr(d, x, y, w, h, h / 2.0, fill=bg, outline=bd, width=S(1.1))
        tb, tf = NAV_TILES[nid]
        d.ellipse([S(x + 13), S(cy - 15), S(x + 43), S(cy + 15)], fill=tb)
        _draw_nav_icon(d, nid, x + 28, cy, tf, tb)
        _tx(d, x + 52, cy - 0.5, label, F(15.2, bold=hovered), (58, 48, 96) if hovered else (70, 60, 106), "lm")
        _chevron(d, x + w - 24, cy, (150, 138, 186) if hovered else (172, 161, 202))
    return d


def _draw_sidebar(img, page, c):
    d = ImageDraw.Draw(img, "RGBA")
    hover = c["hover"] or ""
    version = _str(getattr(core, "APP_VERSION", ""), "")

    # ---- brand / status card (the power switch on the home page) ----
    bx, by, bw, bh = BRAND_RECT_L
    can_power = page == "home" and not c["busy"]
    hov = can_power and hover == "power"
    _shadow_rr(img, bx, by, bw, bh, 26, (126, 103, 232, 104 if hov else 74), 18 if hov else 16,
               9 if hov else 8)
    c1, c2 = ((172, 152, 255), (114, 92, 249)) if hov else ((154, 134, 255), (104, 83, 244))
    d = _grad_rr(img, bx, by, bw, bh, 26, c1, c2)
    _glass(img, bx, by, bw, bh, 26, [(176, 4, 80, 34), (4, 132, 62, 22), (150, 148, 72, 16)])
    d = ImageDraw.Draw(img, "RGBA")
    if hov:
        _rr(d, bx + 1.6, by + 1.6, bw - 3.2, bh - 3.2, 24.4, outline=(238, 232, 255), width=S(1.6))
    _rr(d, bx + 12, by + 10, 38, 38, 12, fill=(178, 160, 255), outline=(212, 200, 255), width=S(1.2))
    B._draw_brand_icon(d, bx + 31, by + 29, WHITE)
    _tx(d, bx + 60, by + 22, "AI 串联开关", F(17.5, bold=True), WHITE, "lm")
    _tx(d, bx + 60, by + 43, "智能分流工作台", F(11.5), (232, 226, 255), "lm")
    d.line([(S(bx + 12), S(by + 65)), (S(bx + bw - 12), S(by + 65))], fill=(174, 155, 255, 255), width=S(1.2))
    _tx(d, bx + 12, by + 81, "状态切换中" if c["busy"] else "当前状态", F(11.2), (232, 226, 255), "lm")
    if c["busy"]:
        chip_fg, chip_bg, chip_txt = (126, 80, 0), (255, 228, 165), "切换中"
    elif c["enabled"]:
        chip_fg, chip_bg, chip_txt = (7, 113, 78), (176, 246, 220), "使用中"
    else:
        chip_fg, chip_bg, chip_txt = (70, 52, 160), (224, 215, 255), "未启用"
    _right_pill(d, bx + bw - 12, by + 81, chip_txt, F(10.5, bold=True), chip_fg, chip_bg, pad_x=9, h=22)
    _tx(d, bx + 12, by + 108, _status_big(c), F(22.5, bold=True), WHITE, "lm")
    if c["busy"]:
        hint = "正在切换状态 · 请稍候"
    elif c["enabled"]:
        hint = ("本次分流 " + _fmt_uptime(c["stats"].get("uptime"))) if c["has_stats"] else "分流进行中"
        if can_power:
            hint += " · 点击切换"
    else:
        hint = "点击卡片开启分流" if can_power else "在首页点击卡片可开启"
    _tx(d, bx + 12, by + 131, hint, F(10.4, bold=can_power), (244, 240, 255) if hov else (234, 228, 255),
        "lm", max_w=bw - 24)

    # ---- navigation ----
    for nid in NAV_ORDER:
        d = _draw_nav_item(img, d, nid, NAV_RECTS_L[nid], nid == page, hover == "nav:" + nid)
    # The version sits in its own frosted pill so the decorative waves can
    # never cut through the small label.
    _rr(d, 69, 720, 104, 28, 14, fill=(250, 248, 255, 230), outline=(255, 255, 255, 235), width=S(1.1))
    d.ellipse([S(82), S(731), S(88), S(737)], fill=(124, 102, 240))
    _tx(d, 126, 734, "版本 v%s" % version, F(11.5, bold=True), (116, 104, 152), "mm")
    return d


# ===========================================================================
# Page 1: home 首页 — 双栏实时监控台（左：本地代理通道 / 右：优选出口）
# ===========================================================================

HOME_CARD_ICON_BLUE = ((92, 180, 246), (52, 128, 228))
HOME_CARD_ICON_VIOLET = ((164, 142, 255), (104, 82, 244))
LAT_TONES = {
    "ok": TONES["ok"],
    "blue": dict(fg=(42, 110, 200), bg=(228, 240, 255), border=(192, 218, 250), dot=(64, 132, 232)),
    "checking": TONES["checking"],
    "idle": TONES["idle"],
}


def _tint(col, a):
    """Pre-blended tint of ``col`` over white (ImageDraw never alpha-blends on RGBA)."""
    return tuple(int(round(255 * (1.0 - a) + c * a)) for c in col[:3])


def _help_button(img, d, hover):
    hx, hy = HELP_CENTER_L
    _shadow_rr(img, hx - 19, hy - 19, 38, 38, 19, (120, 104, 190, 30), 8, 3)
    d = ImageDraw.Draw(img, "RGBA")
    hov = hover == "nav:about"
    _rr(d, hx - 19, hy - 19, 38, 38, 19, fill=(244, 240, 255) if hov else (255, 255, 255, 250),
        outline=(198, 182, 248) if hov else (232, 225, 250), width=S(1.3))
    _tx(d, hx, hy - 0.5, "?", F(16, bold=True), VIOLET if hov else (128, 108, 228), "mm")
    return d


def _sparkline(d, x, y, w, h, series):
    """Light realtime chart. series = [(values, line, fill_or_None, lw), ...], main first.

    Faint grid + baseline, Catmull-Rom smoothing, pre-blended soft fill under the
    main line, and a flat placeholder line when the data is empty / all zero.
    """
    for gy in (y, y + h * 0.55):
        d.line([(S(x), S(gy)), (S(x + w), S(gy))], fill=(242, 239, 251, 255), width=S(1.0))
    d.line([(S(x), S(y + h)), (S(x + w), S(y + h))], fill=(224, 219, 242, 255), width=S(1.2))
    vmax = 0.0
    for ser in series:
        vals = ser[0] if ser else []
        if vals:
            vmax = max(vmax, max(vals))
    if vmax <= 0.0:
        pts = [(x + w * i / 14.0, y + h - 2.0) for i in range(15)]
        _ln(d, pts, (216, 210, 238), 1.8)
        return
    vmax *= 1.2
    top, bot = y + 2.0, y + h - 2.0
    for si in range(len(series) - 1, -1, -1):
        vals, col = series[si][0], series[si][1]
        fill = series[si][2] if len(series[si]) > 2 else None
        lw = series[si][3] if len(series[si]) > 3 else 2.2
        if not vals:
            continue
        n = len(vals)
        if n == 1:
            pts = [(x, bot), (x + w, bot)]
        else:
            raw = []
            step = w / float(n - 1)
            for i, v in enumerate(vals):
                py = bot - (min(vmax, max(0.0, float(v))) / vmax) * (h - 6.0)
                raw.append((x + i * step, max(top, min(bot, py))))
            pts = []
            for i in range(n - 1):
                p0 = raw[i - 1] if i > 0 else raw[i]
                p1, p2 = raw[i], raw[i + 1]
                p3 = raw[i + 2] if i + 2 < n else raw[i + 1]
                for j in range(5):
                    t = j / 5.0
                    t2, t3 = t * t, t * t * t
                    qx = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t
                                + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                                + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
                    qy = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t
                                + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                                + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
                    pts.append((qx, max(top, min(bot, qy))))
            pts.append(raw[-1])
        if fill is not None and len(pts) > 1:
            poly = [(S(pts[0][0]), S(y + h))] + [(S(px), S(py)) for px, py in pts] + \
                   [(S(pts[-1][0]), S(y + h))]
            d.polygon(poly, fill=fill)
        _ln(d, pts, col, lw)
        if si == 0:
            ex, ey = max(x, min(x + w, pts[-1][0])), pts[-1][1]
            d.ellipse([S(ex - 4.2), S(ey - 4.2), S(ex + 4.2), S(ey + 4.2)], fill=(255, 255, 255, 255))
            d.ellipse([S(ex - 2.6), S(ey - 2.6), S(ex + 2.6), S(ey + 2.6)], fill=col)


def _latency_info(code, ms):
    """(value text, quality word, tone key) for the latency tile."""
    ok = _tone_key(code) == "ok"
    val = "—" if ms is None else "%d ms" % ms
    if not ok:
        return val, "未就绪", "idle"
    if ms is None:
        return "—", "待测", "idle"
    if ms <= 300:
        return val, "通畅", "ok"
    if ms <= 800:
        return val, "流畅", "blue"
    return val, "偏慢", "checking"


def _gateway_exit_label(rep, ok):
    """'JP · KIX' (loc + colo) from report['gateway']; '—' when unknown / not ok."""
    if not ok or not isinstance(rep, dict):
        return "—"
    g = _dict(rep.get("gateway"))
    parts = [p for p in (_str(g.get("loc"), "").strip(), _str(g.get("colo"), "").strip()) if p]
    if parts:
        return " · ".join(parts)
    return _str(g.get("ip"), "").strip() or "—"


def _region_head(rep):
    rep = _dict(rep)
    cc = _str(rep.get("country_code"), "").strip().upper()
    cname = _str(rep.get("country_name"), "").strip()
    city = _str(rep.get("city"), "").strip()
    head = cname or cc
    if head and city:
        return "%s · %s" % (head, city)
    return head or city or "未知地区"


def _quality_tone(rep):
    """Badge (tone dict, label) for the exit quality: good green, flagged amber, bad red."""
    rep = _dict(rep)
    q = _str(rep.get("quality"), "").strip().lower()
    label = _str(rep.get("quality_label"), "").strip()
    flags = _report_flags(rep)
    risky = ("flag", "bad", "host", "data", "proxy", "vpn", "relay", "tor", "机房", "代理", "数据")
    benign = ("res", "isp", "broadband", "home", "mobile", "住宅", "宽", "家")
    risky_q = any(t in q for t in risky) and not any(t in q for t in benign)
    if q in ("bad", "poor", "blocked") or risky_q:
        return TONES["bad"], label or "风险较高"
    if flags or any(t in q for t in risky):
        return TONES["checking"], label or "需留意"
    if not label and not q:
        return TONES["idle"], "未检测"
    return TONES["ok"], label or "质量良好"


def _friendly_error(text):
    """One short human sentence for an error string (no stack traces)."""
    s = " ".join(_str(text, "").split())
    if not s:
        return ""
    low = s.lower()
    if "timeout" in low or "timed out" in low or "超时" in s:
        return "出口检测超时，可在「网络体检」中重新检测"
    if "refused" in low or "unreachable" in low or "connect" in low or "连接" in s:
        return "优选出口暂时无法连接，请检查本机网络"
    return s[:34] + ("…" if len(s) > 34 else "")


def _checkup_error_text(raw):
    """Split a checkup failure into a friendly headline and a short raw detail.

    The controller records strings such as ``检测异常：TimeoutError`` for the
    status log.  The page should not repeat that machine-facing prefix in both
    its hero and its detail strip, so the renderer translates it once here.
    """
    s = " ".join(_str(raw, "").split())
    detail = s
    for prefix in ("检测异常：", "检测异常:", "检测异常 "):
        if detail.startswith(prefix):
            detail = detail[len(prefix):].strip()
            break
    low = detail.lower()
    if "timeout" in low or "timed out" in low or "超时" in detail:
        summary = "本次检测等待超时，请检查网络或出口"
    elif "refused" in low or "unreachable" in low or "connect" in low or "连接" in detail:
        summary = "出口暂时无法连接，请检查网络"
    elif "dns" in low or "resolve" in low or "解析" in detail:
        summary = "出口地址暂时无法解析，请稍后再试"
    else:
        summary = "本次检测未完成，请检查网络或出口"
    return summary, (detail or "未知异常")


def _exit_issue_text(c, rep):
    """Friendly one-liner when the exit looks unhealthy, otherwise ''."""
    if _tone_key(c["route_code"]) == "bad":
        det = c["route_state"][2] or c["route_state"][1] or ""
        return _friendly_error(det) if det else "优选出口当前不可用，可在「网络体检」查看详情"
    errs = rep.get("errors") if isinstance(rep, dict) else None
    if isinstance(errs, str):
        return _friendly_error(errs)
    if isinstance(errs, (list, tuple)):
        for e in errs:
            s = _friendly_error(e)
            if s:
                return s
    return ""


def _home_panel_shell(img, x, y, w, h, tile, icon, title, subtitle, triple):
    """Shared white glass panel with icon tile, title, subtitle and state badge."""
    d = _card(img, x, y, w, h, 24, fill=(255, 255, 255, 250), outline=(236, 231, 250),
              shadow=28, blur=20, dy=10)
    _shadow_rr(img, x + 22, y + 21, 44, 44, 14, (tile[1][0], tile[1][1], 224, 80), 9, 5)
    d = _grad_rr(img, x + 22, y + 20, 44, 44, 14, tile[0], tile[1])
    icon(d, x + 44, y + 42)
    _tx(d, x + 80, y + 32, title, F(18.5, bold=True), INK, "lm", max_w=w - 80 - 150)
    _tx(d, x + 80, y + 53, subtitle, F(11.5), (146, 136, 172), "lm", max_w=w - 80 - 14)
    _state_pill_right(d, x + w - 20, y + 33, triple, pad_x=12, h=27, max_text_w=118)
    d.line([(S(x + 22), S(y + 82)), (S(x + w - 22), S(y + 82))], fill=(240, 236, 250, 255), width=S(1.2))
    return d


def _mini_stat_strip(d, x, y, w, h, items):
    """Soft inset strip with evenly spaced caption / value columns."""
    _rr(d, x, y, w, h, 15, fill=(249, 248, 254), outline=(240, 236, 251), width=S(1.1))
    n = max(1, len(items))
    col_w = w / float(n)
    for i, (cap, val, col) in enumerate(items):
        cx = x + col_w * (i + 0.5)
        if i:
            d.line([(S(x + col_w * i), S(y + 11)), (S(x + col_w * i), S(y + h - 11))],
                   fill=(233, 228, 247, 255), width=S(1.0))
        _tx(d, cx, y + 16, cap, F(10.6), (142, 132, 168), "mm", max_w=col_w - 14)
        _tx(d, cx, y + h - 18, val, F(14.0, bold=True), (62, 52, 100), "mm", max_w=col_w - 14)


def _info_row(d, x, y, w, label, value, sep_after=True):
    _tx(d, x, y, label, F(11.5), (134, 124, 162), "lm", max_w=150)
    _tx(d, x + w, y, value, F(12.0, bold=True), (60, 50, 98), "rm", max_w=w - 104)
    if sep_after:
        d.line([(S(x), S(y + 13)), (S(x + w), S(y + 13))], fill=(242, 238, 251, 255), width=S(1.0))


def _legend(d, right_x, y, items, enabled):
    """Right-aligned legend dots ('● 下行  ● 上行') or '分流未开启' when off."""
    if not enabled:
        _tx(d, right_x, y, "分流未开启 · 显示为 0", F(10.6), (156, 142, 188), "rm")
        return
    x_ = right_x
    for lab, col in reversed(items):
        tw = _textlen(d, lab, F(10.8))
        x_ -= tw
        _tx(d, x_, y, lab, F(10.8), (132, 122, 160), "lm")
        _tx(d, x_ - 11, y, "●", F(9.5), col, "lm")
        x_ -= 26


def _home_gateway_panel(img, c):
    x, y, w, h = HOME_CARD_X1, HOME_CARD_Y, HOME_CARD_W, HOME_CARD_H
    gs, code = c["gateway_state"], c["gateway_code"]
    ok = _tone_key(code) == "ok"
    identity = c["route_mode"] == "identity"
    d = _home_panel_shell(img, x, y, w, h, HOME_CARD_ICON_BLUE,
                          lambda dd, cx, cy: _ic_bolt(dd, cx, cy, WHITE, 0.92),
                          "本地网关通道" if identity else "本地代理通道",
                          "纯媒体绕行专用 · 不承载身份流量" if identity else "前置代理通道 · 实时监测", gs)
    lx, rx, lw = x + 22, x + w - 22, w - 44
    p = c["panel"]

    # ---- entry address + latency tile ----
    _tx(d, lx, y + 104, "入口地址", F(11), (148, 138, 174), "lm")
    _tx(d, lx, y + 125, "%s:%d" % (c["gateway_host"], c["gw_port"]), F(15.5, bold=True), (52, 42, 92),
        "lm", max_w=192)
    _tx(d, lx, y + 147, gs[2] or gs[1] or "尚未检测本地代理通道", F(10.6), (132, 122, 160), "lm", max_w=202)

    tx0, ty0, tw0, th0 = x + 226, y + 94, w - 226 - 22, 68
    _rr(d, tx0, ty0, tw0, th0, 15, fill=(247, 249, 255), outline=(231, 236, 250), width=S(1.1))
    lat_txt, lat_q, lat_key = _latency_info(code, c["gateway_ms"])
    ltone = LAT_TONES[lat_key]
    _tx(d, tx0 + 13, ty0 + 17, "通道延迟", F(10.8), (142, 134, 166), "lm")
    _right_pill(d, tx0 + tw0 - 11, ty0 + 17, lat_q, F(10.4, bold=True), ltone["fg"], ltone["bg"],
                border=ltone["border"], pad_x=9, h=21)
    _tx(d, tx0 + 13, ty0 + 39, lat_txt, F(19.5, bold=True), (48, 40, 88), "lm", max_w=tw0 - 26)
    ms = c["gateway_ms"]
    if not ok or ms is None:
        seg_on, seg_col, seg_bg = 0, ltone["dot"], (228, 233, 246)
    elif ms <= 300:
        seg_on, seg_col, seg_bg = 5, (30, 176, 132), (214, 238, 232)
    elif ms <= 800:
        seg_on, seg_col, seg_bg = 3, (64, 140, 232), (220, 232, 250)
    else:
        seg_on, seg_col, seg_bg = 2, (232, 164, 60), (246, 232, 208)
    nseg, gap_s = 5, 4.0
    sw = (tw0 - 26 - gap_s * (nseg - 1)) / float(nseg)
    for i in range(nseg):
        _rr(d, tx0 + 13 + i * (sw + gap_s), ty0 + 55, sw, 4, 2, fill=seg_col if i < seg_on else seg_bg)

    d.line([(S(lx), S(y + 172)), (S(rx), S(y + 172))], fill=(240, 236, 250, 255), width=S(1.2))

    # ---- realtime rate + sparkline ----
    _tx(d, lx, y + 190, "绕行速率 · 仅本通道" if identity else "实时速率", F(11.4, bold=True), (106, 96, 140), "lm")
    _legend(d, rx, y + 190, [("下行", (58, 140, 232)), ("上行", (124, 102, 240))], c["enabled"])
    _tx(d, lx, y + 216, "↓ " + _fmt_bps(p["gw_down_bps"]), F(22.5, bold=True), (36, 116, 208), "lm",
        max_w=248)
    _tx(d, rx, y + 217, "↑ " + _fmt_bps(p["gw_up_bps"]), F(12.6, bold=True), (118, 96, 236), "rm", max_w=140)
    _sparkline(d, lx, y + 234, lw, 82, [
        ([q["gw_down"] for q in c["history"]], (58, 140, 232), _tint((58, 140, 232), 0.12), 2.4),
        ([q["gw_up"] for q in c["history"]], (128, 104, 244), _tint((128, 104, 244), 0.10), 1.7),
    ])

    # ---- traffic totals ----
    _mini_stat_strip(d, x + 16, y + 330, w - 32, 64, [
        ("本次上传", _fmt_bytes(p["gw_up_bytes"]), (62, 52, 100)),
        ("本次下载", _fmt_bytes(p["gw_down_bytes"]), (62, 52, 100)),
        ("活跃连接", str(p["gw_conns"]), (62, 52, 100)),
    ])

    # ---- summary rows ----
    rep = c["report"]
    _info_row(d, lx, y + 416, lw, "本地网关出口" if identity else "代理出口", _gateway_exit_label(rep, ok))
    _info_row(d, lx, y + 444, lw, "未知与身份流量" if identity else "其他流量走向", c["other_label"])
    _info_row(d, lx, y + 472, lw, "监听范围", "仅本机 127.0.0.1", sep_after=False)
    d.line([(S(lx), S(y + 492)), (S(rx), S(y + 492))], fill=(240, 236, 250, 255), width=S(1.2))

    # ---- bottom line ----
    if identity and c["enabled"] and c["port"] > 0:
        foot = "系统代理 127.0.0.1:%d · 其余流量见右侧优选出口" % c["port"]
    elif c["enabled"] and c["port"] > 0:
        foot = "系统代理 127.0.0.1:%d · 仅本机监听" % c["port"]
    else:
        foot = "系统代理 · 开启时自动分配端口"
    _tx(d, lx, y + 520, foot, F(11.4), (128, 118, 156), "lm", max_w=lw)
    return d


def _home_exit_panel(img, c):
    x, y, w, h = HOME_CARD_X2, HOME_CARD_Y, HOME_CARD_W, HOME_CARD_H
    rs, code = c["route_state"], c["route_code"]
    rep = c["report"] or {}
    items = _ai_items(rep) if rep else []
    d = _home_panel_shell(img, x, y, w, h, HOME_CARD_ICON_VIOLET,
                          lambda dd, cx, cy: _ic_sparkle(dd, cx, cy, WHITE, 0.74),
                          "优选出口",
                          ("身份相关与未知公网实际出口 · 实时监测" if c["route_mode"] == "identity"
                           else "AI 流量实际出口 · 实时监测"), rs)
    lx, rx, lw = x + 22, x + w - 22, w - 44
    p = c["panel"]

    # ---- region + quality badge ----
    _tx(d, lx, y + 108, _region_head(rep) if rep else "尚未检测", F(19.5, bold=True), INK, "lm", max_w=240)
    qt, qlab = _quality_tone(rep) if rep else (TONES["idle"], "未检测")
    qf = F(10.6, bold=True)
    _right_pill(d, rx, y + 108, _fit(d, qlab, qf, 118), qf, qt["fg"], qt["bg"], border=qt["border"],
                pad_x=10, h=23)
    _tx(d, lx, y + 134, "实际出口 IP", F(10.8), (148, 138, 174), "lm")
    _tx(d, lx, y + 155, _str(rep.get("ip"), "").strip() or "—", F(17.5, bold=True), (52, 42, 92), "lm",
        max_w=lw)
    asn = _str(rep.get("asn"), "").strip()
    if asn:
        asn = "AS" + asn.upper().replace("AS", "", 1) if asn.upper().startswith("AS") else "AS" + asn
    isp = " · ".join([s for s in (_str(rep.get("isp"), "").strip(), _str(rep.get("org"), "").strip(), asn) if s])
    _tx(d, lx, y + 177, isp or "尚未获取线路信息", F(11), (132, 122, 160), "lm", max_w=lw)
    _tx(d, lx, y + 199, "风险标记", F(11.2), (134, 124, 162), "lm")
    flags = _report_flags(rep) if rep else []
    if not rep:
        chips = [("暂无数据", TONES["idle"])]
    elif not flags:
        chips = [("未发现风险", TONES["ok"])]
    else:
        chips = [(_fit(d, f, F(10.2, bold=True), 84), TONES["checking"]) for f in flags[:2]]
        if len(flags) > 2:
            chips.append(("+%d" % (len(flags) - 2), TONES["idle"]))
    cx_ = rx
    for txt_, tn_ in reversed(chips):
        cx_ -= _right_pill(d, cx_, y + 199, txt_, F(10.2, bold=True), tn_["fg"], tn_["bg"],
                           border=tn_["border"], pad_x=9, h=21) + 6
    d.line([(S(lx), S(y + 218)), (S(rx), S(y + 218))], fill=(240, 236, 250, 255), width=S(1.2))

    # ---- AI availability grid (2 x 2) ----
    _tx(d, lx, y + 234, "AI 服务可用性", F(11.6, bold=True), (106, 96, 140), "lm")
    n_ok = sum(1 for it in items if it["state"] == "supported")
    if items:
        cnt_tone = TONES["ok"] if n_ok == len(items) else (TONES["bad"] if n_ok == 0 else TONES["checking"])
        _right_pill(d, rx, y + 234, "可用 %d / %d" % (n_ok, len(items)), F(10.4, bold=True),
                    cnt_tone["fg"], cnt_tone["bg"], border=cnt_tone["border"], pad_x=10, h=21)
        cw_ = (lw - 8) / 2.0
        for i, it in enumerate(items[:4]):
            gx = lx + (i % 2) * (cw_ + 8)
            gy = y + 246 + (i // 2) * 40
            _rr(d, gx, gy, cw_, 34, 11, fill=(249, 248, 254), outline=(239, 235, 250), width=S(1.0))
            label, tkey = _ai_state_style(it["state"])
            tn_ = TONES[tkey]
            d.ellipse([S(gx + 12), S(gy + 12.6), S(gx + 21), S(gy + 21.6)], fill=tn_["dot"])
            _tx(d, gx + 28, gy + 17, it["name"], F(11.8, bold=True), (56, 46, 96), "lm", max_w=cw_ - 96)
            if it["state"] == "supported":
                rt = ("%d ms" % it["ms"]) if it["ms"] > 0 else "可用"
            else:
                rt = label
            _tx(d, gx + cw_ - 10, gy + 17, rt, F(10.8, bold=True), tn_["fg"], "rm", max_w=62)
    else:
        _rr(d, lx, y + 246, lw, 74, 13, fill=(249, 248, 254), outline=(239, 235, 250), width=S(1.0))
        d.ellipse([S(lx + 16), S(y + 273), S(lx + 36), S(y + 293)], fill=(236, 232, 255))
        _tx(d, lx + 26, y + 282.5, "?", F(11.5, bold=True), (128, 108, 224), "mm")
        _tx(d, lx + 46, y + 274, "正在检测 AI 服务可用性…" if c["checking"] else "暂无检测结果",
            F(12, bold=True), (74, 64, 112), "lm", max_w=lw - 60)
        _tx(d, lx + 46, y + 293, "可在「网络体检」中检测出口与 AI 可达性", F(10.6), (140, 130, 166), "lm",
            max_w=lw - 60)

    # ---- AI realtime rate + sparkline ----
    _tx(d, lx, y + 340, "优选出口实时速率" if c["route_mode"] == "identity" else "AI 实时速率",
        F(11.4, bold=True), (106, 96, 140), "lm")
    _legend(d, rx, y + 340, [("下行", (26, 160, 128)), ("上行", (124, 102, 240))], c["enabled"])
    _tx(d, lx, y + 366, "↓ " + _fmt_bps(p["ai_down_bps"]), F(22.5, bold=True), (20, 146, 116), "lm",
        max_w=248)
    _tx(d, rx, y + 367, "↑ " + _fmt_bps(p["ai_up_bps"]), F(12.6, bold=True), (118, 96, 236), "rm", max_w=140)
    _sparkline(d, lx, y + 382, lw, 60, [
        ([q["ai_down"] for q in c["history"]], (26, 160, 128), _tint((26, 160, 128), 0.12), 2.4),
        ([q["ai_up"] for q in c["history"]], (128, 104, 244), _tint((128, 104, 244), 0.10), 1.7),
    ])

    # ---- AI class totals ----
    _mini_stat_strip(d, x + 16, y + 454, w - 32, 56, [
        ("出口上传" if c["route_mode"] == "identity" else "AI 上传", _fmt_bytes(p["ai_up_bytes"]), (62, 52, 100)),
        ("出口下载" if c["route_mode"] == "identity" else "AI 下载", _fmt_bytes(p["ai_down_bytes"]), (62, 52, 100)),
        ("活跃连接", str(p["ai_conns"]), (62, 52, 100)),
    ])

    # ---- issue strip or calm caption ----
    issue = _exit_issue_text(c, rep)
    if issue:
        if _tone_key(code) == "bad":
            bg, bd, fg = (255, 240, 243), (250, 208, 216), (176, 52, 74)
        else:
            bg, bd, fg = (255, 248, 236), (246, 224, 180), (146, 96, 26)
        _rr(d, lx, y + 520, lw, 26, 13, fill=bg, outline=bd, width=S(1.0))
        d.ellipse([S(lx + 12), S(y + 530), S(lx + 18), S(y + 536)], fill=fg)
        _tx(d, lx + 25, y + 532.5, issue, F(10.8), fg, "lm", max_w=lw - 36)
    else:
        _tx(d, lx, y + 532,
            ("统计优选出口承载的全部流量 · 直连与纯媒体绕行不计入本面板"
             if c["route_mode"] == "identity"
             else "仅统计 AI 类流量 · 其他流量不计入本面板"),
            F(10.8), (148, 138, 174), "lm", max_w=lw)
    return d


def _render_home(img, c):
    d = ImageDraw.Draw(img, "RGBA")
    busy, enabled = c["busy"], c["enabled"]
    if c["route_mode"] == "identity":
        _draw_header(d, "身份保护主页", "身份相关与未知公网默认走优选出口 · 仅直连与纯媒体绕行")
    else:
        _draw_header(d, "串联主页", "轻量 · 按需 · 只把 AI 流量交给你的优选出口")
    d = _help_button(img, d, c["hover"] or "")
    d = _home_gateway_panel(img, c)
    d = _home_exit_panel(img, c)

    # footer (only when no notice is shown; the notice strip is global)
    if not c["notice"]:
        if busy:
            footer = "请稍候 · 正在检测网络通道与优选出口可用性"
        elif enabled:
            if c["route_mode"] == "identity":
                footer = "身份相关与未知公网 → 优选出口 · 仅直连与纯媒体绕行 · 关闭窗口不中断本地服务"
            elif c["ai_mode"] == "direct":
                footer = "AI 域名 → 本机直连 · 关闭窗口不中断本地服务"
            elif c["ai_mode"] == "gateway":
                footer = "AI 域名 → 本地代理通道 · 其他流量按规则分流 · 关闭窗口不中断本地服务"
            else:
                footer = "AI 域名 → 优选出口 · 其他流量按规则分流 · 关闭窗口不中断本地服务"
        else:
            footer = "按需唤起本地服务 · 自动检测代理通道、出口特征与 AI 可用性"
        _draw_footer(d, footer, c, right_clock=True)
    return d


# ===========================================================================
# Page 3: checkup 网络体检
# ===========================================================================


def _region_label(rep):
    cc = _str(rep.get("country_code"), "").strip().upper()
    city = _str(rep.get("city"), "").strip()
    cname = _str(rep.get("country_name"), "").strip()
    if cc and city:
        return "%s · %s" % (cc, city)
    if cc:
        return cc
    if cname:
        return cname
    return "--"


def _report_flags(rep):
    return [str(x).strip() for x in _list(_dict(rep).get("risk_flags")) if str(x).strip()]


def _report_issues(rep, items):
    """Human summary of what needs attention in a report (empty list = all good)."""
    issues = []
    if not _dict(rep).get("ok", False):
        issues.append("出口检测未完成，请检查出口地址与网络连接")
    flags = _report_flags(rep)
    if flags:
        issues.append("出口特征：" + "、".join(flags))
    blocked = [it["name"] for it in items if it["state"] == "blocked"]
    if blocked:
        issues.append("受限服务：" + "、".join(blocked))
    return issues


def _ai_state_style(state):
    s = _str(state, "unknown").strip().lower()
    if s == "supported":
        return "可用", "ok"
    if s == "blocked":
        return "受限", "bad"
    if s == "unknown":
        return "待确认", "checking"
    return "未检测", "idle"


def _checkup_hero(img, c, items):
    """Hero summary card. Returns (draw, kind) with kind in good/warn/bad/none/checking."""
    rep = c["report"]
    checking = c["checking"]
    err = c["report_error"]
    if checking:
        kind = "checking"
    elif err:
        kind = "bad"
    elif rep:
        kind = "good" if not _report_issues(rep, items) else "warn"
    else:
        kind = "none"

    if kind == "good":
        c1, c2, outline, sh = (245, 253, 250), (255, 255, 255, 252), (222, 243, 236), (60, 170, 140)
        g1, g2 = (72, 206, 162), (18, 164, 122)
    elif kind == "warn":
        c1, c2, outline, sh = (255, 250, 242), (255, 255, 255, 252), (247, 231, 205), (220, 160, 70)
        g1, g2 = (255, 196, 104), (238, 148, 54)
    elif kind == "bad":
        c1, c2, outline, sh = (255, 246, 248), (255, 255, 255, 252), (249, 215, 222), (224, 100, 120)
        g1, g2 = (246, 126, 144), (216, 76, 100)
    elif kind == "checking":
        c1, c2, outline, sh = (250, 247, 255), (255, 255, 255, 252), (232, 225, 250), (124, 102, 224)
        g1, g2 = (160, 140, 255), (104, 84, 240)
    else:
        c1, c2, outline, sh = (250, 247, 255), (255, 255, 255, 252), (235, 229, 250), (124, 102, 224)
        g1, g2 = (208, 200, 232), (172, 164, 204)

    x, y, w, h = 270, 100, 880, 120
    d = _gfcard(img, x, y, w, h, 24, c1, c2, outline=outline, shadow=26, blur=16, dy=7, shadow_color=sh)
    icx, icy = x + 58, y + h / 2.0
    _shadow_rr(img, icx - 34, icy - 34, 68, 68, 34, tuple(g2) + (84,), 12, 5)
    d = _grad_circle(img, icx, icy, 34, g1, g2)
    d.arc([S(icx - 34), S(icy - 34), S(icx + 34), S(icy + 34)], start=200, end=258,
          fill=(255, 255, 255, 110), width=S(2.4))
    if kind in ("good",):
        _ic_check_mark(d, icx, icy, WHITE, 1.0, 3.4)
    elif kind in ("warn", "bad"):
        _icon_bang(d, icx, icy, WHITE, 1.45)
    elif kind == "checking":
        _spinner(d, icx, icy, 15, WHITE, (255, 255, 255, 90), start=20, span=250, lw=3.0)
    else:
        d.ellipse([S(icx - 10), S(icy - 12), S(icx + 10), S(icy + 8)], outline=WHITE, width=S(3.4))
        d.ellipse([S(icx - 2.2), S(icy + 9), S(icx + 2.2), S(icy + 13.4)], fill=WHITE)

    tx = x + 112
    clock = _fmt_clock(c["last_ts"] if c["last_ts"] else (_dict(rep).get("ts") if rep else None))
    if kind == "good":
        title = "出口状态良好"
        parts = []
        ip = _str(_dict(rep).get("ip"), "").strip()
        ql = _str(_dict(rep).get("quality_label"), "").strip()
        if ip:
            parts.append(ip)
        if ql:
            parts.append(ql)
        parts.append("AI 服务访问正常" if items else "出口特征正常")
        sub = " · ".join(parts)
    elif kind == "warn":
        title = "发现需要关注的项目"
        sub = " · ".join(_report_issues(rep, items))
    elif kind == "bad":
        title = "体检未完成"
        summary, _detail = _checkup_error_text(err or "检测异常")
        sub = summary + " · 可点击「重新检测」重试"
    elif kind == "checking":
        title = "正在体检…"
        sub = "正在检测出口特征与 AI 服务可用性，请稍候…"
    else:
        title = "尚未完成体检"
        sub = "点击重新检测，了解当前 AI 出口质量与访问能力"
    _tx(d, tx, y + 46, title, F(21, bold=True), INK, "lm", max_w=650)
    _tx(d, tx, y + 74, sub, F(12.8), INK_SOFT, "lm", max_w=640)
    _tx(d, x + w - 24, y + 30, "上次体检  " + clock, F(11.8), MUTED, "rm")
    if checking:
        _right_pill(d, x + w - 24, y + 60, "检测中", F(11.5, bold=True), (156, 101, 8), (255, 242, 214),
                    border=(249, 220, 160), pad_x=11, h=24, dot=(235, 170, 54))
    return d, kind


def _render_checkup(img, c):
    d = ImageDraw.Draw(img, "RGBA")
    _draw_header(d, "网络体检", "检测优选出口特征以及你的 AI 服务能否正常访问")
    checking = c["checking"]

    # top-right retest button
    if checking:
        d = _btn_busy(d, *RETEST_RECT_L, "检测中…")
    elif c["hover"] == "retest":
        d = _btn_primary(img, *RETEST_RECT_L, "重新检测", hovered=True, font_size=13.5)
    else:
        d = _btn_ghost(d, *RETEST_RECT_L, "重新检测", hovered=False, font_size=13.5)

    rep = c["report"]
    items = _ai_items(rep) if rep else []
    d, kind = _checkup_hero(img, c, items)

    # ---------------- card A: exit traits ----------------
    ax, ay, aw, ah = 270, 234, 430, 214
    d = _card(img, ax, ay, aw, ah, 22, fill=(255, 255, 255, 250), outline=(238, 232, 251),
              shadow=22, blur=14, dy=6)
    _rr(d, ax + 20, ay + 16, 36, 36, 11, fill=(238, 233, 255))
    _ic_globe(d, ax + 38, ay + 33, (124, 102, 240), 0.72)
    _tx(d, ax + 66, ay + 34, "优选出口", F(16.5, bold=True), INK, "lm")
    if rep:
        flags = _report_flags(rep)
        rows = [
            ("IP 地址", _str(rep.get("ip"), "").strip() or "--", INK, True),
            ("地区", _region_label(rep), INK, True),
            ("线路类型", _str(rep.get("quality_label"), "").strip() or "--", INK, True),
        ]
        if flags:
            rows.append(("风险标记", "、".join(flags), (196, 62, 82), True))
        else:
            rows.append(("风险标记", "未发现标记", (12, 143, 103), True))
    else:
        rows = [("IP 地址", "--", MUTED, False), ("地区", "--", MUTED, False),
                ("线路类型", "--", MUTED, False), ("风险标记", "--", MUTED, False)]
    ry = ay + 70.0
    row_h = 34.0
    for i, (lab, val, col, bold) in enumerate(rows):
        if i:
            d.line([(S(ax + 24), S(ry - row_h / 2.0)), (S(ax + aw - 24), S(ry - row_h / 2.0))],
                   fill=(241, 237, 251, 255), width=S(1.1))
        _tx(d, ax + 26, ry, lab, F(12.3), (132, 122, 160), "lm")
        _tx(d, ax + aw - 24, ry, val, F(13, bold=bold), col, "rm", max_w=aw - 26 - 24 - 92)
        ry += row_h

    # ---------------- card C: local gateway ----------------
    cx_, cy_, cw, ch = 270, 462, 430, 138
    d = _card(img, cx_, cy_, cw, ch, 22, fill=(255, 255, 255, 250), outline=(238, 232, 251),
              shadow=22, blur=14, dy=6)
    gstate = c["gateway_state"]
    gtone = _tone(gstate[0])
    _rr(d, cx_ + 20, cy_ + 16, 36, 36, 11, fill=gtone["tile"])
    _ic_bolt(d, cx_ + 38, cy_ + 34, gtone["icon"], 0.72)
    _tx(d, cx_ + 66, cy_ + 34, "本地代理通道", F(16.5, bold=True), INK, "lm")
    _state_pill_right(d, cx_ + cw - 20, cy_ + 34, gstate, pad_x=11, h=26, max_text_w=100)
    if c["gateway_used"]:
        detail = gstate[2] or gstate[1]
        port_val = ("127.0.0.1:%d" % c["gateway_port"]) if c["gateway_port"] > 0 else "按需自动分配"
    else:
        detail = "当前其他流量走本机直连，未使用本地代理通道"
        port_val = "未启用"
    _tx(d, cx_ + 24, cy_ + 76, detail, F(12.3), INK_SOFT, "lm", max_w=cw - 48)
    d.line([(S(cx_ + 24), S(cy_ + 92)), (S(cx_ + cw - 24), S(cy_ + 92))], fill=(241, 237, 251, 255), width=S(1.1))
    _tx(d, cx_ + 24, cy_ + 110, "本地端口", F(12.3), (132, 122, 160), "lm")
    _tx(d, cx_ + cw - 24, cy_ + 110, port_val, F(12.8, bold=True), (57, 47, 92), "rm", max_w=270)

    # ---------------- card B: AI service availability ----------------
    bx, by, bw, bh = 716, 234, 434, 366
    d = _card(img, bx, by, bw, bh, 22, fill=(255, 255, 255, 250), outline=(238, 232, 251),
              shadow=22, blur=14, dy=6)
    _rr(d, bx + 20, by + 16, 36, 36, 11, fill=(226, 247, 238))
    _ic_sparkle(d, bx + 38, by + 34, (20, 162, 126), 0.78)
    _tx(d, bx + 66, by + 34, "AI 服务可用性", F(16.5, bold=True), INK, "lm")
    if items:
        ok_n = sum(1 for it in items if it["state"] == "supported")
        all_ok = ok_n == len(items)
        _right_pill(d, bx + bw - 20, by + 34, "可用 %d / %d" % (ok_n, len(items)), F(11.5, bold=True),
                    (12, 143, 103) if all_ok else (156, 101, 8),
                    (223, 247, 237) if all_ok else (255, 242, 214),
                    border=(177, 233, 212) if all_ok else (249, 220, 160), pad_x=11, h=26)
        area_top, area_bottom = by + 68.0, by + bh - 36.0
        avail = area_bottom - area_top
        n = len(items)
        row_h = min(82.0, avail / max(1, n)) if n <= 3 else max(44.0, min(64.0, avail / n))
        shown = items[: max(1, int(avail // max(row_h, 1.0)))]
        for i, it in enumerate(shown):
            ry = area_top + i * row_h
            cy = ry + row_h / 2.0 - 2.0
            label, tkey = _ai_state_style(it["state"])
            t = TONES[tkey]
            d.ellipse([S(bx + 24), S(cy - 8), S(bx + 40), S(cy + 8)], fill=t["bg"])
            d.ellipse([S(bx + 28.5), S(cy - 3.5), S(bx + 35.5), S(cy + 3.5)], fill=t["dot"])
            _tx(d, bx + 50, cy, it["name"], F(14.5, bold=True), (58, 48, 94), "lm", max_w=196)
            if it["ms"] > 0:
                _tx(d, bx + bw - 104, cy, "%d ms" % it["ms"], F(12.3), (128, 118, 156), "rm")
            _right_pill(d, bx + bw - 20, cy, label, F(12, bold=True), t["fg"], t["bg"], border=t["border"],
                        pad_x=12, h=26, dot=t["dot"])
            if i < len(shown) - 1:
                ly = ry + row_h - 2.0
                d.line([(S(bx + 24), S(ly)), (S(bx + bw - 20), S(ly))], fill=(241, 237, 251, 255), width=S(1.1))
        if len(items) > len(shown):
            _tx(d, bx + bw - 20, area_top + len(shown) * row_h + 6, "另有 %d 项未显示" % (len(items) - len(shown)),
                F(11.5), MUTED, "rm")
        _tx(d, bx + bw / 2.0, by + bh - 22, "仅展示本次实际检测的服务项 · 未列出的服务不计入可用性判断",
            F(11.3), (156, 146, 182), "mm", max_w=bw - 36)
    else:
        cxm, cym = bx + bw / 2.0, by + 68 + (bh - 68 - 36) / 2.0
        d.ellipse([S(cxm - 30), S(cym - 50), S(cxm + 30), S(cym + 10)], fill=(242, 238, 252))
        _tx(d, cxm, cym - 21, "?", F(24, bold=True), (150, 138, 190), "mm")
        if c["report_error"]:
            msg, sub = "AI 服务可用性尚未完成检测", "本次检测异常，请重新检测后再查看结果"
        elif rep:
            msg, sub = "本次体检未包含 AI 服务检测", "可在检测设置中启用 AI 服务可用性探测"
        else:
            msg, sub = "尚未完成体检", "重新检测后，这里会列出各 AI 服务的可用性"
        _tx(d, cxm, cym + 28, msg, F(14, bold=True), (108, 98, 144), "mm")
        _tx(d, cxm, cym + 50, sub, F(11.8), (154, 144, 180), "mm", max_w=bw - 40)

    # ---------------- error strip / footer ----------------
    errs = []
    if rep:
        errs = [str(e).strip() for e in _list(rep.get("errors")) if str(e).strip()]
    if c["report_error"]:
        errs = [c["report_error"]] + [e for e in errs if e != c["report_error"]]
    if errs:
        # Show only the concise technical detail here; the hero above already
        # carries the friendly explanation.
        details = []
        for e in errs:
            _summary, detail = _checkup_error_text(e)
            if detail and detail not in details:
                details.append(detail)
        ex, ey, ew, eh = 270, 614, 880, 40
        _rr(d, ex, ey, ew, eh, 14, fill=(255, 248, 238, 255), outline=(247, 218, 174, 255), width=S(1.2))
        d.ellipse([S(ex + 16), S(ey + 9), S(ex + 38), S(ey + 31)], fill=(255, 236, 208))
        _icon_bang(d, ex + 27, ey + 20, (190, 121, 20), 0.7)
        _tx(d, ex + 48, ey + 20, "检测详情：" + "；".join(details), F(12), (150, 96, 26), "lm", max_w=ew - 48 - 20)
    if not c["notice"]:
        _draw_footer(d, "所有检测均在本机发起 · 仅展示实际检测结果", c)
    return d


# ===========================================================================
# Page 4: activity 运行记录
# ===========================================================================


def _event_level(ev):
    lvl = _str(ev.get("level"), "info").strip().lower()
    return lvl if lvl in EVENT_COLORS else "info"


def _activity_events_view(events, low_h):
    """Return (visible events, badge label) for the recent-events card.

    Seven rows fit in the full-height card at the compact rhythm. Keeping the
    badge honest matters: earlier the page said "共 7 条" while drawing only six
    rows, and a long ring buffer was silently truncated without any hint.
    """
    events = list(events or [])
    max_n = 7 if low_h >= 418 else 5
    shown = events[:max_n]
    total = len(events)
    if not total:
        return shown, ""
    if total <= len(shown):
        return shown, "共 %d 条" % total
    return shown, "共 %d 条 · 显示最近 %d 条" % (total, len(shown))


def _render_activity(img, c):
    d = ImageDraw.Draw(img, "RGBA")
    _draw_header(d, "运行记录", "本次会话的实时流量与关键事件，只保存在本机内存中")
    sc = _stat_ctx(c)
    has = c["has_stats"]
    empty = (not c["enabled"]) or (not has)

    y = 104
    if empty:
        _rr(d, 270, 100, 880, 42, 14, fill=(242, 238, 255, 255), outline=(224, 215, 250, 255), width=S(1.2))
        d.ellipse([S(292), S(113), S(308), S(129)], fill=(224, 216, 255))
        _tx(d, 300, 121, "i", F(10.5, bold=True), (96, 78, 210), "mm")
        _tx(d, 320, 121, "分流未开启，开启后将在这里显示实时统计", F(13), (86, 74, 150), "lm")
        y = 152

    card_h = 106 if empty else 112
    stat_specs = [
        ("本次分流时长", _fmt_uptime(sc["uptime"]) if (c["enabled"] and has) else "--:--:--",
         "本次会话" if c["enabled"] else "分流未开启", (238, 233, 255), "clock", (124, 102, 240)),
        ("累计上传", _fmt_bytes(sc["up_bytes"]) if has else "0 B", "本次会话累计",
         (230, 242, 255), "up", (56, 122, 216)),
        ("累计下载", _fmt_bytes(sc["down_bytes"]) if has else "0 B", "本次会话累计",
         (255, 234, 236), "down", (216, 92, 110)),
        ("已处理连接", ("%d" % sc["conn_total"]) if has else "0",
         ("当前活动连接 %d" % sc["conn_active"]) if has else "当前活动连接 0",
         (224, 247, 238), "list", (22, 162, 126)),
    ]
    for i, (label, value, sub, tile_bg, icon, icon_col) in enumerate(stat_specs):
        x = 270 + i * 223
        d = _card(img, x, y, 211, card_h, 20, fill=(255, 255, 255, 250), outline=(238, 232, 251),
                  shadow=20, blur=13, dy=6)
        _rr(d, x + 16, y + 16, 28, 28, 9, fill=tile_bg)
        if icon == "clock":
            _ic_clock(d, x + 30, y + 30, icon_col, 0.58)
        elif icon == "up":
            _ic_arrow(d, x + 30, y + 30, icon_col, 0.6)
        elif icon == "down":
            _ic_arrow(d, x + 30, y + 30, icon_col, 0.6, down=True)
        else:
            _ic_list(d, x + 30, y + 30, icon_col, 0.58)
        _tx(d, x + 52, y + 30, label, F(12), (139, 128, 166), "lm")
        _tx(d, x + 18, y + 65, value, F(23.5 if len(value) <= 9 else 20.5, bold=True), INK, "lm", max_w=180)
        _tx(d, x + 18, y + card_h - 17, sub, F(11.3), (150, 140, 176), "lm", max_w=180)

    # ---------------- lower area: flow destinations + recent events ----------------
    low_y = 272 if empty else 230
    low_h = 648 - low_y
    left_w = 372

    d = _card(img, 270, low_y, left_w, low_h, 22, fill=(255, 255, 255, 250), outline=(238, 232, 251),
              shadow=22, blur=14, dy=6)
    _tx(d, 294, low_y + 32, "流量去向", F(17, bold=True), INK, "lm")
    _tx(d, 270 + left_w - 22, low_y + 33, "按连接数 · 三路合计", F(11.3), (156, 146, 182), "rm")

    ai_n = _class_conns(c, "ai")
    df_n = _class_conns(c, "default")
    dr_n = _class_conns(c, "direct")
    total = ai_n + df_n + dr_n
    cats = [
        (ai_n, "AI 流量", "经 %s" % c["mode_short"], (124, 102, 240)),
        (df_n, "其他流量", "经 %s" % ("本地代理通道" if c["gateway_used"] else "本机直连"), (64, 170, 235)),
        (dr_n, "直连站点", "本机直连 · 保持原有路径", (52, 196, 152)),
    ]
    ry0 = low_y + 62.0
    footer_h = 44.0
    row_h = (low_h - 62.0 - footer_h) / 3.0
    for i, (cnt, label, detail, col) in enumerate(cats):
        ry = ry0 + i * row_h
        d.ellipse([S(295), S(ry + 7.5), S(305), S(ry + 17.5)], fill=col)
        _tx(d, 313, ry + 13, label, F(13.5, bold=True), (60, 50, 96), "lm")
        pct = (cnt / float(total)) if total > 0 else 0.0
        right_txt = ("%d 个 · %d%%" % (cnt, int(round(pct * 100)))) if total > 0 else "0 个 · 0%"
        _tx(d, 270 + left_w - 24, ry + 13, right_txt, F(12.3, bold=True), (88, 76, 128), "rm")
        track_x, track_w, track_y, bar_h = 294.0, left_w - 48.0, ry + 28.0, 10.0
        _rr(d, track_x, track_y, track_w, bar_h, 5, fill=(238, 234, 248))
        if total > 0 and cnt > 0:
            fw = max(bar_h, track_w * pct)
            _rr(d, track_x, track_y, fw, bar_h, 5, fill=col)
            d.ellipse([S(track_x + 2), S(track_y + 2), S(track_x + 6), S(track_y + 6)], fill=(255, 255, 255, 110))
        _tx(d, 294, ry + 55, detail, F(11.5), (148, 138, 174), "lm", max_w=left_w - 48)
    fy = low_y + low_h - 22
    d.line([(S(294), S(fy - 18)), (S(270 + left_w - 24), S(fy - 18))], fill=(240, 235, 250, 255), width=S(1.1))
    _tx(d, 294, fy, "三路合计 %d 个连接" % total, F(12, bold=True), (96, 84, 136), "lm")
    _tx(d, 270 + left_w - 24, fy, "当前活动 %d" % (sc["conn_active"] if has else 0), F(12),
        (139, 128, 166), "rm")

    # events card (events are newest-first: take events[:N] in order)
    ex = 270 + left_w + 14
    ew = 1150 - ex
    d = _card(img, ex, low_y, ew, low_h, 22, fill=(255, 255, 255, 250), outline=(238, 232, 251),
              shadow=22, blur=14, dy=6)
    _tx(d, ex + 24, low_y + 32, "最近事件", F(17, bold=True), INK, "lm")
    evs, badge = _activity_events_view(c["events"], low_h)
    if badge:
        _right_pill(d, ex + ew - 22, low_y + 32, badge, F(11.3, bold=True),
                    (104, 92, 148), (242, 239, 250), border=(228, 222, 242), pad_x=11, h=24)
    if evs:
        area_top, area_bottom = low_y + 58.0, low_y + low_h - 12.0
        erh = min(58.0, (area_bottom - area_top) / len(evs))
        compact = erh < 52.0
        title_dy = 15.5 if compact else 17.0
        detail_dy = 33.5 if compact else 38.0
        for i, ev in enumerate(evs):
            ry = area_top + i * erh
            cy = ry + title_dy
            col, bg = EVENT_COLORS[_event_level(ev)]
            d.ellipse([S(ex + 23), S(cy - 9), S(ex + 41), S(cy + 9)], fill=bg)
            d.ellipse([S(ex + 28), S(cy - 4), S(ex + 36), S(cy + 4)], fill=col)
            title = _str(ev.get("title"), "").strip() or "事件"
            ts_raw = ev.get("ts") if ev.get("ts") is not None else ev.get("time")
            _tx(d, ex + 51, cy, title, F(13.5, bold=True), (58, 48, 94), "lm", max_w=ew - 51 - 24 - 82)
            _tx(d, ex + ew - 24, cy, _fmt_clock(ts_raw), F(11.3), (160, 150, 186), "rm")
            detail = _str(ev.get("detail"), "").strip()
            if detail:
                _tx(d, ex + 51, ry + detail_dy, detail, F(11.3 if compact else 11.5), (137, 127, 164), "lm", max_w=ew - 51 - 26)
            if i < len(evs) - 1:
                ly = ry + erh - 2.0
                d.line([(S(ex + 51), S(ly)), (S(ex + ew - 24), S(ly))], fill=(241, 237, 251, 255), width=S(1.1))
    else:
        cxm, cym = ex + ew / 2.0, low_y + 58 + (low_h - 58) / 2.0
        d.ellipse([S(cxm - 28), S(cym - 44), S(cxm + 28), S(cym + 12)], fill=(242, 238, 252))
        _ic_clock(d, cxm, cym - 16, (146, 134, 186), 0.9)
        _tx(d, cxm, cym + 30, "暂无事件记录", F(14, bold=True), (108, 98, 144), "mm")
        _tx(d, cxm, cym + 52, "关键操作与状态变化会显示在这里", F(11.8), (154, 144, 180), "mm")

    if not c["notice"]:
        _draw_footer(d, "统计数据仅保存在本机内存，关闭软件后清空", c)
    return d


# ===========================================================================
# Page 5: settings 偏好设置
# ===========================================================================


def _group_label(d, x, y, text):
    _rr(d, x, y - 7, 4, 14, 2, fill=(126, 106, 242))
    _tx(d, x + 13, y, text, F(14, bold=True), (112, 100, 150), "lm")


def _row_sep(d, x, y, w):
    d.line([(S(x + 64), S(y)), (S(x + w - 22), S(y))], fill=(240, 236, 250, 255), width=S(1.1))


def _settings_row(d, x, y, w, h, *, icon, tile_bg, title, subtitle=None, value=None,
                  switch=None, hovered=False):
    if hovered:
        _rr(d, x + 6, y + 3, w - 12, h - 6, 14, fill=(245, 241, 255, 255))
    cy = y + h / 2.0
    _rr(d, x + 20, cy - 16, 32, 32, 10, fill=tile_bg)
    icon(d, x + 36, cy)
    if switch is None:
        if subtitle:
            _tx(d, x + 64, cy - 9, title, F(14.3, bold=True), INK, "lm", max_w=w - 64 - 250)
            _tx(d, x + 64, cy + 11, subtitle, F(11.3), (148, 138, 174), "lm", max_w=w - 64 - 250)
            _tx(d, x + w - 22, cy, value or "", F(12.8, bold=hovered),
                (101, 82, 226) if hovered else (96, 86, 130), "rm", max_w=210)
        else:
            _tx(d, x + 64, cy, title, F(14.3, bold=True), INK, "lm", max_w=w - 64 - 250)
            _tx(d, x + w - 22, cy, value or "", F(12.8), (96, 86, 130), "rm", max_w=210)
    else:
        _tx(d, x + 64, cy - 9, title, F(14.3, bold=True), INK, "lm", max_w=w - 64 - 120)
        _tx(d, x + 64, cy + 11, subtitle or "", F(11.3), (148, 138, 174), "lm", max_w=w - 64 - 120)
        _switch(d, x + w - 22, cy, bool(switch))


def _render_settings(img, c):
    d = ImageDraw.Draw(img, "RGBA")
    hover = c["hover"] or ""
    _draw_header(d, "设置", "常用选项一目了然；线路与账号等详细配置在「设置向导」中完成")
    cx0, cw = SETTINGS_COL_X, SETTINGS_COL_W

    # ---------------- 通用 ----------------
    _group_label(d, cx0, 116, "通用")
    d = _card(img, cx0, 130, cw, 140, 22, fill=(255, 255, 255, 250), outline=(238, 232, 251),
              shadow=24, blur=16, dy=7)
    _row_sep(d, cx0, 200, cw)
    _settings_row(d, cx0, 130, cw, 70,
                  icon=lambda dd, cx, cy: _ic_moon(dd, cx, cy, (124, 102, 240), (238, 233, 255), 0.8),
                  tile_bg=(238, 233, 255), title="外观", value=_theme_label(c["theme"]))
    _settings_row(d, cx0, 200, cw, 70,
                  icon=lambda dd, cx, cy: _ic_bolt(dd, cx, cy, (222, 144, 42), 0.68),
                  tile_bg=(255, 240, 220), title="启动方式",
                  subtitle="不常驻后台，不在开机时自动启动", value="按需唤起")

    # ---------------- 分流与网络 ----------------
    _group_label(d, cx0, 304, "分流与网络")
    d = _card(img, cx0, 320, cw, 248, 22, fill=(255, 255, 255, 250), outline=(238, 232, 251),
              shadow=24, blur=16, dy=7)
    for sy in (382, 444, 506):
        _row_sep(d, cx0, sy, cw)
    _settings_row(d, cx0, 320, cw, 62,
                  icon=lambda dd, cx, cy: _ic_sparkle(dd, cx, cy, (124, 102, 240), 0.72),
                  tile_bg=(238, 233, 255), title="分流模式",
                  subtitle=("身份相关与未知外网默认走优选出口；仅直连与纯媒体绕行"
                            if c["route_mode"] == "identity"
                            else "AI 域名走优选出口，其余流量按默认规则"),
                  value=c["route_label"] + "  →", hovered=(hover == "settings_mode"))
    _settings_row(d, cx0, 382, cw, 62,
                  icon=lambda dd, cx, cy: _ic_globe(dd, cx, cy, (62, 146, 234), 0.68),
                  tile_bg=(230, 243, 255),
                  title=("身份与 AI 出口" if c["route_mode"] == "identity" else "AI 流量出口"),
                  value=c["mode_short"])
    if not c["gateway_used"]:
        port_text = "未启用"
    elif c["gateway_port"] > 0:
        port_text = "127.0.0.1:%d" % c["gateway_port"]
    else:
        port_text = "按需自动分配"
    _settings_row(d, cx0, 444, cw, 62,
                  icon=lambda dd, cx, cy: _ic_hash(dd, cx, cy, (22, 150, 150), 0.68),
                  tile_bg=(225, 246, 244), title="本地代理端口", value=port_text)
    close_on = c["close_action"] == "tray"
    close_sub = ("关闭后留在系统托盘，分流继续运行" if close_on
                 else "关闭窗口即断开分流并退出程序")
    _settings_row(d, cx0, 506, cw, 62,
                  icon=lambda dd, cx, cy: _ic_window(dd, cx, cy, (222, 104, 146), 0.72),
                  tile_bg=(250, 231, 240), title="关闭窗口时", subtitle=close_sub,
                  switch=close_on, hovered=(hover == "settings_close"))

    # ---------------- shortcut to the complete wizard ----------------
    # Common switches stay one click away; line/account/port details live in
    # the full wizard. The whole callout is clickable and uses the same
    # "open_settings" action as the button on the About page.
    gx, gy, gw, gh = SETTINGS_GUIDE_RECT_L
    hov = hover == "open_settings"
    _card(img, gx, gy, gw, gh, 20, fill=(248, 245, 255, 250), outline=(224, 215, 250),
          shadow=24 if hov else 16, blur=14, dy=6)
    _shadow_rr(img, gx + 18, gy + 15, 36, 36, 12, (112, 92, 236, 60), 8, 4)
    _grad_rr(img, gx + 18, gy + 15, 36, 36, 12, (160, 140, 255), (104, 84, 242))
    d = ImageDraw.Draw(img, "RGBA")
    _draw_nav_icon(d, "setup", gx + 36, gy + 33, WHITE, (128, 108, 248))
    _tx(d, gx + 66, gy + 23, "还需要配置出口、账号或本地端口？", F(14.2, bold=True), INK, "lm",
        max_w=gw - 66 - 190)
    _tx(d, gx + 66, gy + 44, "打开完整设置向导，保存后自动重新校验，无需重启",
        F(11.4), (124, 114, 152), "lm", max_w=gw - 66 - 190)
    d = _btn_primary(img, gx + gw - 20 - 156, gy + (gh - 38) / 2.0, 156, 38,
                     "打开完整设置向导", hovered=hov, font_size=12.3, icon="arrow")

    if not c["notice"]:
        _draw_footer(d, "设置保存在本机 · 即改即生效的选项会立即重新校验", c)
    return d


# ===========================================================================
# Page 6: about 帮助与关于
# ===========================================================================


FAQ_ITEMS = [
    ("分流开启失败怎么办？",
     "首页底部会给出原因；按提示连接本地代理或切换可用节点后重试，也可在「网络体检」查看出口与 AI 可用性。"),
    ("端口显示“按需自动分配”？",
     "分流未开启时不占用端口；开启时自动选择端口并显示实际监听地址，且只绑定 127.0.0.1。"),
    ("关闭窗口会断网吗？",
     "默认仅收起到系统托盘，分流继续运行；可在「设置」里切换为关闭窗口即断开并退出。"),
    ("我的节点 / IP / 代理会被上传吗？",
     "所有检测与分流均在本机完成；公开仓库仅含去敏示例配置，真实凭据只保存在你的电脑上。"),
]
STEPS = [
    ("完成设置", "从左侧「设置向导」开始配置"),
    ("打开分流", "点击首页左上角开关卡片即可启用"),
    ("正常使用", "AI 流量走优选出口，关闭窗口可留在托盘"),
]


def _render_about(img, c):
    d = ImageDraw.Draw(img, "RGBA")
    hover = c["hover"] or ""
    version = _str(getattr(core, "APP_VERSION", ""), "")
    _draw_header(d, "帮助与关于", "三步了解如何使用，以及常见问题")

    # ---------------- brand hero ----------------
    d = _gfcard(img, 270, 98, 880, 122, 24, (248, 245, 255), (234, 228, 255),
                outline=(255, 255, 255, 235), shadow=26, blur=16, dy=7,
                shadow_color=(124, 102, 224))
    _glass(img, 270, 98, 880, 122, 24, [(812, 0, 130, 32), (640, 122, 100, 18)])
    d = ImageDraw.Draw(img, "RGBA")
    _shadow_rr(img, 296, 125, 68, 68, 21, (112, 92, 236, 92), 12, 6)
    d = _grad_rr(img, 296, 125, 68, 68, 21, (164, 142, 255), (100, 80, 240))
    _rr(d, 296, 125, 68, 68, 21, outline=(255, 255, 255, 96), width=S(1.3))
    B._draw_brand_icon(d, 330, 159, WHITE)
    _tx(d, 386, 143, "AI 串联开关", F(23, bold=True), INK, "lm")
    name_w = _textlen(d, "AI 串联开关", F(23, bold=True))
    _pill_at(d, 386 + name_w + 12, 144, "v%s" % version, F(11.3, bold=True), (96, 78, 214),
             (238, 233, 255), border=(218, 208, 250), pad_x=10, h=24)
    _tx(d, 386, 172, "轻量 · 按需 · 只把 AI 流量交给更合适的出口", F(13), INK_SOFT, "lm", max_w=730)
    _tx(d, 386, 195, "仅本机回环监听 · 按需启用系统代理 · 无遥测上传", F(11.5), (150, 140, 178), "lm",
        max_w=730)

    # ---------------- three steps ----------------
    _group_label(d, 270, 246, "三步开始使用")
    for i, (title, desc) in enumerate(STEPS):
        x = 270 + i * 298
        d = _card(img, x, 260, 284, 92, 20, fill=(255, 255, 255, 250), outline=(238, 232, 251),
                  shadow=20, blur=13, dy=6)
        _soft_ellipse(img, x + 31, 260 + 28, 12, 10, (112, 92, 236, 80), 8)
        d = _grad_circle(img, x + 31, 260 + 27, 13, (160, 140, 255), (104, 84, 244))
        _tx(d, x + 31, 260 + 26.5, str(i + 1), F(12.5, bold=True), WHITE, "mm")
        _tx(d, x + 53, 260 + 27, title, F(14.5, bold=True), INK, "lm", max_w=214)
        _tx(d, x + 18, 260 + 64, desc, F(11.4), (134, 124, 160), "lm", max_w=250)

    # ---------------- FAQ ----------------
    _group_label(d, 270, 370, "常见问题")
    for i, (q, a) in enumerate(FAQ_ITEMS):
        y = 380 + i * 57
        d = _card(img, 270, y, 880, 52, 16, fill=(255, 255, 255, 244), outline=(238, 233, 250),
                  shadow=14, blur=10, dy=4)
        _tx(d, 292, y + 16.5, q, F(13.6, bold=True), (52, 42, 92), "lm", max_w=834)
        _tx(d, 292, y + 35.5, a, F(11.4), (124, 114, 152), "lm", max_w=838)

    # ---------------- actions ----------------
    d = _btn_primary(img, *ABOUT_SETTINGS_RECT_L, "打开设置向导", hovered=(hover == "open_settings"),
                     font_size=13.5)
    d = _btn_ghost(d, *ABOUT_GITHUB_RECT_L, "访问项目主页", hovered=(hover == "open_github_public"),
                   font_size=13.5, icon="ext")
    if not c["notice"]:
        _draw_footer(d, "MIT License · 本地工具，无遥测上传", c)
    return d


# ===========================================================================
# Page 5: setup 设置向导（内嵌完整设置页，绝不新建窗口）
# ===========================================================================
SETUP_FIELD_IDS = ("upstream_host", "upstream_port", "upstream_user", "upstream_pwd",
                   "expected_ip", "gw_host", "gw_port")
SETUP_FIELD_META = {
    "upstream_host": ("上游地址", "IP 或域名，例如 203.0.113.10"),
    "upstream_port": ("上游端口", "1–65535"),
    "upstream_user": ("用户名", "代理认证用户名，可留空"),
    "upstream_pwd": ("密码", "未设置（点击后输入）"),
    "expected_ip": ("期望出口 IP（可选）", "用于校验出口身份"),
    "gw_host": ("本地代理地址", "例如 127.0.0.1"),
    "gw_port": ("本地代理端口", "例如 65532"),
}
SETUP_MODE_IDS = ("upstream", "gateway", "direct")
SETUP_MODE_META = {
    "upstream": ("专用出口", "你的上游节点", "sparkle"),
    "gateway": ("本地代理", "前置代理端口", "bolt"),
    "direct": ("直连", "无需填写", "globe"),
}
SETUP_DEFAULT_OPTIONS = (("gateway", "本地代理通道"), ("direct", "本机直连"))
SETUP_CLOSE_OPTIONS = (("tray", "最小化到托盘"), ("disconnect_exit", "断开并退出"))

# ---- logical geometry (design coords; scaled for output by to_canvas_rect) ----
SETUP_CARD_A_L = (270, 92, 556, 416)
SETUP_MODE_RECTS_L = {"upstream": (286, 170, 170, 58), "gateway": (463, 170, 170, 58),
                      "direct": (640, 170, 170, 58)}
SETUP_TEST_RECT_L = (732, 107, 78, 28)
SETUP_CARD_B_L = (844, 92, 306, 126)
SETUP_DEFAULT_RECTS_L = {"gateway": (858, 132, 278, 36), "direct": (858, 172, 278, 36)}
SETUP_CARD_C_L = (844, 230, 306, 142)
SETUP_CLOSE_RECTS_L = {"tray": (858, 272, 278, 36), "disconnect_exit": (858, 312, 278, 36)}
SETUP_INFO_CARD_L = (844, 384, 306, 184)
SETUP_NOTE_UPSTREAM_L = (552, 404, 258, 78)
SETUP_NOTE_GATEWAY_L = (286, 322, 524, 92)
SETUP_NOTE_DIRECT_L = (286, 246, 524, 126)
SETUP_TIP_RECT_L = (270, 520, 556, 44)
SETUP_CANCEL_RECT_L = (270, 584, 112, 44)
SETUP_SAVE_RECT_L = (394, 584, 200, 44)


def _setup_field_layout(mode):
    """{field_id: (x, label_y, w)} for the active exit mode (logical coords)."""
    if mode == "upstream":
        # Reserve room for a validation hint under each field row:
        # 246 -> hint at 308 -> next label 334 -> next hint at 396 -> label 420.
        # The earlier 76px rhythm made a red hint visually collide with the
        # following row's label whenever both rows had errors.
        return {
            "upstream_host": (286, 246, 344),
            "upstream_port": (642, 246, 168),
            "upstream_user": (286, 334, 254),
            "upstream_pwd": (552, 334, 258),
            "expected_ip": (286, 420, 254),
        }
    if mode == "gateway":
        return {"gw_host": (286, 246, 344), "gw_port": (642, 246, 168)}
    return {}


def _setup_field_rects(c):
    """Ordered {field_id: logical rect (x, y, w, h)} of the visible input boxes."""
    out = {}
    for fid, (x, ly, w) in _setup_field_layout(c["ai_mode"]).items():
        out[fid] = (x, ly + 12, w, 38)
    return out


def _setup_test_action(c):
    return {"upstream": "test_upstream", "gateway": "test_gateway", "direct": "test_direct"}.get(c["ai_mode"], "test_upstream")


def _setup_default_key(c):
    if c["routing_default"] in ("gateway", "direct"):
        return c["routing_default"]
    return "gateway" if c["gateway_used"] else "direct"


def _setup_icon(d, kind, cx, cy, col, k=0.82):
    if kind == "sparkle":
        _ic_sparkle(d, cx, cy, col, k)
    elif kind == "bolt":
        _ic_bolt(d, cx, cy, col, k)
    elif kind == "globe":
        _ic_globe(d, cx, cy, col, k)
    elif kind == "shield":
        _ic_shield(d, cx, cy, col, col, k)
    else:
        _ic_info(d, cx, cy, col, col, k)


def _setup_choice(d, x, y, w, h, label, selected, hovered):
    _rr(d, x, y, w, h, 12,
        fill=(240, 235, 255) if selected else ((248, 246, 255) if hovered else (252, 251, 255)),
        outline=(160, 142, 250) if selected else ((196, 182, 248) if hovered else (232, 226, 248)),
        width=S(1.25 if selected else 1.0))
    cx, cy = x + 19, y + h / 2.0
    if selected:
        d.ellipse([S(cx - 7.5), S(cy - 7.5), S(cx + 7.5), S(cy + 7.5)], outline=VIOLET, width=S(1.9))
        d.ellipse([S(cx - 3.4), S(cy - 3.4), S(cx + 3.4), S(cy + 3.4)], fill=VIOLET)
    else:
        d.ellipse([S(cx - 7.5), S(cy - 7.5), S(cx + 7.5), S(cy + 7.5)], outline=(196, 186, 222), width=S(1.6))
    _tx(d, x + 36, cy - 0.5, label, F(12.6, bold=selected),
        (72, 54, 178) if selected else (72, 62, 108), "lm", max_w=w - 46)


def _setup_note(d, x, y, w, h, icon, title, lines):
    _rr(d, x, y, w, h, 16, fill=(249, 247, 255), outline=(234, 228, 250), width=S(1.1))
    # Centre the whole title + body block inside the card, with explicit
    # breathing room above the first and below the last baseline. Fixed offsets
    # used to put the second line right on the bottom border of 64px cards.
    count = max(1, len(lines))
    block_h = 37.0 + 18.0 * (count - 1)
    top = max(8.0, (h - block_h) / 2.0)
    ty = y + top + 8.0
    ly = y + top + 29.0
    d.ellipse([S(x + 14), S(y + h / 2.0 - 15), S(x + 44), S(y + h / 2.0 + 15)], fill=(236, 232, 255))
    _setup_icon(d, icon, x + 29, y + h / 2.0, VIOLET)
    _tx(d, x + 54, ty, title, F(12.6, bold=True), (62, 52, 100), "lm", max_w=w - 70)
    for i, line in enumerate(lines):
        _tx(d, x + 54, ly + i * 18, line, F(10.6), (126, 116, 154), "lm", max_w=w - 70)


def _setup_field(d, c, fid, x, label_y, w):
    label, placeholder = SETUP_FIELD_META[fid]
    form = c["setup_form"]
    raw = _str(form.get(fid, ""), "")
    active = c["setup_field"] == fid
    hint = c["setup_hints"].get(fid, "")
    hovered = c["hover"] == "field:" + fid
    if fid == "upstream_pwd":
        # never reveal the secret, not even its length; dots only
        shown = "•" * 8 if raw else ""
        empty_hint = "未设置（点击后输入）" if not raw else ""
    else:
        shown = raw
        empty_hint = placeholder
    _tx(d, x, label_y, label, F(11.2, bold=True), (96, 86, 130), "lm", max_w=w)
    by = label_y + 12
    if hint:
        fill, border = (255, 252, 252), (226, 112, 132)
    elif active:
        fill, border = (255, 255, 255), VIOLET
    elif hovered:
        fill, border = (255, 255, 255), (186, 172, 248)
    else:
        fill, border = (249, 248, 255), (226, 220, 244)
    _rr(d, x, by, w, 38, 13, fill=fill, outline=border, width=S(1.9 if active else 1.25))
    if active:
        _rr(d, x + 3, by + 3, w - 6, 32, 10, outline=(226, 220, 252), width=S(1.0))
    tf = F(13)
    if shown:
        _tx(d, x + 13, by + 18.5, shown, tf, (48, 38, 90) if not active else (38, 28, 80), "lm",
            max_w=w - (46 if active else 26))
        if active:
            tw = _textlen(d, _fit(d, shown, tf, w - 46), tf)
            cx_ = min(x + 13 + tw + 4, x + w - 12)
            d.line([(S(cx_), S(by + 10)), (S(cx_), S(by + 28))], fill=VIOLET, width=S(1.7))
    else:
        _tx(d, x + 13, by + 18.5, empty_hint, tf, (168, 158, 192), "lm", max_w=w - 26)
        if active:
            d.line([(S(x + 15), S(by + 10)), (S(x + 15), S(by + 28))], fill=VIOLET, width=S(1.7))
    if hint:
        _tx(d, x + 2, by + 50, hint, F(10.5), (214, 78, 104), "lm", max_w=w - 2)


def _render_setup(img, c):
    d = ImageDraw.Draw(img, "RGBA")
    hover = c["hover"] or ""
    mode = c["ai_mode"]
    _draw_header(d, "设置向导", "分流设置 · 配置 AI 出口、其他流量走向与关闭行为，保存后立即生效")
    _right_pill(d, 1150, 58, "本机保存 · 立即生效", F(11.3, bold=True), (96, 78, 214), (238, 233, 255),
                border=(218, 208, 250), pad_x=13, h=28)

    # ------------------------------------------------------------- card A
    ax, ay, aw, ah = SETUP_CARD_A_L
    d = _card(img, ax, ay, aw, ah, 22, fill=(255, 255, 255, 250), outline=(238, 232, 251),
              shadow=22, blur=15, dy=7)
    _shadow_rr(img, ax + 16, ay + 14, 34, 34, 11, (112, 92, 236, 60), 8, 4)
    d = _grad_rr(img, ax + 16, ay + 14, 34, 34, 11, (160, 140, 255), (104, 84, 242))
    _ic_sparkle(d, ax + 33, ay + 31, WHITE, 0.74)
    _tx(d, ax + 62, ay + 24, "AI 流量出口", F(16.5, bold=True), INK, "lm")
    _tx(d, ax + 62, ay + 44, "AI 服务（Gemini / ChatGPT / Claude 等）的访问路径", F(11), (142, 132, 170), "lm",
        max_w=390)
    # test button (dynamic target by mode)
    ta = _setup_test_action(c)
    tx_, ty_, tw_, th_ = SETUP_TEST_RECT_L
    t_hov = hover == ta
    _rr(d, tx_, ty_, tw_, th_, th_ / 2.0, fill=(240, 235, 255) if t_hov else (252, 251, 255),
        outline=(176, 160, 250) if t_hov else (212, 200, 250), width=S(1.2))
    test_label = {"upstream": "测试出口", "gateway": "测试通道", "direct": "测试直连"}.get(mode, "测试")
    _tx(d, tx_ + tw_ / 2.0, ty_ + th_ / 2.0 - 0.5, test_label, F(11.3, bold=True),
        (88, 68, 214) if t_hov else (112, 92, 228), "mm")

    # exit-mode cards
    for m in SETUP_MODE_IDS:
        x, y, w, h = SETUP_MODE_RECTS_L[m]
        sel, hov = (mode == m), (hover == "pick_mode:" + m)
        label, sub, icon = SETUP_MODE_META[m]
        if sel:
            _shadow_rr(img, x, y, w, h, 16, (112, 92, 236, 76 if hov else 60), 10, 5)
            d = _grad_rr(img, x, y, w, h, 16, (162, 142, 255), (100, 80, 242))
            _rr(d, x, y, w, h, 16, outline=(255, 255, 255, 70), width=S(1.1))
            lc, sc, ic, tile = WHITE, (230, 224, 255), VIOLET, (255, 255, 255)
        else:
            _rr(d, x, y, w, h, 16, fill=(247, 243, 255) if hov else (251, 250, 255),
                outline=(186, 172, 248) if hov else (231, 225, 248), width=S(1.2))
            lc, sc, ic, tile = (62, 52, 100), (142, 132, 170), VIOLET, (236, 231, 255)
        d.ellipse([S(x + 11), S(y + h / 2.0 - 13), S(x + 37), S(y + h / 2.0 + 13)], fill=tile)
        _setup_icon(d, icon, x + 24, y + h / 2.0, ic, 0.7)
        _tx(d, x + 45, y + 21, label, F(13, bold=True), lc, "lm", max_w=w - 54)
        _tx(d, x + 45, y + 39, sub, F(9.8), sc, "lm", max_w=w - 54)

    # fields / note panels
    fl = _setup_field_layout(mode)
    for fid, (fx, fly, fw) in fl.items():
        _setup_field(d, c, fid, fx, fly, fw)
    if mode == "upstream":
        _setup_note(d, *SETUP_NOTE_UPSTREAM_L, "info", "期望出口 IP 有什么用？",
                    ["留空不校验；填写后与检测到的", "出口 IP 比对，不一致会提示。"])
    elif mode == "gateway":
        _setup_note(d, *SETUP_NOTE_GATEWAY_L, "bolt", "本地代理通道",
                    ["分流流量会转发到上面填写的地址与端口。",
                     "保存后会自动检测该端口是否可达，无需重启。"])
    else:
        _setup_note(d, *SETUP_NOTE_DIRECT_L, "globe", "直接使用本机网络",
                    ["无需填写上游地址或账号信息。",
                     "适合当前网络已经可以正常访问 AI 服务的场景。",
                     "其他流量走向仍按右侧的设置执行。"])

    # tip strip under card A
    px, py, pw, ph = SETUP_TIP_RECT_L
    _rr(d, px, py, pw, ph, 15, fill=(247, 244, 255), outline=(232, 226, 250), width=S(1.1))
    d.ellipse([S(px + 14), S(py + 13.5), S(px + 31), S(py + 30.5)], fill=(232, 226, 255))
    _ic_check_mark(d, px + 22.5, py + 22, VIOLET, 0.62, lw=2.0)
    _tx(d, px + 40, py + ph / 2.0 - 0.5, "密码只以圆点显示；所有配置仅保存在本机，不会上传。", F(11.4),
        (104, 92, 140), "lm", max_w=pw - 54)

    # ------------------------------------------------------------- card B
    bx, by, bw, bh = SETUP_CARD_B_L
    d = _card(img, bx, by, bw, bh, 22, fill=(255, 255, 255, 250), outline=(238, 232, 251),
              shadow=20, blur=14, dy=6)
    d.ellipse([S(bx + 14), S(by + 13), S(bx + 44), S(by + 43)], fill=(226, 240, 255))
    _ic_globe(d, bx + 29, by + 28, (70, 130, 232), 0.72)
    _tx(d, bx + 54, by + 27, "其他流量走向", F(15, bold=True), INK, "lm", max_w=bw - 70)
    dcur = _setup_default_key(c)
    for key, lab in SETUP_DEFAULT_OPTIONS:
        rx, ry, rw, rh = SETUP_DEFAULT_RECTS_L[key]
        _setup_choice(d, rx, ry, rw, rh, lab, dcur == key, hover == "pick_default:" + key)

    # ------------------------------------------------------------- card C
    cx0, cy0, cw0, ch0 = SETUP_CARD_C_L
    d = _card(img, cx0, cy0, cw0, ch0, 22, fill=(255, 255, 255, 250), outline=(238, 232, 251),
              shadow=20, blur=14, dy=6)
    d.ellipse([S(cx0 + 14), S(cy0 + 13), S(cx0 + 44), S(cy0 + 43)], fill=(250, 231, 244))
    _ic_window(d, cx0 + 29, cy0 + 28, (146, 108, 226), 0.74)
    _tx(d, cx0 + 54, cy0 + 27, "关闭窗口时", F(15, bold=True), INK, "lm", max_w=cw0 - 70)
    ccur = c["close_action"]
    for key, lab in SETUP_CLOSE_OPTIONS:
        rx, ry, rw, rh = SETUP_CLOSE_RECTS_L[key]
        _setup_choice(d, rx, ry, rw, rh, lab, ccur == key, hover == "pick_close:" + key)

    # ------------------------------------------------------------- local-save info card
    dx0, dy0, dw0, dh0 = SETUP_INFO_CARD_L
    d = _card(img, dx0, dy0, dw0, dh0, 22, fill=(255, 255, 255, 250), outline=(238, 232, 251),
              shadow=20, blur=14, dy=6)
    _tx(d, dx0 + 18, dy0 + 22, "本机保存 · 安心使用", F(11.6, bold=True), (120, 110, 152), "lm")
    info_rows = (
        ((234, 231, 255), (124, 102, 240), "check", "仅保存在本机", "配置写入本地设置文件，不会上传"),
        ((225, 246, 244), (22, 150, 150), "shield", "密码不回显", "界面只显示圆点，不展示明文"),
        ((255, 240, 220), (220, 144, 42), "clock", "保存后自动校验", "重新校验通道与出口，无需重启"),
    )
    for i, (tile, ic, glyph, title, sub) in enumerate(info_rows):
        ry = dy0 + 48 + i * 44
        d.ellipse([S(dx0 + 18), S(ry), S(dx0 + 48), S(ry + 30)], fill=tile)
        if glyph == "check":
            _ic_check_mark(d, dx0 + 33, ry + 15, ic, 0.68, 2.2)
        elif glyph == "shield":
            _ic_shield(d, dx0 + 33, ry + 15, ic, tile, 0.72)
        else:
            _ic_clock(d, dx0 + 33, ry + 15, ic, 0.7)
        _tx(d, dx0 + 58, ry + 8, title, F(12.2, bold=True), INK, "lm", max_w=dw0 - 74)
        _tx(d, dx0 + 58, ry + 24, sub, F(10.4), (142, 132, 170), "lm", max_w=dw0 - 74)

    # ------------------------------------------------------------- actions
    d = _btn_ghost(d, *SETUP_CANCEL_RECT_L, "取消", hovered=(hover == "cancel_settings"), font_size=13.5)
    d = _btn_primary(img, *SETUP_SAVE_RECT_L, "保存并应用", hovered=(hover == "save_settings"),
                     font_size=14.0)
    _tx(d, 1150, SETUP_SAVE_RECT_L[1] + 22, "保存后自动重新校验并重连，无需重启", F(11.5), MUTED, "rm",
        max_w=520)

    if not c["notice"]:
        _draw_footer(d, "所有配置仅保存在本机 · 密码不会在任何界面明文显示", c)
    return d


_RENDERERS = {
    "home": _render_home,
    "checkup": _render_checkup,
    "activity": _render_activity,
    "settings": _render_settings,
    "about": _render_about,
    "setup": _render_setup,
}


def _page_name(page, state):
    if isinstance(page, str) and page in _RENDERERS:
        return page
    if page is None or page == "":
        sp = state.get("page") if isinstance(state, dict) else None
        if isinstance(sp, str) and sp in _RENDERERS:
            return sp
    return "home"


# ===========================================================================
# Canvas mapping (1526x929) and public API
# ===========================================================================
def to_canvas_rect(rect, pad=True):
    """Map a logical design rect to canvas coordinates.

    Page content is drawn inside the padded frame (``pad=True``); the sidebar
    lives in the unpadded 0..SIDEBAR_W strip directly on the full canvas.
    """
    x, y, w, h = rect
    dx = PAD_X if pad else 0.0
    return (int(round((x + dx) * KX)), int(round(y * KY)),
            int(round(w * KX)), int(round(h * KY)))


def _to_canvas_pt(pt, pad=True):
    dx = PAD_X if pad else 0.0
    return (int(round((pt[0] + dx) * KX)), int(round(pt[1] * KY)))


def to_logical(x, y):
    """Map canvas (1526x929) coordinates back to logical design coordinates."""
    return (x / KX - PAD_X, y / KY)


# Public geometry: canvas (1526x929) coordinates, matching hit_action / action_rects.
NAV_RECTS = {nid: to_canvas_rect(r, pad=False) for nid, r in NAV_RECTS_L.items()}
POWER_CENTER = _to_canvas_pt(POWER_CENTER_L, pad=False)
POWER_HIT_R = int(round(POWER_HIT_R_L * (KX + KY) / 2.0))
POWER_RECT = to_canvas_rect(POWER_RECT_L, pad=False)
HELP_CENTER = _to_canvas_pt(HELP_CENTER_L)
HELP_HIT_R = int(round(HELP_HIT_R_L * (KX + KY) / 2.0))
NOTICE_RECT = to_canvas_rect(NOTICE_RECT_L)
NOTICE_BUTTON_RECT = to_canvas_rect(NOTICE_BUTTON_RECT_L)
BRAND_RECT = to_canvas_rect(BRAND_RECT_L, pad=False)
HOME_CARD_RECTS = (
    to_canvas_rect((HOME_CARD_X1, HOME_CARD_Y, HOME_CARD_W, HOME_CARD_H)),
    to_canvas_rect((HOME_CARD_X2, HOME_CARD_Y, HOME_CARD_W, HOME_CARD_H)),
)
RETEST_RECT = to_canvas_rect(RETEST_RECT_L)
SETTINGS_CLOSE_RECT = to_canvas_rect(SETTINGS_CLOSE_RECT_L)
SETTINGS_MODE_RECT = to_canvas_rect(SETTINGS_MODE_RECT_L)
SETTINGS_GUIDE_RECT = to_canvas_rect(SETTINGS_GUIDE_RECT_L)
ABOUT_SETTINGS_RECT = to_canvas_rect(ABOUT_SETTINGS_RECT_L)
ABOUT_GITHUB_RECT = to_canvas_rect(ABOUT_GITHUB_RECT_L)


def setup_field_rects(state):
    """Visible setup input boxes as {field_id: canvas rect (x, y, w, h)}."""
    c = _ctx(state)
    return {fid: to_canvas_rect(r) for fid, r in _setup_field_rects(c).items()}


def render_page(page, state):
    """Render one workbench page as a (1526, 929) RGB PIL image.

    Pure function: no network, disk, threads or sleeps. Pages are drawn in the
    1180x760 design space on the centre of a 1248x760 extended frame (matching
    background, no seam) and LANCZOS-scaled uniformly to (1526, 929). The
    static background is cached per supersampling scale; every call returns an
    independent image. Unknown ``page`` falls back to ``home`` (``None``/``""``
    reads ``state["page"]`` first). ``state`` may be any object; non-dict is
    treated as ``{}``.
    """
    c = _ctx(state)
    pg = _page_name(page, state)
    full = _background().copy()
    x0 = S(PAD_X)
    img = full.crop((x0, 0, x0 + S(DESIGN_W), S(DESIGN_H)))
    _RENDERERS[pg](img, c)
    if c["notice"]:
        _draw_notice(img, c["notice"], c["hover"])
    full.paste(img, (x0, 0))
    # The sidebar is part of the outer frame, not the padded page layer:
    # draw it directly on the full canvas so its 24px side margins are equal
    # and it never runs past the tinted sidebar boundary.
    _draw_sidebar(full, pg, c)
    return full.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")


def _in_rect(rect, x, y):
    rx, ry, rw, rh = rect
    return rx <= x < rx + rw and ry <= y < ry + rh


def _logical_actions(pg, c):
    """Clickable targets of a page as {action: logical rect}."""
    out = {}
    if pg == "home":
        out["power"] = POWER_RECT_L
        out["nav:about"] = HELP_RECT_L
    elif pg == "checkup":
        out["retest"] = RETEST_RECT_L
    elif pg == "settings":
        out["settings_mode"] = SETTINGS_MODE_RECT_L
        out["settings_close"] = SETTINGS_CLOSE_RECT_L
        out["open_settings"] = SETTINGS_GUIDE_RECT_L
    elif pg == "about":
        out["open_settings"] = ABOUT_SETTINGS_RECT_L
        out["open_github_public"] = ABOUT_GITHUB_RECT_L
    elif pg == "setup":
        for fid, rect in _setup_field_rects(c).items():
            out["field:" + fid] = rect
        for m in SETUP_MODE_IDS:
            out["pick_mode:" + m] = SETUP_MODE_RECTS_L[m]
        for key, _lab in SETUP_DEFAULT_OPTIONS:
            out["pick_default:" + key] = SETUP_DEFAULT_RECTS_L[key]
        for key, _lab in SETUP_CLOSE_OPTIONS:
            out["pick_close:" + key] = SETUP_CLOSE_RECTS_L[key]
        out[_setup_test_action(c)] = SETUP_TEST_RECT_L
        out["save_settings"] = SETUP_SAVE_RECT_L
        out["cancel_settings"] = SETUP_CANCEL_RECT_L
    if c["notice"]:
        out["dismiss_notice"] = NOTICE_BUTTON_RECT_L
    return out


def action_rects(page, state):
    """Clickable targets of the current page as {action: canvas rect (x,y,w,h)}.

    Canvas coordinates (1526x929), matching hit_action. Includes the notice
    button ("dismiss_notice") when a notice is present; sidebar navigation lives
    in NAV_RECTS. Home's "power" is the whole brand/status card (POWER_RECT).
    For "setup" it lists every visible input box ("field:<id>"), the mode /
    default-exit / close choices, the dynamic test button, "save_settings" and
    "cancel_settings".
    """
    c = _ctx(state)
    pg = _page_name(page, state)
    # "power" is the sidebar brand card (unpadded); all other actions belong
    # to the padded page layer.
    return {act: to_canvas_rect(rect, pad=(act != "power"))
            for act, rect in _logical_actions(pg, c).items()}


def hit_action(page, x, y, state):
    """Resolve a click at canvas (x, y) in 1526x929 into an action id, or None.

    ``x`` / ``y`` are canvas pixels (Tk event.x / event.y on a W x H canvas).
    Priority: notice dismiss button -> sidebar NAV_RECTS ("nav:<id>") -> page
    targets. On the home page the whole brand/status card is the power switch
    ("power", disabled while ``busy``); checkup's "retest" is disabled while
    ``checking``. Never raises for junk input.
    """
    c = _ctx(state)
    pg = _page_name(page, state)
    try:
        fx, fy = float(x), float(y)
    except Exception:
        return None
    if not (math.isfinite(fx) and math.isfinite(fy)):
        return None
    # Canvas -> logical coordinates. The sidebar uses the raw frame coords;
    # page content uses the padded page-layer coords.
    sx, sy = fx / KX, fy / KY
    fx = sx - PAD_X
    fy = sy
    if c["notice"] and _in_rect(NOTICE_BUTTON_RECT_L, fx, fy):
        return "dismiss_notice"
    for nid in NAV_ORDER:
        if _in_rect(NAV_RECTS_L[nid], sx, sy):
            return "nav:" + nid
    if pg == "home":
        if not c["busy"] and _in_rect(POWER_RECT_L, sx, sy):
            return "power"
        dx = fx - HELP_CENTER_L[0]
        dy = fy - HELP_CENTER_L[1]
        if dx * dx + dy * dy <= HELP_HIT_R_L * HELP_HIT_R_L:
            return "nav:about"
    elif pg == "checkup":
        if not c["checking"] and _in_rect(RETEST_RECT_L, fx, fy):
            return "retest"
    elif pg == "settings":
        if _in_rect(SETTINGS_MODE_RECT_L, fx, fy):
            return "settings_mode"
        if _in_rect(SETTINGS_CLOSE_RECT_L, fx, fy):
            return "toggle_close_action"
        if _in_rect(SETTINGS_GUIDE_RECT_L, fx, fy):
            return "open_settings"
    elif pg == "about":
        if _in_rect(ABOUT_SETTINGS_RECT_L, fx, fy):
            return "open_settings"
        if _in_rect(ABOUT_GITHUB_RECT_L, fx, fy):
            return "open_github_public"
    elif pg == "setup":
        for fid, rect in _setup_field_rects(c).items():
            if _in_rect(rect, fx, fy):
                return "field:" + fid
        for m in SETUP_MODE_IDS:
            if _in_rect(SETUP_MODE_RECTS_L[m], fx, fy):
                return "pick_mode:" + m
        for key, _lab in SETUP_DEFAULT_OPTIONS:
            if _in_rect(SETUP_DEFAULT_RECTS_L[key], fx, fy):
                return "pick_default:" + key
        for key, _lab in SETUP_CLOSE_OPTIONS:
            if _in_rect(SETUP_CLOSE_RECTS_L[key], fx, fy):
                return "pick_close:" + key
        if _in_rect(SETUP_TEST_RECT_L, fx, fy):
            return _setup_test_action(c)
        if _in_rect(SETUP_SAVE_RECT_L, fx, fy):
            return "save_settings"
        if _in_rect(SETUP_CANCEL_RECT_L, fx, fy):
            return "cancel_settings"
    return None
