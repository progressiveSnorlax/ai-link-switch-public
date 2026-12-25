# -*- coding: utf-8 -*-
"""Light lavender theme for AI Link Switch (v1.5).

Visual direction: soft white/lavender surfaces, rounded white cards, violet
primary actions, pastel status chips and a sidebar with the main power dial in
the content area. All drawing is pure Pillow and independent of Tk rendering.
"""
from __future__ import annotations

import math
import time

from PIL import Image, ImageDraw, ImageFilter

import ailink_core as core
import ailink_ui as B

W, H = B.W, B.H
S = B.S
F = B.F
_text = B._text
_fit = B._fit_text
_textlen = B._textlen
_rr = B._rr

# ---------------------------------------------------------------------------
# Geometry (also mirrored into ailink_ui for hit testing)
# ---------------------------------------------------------------------------
SIDEBAR_W = 242
POWER_CX, POWER_CY, POWER_R = 711, 246, 92
POWER_HIT_R = 108
HOME_RECT = (20, 188, 202, 54)
SETTINGS_RECT = (20, 250, 202, 54)
INFO_RECT = (20, 324, 202, 178)

# Notice pill lives in the content area above the footer.
NOTICE_X, NOTICE_Y, NOTICE_W, NOTICE_H = 270, 674, 880, 72
NOTICE_BTN_W, NOTICE_BTN_H = 96, 36
NOTICE_BTN_X = NOTICE_X + NOTICE_W - 16 - NOTICE_BTN_W
NOTICE_BTN_Y = NOTICE_Y + (NOTICE_H - NOTICE_BTN_H) // 2

CARD_Y, CARD_H = 566, 100
CARD_W = 432
CARD_X1, CARD_X2 = 270, 718

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
INK = (45, 36, 82)
INK_SOFT = (98, 88, 130)
MUTED = (139, 130, 164)
VIOLET = (116, 94, 242)
VIOLET_DEEP = (79, 61, 192)
BORDER_SOFT = (233, 226, 250)
WHITE = (255, 255, 255)

TONE_LIGHT = {
    "ok": dict(fg=(12, 143, 103), bg=(223, 247, 237), border=(177, 233, 212),
               icon_bg=(228, 247, 240), icon_fg=(24, 166, 123), dot=(21, 184, 132)),
    "checking": dict(fg=(156, 101, 8), bg=(255, 242, 214), border=(249, 220, 160),
                     icon_bg=(255, 245, 224), icon_fg=(226, 157, 44), dot=(235, 170, 54)),
    "idle": dict(fg=(99, 91, 133), bg=(237, 233, 248), border=(222, 215, 242),
                 icon_bg=(239, 235, 251), icon_fg=(134, 111, 220), dot=(155, 142, 199)),
}


def _tone_light(code: str) -> dict:
    return TONE_LIGHT.get(code, TONE_LIGHT.get("ok") if code == "ok" else TONE_LIGHT["idle"]) if code in ("ok", "checking", "idle") else TONE_LIGHT.setdefault(
        "_red", dict(fg=(196, 62, 82), bg=(255, 232, 236), border=(249, 198, 207),
                     icon_bg=(255, 234, 238), icon_fg=(224, 86, 104), dot=(226, 84, 103)))


# ---------------------------------------------------------------------------
# Low-level helpers (all coordinates in 1180x760 logical pixels)
# ---------------------------------------------------------------------------
def _grad_rr(img: Image.Image, x, y, w, h, r, c1, c2):
    B._grad_roundrect(img, S(x), S(y), S(w), S(h), S(r), c1, c2)


def _shadow_rr(img: Image.Image, x, y, w, h, r, color, blur, dy):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle([S(x), S(y + dy), S(x + w) - 1, S(y + h + dy) - 1], radius=S(r), fill=color)
    layer = layer.filter(ImageFilter.GaussianBlur(S(blur)))
    img.alpha_composite(layer)


