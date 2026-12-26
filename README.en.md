# AI Link Switch

![version](https://img.shields.io/badge/version-v2.1.2-6d5ce7) ![CI](https://github.com/progressiveSnorlax/ai-link-switch-public/actions/workflows/ci.yml/badge.svg) ![platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0ea5e9) ![python](https://img.shields.io/badge/python-3.11%2B-3776ab) ![license](https://img.shields.io/badge/license-MIT-22c55e)

A vendor-neutral Windows smart-routing panel for AI traffic. Bring your own local proxy and choose how AI domains leave the machine — a dedicated authenticated HTTP upstream, your existing local mixed-port proxy, or a direct connection. Other traffic keeps your usual route. No bundled nodes, subscriptions, vendor lock-in, telemetry, or fixed ports.

[中文](README.md)

![AI Link Switch v2.1.2 — dual-channel live home](screenshots/home_on.png)

> All screenshots are rendered from **synthetic demo data**. `JP`, `203.0.113.10`, `198.51.100.7`, `AS64500`, `7891`, and `65532` are placeholders or example values, not real nodes, accounts, or exit IPs.

## v2.1 — one switch, two live channels

- **The top-left status card is the power switch on Home.** Click the whole card to enable or disable routing; it highlights on hover and shows the live session duration. On other pages it is status-only.
- **Left card — local proxy channel:** real entry address, health and measured latency in milliseconds with a quality grade, live upload/download speed and trend, session bytes, active connections, gateway region when detected, and the system-proxy listener.
- **Right card — preferred exit:** actual exit city/region, IP, ISP/ASN, objective IP quality and risk chips, real AI-service availability with latency, and **AI-only** live speed, trend, session bytes and active connections.
- Both cards poll the local relay every 1–2 seconds; each trend keeps the latest 60 samples. The large live-rate figures and the newest chart point read the *same* smoothed sample: real byte deltas are lightly smoothed (factor 0.35) so short bursts decay smoothly instead of leaving the headline at zero while the chart shows spikes. The first valid delta is shown immediately. Statistics are kept in memory for the current session and are cleared when the app exits. Unavailable measurements are shown as missing/zero, never fabricated.

Six pages appear in the sidebar: **Home / Network Checkup / Activity / Settings / Setup Wizard / Help & About**. The former standalone routes diagram and the bottom-left current-config summary were removed so the home page itself is the monitoring console.

| Page | What it does |
| --- | --- |
| Home | Global switch on the sidebar brand card + the two live channel cards described above |
| Network Checkup | On-demand real probes: exit IP, region, line type, risk flags, local proxy health, and actual availability/latency of Gemini, ChatGPT, Claude and related services. Green=available, red=restricted, amber=unconfirmed, not cached as success |
| Activity | In-memory session dashboard: uptime, bytes, handled connections, active connections, connection shares for AI / other / direct, and recent events |
| Settings | Only common options: appearance, launch mode, AI-flow exit, other-traffic route, local proxy port, close-window behavior (tray or disconnect & exit), plus a quick wizard shortcut at the bottom |
| Setup Wizard | Full configuration form embedded as its own top-level sidebar page — no second window. Three AI exit modes, other-traffic routing, close behavior, real test buttons, inline validation and notices with reserved breathing room under each field row. Supports keyboard editing with masked passwords |
| Help & About | Version, three-step guide, FAQ and project links |

## Quick start

1. **First launch** opens the embedded Setup Wizard when no config exists.
   - **Dedicated exit:** host, port, username, password of an authenticated HTTP upstream (optional expected exit IP).
   - **Existing local proxy:** loopback address and HTTP/SOCKS mixed port (with automatic local port detection and real testing).
   - **Direct:** no fields; use this when your current network already reaches the AI services you need.
2. Choose where other traffic goes: through the local proxy channel or direct. Only hosts matching the AI domain list are sent to the chosen AI exit.
3. Use the test buttons (they never save config or touch the system proxy), then **Save and apply**. No restart is needed.
4. On Home, click the **top-left status card** to turn routing on; click again to turn it off. Watch the left and right cards for real-time proxy/exit telemetry.
5. Closing the window minimizes to the tray by default and keeps routing alive; switch it to disconnect-and-exit if preferred. The app does not auto-start at login and does not keep a background relay before switching on.

Configuration for the installed build lives in `%LOCALAPPDATA%\Programs\AILinkSwitch\config.json` with logs under `logs/`. See [config.example.json](config.example.json) for neutral placeholders. The app binds only to `127.0.0.1`, picks a temporary loopback port when switched on if configured as 0, and rolls back if enabling the system proxy or preflight fails. Upstream credentials stay on this machine and are not written to logs. The config file is plain JSON, not an encrypted vault; protect your Windows account and disk.

## Routing model

| Traffic | Destination |
| --- | --- |
| Hostname/subdomain matches `routing.ai_domains` (68 de-duplicated common AI domains by default, including Antigravity; editable) | `routing.ai_exit`: `upstream` (dedicated authenticated HTTP proxy), `gateway` (local mixed-port proxy), or `direct` |
| Matches `routing.direct_domains` (common direct list) | Direct from this PC |
| Everything else | `routing.default_exit`: `gateway` or `direct` |

The relay is a loopback HTTP proxy. CONNECT tunnels are forwarded through an authenticated upstream or your local mixed port; gateway-only and direct modes need no dedicated upstream credentials. Probe and routing checks run before the system proxy is enabled; any failure stops the relay and avoids a half-enabled state. Only standard, portable capabilities are included — no vendor-specific nodes, protocols, subscriptions, or cloud service.

**Config migration.** `schema_version` versions the built-in routing defaults. On the first load after upgrading to v2.1.2, an existing canonical config receives `antigravity.google` once without replacing its custom entries. After migration, removing a built-in domain is respected and it is not re-added on every launch. Legacy configs that only define `residential_domains` are left unchanged.

## Privacy

No telemetry, accounts, or cloud sync. Config, real-time counters and events stay on this machine; events are held in memory only. Screenshots, tests, and examples use synthetic or RFC 5737 documentation values. See [SECURITY.md](SECURITY.md).

## Development

Python 3.11+, Windows 10/11. GUI is custom-drawn with Tkinter + Pillow; networking uses `httpx`; tray support uses `pystray`.

Pushes to `main` and pull requests run the four offline test suites on Windows with Python 3.11 and 3.12 via GitHub Actions (`.github/workflows/ci.yml`).

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

python tests\test_core.py
python tests\test_metrics.py
python tests\test_v2_controller.py
python tests\test_workbench_polish.py
python tools\preview_workbench.py   # synthetic documentation previews
python -m PyInstaller AILinkSwitch.spec --noconfirm --clean
```

Run from source with `python ai_link_switch.py`. The GUI launches `--relay` on demand; manual use is not normally needed. Main modules: `ailink_core.py` (config, routing, proxy/upstream/gateway, probes, system proxy, stats/events), `ailink_ui.py` (base lifecycle/tray), `ailink_v2.py` (v2 controller: navigation, forms, validation, probes, sampling), `ailink_workbench.py` (v2.1 six-page renderer and hit-testing). Preview output defaults to `v2-previews/` and can be redirected with `AILINK_PREVIEW_DIR`.

## Changelog

See [CHANGELOG.md](CHANGELOG.md). **v2.1.2** adds the official `antigravity.google` route, a one-time config-schema migration for existing installations, duplicate-free built-in domain checks, and Windows CI for the offline test suites. The UI and routing behaviour remain those of v2.1.1.

**v2.1.1** is the polished v2.1 release: a switch + two live channels on Home, Setup Wizard as a sidebar page, simplified Settings with a convenient wizard shortcut, clearer validation and checkup copy, and removal of non-portable extras and legacy renderers.

## License

[MIT](LICENSE). Contributions welcome under [CONTRIBUTING.md](CONTRIBUTING.md); never submit real credentials, nodes, logs, or screenshots.
