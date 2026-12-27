# -*- coding: utf-8 -*-
"""Render every workbench page with synthetic demo data into v2-previews/.

Usage:  D:/Python/python.exe tools/preview_workbench.py
Output: ../v2-previews/*.png (1526x929). No network, no real credentials.
All demo text (IPs, names, nodes) is synthetic (RFC 5737 test addresses).
"""
from __future__ import annotations

import math
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import ailink_workbench as W  # noqa: E402

OUT_DIR = os.environ.get(
    "AILINK_PREVIEW_DIR",
    os.path.join(os.path.dirname(_ROOT), "v2-previews"),
)

_PAGES = ("home", "checkup", "activity", "settings", "setup", "about")


def _demo_report():
    return {
        "ok": True,
        "ip": "203.0.113.10",
        "country_code": "JP",
        "country_name": "日本",
        "city": "Tokyo",
        "region": "Tokyo",
        "isp": "Example Broadband",
        "org": "ExampleNet",
        "asn": "AS64500",
        "quality": "residential",
        "quality_label": "住宅宽带 · ISP",
        "risk_flags": [],
        "required": ["gemini", "openai", "anthropic"],
        "ai": {
            "gemini": {"name": "Gemini", "state": "supported", "ms": 831, "http": 200},
            "openai": {"name": "ChatGPT", "state": "supported", "ms": 642, "http": 200},
            "anthropic": {"name": "Claude", "state": "blocked", "ms": 0, "http": 403},
        },
        "gateway": {"ip": "198.51.100.7", "loc": "JP", "colo": "KIX"},
        "errors": [],
    }


def _demo_history(n=40):
    """Deterministic, gently varying traffic samples (B/s) from oldest to newest."""
    out = []
    kb, mb = 1024.0, 1024.0 * 1024.0
    for i in range(n):
        t = i / float(n - 1)
        gw_down = mb * (1.35 + 0.55 * math.sin(t * 7.2) + 0.25 * math.sin(t * 17.0 + 0.8)) \
            + (0.35 * mb if 0.55 < t < 0.72 else 0.0)
        gw_up = kb * (48 + 22 * math.sin(t * 9.1 + 0.4) + 8 * math.sin(t * 21.0))
        ai_down = kb * (700 + 300 * math.sin(t * 6.4 + 1.6) + 120 * math.sin(t * 15.0 + 0.3))
        ai_up = kb * (20 + 9 * math.sin(t * 8.3 + 2.0))
        out.append({
            "gw_down": round(max(0.0, gw_down), 1),
            "gw_up": round(max(0.0, gw_up), 1),
            "ai_down": round(max(0.0, ai_down), 1),
            "ai_up": round(max(0.0, ai_up), 1),
        })
    return out


def _demo_events():
    base = 1766680000.0
    return [
        {"ts": base + 900, "kind": "ai", "level": "ok", "title": "AI 域名走优选出口",
         "detail": "已加载 71 条 AI 规则，其他流量经本地代理通道"},
        {"ts": base + 780, "kind": "detect", "level": "info", "title": "完成出口特征检测",
         "detail": "地区 JP · Tokyo · 住宅宽带 · ISP"},
        {"ts": base + 620, "kind": "gateway", "level": "ok", "title": "本地代理通道就绪",
         "detail": "127.0.0.1:65532 响应正常，延迟 18 ms"},
        {"ts": base + 480, "kind": "power", "level": "ok", "title": "分流已开启",
         "detail": "本机监听 127.0.0.1:7891，仅本机可访问"},
        {"ts": base + 300, "kind": "settings", "level": "info", "title": "保存偏好设置",
         "detail": "关闭窗口时：保留托盘运行"},
        {"ts": base + 180, "kind": "ai", "level": "warn", "title": "Claude 可用性受限",
         "detail": "检测到上游拒绝连接，建议切换出口节点"},
        {"ts": base + 60, "kind": "traffic", "level": "info", "title": "AI 流量回落直连",
         "detail": "检测到出口不可用，临时切换为直连并记录"},
    ]