def _soft_ellipse(img: Image.Image, cx, cy, rx, ry, color, blur):
    pad = max(rx, ry) + blur * 3 + 4
    ph = S(pad)
    layer = Image.new("RGBA", (ph * 2, ph * 2), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.ellipse([ph - S(rx), ph - S(ry), ph + S(rx), ph + S(ry)], fill=color)
    layer = layer.filter(ImageFilter.GaussianBlur(S(blur)))
    img.alpha_composite(layer, (S(cx) - ph, S(cy) - ph))


def _pill(d, cx, cy, text, font, fg, bg, border=None, pad_x=14, h=28):
    tw = _textlen(d, text, font)
    pw = tw + pad_x * 2
    x = cx - pw / 2
    _rr(d, x, cy - h / 2, pw, h, h / 2, fill=bg, outline=border or bg, width=S(1))
    _text(d, cx, cy - 0.5, text, font, fg, "mm")
    return pw


def _right_pill(d, right_x, cy, text, font, fg, bg, border=None, pad_x=11, h=28):
    tw = _textlen(d, text, font)
    pw = tw + pad_x * 2
    x = right_x - pw
    _rr(d, x, cy - h / 2, pw, h, h / 2, fill=bg, outline=border or bg, width=S(1))
    _text(d, x + pw / 2, cy - 0.5, text, font, fg, "mm")
    return pw


def _draw_home_icon(d, cx, cy, color):
    lw = S(2.4)
    d.line([(S(cx - 10), S(cy - 1)), (S(cx), S(cy - 10)), (S(cx + 10), S(cy - 1))], fill=color, width=lw, joint="curve")
    d.rounded_rectangle([S(cx - 6.5), S(cy - 2), S(cx + 6.5), S(cy + 9.5)], radius=S(2), outline=color, width=lw)
    d.rounded_rectangle([S(cx - 1.8), S(cy + 2.5), S(cx + 1.8), S(cy + 9.5)], radius=S(1.4), fill=color)


def _draw_chevron(d, cx, cy, color):
    d.line([(S(cx - 2.5), S(cy - 5.5)), (S(cx + 3), S(cy)), (S(cx - 2.5), S(cy + 5.5))], fill=color, width=S(2.1), joint="curve")


def _draw_brand(d, cx, cy, color):
    B._draw_brand_icon(d, cx, cy, color)


def _draw_bolt(d, cx, cy, color):
    B._draw_bolt(d, cx, cy, color)


def _draw_globe(d, cx, cy, color):
    B._draw_globe(d, cx, cy, color)


def _draw_power(d, cx, cy, color):
    B._draw_power(d, cx, cy, color)


# ---------------------------------------------------------------------------
# Background (static, cached)
# ---------------------------------------------------------------------------
_BG_CACHE = None


def _build_background() -> Image.Image:
    img = B._grad(S(W), S(H), (247, 244, 255), (239, 235, 255)).convert("RGBA")

    def blob(cx, cy, rx, ry, color, blur):
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.ellipse([S(cx - rx), S(cy - ry), S(cx + rx), S(cy + ry)], fill=color)
        layer = layer.filter(ImageFilter.GaussianBlur(S(blur)))
        img.alpha_composite(layer)

    # airy pastel chroma in the content area
    blob(860, 40, 330, 210, (206, 193, 255, 118), 52)
    blob(1110, 180, 180, 150, (212, 225, 255, 122), 48)
    blob(690, 410, 300, 150, (236, 217, 255, 104), 52)
    blob(1090, 710, 210, 160, (255, 228, 242, 128), 48)
    blob(860, 770, 200, 120, (207, 235, 255, 86), 42)

    # sidebar tint
    side = B._grad(S(SIDEBAR_W), S(H), (235, 225, 255), (248, 243, 255)).convert("RGBA")
    side.putalpha(235)
    img.alpha_composite(side, (0, 0))
    sd = ImageDraw.Draw(img, "RGBA")
    sd.line([(S(SIDEBAR_W), 0), (S(SIDEBAR_W), S(H))], fill=(228, 221, 248, 255), width=S(1.2))

    # faint glassy circles in sidebar
    glass = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glass)
    gd.ellipse([S(-70), S(520), S(120), S(710)], fill=(255, 255, 255, 42))
    gd.ellipse([S(90), S(610), S(270), S(790)], fill=(255, 255, 255, 34))
    glass = glass.filter(ImageFilter.GaussianBlur(S(2)))
    img.alpha_composite(glass)

    # baked soft shadows
    _shadow_rr(img, 20, 20, 202, 150, 26, (126, 103, 232, 72), 16, 8)
    _shadow_rr(img, 20, 188, 202, 54, 27, (120, 98, 240, 86), 12, 7)
    _shadow_rr(img, 20, 250, 202, 54, 27, (120, 105, 180, 32), 10, 5)
    _shadow_rr(img, 20, 324, 202, 178, 24, (120, 105, 180, 30), 14, 7)
    _shadow_rr(img, CARD_X1, CARD_Y, CARD_W, CARD_H, 24, (120, 105, 180, 34), 18, 8)
    _shadow_rr(img, CARD_X2, CARD_Y, CARD_W, CARD_H, 24, (120, 105, 180, 34), 18, 8)
    return img


