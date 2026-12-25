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
    try:
        cfg = core.load_config()
    except Exception as exc:
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, "读取配置失败：%r" % (exc,), core.APP_NAME, 0x10)
        except Exception:
            pass
        return 1
    from ailink_ui import run_gui
    return run_gui(cfg)


if __name__ == "__main__":
    sys.exit(main())
