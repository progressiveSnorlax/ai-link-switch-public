# -*- coding: utf-8 -*-
"""AI 串联开关 — Tkinter shell with a Pillow-rendered, glossy dark control panel."""
from __future__ import annotations

import ctypes
import math
import os
import sys
import threading
import time
from pathlib import Path

import tkinter as tk
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageTk

import ailink_core as core

W, H = 1180, 760
SS = 2


def S(v) -> int:
    return int(round(v * SS))


# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
COL_BG_TOP = (9, 14, 28)
COL_BG_BOTTOM = (16, 25, 46)
COL_CARD = (17, 27, 48, 245)
COL_CARD_BORDER = (39, 55, 88, 255)
COL_TEXT = (241, 245, 249)
COL_MUTED = (148, 163, 184)
COL_SUB = (168, 185, 210)
COL_TRACK = (37, 52, 82)

GREEN = (52, 211, 153)
GREEN_TILE = (12, 54, 46)
GREEN_BADGE = (14, 62, 52)
AMBER = (251, 191, 36)
AMBER_TILE = (58, 45, 16)
AMBER_BADGE = (66, 48, 12)
RED = (248, 113, 113)
RED_TILE = (65, 28, 36)
RED_BADGE = (72, 26, 34)
SLATE = (148, 163, 184)

TONE = {
    "ok": (GREEN, GREEN_TILE, GREEN_BADGE),
    "checking": (AMBER, AMBER_TILE, AMBER_BADGE),
    "down": (RED, RED_TILE, RED_BADGE),
    "fail": (RED, RED_TILE, RED_BADGE),
    "bad": (RED, RED_TILE, RED_BADGE),
    "off": (RED, RED_TILE, RED_BADGE),
    "idle": (SLATE, (35, 48, 72), (30, 41, 59)),
}

# In-window notification bar (replaces native Windows message boxes).
NOTICE_X, NOTICE_Y, NOTICE_W, NOTICE_H = 270, 674, 880, 72
NOTICE_BTN_W, NOTICE_BTN_H = 96, 36
NOTICE_BTN_X = NOTICE_X + NOTICE_W - 16 - NOTICE_BTN_W
NOTICE_BTN_Y = NOTICE_Y + (NOTICE_H - NOTICE_BTN_H) // 2

# Settings entry in the lavender sidebar (v1.4 light lavender theme).
SETTINGS_RECT = (20, 250, 202, 54)

NOTICE_TONE = {
    "warn": {
        "accent": (251, 191, 36),
        "bg": (44, 35, 22, 250),
        "border": (156, 118, 38, 255),
        "glow": (251, 191, 36, 42),
        "title": (254, 243, 199),
        "detail": (253, 230, 138),
        "tile": (74, 54, 18, 255),
        "icon": (252, 211, 77),
        "btn_bg": (58, 44, 21, 255),
        "btn_border": (164, 124, 46, 230),
        "btn_fg": (254, 243, 199),
    },
    "error": {
        "accent": (248, 113, 113),
        "bg": (46, 25, 35, 250),
        "border": (150, 64, 78, 255),
        "glow": (248, 113, 113, 42),
        "title": (254, 226, 226),
        "detail": (254, 202, 202),
        "tile": (82, 32, 43, 255),
        "icon": (252, 165, 165),
        "btn_bg": (62, 31, 42, 255),
        "btn_border": (160, 74, 90, 230),
        "btn_fg": (254, 226, 226),
    },
}


def _tone(code: str):
    return TONE.get(code, TONE["checking"])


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