def _background() -> Image.Image:
    global _BG_CACHE
    if _BG_CACHE is None:
        _BG_CACHE = _build_background()
    return _BG_CACHE


# ---------------------------------------------------------------------------
# Main frame
# ---------------------------------------------------------------------------
def _status_title(enabled, busy, port):
    if busy:
        return "正在切换…"
    if enabled:
        return "分流已开启"
    return "分流已关闭"


def _mode_labels(ai_exit_mode):
    m = str(ai_exit_mode or "upstream")
    return {
        "upstream": ("优选出口", "优选出口 · 智能分流", "AI 流量已走优选出口，其余流量按规则分流"),
        "gateway": ("本地代理通道", "本地代理通道 · 智能分流", "AI 流量已走本地代理通道，其余流量按规则分流"),
        "direct": ("本机直连", "AI 直连 · 智能分流", "AI 流量本地直连（当前网络可直接访问）"),
    }.get(m, ("优选出口", "优选出口 · 智能分流", "AI 流量已走优选出口，其余流量按规则分流"))


def render_frame_light(*, enabled: bool, busy: bool, hover: bool, gateway_state, route_state, last_ts,
                       port: int = 7891, notice: dict | None = None, ai_exit_mode: str = "upstream",
                       settings_hover: bool = False) -> Image.Image:
    img = _background().copy()
    d = ImageDraw.Draw(img, "RGBA")
    version = core.APP_VERSION
    mode = str(ai_exit_mode or "upstream")
    mode_short, eyebrow_on, subtitle_on = _mode_labels(mode)

    # ------------------------------------------------------------------ sidebar
    # Brand / status card
    c1, c2 = ((150, 130, 255), (105, 84, 245))
    _grad_rr(img, 20, 20, 202, 150, 26, c1, c2)
    d = ImageDraw.Draw(img, "RGBA")
    # glossy decorative circles inside the purple card
    glass = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glass)
    gd.ellipse([S(132), S(-34), S(270), S(104)], fill=(255, 255, 255, 28))
    gd.ellipse([S(-38), S(88), S(90), S(216)], fill=(255, 255, 255, 20))
    img.alpha_composite(glass)
    d = ImageDraw.Draw(img, "RGBA")
    # app glyph tile
    _rr(d, 26, 24, 40, 40, 13, fill=(190, 176, 255), outline=(206, 194, 255), width=S(1))
    _draw_brand(d, 46, 44, (255, 255, 255))
    _text(d, 77, 37, "AI 串联开关", F(19, bold=True), WHITE, "lm")
    _text(d, 77, 58, "智能分流工作台", F(12), (232, 226, 255), "lm")
    d.line([(S(26), S(82)), (S(216), S(82))], fill=(165, 148, 255, 255), width=S(1.2))
    _text(d, 27, 99, "当前状态" if not busy else "状态切换中", F(12), (233, 227, 255), "lm")
    if busy:
        big = "正在开启…" if not enabled else "正在关闭…"
    else:
        big = "分流已开启" if enabled else "分流已关闭"
    _text(d, 26, 127, big, F(25, bold=True), WHITE, "lm")
    if busy:
        chip_fg, chip_bg, chip_txt = (126, 80, 0), (255, 228, 165), "切换中"
    elif enabled:
        chip_fg, chip_bg, chip_txt = (7, 113, 78), (168, 244, 218), "使用中"
    else:
        chip_fg, chip_bg, chip_txt = (82, 62, 180), (220, 211, 255), "未启用"
    _right_pill(d, 208, 128, chip_txt, F(11, bold=True), chip_fg, chip_bg, pad_x=10, h=26)

    # Selected "首页" gradient pill
    _grad_rr(img, *HOME_RECT, 27, (155, 134, 255), (110, 88, 244))
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([S(39), S(206), S(71), S(238)], fill=(193, 179, 255, 255))
    _draw_home_icon(d, 55, 221, WHITE)
    _text(d, 82, 215, "首页", F(16, bold=True), WHITE, "lm")
    _draw_chevron(d, 201, 215, (240, 235, 255))

    # Settings pill (clickable)
    sp = (248, 244, 255) if settings_hover else WHITE
    sb = (206, 192, 250) if settings_hover else BORDER_SOFT
    _rr(d, *SETTINGS_RECT, 27, fill=sp, outline=sb, width=S(1.4))
    d.ellipse([S(39), S(265), S(71), S(297)], fill=(250, 231, 244, 255))
    B._draw_gear(d, 55, 281, (125, 96, 230) if settings_hover else (145, 124, 214), (250, 231, 244), r=6.2)
    _text(d, 82, 277, "设置", F(16, bold=True), VIOLET_DEEP if settings_hover else (66, 56, 103), "lm")
    _draw_chevron(d, 201, 277, (150, 138, 190))

    # Info card: current routing summary
    _rr(d, *INFO_RECT, 24, fill=(255, 255, 255, 245), outline=(240, 235, 251), width=S(1.2))
    _text(d, 38, 349, "当前配置", F(12, bold=True), (139, 128, 174), "lm")
    # The gateway probe reports "idle" only when no route uses the local gateway,
    # i.e. the default traffic goes direct as well.
    other_label = "本机直连" if str(gateway_state[0]) == "idle" else "本地代理"
    rows = [
        ((134, 112, 247), "AI 流量", mode_short),
        ((73, 190, 157), "其他流量", other_label),
        ((240, 156, 72), "本地端口", ("127.0.0.1:%d" % int(port)) if int(port) > 0 else "按需自动分配"),
    ]
    yy = 384
    for color, label, value in rows:
        d.ellipse([S(38), S(yy - 4), S(46), S(yy + 4)], fill=color)
        _text(d, 54, yy, label, F(12), (129, 119, 158), "lm")
        vf = F(12.5, bold=True)
        _text(d, 208, yy, _fit(d, value, vf, 118), vf, (57, 47, 92), "rm")
        yy += 39
    _text(d, 36, 719, "版本 v%s" % version, F(11.5), (140, 130, 168), "lm")

    # ------------------------------------------------------------------ header
    _text(d, 270, 50, "串联主页", F(23, bold=True), INK, "lm")
    _text(d, 270, 77, "轻量 · 按需 · 只把 AI 流量交给你的优选出口", F(12), MUTED, "lm")
    if busy:
        hfg, hbg, hbd, hdot, htxt = (156, 101, 8), (255, 242, 214), (247, 219, 160), (229, 160, 45), "正在切换"
    elif enabled:
        hfg, hbg, hbd, hdot, htxt = (9, 130, 94), (222, 248, 238), (171, 232, 209), (21, 184, 132), "本机分流已开启"
    else:
        hfg, hbg, hbd, hdot, htxt = (100, 92, 133), (237, 233, 248), (222, 215, 242), (154, 142, 186), "本机分流未开启"
    hf = F(13.5, bold=True)
    hw = _textlen(d, htxt, hf) + 34
    hx = 1150 - hw
    _rr(d, hx, 42, hw, 34, 17, fill=hbg, outline=hbd, width=S(1))
    d.ellipse([S(hx + 14), S(56.5), S(hx + 22), S(64.5)], fill=hdot)
    _text(d, hx + 29, 58, htxt, hf, hfg, "lm")

    # ------------------------------------------------------------------ power dial
    cx, cy, R = POWER_CX, POWER_CY, POWER_R
    if busy:
        halo, ring, c1, c2, glow = (255, 239, 210), (249, 216, 153), (255, 213, 126), (243, 160, 66), (242, 178, 82, 92)
    elif enabled:
        halo, ring, c1, c2, glow = (238, 231, 255), (207, 190, 255), (166, 143, 255), (100, 79, 243), (121, 99, 244, 92)
        if hover:
            c1, c2, ring = (178, 157, 255), (111, 91, 250), (160, 138, 252)
    else:
        halo, ring, c1, c2, glow = (247, 244, 252), (228, 222, 242), (199, 194, 217), (157, 151, 184), (120, 105, 170, 48)
        if hover:
            ring, c1, c2 = (194, 178, 247), (204, 197, 228), (163, 155, 197)

    # soft shadow and concentric halo
    _soft_ellipse(img, cx, cy + 10, R + 4, R + 2, glow, 20)
    d = ImageDraw.Draw(img, "RGBA")
    ch, cv = S(cx), S(cy)
    # decorative orbit arcs & dots
    orbit = ring
    d.ellipse([ch - S(R + 30), cv - S(R + 30), ch + S(R + 30), cv + S(R + 30)], outline=(224, 214, 250), width=S(1.2))
    d.arc([ch - S(R + 22), cv - S(R + 22), ch + S(R + 22), cv + S(R + 22)], start=-64, end=38, fill=(185, 167, 252), width=S(2.2))
    d.arc([ch - S(R + 22), cv - S(R + 22), ch + S(R + 22), cv + S(R + 22)], start=116, end=205, fill=(208, 197, 250), width=S(2.0))
    for dx, dy, col, rad in [(R + 30, -9, (154, 132, 250), 3.3), (-(R + 30), 11, (120, 203, 186), 2.8),
                             (62, -(R + 30), (236, 172, 205), 2.6), (-70, R + 27, (170, 173, 248), 2.6),
                             (R + 28, R * 0.5, (188, 176, 252), 2.2), (-(R + 27), -(R * 0.55), (208, 184, 248), 2.2)]:
        if not enabled and not busy:
            col = (214, 206, 238)
        d.ellipse([ch + S(dx - rad), cv + S(dy - rad), ch + S(dx + rad), cv + S(dy + rad)], fill=col)
    # halo and white ring
    d.ellipse([ch - S(R + 16), cv - S(R + 16), ch + S(R + 16), cv + S(R + 16)], fill=halo)
    d.ellipse([ch - S(R + 10), cv - S(R + 10), ch + S(R + 10), cv + S(R + 10)], fill=(255, 255, 255))
    d.ellipse([ch - S(R + 22), cv - S(R + 22), ch + S(R + 22), cv + S(R + 22)], outline=orbit, width=S(2.2))
    # gradient button
    B._grad_ellipse(img, ch, cv, S(R), c1, c2)
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([ch - S(R), cv - S(R), ch + S(R), cv + S(R)], outline=(255, 255, 255, 160), width=S(1.6))
    _draw_power(d, cx, cy, WHITE)

    # ------------------------------------------------------------------ hero text
    accent = (232, 156, 70) if busy else ((111, 91, 230) if enabled else (126, 112, 173))
    eyebrow = eyebrow_on if enabled else "AI 流量 · 智能分流"
    if busy:
        eyebrow = "正在检查 · 请稍候"
    _text(d, cx, 360, eyebrow, F(13.5, bold=True), accent, "mm")
    title = _status_title(enabled, busy, port)
    _text(d, cx, 405, title, F(42, bold=True), INK if not busy else (83, 67, 134), "mm")
    if busy:
        subtitle = "正在确认网络通道与出口可用性，请稍候…"
    elif enabled:
        subtitle = subtitle_on
    else:
        subtitle = "点击开关按需启用 · 先确认网络通道就绪"
    _text(d, cx, 447, subtitle, F(17), (96, 86, 128), "mm")

    # local listener pill
    if int(port) > 0:
        listen_txt = "仅本机监听 · 127.0.0.1:%d" % int(port)
    else:
        listen_txt = "仅本机监听 · 端口按需自动分配"
    lf = F(13, bold=True)
    lw_ = _textlen(d, listen_txt, lf) + 46
    lx = cx - lw_ / 2
    if enabled and not busy:
        pbg, pbd, pfg, pdot = (255, 255, 255), (196, 236, 222), (59, 50, 94), (20, 174, 127)
    elif busy:
        pbg, pbd, pfg, pdot = (255, 252, 244), (244, 221, 176), (92, 69, 30), (224, 157, 45)
    else:
        pbg, pbd, pfg, pdot = (255, 255, 255), (228, 220, 248), (92, 83, 124), (157, 146, 192)
    _rr(d, lx, 468, lw_, 34, 17, fill=pbg, outline=pbd, width=S(1.3))
    d.ellipse([S(lx + 17), S(481.4), S(lx + 25), S(489.4)], fill=pdot)
    _text(d, lx + 32, 484.5, listen_txt, lf, pfg, "lm")

    _text(d, cx, 521, "覆盖 AI · Gemini / ChatGPT / Claude / Perplexity / Grok / Copilot / Cursor",
          F(12.5), (137, 127, 166), "mm")

    # ------------------------------------------------------------------ info cards
    def draw_card(x, title, subtitle, state, kind):
        code, _title, detail = state
        tone = _tone_light(code)
        _rr(d, x, CARD_Y, CARD_W, CARD_H, 24, fill=(255, 255, 255), outline=(238, 232, 251), width=S(1.4))
        # icon tile
        ix, iy = x + 22, CARD_Y + 22
        _rr(d, ix, iy, 48, 48, 15, fill=tone["icon_bg"])
        if kind == "gateway":
            _draw_bolt(d, ix + 24, iy + 24, tone["icon_fg"])
        else:
            _draw_globe(d, ix + 24, iy + 24, tone["icon_fg"])
        _text(d, x + 84, CARD_Y + 30, title, F(18.5, bold=True), INK, "lm")
        _text(d, x + 84, CARD_Y + 51, subtitle, F(12.5), (147, 136, 173), "lm")
        bf = F(12, bold=True)
        _right_pill(d, x + CARD_W - 18, CARD_Y + 32, str(_title), bf, tone["fg"], tone["bg"], border=tone["border"], pad_x=12, h=28)
        d.line([(S(x + 22), S(CARD_Y + 68)), (S(x + CARD_W - 22), S(CARD_Y + 68))], fill=(240, 235, 250, 255), width=S(1.2))
        dot = tone["dot"]
        d.ellipse([S(x + 30), S(CARD_Y + 81.5), S(x + 38), S(CARD_Y + 89.5)], fill=dot)
        df = F(13)
        _text(d, x + 47, CARD_Y + 85.5, _fit(d, str(detail), df, CARD_W - 70), df, (94, 83, 123), "lm")

    draw_card(CARD_X1, "本地代理通道", "前置代理端口 · 自动检测", gateway_state, "gateway")
    draw_card(CARD_X2, "优选出口", "直连观测 · 实时特征" if mode == "direct" else "自备上游 · 智能分流", route_state, "exit")

    # ------------------------------------------------------------------ notice / footer
    if notice:
        _draw_notice(img, notice, d)
    else:
        if busy:
            footer = "请稍候 · 正在检测网络通道与优选出口可用性"
        elif enabled:
            if mode == "direct":
                footer = "AI 域名 → 本机直连 · 关闭窗口不中断本地服务"
            elif mode == "gateway":
                footer = "AI 域名 → 本地代理通道 · 其他流量按规则分流 · 关闭窗口不中断本地服务"
            else:
                footer = "AI 域名 → 优选出口 · 其他流量按规则分流 · 关闭窗口不中断本地服务"
        else:
            footer = "按需唤起本地服务 · 自动检测代理通道、出口特征与 AI 可用性"
        _text(d, 710, 716, footer, F(12.5), MUTED, "mm")
        if last_ts:
            ltxt = "上次检测  " + time.strftime("%H:%M:%S", time.localtime(last_ts))
        else:
            ltxt = "上次检测  --:--:--"
        _text(d, 1150, 716, ltxt, F(12.5), MUTED, "rm")

    return img.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")


