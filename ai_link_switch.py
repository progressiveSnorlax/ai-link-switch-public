# -*- coding: utf-8 -*-
"""AI 串联开关 — entry point. `--relay` runs the headless smart relay."""
from __future__ import annotations

import sys


def main() -> int:
    import ailink_core as core
    if "--relay" in sys.argv[1:]:
        try:
            cfg = core.load_config()
            args = sys.argv[1:]
            if "--port" in args:
                idx = args.index("--port")
                if idx + 1 < len(args):
                    cfg["relay"]["listen_port"] = int(args[idx + 1])
            return core.run_relay(cfg)
        except Exception as exc:  # never show a dialog for the background relay
            core._append_log(core.log_dir() / "relay.log", "relay fatal: %r" % (exc,))
            return 1
    first_run = False
    try:
        cfg = core.load_config()
    except FileNotFoundError:
        # Brand-new user: start with the zero-dependency direct mode and open the
        # friendly setup wizard. Nothing is installed or left running.
        first_run = True
        cfg = core.normalize_config({})
        cfg["routing"]["ai_exit"] = "direct"
        cfg["routing"]["default_exit"] = "direct"
        try:
            core.save_config(cfg)
        except Exception:
            pass
    except Exception as exc:
        try:
            import tkinter as tk
            from tkinter import messagebox
            r = tk.Tk()
            r.withdraw()
            messagebox.showerror(core.APP_NAME, "读取配置失败：%r\n\n将使用默认设置启动。" % (exc,), parent=r)
            r.destroy()
        except Exception:
            pass
        first_run = True
        cfg = core.normalize_config({})
        cfg["routing"]["ai_exit"] = "direct"
        cfg["routing"]["default_exit"] = "direct"
    from ailink_v2 import run_gui
    return run_gui(cfg, first_run=first_run)


if __name__ == "__main__":
    sys.exit(main())
