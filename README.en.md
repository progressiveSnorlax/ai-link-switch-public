# AI Link Switch

![version](https://img.shields.io/badge/version-v1.3.0-6d5ce7) ![platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0ea5e9) ![python](https://img.shields.io/badge/python-3.11%2B-3776ab) ![license](https://img.shields.io/badge/license-MIT-22c55e)

**A vendor-neutral Windows desktop panel for routing AI traffic through the exit you choose.**

[中文](README.md) · English

![AI Link Switch v1.3.0 enabled](screenshots/on.png)

> All screenshots contain **synthetic demo data only**: `ZZ` is a placeholder location code and `203.0.113.10` / `198.51.100.7` are RFC 5737 documentation addresses. No real nodes, accounts or exits are shown.

## What it does

AI Link Switch runs a loopback-only HTTP smart proxy and a small dark-mode control panel. Based on hostname it splits traffic into three routes:

| Route | Destination |
| --- | --- |
| `ai_domains` (+ optional `ai_extra_domains`) | Chosen **AI exit**: `ai_exit = upstream`, `gateway`, or `direct` |
| `direct_domains` | Local direct connection |
| Everything else | `default_exit`: `gateway` or `direct` |

### Exit modes

- **`upstream`** — Send AI domains through your own authenticated HTTP proxy (standard HTTP `CONNECT`; static residential, ISP, mobile or hosting proxies are all fine — IP traits are shown, not enforced by default).
- **`gateway`** — Send AI domains through your existing local HTTP/SOCKS mixed port. No separate upstream required.
- **`direct`** — Connect AI domains directly from this machine. Works with zero extra dependencies when your current network already reaches the services you need.

It is not tied to any specific proxy brand or fixed port. The gateway defaults to `127.0.0.1:65532`, configurable under `gateway.mixed_host` / `gateway.mixed_port`.

## Highlights

- **On-demand, always lean** — Opening the panel only inspects status. The background relay starts when you switch it on and stops when you switch it off. No startup entry, Windows service, or driver.
- **Fail-closed preflight** — Before enabling: check the local gateway (if the selected mode needs it), detect the AI exit, validate an optional expected IP, and probe AI service availability with dummy invalid keys. Nothing is spent and no real account keys are used.
- **Real route verification** — After preflight, the relay is started and both the default route and the AI route are exercised through the local relay. Only then is the Windows WinINET proxy set; any failure rolls back and stops the relay.
- **Preview while off** — In the off state the panel still checks exit reachability and AI service availability. The right card shows green **Available** or a red reason without starting the relay or touching proxy settings.
- **Automatic loopback port** — `relay.listen_port: 0` picks a free port when needed and persists it. The panel always displays the actual `127.0.0.1:<port>`.
- **Embedded notices** — Errors are drawn inside the panel; no native Windows message boxes.
- **Factual IP traits** — Shows residential/mobile/hosting/proxy traits returned by public IP data. Flagged exits are allowed by default (`block_flagged_exit: false`); opt in to block them.

### More screenshots

| Off — exit available | Off — exit unavailable |
| --- | --- |
| ![off available](screenshots/off_available.png) | ![off unavailable](screenshots/off_unavailable.png) |

| `ai_exit=gateway` | `ai_exit=direct` |
| --- | --- |
| ![gateway mode](screenshots/gateway_mode.png) | ![direct mode](screenshots/direct_only.png) |

![gateway not connected](screenshots/gateway_down.png)

## Quick start

1. Copy `config.example.json` to `config.json` (never commit it).
2. Pick an exit mode:
   - `upstream`: set `relay.upstream_host`, `upstream_port`, `upstream_auth` (`user:password`) and `expected_exit_ip` (or `""` to skip the IP check).
   - `gateway`: set `gateway.mixed_port` to your local proxy client's HTTP/SOCKS mixed port; upstream can be empty.
   - `direct`: no upstream or local proxy needed.
3. Start `AILinkSwitch.exe` (or `python ai_link_switch.py`) and click the big power button when both cards are green.

`config.example.json` contains only placeholders (`residential-proxy.example`, `YOUR_PROXY_USERNAME:YOUR_PROXY_PASSWORD`, RFC 5737 addresses). Defaults, domain lists and all tunables are fully overridable.

### Configuration sections

`relay`, `expected_exit_ip`, `gateway`, `routing`, `detection`, `probes`, `proxy`, `update`. See the Chinese README or the annotated `config.example.json` for every field.

Important `detection` switches: `enabled`, `cache_seconds`, `timeout_seconds`, `required_services`, `block_flagged_exit` (default `false`), `block_on_unknown_ai`, `refresh_on_enable`.

## Status endpoint

While the relay is running: `GET http://127.0.0.1:<port>/__ailink/status` returns service tag, version, PID, listening address, exit modes, rule counts and uptime. Credentials are never included. The relay binds loopback only.

## Build & test

```powershell
python -m pip install -r requirements-dev.txt
python tests\test_core.py
python -m py_compile ailink_core.py ailink_ui.py ai_link_switch.py

python -m PyInstaller --noconfirm --clean --onefile --windowed `
  --name AILinkSwitch --icon assets\app.ico --add-data "assets;assets" `
  --collect-all httpx --collect-all httpcore --collect-all h11 --collect-all anyio `
  --collect-all certifi --hidden-import sniffio --hidden-import idna ai_link_switch.py
```

Requires Windows 10/11 x64 and Python 3.11+ for source runs/builds. Runtime dependencies: `httpx`, `Pillow`.

## Privacy & security

- No real credentials, upstream addresses, exit IPs, subscriptions, node data, or user logs are included in this repository.
- All example values and screenshots are synthetic/placeholders.
- AI probes use hardcoded invalid placeholder keys and cannot spend real quota.
- Diagnostics contact Cloudflare trace, ip-api.com, and AI probe endpoints; configurable or disableable via `detection` and `gateway.test_urls`.
- MIT License — see [LICENSE](LICENSE). More in [SECURITY.md](SECURITY.md) and [CHANGELOG.md](CHANGELOG.md).