def _draw_power(d: ImageDraw.ImageDraw, cx: float, cy: float, color=(255, 255, 255)):
    r = 31
    lw = S(6)
    box = [S(cx - r), S(cy - r), S(cx + r), S(cy + r)]
    d.arc(box, start=-58, end=238, fill=color, width=lw)
    # round arc end caps
    for ang in (-58, 238):
        import math
        a = math.radians(ang)
        ex = cx + r * math.cos(a)
        ey = cy + r * math.sin(a)
        d.ellipse([S(ex) - lw // 2, S(ey) - lw // 2, S(ex) + lw // 2, S(ey) + lw // 2], fill=color)
    d.rounded_rectangle([S(cx - 3), S(cy - r - 6), S(cx + 3), S(cy - 4)], radius=S(3), fill=color)


def _draw_bolt(d: ImageDraw.ImageDraw, cx: float, cy: float, color):
    pts = [(cx + 4, cy - 16), (cx - 11, cy + 2), (cx - 2, cy + 2), (cx - 5, cy + 16),
           (cx + 11, cy - 3), (cx + 2, cy - 3)]
    d.polygon([(S(px), S(py)) for px, py in pts], fill=color)


def _draw_globe(d: ImageDraw.ImageDraw, cx: float, cy: float, color):
    r = 16
    d.ellipse([S(cx - r), S(cy - r), S(cx + r), S(cy + r)], outline=color, width=S(2.6))
    d.ellipse([S(cx - r * 0.48), S(cy - r), S(cx + r * 0.48), S(cy + r)], outline=color, width=S(2.2))
    d.line([S(cx - r), S(cy), S(cx + r), S(cy)], fill=color, width=S(2.2))
    d.line([S(cx - r * 0.82), S(cy - r * 0.52), S(cx + r * 0.82), S(cy - r * 0.52)], fill=color, width=S(1.8))
    d.line([S(cx - r * 0.82), S(cy + r * 0.52), S(cx + r * 0.82), S(cy + r * 0.52)], fill=color, width=S(1.8))


def _draw_exclaim(d: ImageDraw.ImageDraw, cx: float, cy: float, color):
    d.rounded_rectangle([S(cx - 2.4), S(cy - 11.2), S(cx + 2.4), S(cy + 3.2)], radius=S(2.4), fill=color)
    d.ellipse([S(cx - 2.7), S(cy + 6.6), S(cx + 2.7), S(cy + 12.0)], fill=color)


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


def _draw_notice(img: Image.Image, notice: dict) -> Image.Image:
    """Render the embedded bottom notification bar in the app's own style."""
    tone = NOTICE_TONE.get(str(notice.get("tone", "error")), NOTICE_TONE["error"])
    # soft colored glow behind the bar
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow, "RGBA")
    gd.rounded_rectangle([S(NOTICE_X + 4), S(NOTICE_Y + 3), S(NOTICE_X + NOTICE_W - 4), S(NOTICE_Y + NOTICE_H + 3)],
                         radius=S(24), fill=tone["glow"])
    glow = glow.filter(ImageFilter.GaussianBlur(S(10)))
    img.alpha_composite(glow)
    d = ImageDraw.Draw(img, "RGBA")
    _rr(d, NOTICE_X, NOTICE_Y, NOTICE_W, NOTICE_H, 22, fill=tone["bg"], outline=tone["border"], width=S(1.4))
    # accent bar on the left
    _rr(d, NOTICE_X + 15, NOTICE_Y + 19, 4, NOTICE_H - 38, 2, fill=tone["accent"] + (255,))
    # icon tile
    tile = 42
    tx = NOTICE_X + 32
    ty = NOTICE_Y + (NOTICE_H - tile) / 2
    _rr(d, tx, ty, tile, tile, 13, fill=tone["tile"])
    _draw_exclaim(d, tx + tile / 2, ty + tile / 2, tone["icon"])
    # texts
    tx_txt = NOTICE_X + 88
    max_w = NOTICE_BTN_X - 22 - tx_txt
    f_title = F(16, bold=True)
    f_detail = F(14)
    _text(d, tx_txt, NOTICE_Y + 25, _fit_text(d, notice.get("title", ""), f_title, max_w), f_title, tone["title"], "lm")
    _text(d, tx_txt, NOTICE_Y + 51, _fit_text(d, notice.get("detail", ""), f_detail, max_w), f_detail, tone["detail"], "lm")
    # dismiss button
    _rr(d, NOTICE_BTN_X, NOTICE_BTN_Y, NOTICE_BTN_W, NOTICE_BTN_H, 19, fill=tone["btn_bg"],
        outline=tone["btn_border"], width=S(1.2))
    _text(d, NOTICE_BTN_X + NOTICE_BTN_W / 2, NOTICE_BTN_Y + NOTICE_BTN_H / 2, "知道了", F(13, bold=True), tone["btn_fg"], "mm")
    return img


# ---------------------------------------------------------------------------
# Background cache
# ---------------------------------------------------------------------------
_BG_CACHE: dict = {}


def make_background(on: bool) -> Image.Image:
    key = bool(on)
    if key in _BG_CACHE:
        return _BG_CACHE[key].copy()
    w, h = S(W), S(H)
    mask = Image.linear_gradient("L").resize((w, h))
    img = ImageOps.colorize(mask, COL_BG_TOP, COL_BG_BOTTOM).convert("RGBA")
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow, "RGBA")
    if on:
        a1, a2, a3 = 105, 58, 32
    else:
        a1, a2, a3 = 34, 22, 14
    # glow behind big toggle (left)
    gd.ellipse([S(40), S(70), S(560), S(540)], fill=(124, 92, 246, a1))
    # top-right blue ambient
    gd.ellipse([S(890), S(-170), S(1320), S(220)], fill=(59, 130, 246, a2))
    # bottom-left teal ambient
    gd.ellipse([S(-180), S(470), S(320), S(880)], fill=(20, 184, 166, a3))
    glow = glow.filter(ImageFilter.GaussianBlur(S(92)))
    img = Image.alpha_composite(img, glow)
    _BG_CACHE[key] = img
    return img.copy()