def demo_state(**over):
    base = {
        "enabled": True, "busy": False, "hover": None,
        "gateway_state": ("ok", "通道正常", "本地代理端口 127.0.0.1:65532 响应正常"),
        "route_state": ("ok", "出口可用", "已连接优选出口 · JP · Tokyo"),
        "last_ts": time.time() - 420, "port": 7891,
        "ai_exit_mode": "upstream",
        "routing": {"ai_exit": "upstream", "default_exit": "gateway", "mode": "smart"},
        "route_mode": "smart",
        "rules": {"ai": 71, "direct": 95, "bypass": 3},
        "gateway_host": "127.0.0.1", "gateway_port": 65532, "gateway_ms": 18,
        "close_action": "tray",
        "stats": {
            "uptime": 754, "up_bytes": 182400, "down_bytes": 4813000,
            "up_bps": 61440, "down_bps": 1887437, "conn_total": 128, "conn_active": 6,
            "by_route": {
                "gateway": {"conns": 46, "up_bytes": 8_900_000, "down_bytes": 214_000_000},
                "upstream": {"conns": 18, "up_bytes": 2_400_000, "down_bytes": 96_500_000},
                "direct": {"conns": 64, "up_bytes": 5_100_000, "down_bytes": 61_000_000},
            },
            "by_class": {
                "ai": {"conns": 18, "up_bytes": 2_400_000, "down_bytes": 96_500_000,
                       "up_bps": 24576, "down_bps": 880640},
                "default": {"conns": 46, "up_bytes": 8_900_000, "down_bytes": 214_000_000,
                            "up_bps": 61440, "down_bps": 1887437},
                "direct": {"conns": 64, "up_bytes": 5_100_000, "down_bytes": 61_000_000,
                           "up_bps": 0, "down_bps": 0},
            },
            "by_route_bps": {
                "gateway": {"down_bps": 1887437, "up_bps": 61440},
                "upstream": {"down_bps": 880640, "up_bps": 24576},
            },
            "by_class_bps": {
                "ai": {"down_bps": 880640, "up_bps": 24576},
                "default": {"down_bps": 1887437, "up_bps": 61440},
            },
        },
        "traffic_history": _demo_history(),
        "events": _demo_events(),
        "report": _demo_report(),
        "checking": False, "notice": None, "theme": "light",
        "setup_form": {
            "upstream_host": "203.0.113.10", "upstream_port": "443",
            "upstream_user": "demo-user", "upstream_pwd": "demo-pass-000",
            "expected_ip": "203.0.113.10", "gw_host": "127.0.0.1", "gw_port": "65532",
        },
        "setup_active_field": None, "setup_hints": {},
    }
    base.update(over)
    return base


