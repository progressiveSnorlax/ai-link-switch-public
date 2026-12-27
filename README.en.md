# AI Link Switch

![version](https://img.shields.io/badge/version-v2.3.0-6d5ce7) ![CI](https://github.com/progressiveSnorlax/ai-link-switch-public/actions/workflows/ci.yml/badge.svg) ![platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0ea5e9) ![python](https://img.shields.io/badge/python-3.11%2B-3776ab) ![license](https://img.shields.io/badge/license-MIT-22c55e)

A vendor-neutral Windows smart-routing panel. Bring your own local proxy and a dedicated upstream, local mixed port, or direct connection. Smart mode sends only AI domains to the chosen exit; **v2.3.0 adds Identity Protection mode**, where identity-related and unknown public domains default to the premium exit, with direct rules and audited pure-media bypasses as exceptions. No bundled nodes, subscriptions, vendor lock-in, telemetry, or fixed ports.

[中文](README.md)

![AI Link Switch v2.3.0 — Identity Protection home](screenshots/home_identity.png)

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
| **Identity Protection**: any public host not direct or bypassed (including unknown sites and OAuth domains) | `routing.ai_exit` (mode is allowed only with `upstream`) |
| **Identity Protection**: `routing.bypass_domains` (default `googlevideo.com`, `ytimg.com`, `ggpht.com`) when a local gateway exists | Local mixed port (`gateway`) for audited pure-media delivery |
| `routing.direct_domains` (common direct list) | Direct from this PC, in either mode |
| **Smart mode**: `routing.ai_domains` (71 deduplicated AI domains by default, including Antigravity and Meta Muse / Meta AI; editable) | `routing.ai_exit`: `upstream`, `gateway`, or `direct` |
| **Smart mode**: everything else | `routing.default_exit`: `gateway` or `direct` |

Switch modes with **Settings → Routing mode**. Identity Protection is fail-safe for new services such as Muse, but all unknown public traffic shares the premium exit's bandwidth (10 Mbps in the reference deployment). It is not a high-throughput download or gaming mode. Without a dedicated upstream the app refuses to enable it and keeps Smart mode rather than silently downgrading.

The relay is a loopback HTTP proxy. CONNECT tunnels are forwarded through an authenticated upstream or your local mixed port; gateway-only and direct modes need no dedicated upstream credentials. Probe and routing checks run before the system proxy is enabled; any failure stops the relay and avoids a half-enabled state. Only standard, portable capabilities are included — no vendor-specific nodes, protocols, subscriptions, or cloud service.

**Config migration.** `schema_version` versions the built-in routing defaults. On the first load after upgrading to v2.2.0, an existing canonical config receives `muse.ai`, `meta.com`, and `meta.ai` once without replacing custom entries (older configs also receive `antigravity.google`). After migration, removing a built-in domain is respected and it is not re-added on every launch. Shared Meta social-login domains are enabled only in the mobile identity profile, not in the desktop default list. Legacy configs that only define legacy routing names are left unchanged.

## Privacy

No telemetry, accounts, or cloud sync. Config, real-time counters and events stay on this machine; events are held in memory only. Screenshots, tests, and examples use synthetic or RFC 5737 documentation values. See [SECURITY.md](SECURITY.md).

### Microsoft Store and other UWP apps

The relay is a loopback (`127.0.0.1`) system proxy. UWP/AppContainer apps are isolated from loopback by default, so Microsoft Store may bypass or fail to use it. v2.3.0 does not change UWP or WinHTTP settings automatically. For the required packages only, an elevated terminal can add targeted exemptions:

```powershell
CheckNetIsolation LoopbackExempt -a -n="Microsoft.WindowsStore_8wekyb3d8bbwe"
CheckNetIsolation LoopbackExempt -a -n="Microsoft.StorePurchaseApp_8wekyb3d8bbwe"
```

Replace `-a` with `-d` to remove an exemption. Avoid exempting every UWP package. This is not a TUN driver; some background download stacks may still bypass the proxy.

## Development

Python 3.11+, Windows 10/11. GUI is custom-drawn with Tkinter + Pillow; networking uses `httpx`; tray support uses `pystray`.

Pushes to `main` and pull requests run the five offline test suites on Windows with Python 3.11 and 3.12 via GitHub Actions (`.github/workflows/ci.yml`). The optional profile generator additionally requires PyYAML.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

python tests\test_core.py
python tests\test_metrics.py
python tests\test_v2_controller.py
python tests\test_workbench_polish.py
python tests\test_chain_profiles.py
python tools\preview_workbench.py   # synthetic documentation previews
python -m PyInstaller AILinkSwitch.spec --noconfirm --clean
```

Run from source with `python ai_link_switch.py`. The GUI launches `--relay` on demand; manual use is not normally needed. Main modules: `ailink_core.py` (config, routing, proxy/upstream/gateway, probes, system proxy, stats/events), `ailink_ui.py` (base lifecycle/tray), `ailink_v2.py` (v2 controller: navigation, forms, validation, probes, sampling), `ailink_workbench.py` (v2.1 six-page renderer and hit-testing). Preview output defaults to `v2-previews/` and can be redirected with `AILINK_PREVIEW_DIR`.

### Mobile chaining: identity-protection profile generator (v1, experimental)

`ailink_chain.py` and `tools/build_mobile_profiles.py` derive private Clash/Mihomo mobile profiles from a local base; they make no network requests and do not change the desktop GUI or its routing. The base must contain Nano outbounds and a separate residential proxy named `JP-Static` by default. Real credentials stay under the git-ignored `mobile/` directory.

```powershell
python tools\build_mobile_profiles.py --input mobile\nano-plus-jp-static.yaml --out-dir mobile\profiles `
  --explain muse.ai auth.muse.ai ai.meta.com googlevideo.com www.unknown-ai-startup.example
```

The CLI prints only counts, output paths and requested host explanations; never print or commit a generated profile. Both outputs force `mode: rule`, remove `JP-Static` from every selectable group, and set its `dialer-proxy` to the manual main selector (`🚀 节点选择`). Changing the selected Nano outbound therefore moves both ordinary traffic and the residential proxy's transport leg. `identity.yaml` routes reviewed pure-media CDNs to the manual Nano selector, identity packs and built-in AI domains to `JP-Static`, preserves original `DIRECT`/`REJECT` rules, and ends with `MATCH,JP-Static`: unknown public domains fail safe to the residential exit. It disables IPv6 in the profile and DNS, is intended for registration/login and region-sensitive sessions, and shares the residential line's bandwidth (10 Mbps in the reference deployment). `daily.yaml` keeps the subscription's routing for ordinary browsing and only prepends applicable identity packs, so it does not provide the same unknown-domain guarantee.

`profiles/service-packs.json` is a public, versioned registry grouped by service ecosystem rather than individual URLs. The first added pack, `meta-muse`, covers `muse.ai`, `meta.com`, `meta.ai`, with shared Meta sign-in/asset domains enabled only in identity mode. `--bulk-bypass` accepts explicit pure-media suffixes; a value equal to or broader than an identity domain is rejected. `--explain` evaluates domain rules offline only: IP/CIDR, GEOIP and PROCESS rules are not resolved and are reported as unmatched/unknown. v1 does not automatically merge subscriptions, provide a TUN driver, modify WinHTTP/UWP settings, or guarantee UDP, NAT type, regional eligibility or third-party risk checks.

## Changelog

See [CHANGELOG.md](CHANGELOG.md). **v2.2.1** repairs a legacy mangled SmartDNS rule in generated profiles and makes `--explain` UTF-8 safe on GBK Windows consoles. **v2.2.0** adds the experimental mobile identity/daily profile generator with Meta Muse service packs and fail-safe unknown-domain routing, plus one-time desktop defaults for `muse.ai`, `meta.com`, and `meta.ai` (`schema_version: 3`). The desktop UI is unchanged. **v2.1.2** added the official `antigravity.google` route, config-schema migration, duplicate-free built-in domain checks, and Windows CI for the offline test suites.

**v2.1.1** is the polished v2.1 release: a switch + two live channels on Home, Setup Wizard as a sidebar page, simplified Settings with a convenient wizard shortcut, clearer validation and checkup copy, and removal of non-portable extras and legacy renderers.

## License

[MIT](LICENSE). Contributions welcome under [CONTRIBUTING.md](CONTRIBUTING.md); never submit real credentials, nodes, logs, or screenshots.
