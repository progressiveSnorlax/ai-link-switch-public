# -*- coding: utf-8 -*-
"""Offline regression checks for layout polish, copy, and secondary CTAs."""
from pathlib import Path
import sys
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import ailink_workbench as wb
from test_v2_controller import _dummy


def _center(rect):
    x, y, w, h = rect
    return x + w / 2.0, y + h / 2.0


def test_checkup_timeout_copy_is_friendly_and_split():
    summary, detail = wb._checkup_error_text("检测异常：TimeoutError")
    assert "等待超时" in summary and "TimeoutError" not in summary
    assert detail == "TimeoutError"
    s2, d2 = wb._checkup_error_text("连接被拒绝")
    assert "无法连接" in s2 and d2 == "连接被拒绝"
    s3, d3 = wb._checkup_error_text("")
    assert "未完成" in s3 and d3 == "未知异常"


def test_activity_shows_every_fitted_event_and_honest_badge():
    events = [{"id": i, "title": "e%d" % i} for i in range(7)]
    shown, badge = wb._activity_events_view(events, 418)
    assert len(shown) == 7 and shown == events and badge == "共 7 条"
    shown, badge = wb._activity_events_view(events + [{"id": 7}], 418)
    assert len(shown) == 7 and shown[0]["id"] == 0 and "显示最近 7 条" in badge
    shown, badge = wb._activity_events_view(events, 380)
    assert len(shown) == 5 and "显示最近 5 条" in badge
    assert wb._activity_events_view([], 418) == ([], "")


def test_setup_field_rhythm_reserves_space_for_errors():
    lay = wb._setup_field_layout("upstream")
    labels = [lay[k][1] for k in ("upstream_host", "upstream_user", "expected_ip")]
    assert labels == [246, 334, 420]
    box_bottoms = [lay[k][1] + 12 + 38 for k in ("upstream_host", "upstream_user")]
    assert labels[1] - box_bottoms[0] >= 36 and labels[2] - box_bottoms[1] >= 34


def test_setup_note_cards_have_bottom_breathing_room():
    for rect, n in ((wb.SETUP_NOTE_UPSTREAM_L, 2), (wb.SETUP_NOTE_GATEWAY_L, 2),
                    (wb.SETUP_NOTE_DIRECT_L, 3)):
        _x, _y, _w, h = rect
        block_h = 37.0 + 18.0 * (n - 1)
        top = max(8.0, (h - block_h) / 2.0)
        assert top >= 8.0 and top <= 40.0
        # Last baseline is ly + 18*(n-1) = top+29+18*(n-1); 10.6px text needs ~6px below.
        assert top + 29.0 + 18.0 * (n - 1) + 6.0 <= h - 8.0


def test_settings_and_about_wizard_buttons_hit_their_targets():
    for page, rect, state in (
        ("settings", wb.SETTINGS_GUIDE_RECT, {"page": "settings"}),
        ("about", wb.ABOUT_SETTINGS_RECT, {"page": "about"}),
    ):
        x, y = _center(rect)
        assert wb.hit_action(page, x, y, state) == "open_settings", page
        assert "open_settings" in wb.action_rects(page, state)


def test_open_settings_action_reaches_controller_from_both_pages():
    for page, rect in (("settings", wb.SETTINGS_GUIDE_RECT), ("about", wb.ABOUT_SETTINGS_RECT)):
        app = _dummy()
        app.page = page
        app._build_state = lambda: {"page": page}
        calls = []
        app.open_settings = lambda first_run=True: calls.append(first_run)
        x, y = _center(rect)
        app._on_click(SimpleNamespace(x=x, y=y))
        assert calls == [False], (page, calls)


def test_identity_home_stats_show_whole_premium_branch_not_only_ai_class():
    st = {
        "enabled": True,
        "route_mode": "identity",
        "routing": {"mode": "identity", "ai_exit": "upstream", "default_exit": "gateway"},
        "stats": {
            "by_route_bps": {
                "gateway": {"up_bps": 0, "down_bps": 0},
                "upstream": {"up_bps": 150, "down_bps": 800},
                "direct": {"up_bps": 9, "down_bps": 99},
            },
            "by_class_bps": {
                "ai": {"up_bps": 10, "down_bps": 20},
                "default": {"up_bps": 140, "down_bps": 780},
            },
            "by_route": {
                "gateway": {"conns": 0, "up_bytes": 0, "down_bytes": 0},
                "upstream": {"conns": 8, "up_bytes": 4100, "down_bytes": 29300},
            },
            "by_class": {
                "ai": {"conns": 2, "up_bytes": 1000, "down_bytes": 5000},
                "default": {"conns": 6, "up_bytes": 3100, "down_bytes": 24300},
            },
        },
    }
    p = wb._panel_ctx(st, True)
    assert (p["ai_up_bps"], p["ai_down_bps"]) == (150, 800)
    assert p["ai_conns"] == 8 and p["ai_up_bytes"] == 4100 and p["ai_down_bytes"] == 29300
    # Gateway is intentionally only the audited media-bypass branch.
    assert p["gw_conns"] == 0 and p["gw_down_bps"] == 0
    c = wb._ctx(st)
    assert c["other_label"] == "优选出口（默认）"
    assert c["gateway_used"] is False


def run_all():
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("PASS", name)
    print("ALL %d WORKBENCH POLISH TESTS PASSED" % len(tests))


if __name__ == "__main__":
    run_all()