def _setup_over(**over):
    st = demo_state()
    st["setup_active_field"] = None
    st["setup_hints"] = {}
    st.update(over)
    return st


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    report = _demo_report()
    checks = []

    # ------------------------------------------------------------------ home
    checks.append(("home_on", "home", demo_state()))
    checks.append(("home_off", "home", demo_state(
        enabled=False, port=0, gateway_ms=None,
        gateway_state=("idle", "未检测", "分流未开启，本地代理通道尚未检测"),
        route_state=("idle", "未检测", "开启后自动检测优选出口特征"),
        stats=None, traffic_history=[], report=None, last_ts=time.time() - 3600)))
    checks.append(("home_busy", "home", demo_state(
        busy=True, enabled=False, port=0, gateway_ms=None,
        gateway_state=("checking", "检测中", "正在确认本地代理端口是否可用…"),
        route_state=("checking", "检测中", "正在检测优选出口特征与 AI 可用性…"),
        stats=None, traffic_history=[], report=None)))
    checks.append(("home_notice", "home", demo_state(
        enabled=False, port=0, gateway_ms=None,
        gateway_state=("fail", "不可用", "本地代理端口 127.0.0.1:65532 拒绝连接"),
        route_state=("ok", "出口可用", "已连接优选出口 · JP · Tokyo"),
        stats=None, traffic_history=[],
        notice={"tone": "error", "title": "分流开启失败",
                "detail": "本地代理端口 127.0.0.1:65532 无法连接，请先启动本地代理后重试"})))
    checks.append(("home_notice_ok", "home", demo_state(
        notice={"tone": "ok", "title": "设置已保存",
                "detail": "关闭窗口时：保留托盘运行，分流继续生效"})))
    checks.append(("home_notice_warn", "home", demo_state(
        notice={"tone": "warn", "title": "尚未完成网络体检",
                "detail": "建议先在「网络体检」确认出口特征与 AI 可用性"})))
    slow_report = dict(report, quality="hosting", quality_label="机房 / 代理",
                       risk_flags=["机房 IP", "代理出口"],
                       ai={"gemini": {"name": "Gemini", "state": "supported", "ms": 1280},
                           "openai": {"name": "ChatGPT", "state": "unknown", "ms": 0},
                           "anthropic": {"name": "Claude", "state": "blocked", "ms": 0}})
    checks.append(("home_slow_flagged", "home", demo_state(
        gateway_ms=940, report=slow_report,
        route_state=("bad", "出口异常", "优选出口连接超时 · 请检查出口配置"))))
    checks.append(("home_gateway_down", "home", demo_state(
        gateway_ms=None, gateway_port=0,
        gateway_state=("down", "通道异常", "本地代理端口 127.0.0.1:65532 拒绝连接"),
        stats=None, traffic_history=[], report=None,
        notice={"tone": "error", "title": "本地代理通道不可用",
                "detail": "无法连接 127.0.0.1:65532，请确认前置代理已启动"})))
    checks.append(("home_direct_mode", "home", demo_state(
        ai_exit_mode="direct", routing={"ai_exit": "direct", "default_exit": "direct"},
        gateway_state=("idle", "未使用", "AI 直连模式下不使用本地代理通道"),
        gateway_ms=None, port=0,
        stats={"uptime": 96, "by_route_bps": {}, "by_class_bps": {
            "ai": {"down_bps": 512000, "up_bps": 18432}},
            "by_class": {"ai": {"conns": 3, "up_bytes": 410000, "down_bytes": 8200000}}},
        traffic_history=[], report=None)))

    # --------------------------------------------------------------- checkup
    checks.append(("checkup", "checkup", demo_state()))
    checks.append(("checkup_empty", "checkup", demo_state(
        report=None, checking=True, last_ts=None)))
    checks.append(("checkup_error", "checkup", demo_state(
        report=None, report_error="检测异常：TimeoutError", last_ts=time.time() - 60)))

    # -------------------------------------------------------------- activity
    checks.append(("activity", "activity", demo_state()))
    checks.append(("activity_empty", "activity", demo_state(
        enabled=False, stats=None, events=[])))
    checks.append(("activity_by_route", "activity", demo_state(
        stats={"uptime": 320, "up_bytes": 52000, "down_bytes": 1300000, "conn_total": 22,
               "conn_active": 4,
               "by_route": {"upstream": {"conns": 6}, "gateway": {"conns": 10}, "direct": 6}},
        events=_demo_events()[:3])))

    # -------------------------------------------------------------- settings
    checks.append(("settings", "settings", demo_state()))
    checks.append(("settings_hover", "settings", demo_state(hover="settings_close")))
    checks.append(("settings_direct", "settings", demo_state(
        ai_exit_mode="direct", routing={"ai_exit": "direct", "default_exit": "direct"},
        close_action="disconnect_exit", gateway_state=("idle", "未使用", ""), port=0)))
    checks.append(("settings_identity", "settings", demo_state(
        route_mode="identity", routing={"ai_exit": "upstream", "default_exit": "gateway", "mode": "identity"})))
    checks.append(("settings_identity_hover", "settings", demo_state(
        route_mode="identity", routing={"ai_exit": "upstream", "default_exit": "gateway", "mode": "identity"},
        hover="settings_mode")))
    checks.append(("home_identity", "home", demo_state(
        route_mode="identity", routing={"ai_exit": "upstream", "default_exit": "gateway", "mode": "identity"})))

    # ----------------------------------------------------------------- setup
    checks.append(("setup_upstream", "setup", _setup_over(setup_active_field="upstream_host")))
    checks.append(("setup_gateway", "setup", _setup_over(
        ai_exit_mode="gateway", routing={"ai_exit": "gateway", "default_exit": "direct"},
        setup_active_field="gw_port")))
    checks.append(("setup_direct", "setup", _setup_over(
        ai_exit_mode="direct", routing={"ai_exit": "direct", "default_exit": "direct"})))
    checks.append(("setup_pwd_active", "setup", _setup_over(setup_active_field="upstream_pwd")))
    checks.append(("setup_hint", "setup", _setup_over(
        setup_form=dict(demo_state()["setup_form"], upstream_host="", upstream_port="70000"),
        setup_active_field="upstream_port",
        setup_hints={"upstream_host": "请填写上游地址（IP 或域名）",
                     "upstream_port": "端口需在 1–65535 之间"})))
    checks.append(("setup_notice_ok", "setup", _setup_over(
        notice={"tone": "ok", "title": "设置已保存并生效",
                "detail": "已重新校验出口与本地代理通道，分流无需重启"})))
    checks.append(("setup_notice_error", "setup", _setup_over(
        setup_hints={"upstream_host": "无法解析该上游地址，请检查后重试"},
        setup_active_field="upstream_host",
        notice={"tone": "error", "title": "保存失败",
                "detail": "上游地址无效或出口不可用，修正后再次点击「保存并应用」"})))

    # ----------------------------------------------------------------- about
    checks.append(("about", "about", demo_state()))

    for name, page, state in checks:
        img = W.render_page(page, state)
        path = os.path.join(OUT_DIR, name + ".png")
        img.save(path)
        print("wrote", os.path.relpath(path, _ROOT), img.size)


if __name__ == "__main__":
    main()