# ---------------------------------------------------------------------------
# Frame renderer
# ---------------------------------------------------------------------------
def render_frame(*, enabled: bool, busy: bool, hover: bool, gateway_state, route_state, last_ts, port: int = 7891, notice: dict | None = None, ai_exit_mode: str = "upstream", settings_hover: bool = False) -> Image.Image:
    cx, cy = 286, 297
    power_mode = "busy" if busy else ("on" if enabled else "off")
    mode = ai_exit_mode if ai_exit_mode in ("upstream", "gateway", "direct") else "upstream"

    img = make_background(enabled or busy)
    d = ImageDraw.Draw(img, "RGBA")

    # ---- Header ----
    _grad_roundrect(img, S(42), S(40), S(48), S(48), S(15), (139, 92, 246), (37, 99, 235))
    _draw_brand_icon(d, 66, 64, (255, 255, 255))
    _text(d, 106, 55, core.APP_NAME, F(21, bold=True), COL_TEXT, "lm")
    _text(d, 106, 83, "v%s · 本机智能分流" % core.APP_VERSION, F(12), (122, 143, 170), "lm")

    # top-right: system-proxy pill (actual WinINET state)
    if enabled:
        pill_txt = "本机分流已开启"
        pill_fg = (110, 231, 183)
        pill_bg = (13, 59, 53, 255)
        pill_bd = (34, 160, 133, 255)
        dot = (52, 211, 153)
    else:
        pill_txt = "本机分流未开启"
        pill_fg = (203, 213, 225)
        pill_bg = (26, 37, 58, 255)
        pill_bd = (55, 70, 98, 255)
        dot = (100, 116, 139)
    f_pill = F(13, bold=True)
    tw = _textlen(d, pill_txt, f_pill)
    pw = 18 + 8 + 8 + tw + 18
    px = W - 44 - pw
    _rr(d, px, 48, pw, 38, 19, fill=pill_bg, outline=pill_bd, width=S(1.4))
    d.ellipse([S(px + 18), S(62), S(px + 18 + 8), S(62 + 8)], fill=dot)
    _text(d, px + 18 + 8 + 8, 67, pill_txt, f_pill, pill_fg, "lm")

    # settings button (opens the friendly setup wizard)
    sx, sy, sw, sh = SETTINGS_RECT
    sfill = (39, 51, 82, 255) if settings_hover else (22, 34, 54, 255)
    soutline = (129, 108, 250, 230) if settings_hover else (64, 82, 120, 255)
    _rr(d, sx, sy, sw, sh, 19, fill=sfill, outline=soutline, width=S(1.3))
    _draw_gear(d, sx + 24, sy + sh / 2, (203, 213, 225) if not settings_hover else COL_TEXT,
               sfill[:3], r=6.5)
    _text(d, sx + 42, sy + sh / 2, "设置", F(13, bold=True),
          (226, 232, 240) if settings_hover else (203, 213, 225), "lm")

    # ---- Hero card ----
    hx, hy, hw, hh = 42, 124, W - 84, 346
    _rr(d, hx, hy, hw, hh, 26, fill=COL_CARD, outline=(63, 65, 128, 255) if (enabled or busy) else COL_CARD_BORDER, width=S(1.5))

    # big toggle
    accent = (139, 92, 246) if power_mode == "on" else ((245, 158, 11) if power_mode == "busy" else (100, 116, 139))
    if power_mode == "on":
        ring1_a, ring2_a = (110 if hover else 58), 105
        ring3_a = 34 if hover else 20
    elif power_mode == "busy":
        ring1_a, ring2_a, ring3_a = 70, 130, 30
    else:
        ring1_a, ring2_a, ring3_a = 44, 85, 18

    # soft colored halo behind button
    halo = Image.new("RGBA", img.size, (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo, "RGBA")
    if power_mode == "on":
        hcol = (124, 92, 246, 100 if hover else 70)
    elif power_mode == "busy":
        hcol = (245, 158, 11, 70)
    else:
        hcol = (51, 65, 85, 55)
    hd.ellipse([S(cx - 128), S(cy - 124), S(cx + 128), S(cy + 136)], fill=hcol)
    halo = halo.filter(ImageFilter.GaussianBlur(S(34)))
    img.alpha_composite(halo)
    d = ImageDraw.Draw(img, "RGBA")

    d.ellipse([S(cx - 154), S(cy - 154), S(cx + 154), S(cy + 154)], outline=accent + (ring1_a,), width=S(1.6))
    d.ellipse([S(cx - 134), S(cy - 134), S(cx + 134), S(cy + 134)], outline=accent + (ring2_a,), width=S(2.2))
    # small orbiting dots on outer ring
    d.ellipse([S(cx - 154 - 3), S(cy - 118), S(cx - 154 + 3), S(cy - 112)], fill=accent + (min(255, ring1_a + 80),))
    d.ellipse([S(cx + 148), S(cy + 80), S(cx + 154), S(cy + 86)], fill=accent + (min(255, ring1_a + 50),))

    R = 106
    if power_mode == "on":
        c_top, c_bottom = (142, 96, 250), (37, 99, 235)
    elif power_mode == "busy":
        c_top, c_bottom = (251, 191, 36), (217, 119, 6)
    else:
        c_top, c_bottom = (64, 78, 108), (28, 40, 64)

    # subtle drop shadow under button
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh, "RGBA")
    sd.ellipse([S(cx - R - 4), S(cy - R + 12), S(cx + R + 4), S(cy + R + 18)], fill=(0, 0, 0, 150))
    sh = sh.filter(ImageFilter.GaussianBlur(S(14)))
    img.alpha_composite(sh)
    d = ImageDraw.Draw(img, "RGBA")

    _grad_ellipse(img, S(cx), S(cy), S(R), c_top, c_bottom)
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([S(cx - R), S(cy - R), S(cx + R), S(cy + R)], outline=(255, 255, 255, 60), width=S(2))
    # inner highlight arc
    d.arc([S(cx - R + 4), S(cy - R + 4), S(cx + R - 4), S(cy + R - 4)], start=196, end=310,
          fill=(255, 255, 255, 70), width=S(2))
    icon_col = (255, 255, 255) if power_mode != "off" else (203, 213, 225)
    _draw_power(d, cx, cy + 1, icon_col)

    # hero text (right of button)
    tx = 522
    if power_mode == "on":
        if mode == "direct":
            eyebrow, subtitle = "AI 直连 · 智能分流", "AI 流量本地直连（当前网络可直接访问）"
        elif mode == "gateway":
            eyebrow, subtitle = "本地代理通道 · 智能分流", "AI 流量已走本地代理通道，其余流量按规则分流"
        else:
            eyebrow, subtitle = "优选出口 · 智能分流", "AI 流量已走优选出口，其余流量按规则分流"
        eyebrow_col = (165, 180, 252)
        title = "分流已开启"
        title_col = (248, 250, 252)
    elif power_mode == "busy":
        eyebrow, eyebrow_col = "请稍候", (253, 230, 138)
        title = "正在切换…"
        subtitle = "正在检查本地通道、优选出口与 AI 可用性"
        title_col = (254, 243, 199)
    else:
        eyebrow, eyebrow_col = "AI 流量 · 智能分流", (148, 163, 184)
        title = "分流已关闭"
        subtitle = "点击开关按需启用 · 先确认网络通道就绪"
        title_col = (226, 232, 240)

    _text(d, tx, 214, eyebrow, F(14, bold=True), eyebrow_col, "lm")
    _text(d, tx, 260, title, F(40, bold=True), title_col, "lm")
    _text(d, tx, 318, subtitle, F(18), COL_SUB, "lm")

    # local-only pill
    if int(port) > 0:
        loc_txt = "仅本机监听 · 127.0.0.1:%d" % int(port)
    else:
        loc_txt = "仅本机监听 · 端口按需自动分配"
    f_loc = F(13)
    lw_ = 16 + 8 + 8 + _textlen(d, loc_txt, f_loc) + 18
    _rr(d, tx, 356, lw_, 34, 17, fill=(14, 54, 48, 210), outline=(31, 129, 108, 210), width=S(1.2))
    d.ellipse([S(tx + 16), S(356 + 13), S(tx + 16 + 8), S(356 + 21)], fill=GREEN)
    _text(d, tx + 16 + 8 + 8, 356 + 17, loc_txt, f_loc, (167, 243, 208), "lm")
    # Explicit AI coverage (kept short so it fits on one line)
    cover_txt = "覆盖 AI · Gemini / ChatGPT / Claude / Perplexity / Grok / Copilot / Cursor"
    _text(d, tx, 419, cover_txt, F(12.5), (128, 147, 174), "lm")

    # ---- Status cards ----
    cards = [
        ("本地代理通道", "前置代理端口 · 自动检测", gateway_state, _draw_bolt),
        ("优选出口", {"upstream": "自备上游 · 智能分流", "gateway": "本地代理通道 · 无需自备上游", "direct": "本地直连 · 当前网络可直接访问"}[mode], route_state, _draw_globe),
    ]
    card_y, card_h, gap = 494, 170, 24
    card_w = (W - 84 - gap) // 2
    for idx, (title, sub, state, icon_fn) in enumerate(cards):
        x = 42 + idx * (card_w + gap)
        code, badge, detail = state
        tone, tile_bg, badge_bg = _tone(code)
        _rr(d, x, card_y, card_w, card_h, 24, fill=COL_CARD, outline=COL_CARD_BORDER, width=S(1.5))

        # icon tile
        tile_s = 56
        tile_x, tile_y = x + 26, card_y + 36
        _rr(d, tile_x, tile_y, tile_s, tile_s, 16, fill=tile_bg + (255,))
        if icon_fn is _draw_bolt:
            _draw_bolt(d, tile_x + tile_s / 2, tile_y + tile_s / 2, tone)
        else:
            _draw_globe(d, tile_x + tile_s / 2, tile_y + tile_s / 2, tone)

        _text(d, x + 102, card_y + 55, title, F(19, bold=True), COL_TEXT, "lm")
        _text(d, x + 102, card_y + 84, sub, F(14), (139, 157, 184), "lm")

        # right badge
        f_b = F(13, bold=True)
        bw = _textlen(d, badge, f_b) + 26
        bh = 32
        bx2 = x + card_w - 24
        bx1 = bx2 - bw
        by1 = card_y + 38
        _rr(d, bx1, by1, bw, bh, 16, fill=badge_bg + (255,), outline=tone + (130,), width=S(1.2))
        _text(d, (bx1 + bx2) / 2, by1 + bh / 2, badge, f_b, tone, "mm")

        # divider
        d.line([S(x + 26), S(card_y + 112), S(x + card_w - 26), S(card_y + 112)], fill=(40, 55, 86, 220), width=S(1.1))

        # detail row
        d.ellipse([S(x + 30), S(card_y + 131), S(x + 38), S(card_y + 139)], fill=tone)
        f_detail = F(14.4)
        _text(d, x + 48, card_y + 135, _fit_text(d, detail, f_detail, card_w - 74), f_detail, (203, 216, 234), "lm")

    # ---- Footer (hidden while the embedded notification bar is visible) ----
    if notice:
        img = _draw_notice(img, notice)
    else:
        if power_mode == "off":
            footer = "按需唤起本地服务 · 自动检测代理通道、出口特征与 AI 可用性"
        else:
            footer = {"upstream": "AI 域名 → 优选出口 · 其他流量按规则分流 · 关闭窗口不中断本地服务",
                      "gateway": "AI 域名 → 本地代理通道 · 其他流量按规则分流 · 关闭窗口不中断本地服务",
                      "direct": "AI 域名 → 本地直连 · 关闭窗口不中断本地服务"}[mode]
        _text(d, W / 2, 700, footer, F(13), (124, 143, 168), "mm")
        if last_ts:
            ltxt = "上次检测  " + time.strftime("%H:%M:%S", time.localtime(last_ts))
        else:
            ltxt = "上次检测  --:--:--"
        _text(d, W - 44, 700, ltxt, F(13), (124, 143, 168), "rm")

    return img.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")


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
    def render(self):
        try:
            with self.lock:
                enabled = self.enabled
                busy = self.busy
                hover = self.hover
                gateway = self.gateway_state
                route = self.route_state
                notice = dict(self.notice) if self.notice else None
                settings_hover = self.settings_hover
            import ailink_light
            frame = ailink_light.render_frame_light(
                enabled=enabled, busy=busy, hover=hover,
                gateway_state=gateway, route_state=route, last_ts=self.last_ts,
                port=int(self.cfg["relay"]["listen_port"]), notice=notice,
                ai_exit_mode=str((self.cfg.get("routing") or {}).get("ai_exit", "upstream")),
                settings_hover=settings_hover)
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
        if self.dirty:
            self.dirty = False
            self.render()
        if not self.stop.is_set():
            self.root.after(90, self._tick)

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
            if not gateway_needed:
                res = ("idle", "未使用", "当前未使用本地代理通道 · 直连模式")
            else:
                try:
                    res = core.probe_gateway(self.cfg)
                except Exception:
                    res = ("fail", "未连接", "本地代理通道检测异常，请重试")
            with self.lock:
                self.gateway_state = res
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
    @staticmethod
    def _in_button(x, y) -> bool:
        return (x - 711) ** 2 + (y - 246) ** 2 <= 108 ** 2

    @staticmethod
    def _in_notice_button(x, y) -> bool:
        return (NOTICE_BTN_X <= x <= NOTICE_BTN_X + NOTICE_BTN_W
                and NOTICE_BTN_Y <= y <= NOTICE_BTN_Y + NOTICE_BTN_H)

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
    def open_settings(self, first_run: bool = False):
        if self.busy:
            return
        try:
            if self._settings_dialog is not None and self._settings_dialog.winfo_exists():
                self._settings_dialog.lift()
                self._settings_dialog.focus_force()
                return
        except Exception:
            pass
        self._settings_dialog = None
        try:
            import ailink_settings as settings_ui
            self._settings_dialog = settings_ui.SettingsDialog(
                self.root, self.cfg, on_save=self._apply_new_config, first_run=first_run)
        except Exception as exc:
            core._append_log(core.log_dir() / "app.log", "open settings failed: %r" % (exc,))
            self._show_notice("无法打开设置", "设置面板初始化失败：%s" % exc, tone="error", duration=10)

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

    def _on_motion(self, event):
        in_power = self._in_button(event.x, event.y)
        in_notice = bool(self.notice) and self._in_notice_button(event.x, event.y)
        sx, sy, sw, sh = SETTINGS_RECT
        in_settings = sx <= event.x <= sx + sw and sy <= event.y <= sy + sh
        inside = in_power or in_notice or in_settings
        try:
            self.root.config(cursor="hand2" if inside and not self.busy else "")
        except Exception:
            pass
        changed = False
        if in_power != self.hover:
            self.hover = in_power
            changed = True
        if in_settings != self.settings_hover:
            self.settings_hover = in_settings
            changed = True
        if changed:
            self.dirty = True

    def _on_leave(self, _event):
        if self.hover or self.settings_hover:
            self.hover = False
            self.settings_hover = False
            self.dirty = True
        try:
            self.root.config(cursor="")
        except Exception:
            pass

    def _on_click(self, event):
        if self.notice and self._in_notice_button(event.x, event.y):
            self._dismiss_notice()
            return
        sx, sy, sw, sh = SETTINGS_RECT
        if sx <= event.x <= sx + sw and sy <= event.y <= sy + sh:
            if not self.busy:
                self.open_settings()
            return
        if not self._in_button(event.x, event.y):
            return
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


def run_gui(cfg: dict, first_run: bool = False) -> int:
    try:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass
        if not _acquire_mutex():
            _focus_existing()
            return 0
        root = tk.Tk()
        app = App(root, cfg)
        if first_run:
            root.after(450, lambda: app.open_settings(first_run=True))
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