def _draw_notice(img: Image.Image, notice: dict, d: ImageDraw.ImageDraw):
    tone_name = str(notice.get("tone", "error"))
    if tone_name == "warn":
        bg, border, accent, tile, icon, title_fg, detail_fg, btn_bg, btn_fg = (
            (255, 249, 238), (245, 219, 170), (224, 158, 48), (255, 237, 208), (190, 121, 20),
            (91, 62, 12), (127, 92, 38), (224, 158, 48), (255, 255, 255))
    else:
        bg, border, accent, tile, icon, title_fg, detail_fg, btn_bg, btn_fg = (
            (255, 244, 246), (247, 196, 208), (226, 92, 119), (255, 229, 235), (201, 63, 89),
            (106, 36, 56), (135, 71, 89), (228, 98, 125), (255, 255, 255))
    # local soft shadow under the notice
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.rounded_rectangle([S(NOTICE_X + 6), S(NOTICE_Y + 5), S(NOTICE_X + NOTICE_W - 6), S(NOTICE_Y + NOTICE_H + 5)],
                         radius=S(23), fill=(226, 92, 119, 48) if tone_name != "warn" else (224, 158, 48, 42))
    layer = layer.filter(ImageFilter.GaussianBlur(S(14)))
    img.alpha_composite(layer)
    d = ImageDraw.Draw(img, "RGBA")
    _rr(d, NOTICE_X, NOTICE_Y, NOTICE_W, NOTICE_H, 22, fill=bg, outline=border, width=S(1.3))
    _rr(d, NOTICE_X + 17, NOTICE_Y + 19, 4, NOTICE_H - 38, 2, fill=accent)
    tile_w = 42
    tx = NOTICE_X + 34
    ty = NOTICE_Y + (NOTICE_H - tile_w) / 2
    _rr(d, tx, ty, tile_w, tile_w, 13, fill=tile)
    B._draw_exclaim(d, tx + tile_w / 2, ty + tile_w / 2, icon)
    txt_x = NOTICE_X + 90
    max_w = NOTICE_BTN_X - 22 - txt_x
    ft = F(15.5, bold=True)
    fd = F(13.5)
    _text(d, txt_x, NOTICE_Y + 25, _fit(d, notice.get("title", ""), ft, max_w), ft, title_fg, "lm")
    _text(d, txt_x, NOTICE_Y + 49, _fit(d, notice.get("detail", ""), fd, max_w), fd, detail_fg, "lm")
    _rr(d, NOTICE_BTN_X, NOTICE_BTN_Y, NOTICE_BTN_W, NOTICE_BTN_H, 18, fill=btn_bg, outline=btn_bg, width=S(1))
    _text(d, NOTICE_BTN_X + NOTICE_BTN_W / 2, NOTICE_BTN_Y + NOTICE_BTN_H / 2 - 0.5, "知道了", F(13, bold=True), btn_fg, "mm")
