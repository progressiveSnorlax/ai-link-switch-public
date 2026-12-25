# -*- coding: utf-8 -*-
"""Offline tests for the settings wizard model (no network, no real credentials).

Uses one withdrawn Tk root for the whole run. If no desktop/window station is
available it prints SKIP and returns exit code 77.
"""
import copy
import sys
import tkinter as tk
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ailink_core as core
import ailink_settings as settings

ROOT = None


def demo_cfg():
    return core.normalize_config({
        "relay": {
            "listen_host": "127.0.0.1", "listen_port": 0,
            "upstream_host": "proxy.example", "upstream_port": 7085,
            "upstream_auth": "demo-user:demo-pass",
        },
        "expected_exit_ip": "203.0.113.10",
        "gateway": {"mixed_host": "127.0.0.1", "mixed_port": 7890},
        "routing": {"ai_exit": "upstream", "default_exit": "gateway"},
        "ui": {"close_action": "tray"},
    })


def make_dialog(cfg, first_run=False):
    global ROOT
    if ROOT is None:
        ROOT = tk.Tk()
        ROOT.withdraw()
    saved = []
    dlg = settings.SettingsDialog(ROOT, cfg, on_save=lambda c: saved.append(c), first_run=first_run)
    dlg.update_idletasks()
    return dlg, saved


def main():
    global ROOT
    try:
        ROOT = tk.Tk()
        ROOT.withdraw()
    except tk.TclError as exc:
        print("SKIP settings UI test: no display available:", exc)
        return 77
    try:
        # ---------------- initial values from config ----------------
        dlg, saved = make_dialog(demo_cfg())
        assert dlg.v_mode.get() == "upstream"
        assert dlg.v_default.get() == "gateway"
        assert dlg.v_up_host.get() == "proxy.example"
        assert dlg.v_up_port.get() == "7085"
        assert dlg.v_up_user.get() == "demo-user"
        assert dlg.v_up_pwd.get() == "demo-pass"
        assert dlg._pwd_entry.cget("show") != ""     # password masked by default
        dlg._toggle_pwd(); assert dlg._pwd_entry.cget("show") == ""
        dlg._toggle_pwd(); assert dlg._pwd_entry.cget("show") != ""
        assert dlg.v_close.get() == "tray"
        assert dlg.v_extra.get() is False and dlg.v_strict.get() is False

        # ---------------- save upstream ----------------
        dlg._save()
        assert len(saved) == 1 and dlg._closed
        c1 = saved[-1]
        assert c1["routing"]["ai_exit"] == "upstream"
        assert c1["routing"]["default_exit"] == "gateway"
        assert c1["relay"]["upstream_auth"] == "demo-user:demo-pass"
        assert c1["expected_exit_ip"] == "203.0.113.10"
        assert c1["ui"] == {"close_action": "tray"}

        # ---------------- gateway mode + all options ----------------
        dlg, saved = make_dialog(demo_cfg())
        dlg.v_mode.set("gateway"); dlg._mode_changed()
        assert dlg.v_default.get() == "gateway"
        assert dlg._frames["gateway"].winfo_manager() == "grid"
        assert dlg._frames["upstream"].winfo_manager() == ""
        dlg.v_gw_port.set("7890")
        dlg.v_close.set("disconnect_exit")
        dlg.v_strict.set(True)
        dlg.v_extra.set(True)
        dlg._save()
        assert dlg._closed and len(saved) == 1
        c2 = saved[-1]
        assert c2["routing"]["ai_exit"] == "gateway"
        assert c2["routing"]["default_exit"] == "gateway"
        assert c2["gateway"]["mixed_port"] == 7890
        assert c2["ui"]["close_action"] == "disconnect_exit"
        assert c2["detection"]["block_flagged_exit"] is True
        assert c2["routing"]["ai_extra_enabled"] is True
        assert c2["relay"]["upstream_auth"] == "demo-user:demo-pass"  # kept for switching back

        # ---------------- direct mode: nothing required ----------------
        dlg, saved = make_dialog(demo_cfg())
        dlg.v_gw_port.set("")
        dlg.v_mode.set("direct"); dlg._mode_changed()
        assert dlg.v_default.get() == "direct"
        dlg._save()
        assert dlg._closed and len(saved) == 1
        c3 = saved[-1]
        assert c3["routing"]["ai_exit"] == "direct"
        assert c3["routing"]["default_exit"] == "direct"
        assert c3["expected_exit_ip"] == ""

        # ---------------- auto-defaults when switching modes ----------------
        dlg, saved = make_dialog(demo_cfg())
        dlg.v_mode.set("direct"); dlg._mode_changed()
        assert dlg.v_default.get() == "direct"
        dlg.v_mode.set("gateway"); dlg._mode_changed()
        assert dlg.v_default.get() == "gateway"
        dlg.v_mode.set("direct"); dlg._mode_changed()
        assert dlg.v_default.get() == "direct"
        dlg.v_mode.set("upstream"); dlg._mode_changed()
        assert dlg.v_default.get() == "gateway"       # proxy user: regular traffic follows local proxy
        # the user can still explicitly choose default=direct with an upstream AI exit
        dlg._pick_default("direct")
        assert dlg.v_default.get() == "direct"
        dlg._save()
        assert saved[-1]["routing"]["ai_exit"] == "upstream"
        assert saved[-1]["routing"]["default_exit"] == "direct"

        # ---------------- validation errors are shown in footer ----------------
        dlg, saved = make_dialog(demo_cfg())
        dlg.v_mode.set("gateway"); dlg._mode_changed()
        dlg.v_gw_port.set("abc")
        dlg._save()
        assert not saved and not dlg._closed
        assert "只能填数字" in dlg._footer_status.cget("text")
        dlg.v_gw_port.set("7890")
        dlg.v_close.set("disconnect_exit")
        dlg._save()
        assert len(saved) == 1 and saved[-1]["ui"]["close_action"] == "disconnect_exit"

        dlg, saved = make_dialog(demo_cfg())
        dlg.v_mode.set("upstream"); dlg._mode_changed()
        dlg.v_up_host.set("")
        dlg._save()
        assert not saved and not dlg._closed
        assert "代理地址" in dlg._footer_status.cget("text")

        dlg, saved = make_dialog(demo_cfg())
        dlg.v_mode.set("gateway"); dlg._mode_changed()
        dlg.v_gw_port.set("")
        dlg._save()
        assert not saved and not dlg._closed
        assert "混合端口" in dlg._footer_status.cget("text")

        # ---------------- first-run variant ----------------
        dlg, saved = make_dialog(core.normalize_config({}), first_run=True)
        assert dlg.first_run is True
        assert dlg.v_close.get() == "tray"
        assert dlg._collect_config()["ui"]["close_action"] == "tray"
        dlg.v_mode.set("direct"); dlg._mode_changed()
        dlg._save()
        assert len(saved) == 1 and saved[-1]["routing"]["ai_exit"] == "direct"
    except Exception:
        try:
            ROOT.destroy()
        except Exception:
            pass
        raise
    try:
        ROOT.destroy()
    except Exception:
        pass
    print("ALL SETTINGS TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
