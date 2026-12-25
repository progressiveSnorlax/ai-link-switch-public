# AI Link Switch

![version](https://img.shields.io/badge/version-v1.5.0-6d5ce7) ![platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0ea5e9) ![python](https://img.shields.io/badge/python-3.11%2B-3776ab) ![license](https://img.shields.io/badge/license-MIT-22c55e)

**A vendor-neutral Windows desktop app for sending only the AI traffic you choose through the exit you choose.**

[中文](README.md) · English

![AI Link Switch v1.5.0 — light workbench, enabled](screenshots/on.png)

> All screenshots use **synthetic demo data only**: `JP` is just a sample region, `203.0.113.10` / `198.51.100.7` are RFC 5737 documentation addresses, and `54321` is a sample loopback port. No real nodes, accounts, keys or exit IPs are shown.

## What it does

AI Link Switch runs a loopback-only HTTP smart proxy plus a small Windows panel. It splits traffic by hostname into three routes:

| Route | Destination |
| --- | --- |
| `ai_domains` (+ optional `ai_extra_domains`) | Chosen **AI exit**: `ai_exit = upstream`, `gateway`, or `direct` |
| `direct_domains` | Local direct connection |
| Everything else | `default_exit`: `gateway` or `direct` |

### Exit modes

- **`upstream`** — AI domains use your own authenticated HTTP proxy (standard HTTP `CONNECT`). Static residential, ISP, mobile or hosting proxies all work; IP traits are shown objectively, not enforced by default.
- **`gateway`** — AI domains use an existing local HTTP/SOCKS mixed port. No separate upstream is required. Default `127.0.0.1:65532`, configurable.
- **`direct`** — AI domains connect directly from this PC. Zero extra dependencies when your current network already reaches the AI services you need; useful for users who are already in a supported region or have a working direct connection.

No proxy brand, provider, node name, region or fixed local port is hard-coded. The app only writes the current user's WinINET proxy settings while enabled.

## v1.5.0 highlights

- **Light “workbench” UI** — lavender gradient, white rounded cards, purple power button, soft shadows, a left sidebar with current status / Home / Settings / current configuration summary. The central power button, sidebar entries and Settings are real clickable controls with hover feedback.
- **Graphical setup wizard for beginners — no JSON editing needed.** On first launch (when `config.json` is absent) a “首次使用 · 设置向导” opens automatically; later reopen it from the left sidebar **设置**. Pick an exit mode, enter your own upstream or local mixed port (with one-click local-port auto detection), optionally test it in place, choose what other traffic does and choose what the close button should do, then press **保存并应用**. Existing installations are never overwritten by the first-run wizard.
- **Close button behavior is yours to choose** — default *最小化到托盘，继续在后台运行* (hide to the system tray; active routing keeps working; double-click the tray icon to reopen; tray menu also offers **显示主界面 / 退出并断开**), or *直接断开并退出程序* (immediately disable routing if enabled and exit, leaving nothing behind). Stored in `ui.close_action` as `tray` or `disconnect_exit`.
- **On-demand, always lean** — Opening the panel only inspects status. The background relay starts only when you switch it on and stops when you switch it off. No Windows service, driver or auto-start registry entry is installed by the app.
- **Fail-closed preflight** — Before enabling, check the local gateway if the mode needs it, detect the selected exit, validate an optional expected IP, and probe AI availability with invalid placeholder keys. Nothing is spent and no real account keys are sent.
- **Real route verification** — After preflight the relay starts and the actual AI/default routes are exercised through the local relay. Only then is the system proxy enabled; any failure rolls back and stops the relay.
- **Preview while off** — In the off state the panel still checks exit reachability and AI availability. The right card shows green **可用** / **Available** or a red reason without starting the relay or touching proxy settings.
- **Automatic loopback port** — `relay.listen_port: 0` picks a free loopback port when needed and persists it. The panel always displays the actual `127.0.0.1:<port>` once assigned.
- **Embedded notices** — Errors are drawn inside the panel (amber for unmet prerequisites, red for other failures); no native Windows message boxes. Click **知道了** or press `Esc` to dismiss; they also auto-hide after about nine seconds.
- **Factual IP traits** — Shows residential/mobile/hosting/proxy traits from public IP data. Hosting or proxy-marked exits are allowed by default (`block_flagged_exit: false`); opt in to strict blocking from the wizard’s Advanced section or config.
- **Self-contained, open source** — MIT-licensed Python/Tkinter/Pillow app; no real credentials, upstream hosts, exit IPs, personal proxy tools or logs are shipped. Screenshots in this repository are rendered from synthetic state.

### More screenshots

| Off — exit available | Off — exit unavailable |
| --- | --- |
| ![off available](screenshots/off_available.png) | ![off unavailable](screenshots/off_unavailable.png) |

| `ai_exit=gateway` | `ai_exit=direct` |
| --- | --- |
| ![gateway mode](screenshots/gateway_mode.png) | ![direct mode](screenshots/direct_only.png) |

![gateway not connected — embedded notice](screenshots/gateway_down.png)

## Quick start

### New users: use the graphical wizard

1. Start `AILinkSwitch.exe` (or `python ai_link_switch.py` from source).
2. First run shows **首次使用 · 设置向导**:
   - **Step 1 — Choose the AI exit**: own dedicated authenticated HTTP exit (host / port / username / password, optional expected exit IP); existing local proxy (mixed port + auto-detect); or direct connection. Use **测试这个出口 / 测试这个通道 / 测试直连** to probe using current form values without saving or enabling anything.
   - **Step 2 — Other traffic**: route through your local proxy as usual (`default_exit=gateway`) or direct (`default_exit=direct`). Selecting direct-only AI mode auto-switches this to direct; switch it back if you want normal browsing through your local tool.
   - **Step 3 — Close button behavior**: minimize to tray and keep running (recommended) or disconnect and exit.
   - Optional **高级选项**: enable extra AI sites, or strict mode that rejects hosting/proxy-marked IPs.
3. Press **保存并应用**. The main window opens (or refreshes) with the new palette and status. Reopen the wizard any time from the left sidebar **设置** (or hover the “设置” pill and click the gear).
4. When both bottom cards are green and the exit is usable, click the large circular power button. The ring turns into the vivid active state and the left status pill switches to **使用中**.

### Already comfortable with config files

1. Copy `config.example.json` to `config.json` in the app data directory (never commit it).
2. Pick an exit mode:
   - `upstream`: set `relay.upstream_host`, `upstream_port`, `upstream_auth` (`user:password`) and `expected_exit_ip` (or `""` to skip the IP equality check);
   - `gateway`: set `gateway.mixed_port` to your local proxy's HTTP/SOCKS mixed port; upstream can be empty;
   - `direct`: no upstream or local proxy needed.
3. Start the app and click the big power button. The wizard and config file produce the same normalized `config.json`; the wizard is simply a form on top of it.

`config.example.json` contains only placeholders (`residential-proxy.example`, `YOUR_PROXY_USERNAME:YOUR_PROXY_PASSWORD`, RFC 5737 addresses). Domain lists and all tunables are overridable.

### Configuration sections

`relay`, `expected_exit_ip`, `gateway`, `routing`, `detection`, `update`, `ui`, `probes`, `proxy`. See the Chinese README or the annotated `config.example.json` for details. `ui.close_action` is `tray` (default if omitted) or `disconnect_exit`.

Important `detection` switches: `enabled`, `cache_seconds`, `timeout_seconds`, `required_services`, `block_flagged_exit` (default `false`), `block_on_unknown_ai`, `refresh_on_enable`.

> Data directory: the installed app uses `%LOCALAPPDATA%\Programs\AILinkSwitch`. For source runs you can override the data directory with the `AILINK_DATA_DIR` environment variable.

## Status endpoint

While the relay is running: `GET http://127.0.0.1:<port>/__ailink/status` returns service tag, version, PID, listening address, exit modes, rule counts and uptime. Credentials are never included. The relay binds loopback only.

## Build & test

```powershell
python -m pip install -r requirements-dev.txt
python tests\test_core.py          # offline core tests (routing / evaluation / preflight / config migration)
python tests\test_settings.py      # offline settings-wizard tests
python -m py_compile ailink_core.py ailink_ui.py ailink_settings.py ailink_light.py ai_link_switch.py

python -m PyInstaller --noconfirm --clean --onefile --windowed `
  --name AILinkSwitch --icon assets\app.ico --add-data "assets;assets" `
  --collect-all httpx --collect-all httpcore --collect-all h11 --collect-all anyio `
  --collect-all certifi --hidden-import sniffio --hidden-import idna --hidden-import pystray --hidden-import pystray._win32 ai_link_switch.py
```

Requires Windows 10/11 x64 and Python 3.11+ for source runs/builds. Runtime dependencies: `httpx`, `Pillow`, `pystray`.

## Privacy & security

- No real credentials, upstream addresses, exit IPs, subscriptions, node data, proxy-tool names or user logs are included in this repository.
- All example values and screenshots are synthetic/placeholders.
- AI probes use hardcoded invalid placeholder keys and cannot spend real quota. They send no real credentials.
- Diagnostics contact Cloudflare trace, ip-api.com, and AI probe endpoints; configurable or disableable via `detection` and `gateway.test_urls`.
- Real `config.json` is stored locally only, is git-ignored and contains any upstream credentials in plain text — keep it private.
- MIT License — see [LICENSE](LICENSE). More in [SECURITY.md](SECURITY.md) and [CHANGELOG.md](CHANGELOG.md).
