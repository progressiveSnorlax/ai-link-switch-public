# AI 串联开关 · AI Link Switch

![version](https://img.shields.io/badge/version-v1.5.0-6d5ce7) ![platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0ea5e9) ![python](https://img.shields.io/badge/python-3.11%2B-3776ab) ![license](https://img.shields.io/badge/license-MIT-22c55e)

**一个面向所有人的 Windows AI 智能分流面板。** 不绑定任何特定代理软件，不假定你用的是某一种宽带或住宅 IP，也不要求某个固定端口：你现有的本地代理工具 + 你自选的出口都可以配合使用。

[中文](#ai-串联开关--ai-link-switch) · [English](README.en.md)

![v1.5.0 开启状态](screenshots/on.png)

> 文档截图为**完全合成的演示数据**（`JP` / `ZZ` 仅为示意位置码，`203.0.113.10` / `198.51.100.7` 为 RFC 5737 文档保留地址，`54321` 为示例本地端口），不代表任何真实节点、账号或出口。

> **v1.5.0 新外观与新手指引**：界面改用浅色「工作台」设计（浅紫背景、白色圆角卡片、中央大电源按钮、左侧状态与导航）；首次启动自动弹出**图形化设置向导**，三步选好 AI 出口、其他流量去向和关闭按钮行为即可，无需改 JSON。之后点击左侧「设置」（或把鼠标移到标签上点齿轮）可随时重新打开。主界面的圆环按钮与左侧导航均可直接点击。

## 图形化设置（推荐，新手无需改配置文件）

![v1.5.0 浅色主界面](screenshots/on.png)

### 首次启动

第一次运行（运行目录还没有 `config.json`）会自动打开「首次使用 · 设置向导」：

1. **第 1 步：选择 AI 流量的出口**
   - **使用我自己的专用出口** — 填写任意标准认证 HTTP 代理的地址、端口、用户名、密码（可选填期望出口 IP，不知道就留空）。右侧「显示」可临时查看密码；「测试这个出口」会用表单当前值做真实探测（不写入配置、不改变系统代理）；测试通过后仍需点向导右下角「保存并应用」才生效。
   - **使用我现有的本地代理** — 只需填本地混合端口（HTTP/SOCKS 均可），默认 `127.0.0.1:65532`；点「自动检测本机端口」可扫描常用端口并填入第一个可用端口；「测试这个通道」验证连通性。
   - **本机直接连接（不需要代理）** — 当前网络本来就能访问 AI 时选这个，「测试直连」检查 AI 可用性；海外或直连可用的人无需额外代理软件或账号。
2. **第 2 步：其他上网流量怎么走**
   - 「继续走我的本地代理（和平时一样）」→ `default_exit=gateway`；
   - 「直接连接，不走代理」→ `default_exit=direct`。
   - 选纯直连 AI 模式时，向导会自动把本步切到直连，也可手动改回混合模式（此时左边本地代理端口必须可用）。
3. **第 3 步：关闭按钮行为**
   - **最小化到右下角托盘，继续在后台运行（推荐）** — 点 × 只收起面板；正在使用的分流不会中断；双击托盘图标重新打开；托盘右键菜单有「打开面板 / 断开分流并退出」。
   - **直接断开并退出程序** — 点 × 立刻关闭分流（如果开着）、断开连接并退出，不在后台留任何东西。
4. 底部「高级选项（一般不用改）」可展开：同时让扩展站点走 AI 出口（社交/视频等，默认关闭）与严格模式（拒绝机房/代理标记 IP，默认关闭）。不展开也能直接点「保存并应用」。切换成「使用我现有的本地代理」或「本机直接连接」模式时，选本机直接连接会把第 2 步自动切到直连；切换到本地代理模式时第 2 步默认沿用你当前的设置（首次使用默认直连），需要普通流量也走本地代理时请把第 2 步改成「继续走我的本地代理」。

> 「测试这个出口 / 测试这个通道 / 测试直连」只做真实探测预览，**不会写入配置、不会自动开启分流**；如果填错，向导内会显示红色原因（不弹原生报错框）。「自动检测本机端口」会先探测本机常见混合端口（包含当前配置/系统代理端口与常见 7890、7897、65532 等），找到真正可用的端口填入。保存并应用后向导会消失并回到主界面，主界面定时刷新。

### 日常使用

- **主界面新布局（仿照现代轻量网络工具）**：左侧从上到下是品牌、当前状态胶囊（已开启/已关闭）、首页、设置、当前配置摘要（AI 流量 / 其他流量 / 本地端口）；中间是大圆电源按钮；下方两张卡片分别显示本地代理通道与优选出口的状态；右上角胶囊读取系统代理真实状态。
- 左侧导航、设置、中央大电源按钮都支持**鼠标移入高亮 + 点击**（不是图片）。托盘图标也支持双击打开、右键菜单。
- 已配好环境的人继续看下面的「快速开始（按你的网络环境选一种模式）」手动配置章节；两种配置方式完全等价，向导只是用表单生成/更新同一个 `config.json`。
- 用向导保存后 `ui.close_action` 会写入配置（`tray` 或 `disconnect_exit`）；若直接手工改配置，缺省为 `tray`。
- 首次向导弹出的前提：运行数据目录里还没有 `config.json`；已有的老配置不会被覆盖，正常进入主界面。源码运行时可用环境变量 `AILINK_DATA_DIR` 指定数据目录，默认是 `%LOCALAPPDATA%\Programs\AILinkSwitch`。

---

## 为什么需要它

同一个 AI 服务，可能只想让它走某条更合适的线路，而其它网页、视频、网银、内网系统仍走原来的通道。手动切开浏览器代理很麻烦，也不够灵活。

**AI Link Switch** 在你的本机提供一个只监听回环地址的 HTTP 智能分流器：按目标域名把连接分成三路，并提供一个漂亮的小面板，一键开启、关闭和随时查看出口状态。它本身**不提供任何网络服务、不附带节点、不卖流量、不含任何真实数据**。

### 它适合谁

- 已有本地代理工具（Clash / mihomo 内核、sing-box、v2rayN、Hiddify 等）并希望只为 AI 域名指定另一条出口的人；
- 使用静态/动态住宅、ISP、移动网络、机房代理或其它 HTTP 认证代理作为「优选出口」的人；
- 本地代理通道已经足够可用，不需要额外上游，只想把 AI 域名单独指向这条通道的人；
- **当前网络本来就能直接访问所需 AI 服务**的人：可以不配置任何本地代理或上游，纯本地分流（直连模式）；
- 希望「关闭状态也能一眼看到当前出口好不好」的人：关闭时自动预检，不启动后台、不改系统代理。

---

## 核心特性

| 特性 | 说明 |
| --- | --- |
| **通用本地代理前置** | 自动探测任意本地 **HTTP / SOCKS 混合端口**（默认 `127.0.0.1:65532`，端口、主机、检测 URL 均可配置）。不改动、不读取你的代理软件配置或节点。 |
| **三种 AI 出口模式** | `ai_exit`：`upstream`（走你配置的认证 HTTP 上游，这是填写上游时的默认值）/ `gateway`（AI 域名也走本地代理通道，无需另备上游）/ `direct`（AI 域名本机直接连接，适合当前网络已可直接访问的人）。 |
| **三路分流** | `ai_domains` → 选定 AI 出口；`direct_domains` → 本机直连；**其余所有流量** → `default_exit`（`gateway` 或 `direct`）。`ai_extra_domains` 可选开启。全部清单可在 `config.json` 覆盖。 |
| **按需被动启动** | 双击只打开面板；点击开启时才启动后台 `--relay`。关闭后停止 relay，不写开机启动项，不注册服务，不装驱动。 |
| **开启前 fail-closed 预检** | 按模式依次检测：本地代理通道 → 优选出口连通性与预期 IP → AI 服务可用性（Gemini / ChatGPT / Claude 等）→ 出口实际 IP 特征；任何必需项不通过就拒绝开启。 |
| **真实路由校验** | 预检通过后先启动 relay，实际经本地代理验证普通流量走对默认出口、AI 流量走对 AI 出口；全部通过才写 Windows 系统代理，失败自动回滚并停止 relay。 |
| **关闭也能看质量** | 关闭状态经本地通道/已配置出口自动预检，右卡片直接给出绿色「可用」或红色原因（不可用 / 未连通 / 有风险），**不启动 relay、不改系统代理**。 |
| **不只认住宅 IP** | 右卡片叫「优选出口」：住宅宽带、移动网络、ISP 代理、机房代理都可以用。IP 类型只作客观标注；`block_flagged_exit` 默认 `false`，是否拦截机房/代理由你决定。 |
| **内嵌通知条** | 所有错误在面板底部自绘显示，不弹 Windows 原生消息框；点「知道了」或按 `Esc` 关闭，约 9 秒自动收起。 |
| **端口零配置** | `relay.listen_port: 0`（示例配置默认）会自动挑选一个空闲回环端口并持久化；面板始终显示**实际**监听的端口。也可显式填写固定端口。 |

### 界面预览

| 关闭状态（自动预检可用） | 关闭状态（不可用示例） |
| --- | --- |
| ![关闭可用](screenshots/off_available.png) | ![关闭不可用](screenshots/off_unavailable.png) |

| AI 走本地代理通道（`ai_exit=gateway`） | AI 直连模式（`ai_exit=direct`） |
| --- | --- |
| ![gateway 模式](screenshots/gateway_mode.png) | ![直连模式](screenshots/direct_only.png) |

![本地代理通道未连接](screenshots/gateway_down.png)

- **本地代理通道**（左卡）：只负责检测你本地混合端口和通道是否畅通，不显示任何个人代理工具/节点名称。`gateway`/`direct` 模式下无需自备它也能工作。
- **优选出口**（右卡）：`upstream` 模式走你配置的认证代理；显示 `位置代码 · 出口IP · IP 特征 · AI x/y 可用`（截图用 `ZZ` 示意）。
- **右上胶囊**：读取 Windows 注册表实际开关状态，只认本程序设置的 `ProxyEnable=1` + `ProxyServer=127.0.0.1:<实际端口>`。
- **自动刷新**：每约 2 秒更新通道与注册表状态；出口检测有短期缓存（默认 45 秒），点击开启强制重测。

---

## 快速开始

### 方式 A：自备认证 HTTP 出口（默认 upstream 模式）

1. 运行你已有的本地代理工具，确认其 HTTP/SOCKS 混合端口（示例配置 `65532`，按实际修改）。
2. 复制 `config.example.json` 为 `config.json`，填写：
   - `relay.upstream_host` / `upstream_port` / `upstream_auth`（标准 HTTP `CONNECT` 认证代理，`user:pass`）；
   - `expected_exit_ip`：你期望的出口 IP；留空 `""` 则不校验；
   - `gateway.mixed_host` / `mixed_port`：你的本地混合端口。
3. 运行 `AILinkSwitch.exe`（或源码 `python ai_link_switch.py`），观察两卡片变绿后点大圆按钮开启。

> 不想用住宅/代理 IP？没问题：任何支持 HTTP `CONNECT` 的认证代理都可以作为 `upstream`，程序只客观显示 IP 特征，不强制它是「住宅」。

### 方式 B：AI 走本地代理通道（`routing.ai_exit = "gateway"`）

不需要另备上游认证代理。只要有可用的本地代理混合端口即可：

```json
"routing": { "ai_exit": "gateway", "default_exit": "gateway" }
```

`relay.upstream_*` 可留空。若希望普通流量直连、仅 AI 走本地代理还可用 `default_exit: "direct"`。

### 方式 C：当前网络已能直接访问所需 AI 服务（`routing.ai_exit = "direct"`）

零额外依赖：不必装任何代理客户端，也不需要上游。甚至把 `relay.upstream_host` 和 `gateway.mixed_port` 留空/0 时，程序会自动判定为纯直连配置：

```json
"routing": { "ai_exit": "direct", "default_exit": "direct" }
```

此时所有流量均本机直连，面板仍提供开关、检测与通知。也支持混合：例如 `ai_exit: "direct"`, `default_exit: "gateway"`。

> 只要配置里任一路需要 `gateway`，则必须有可用的本地混合端口；`direct` 模式不会强制检测或使用它。

---

## 分流规则矩阵

| 目标域名 | `ai_exit: upstream`（默认） | `ai_exit: gateway` | `ai_exit: direct` |
| --- | --- | --- | --- |
| 命中 `routing.ai_domains`（以及开启后的 `ai_extra_domains`） | `upstream` 认证代理 | 本地 `gateway` 混合端口 | 本机直连 |
| 命中 `routing.direct_domains` | `direct` 本机直连 | `direct` 本机直连 | `direct` 本机直连 |
| 其余所有域名 | `default_exit`（`gateway` 或 `direct`） | 同左 | 同左 |

- 主域名或任意子域命中：`openai.com` 命中 `api.openai.com`，但 `notopenai.com`、`chatgpt.com.evil.example` 不命中。
- `ai_domains` 优先于 `direct_domains`（同一域名只走 AI 出口）。
- `ai_extra_enabled` 默认 `false`；打开后 `ai_extra_domains` 也走 AI 出口。
- `relay.rules` 是旧字段，会自动并入 `routing.ai_domains`。
- relay 是标准 HTTP 代理：HTTPS 经 `CONNECT` 端到端透传，不解密 TLS，也不读取页面内容。

---

## 开启前的严格检查（fail-closed）

点击开启后在后台线程执行，不会卡 UI：

1. **本地代理通道** `probe_gateway`：若当前模式需要 gateway，则检测 `gateway.mixed_host:mixed_port` 并可经它访问 `gateway.test_urls` 之一（HTTP 200/204）；否则标记「未使用」继续。
2. **AI 出口预检** `detect_exit`：
   - `upstream`/`gateway` 模式：经对应代理请求 `https://www.cloudflare.com/cdn-cgi/trace` 得到实际出口 IP；再用 `ip-api.com` 查询该 IP 的运营商/ASN/IP 特征；
   - `direct` 模式：直接请求 trace 获取本机公网出口并做同样的可用性检测；
   - 如 `expected_exit_ip` 非空且实际出口不符 → 拒绝；
   - AI 可用性探针并发请求（使用**硬编码的无效占位 Key**，不会消耗真实额度，也不会发送你的任何真实密钥）：
     - Gemini：`generativelanguage.googleapis.com`；
     - ChatGPT/OpenAI：`api.openai.com/v1/models`；
     - Claude/Anthropic：`api.anthropic.com`；
     - 每个服务结果为 `supported | blocked | unknown`；
   - `required_services`（默认 `["gemini","openai"]`）任一 `blocked` → 拒绝；`block_on_unknown_ai=true` 时 `unknown` 也拒绝；`block_flagged_exit=true` 时可拒绝被 `proxy`/`hosting` 标记的出口，默认 `false` 只展示；
   - `detection.enabled=false` 可关闭 AI 探针（仍保留基础连通/IP 校验）；`timeout_seconds` 控制单次检测上限；`refresh_on_enable=true` 每次开启强制重测。
3. **启动本地 relay**：仅在预检通过后按需 `--relay` 启动；`relay.listen_port=0` 时自动挑选空闲回环端口并写入 `config.json`。
4. **真实路由校验** `verify_relay_routes`：实际经本地 relay 发请求，确认默认流量走 gateway/direct 且出口符合预期、AI 域名走选定的 AI 出口并可用、直连清单分支可达；任何不符 → 停止刚启动的 relay，不写系统代理。
5. **写系统代理**（WinINET 当前用户）：`ProxyServer=127.0.0.1:<实际端口>`、`ProxyOverride=localhost;127.0.0.1;<local>`、`ProxyEnable=1`。写入失败也会回滚停 relay。

### 关闭状态如何预检

- 每约 2 秒：读取注册表实际状态 + `probe_gateway`；
- 当 switch 关闭且 `detection.enabled` 时，后台自动调用 `detect_exit` 做出口预览：`upstream`/`gateway` 模式需对应通道可用；`direct` 模式无需任何本地代理。右卡片用绿色「可用」或红色原因提示，**全程不启动 relay、不触碰代理设置**。因此即使没开启，也能先看这个出口能不能满足你的 AI 需求。

---

## 配置参考

完整字段与默认清单见 [`config.example.json`](config.example.json)。它是纯占位示例：主机为 `.example`，认证为 `YOUR_PROXY_USERNAME:YOUR_PROXY_PASSWORD`，出口 IP 为 `203.0.113.10`，完全不含任何真实数据。真实配置请放到运行目录 `config.json`（已被 `.gitignore` 忽略，永远不要提交）。

```jsonc
{
  "relay": {
    "listen_host": "127.0.0.1",
    "listen_port": 0,                    // 0 = 按需自动挑选空闲回环端口并持久化；也可填固定端口
    "upstream_host": "residential-proxy.example",  // 你的认证 HTTP 代理上游；不用可留空
    "upstream_port": 7085,
    "upstream_auth": "YOUR_PROXY_USERNAME:YOUR_PROXY_PASSWORD"
  },
  "expected_exit_ip": "203.0.113.10",    // 留空 "" = 不校验
  "gateway": { "mixed_host": "127.0.0.1", "mixed_port": 65532, "test_urls": ["..."] },
  "routing": {
    "ai_domains": ["openai.com", "..."],        // 走 AI 出口
    "ai_extra_domains": ["x.com", "..."],        // 可选扩展，默认不启用
    "ai_extra_enabled": false,
    "direct_domains": ["..."],                   // 本机直连
    "ai_exit": "upstream",                       // upstream | gateway | direct
    "default_exit": "gateway"                    // gateway | direct
  },
  "detection": {
    "enabled": true, "cache_seconds": 45, "timeout_seconds": 12.0,
    "required_services": ["gemini", "openai"],
    "block_flagged_exit": false, "block_on_unknown_ai": false, "refresh_on_enable": true
  },
  "ui": { "close_action": "tray" },           // tray=最小化到托盘继续运行；disconnect_exit=断开并退出
  "probes": { "exit_ip_urls": ["https://www.cloudflare.com/cdn-cgi/trace"], "ai_check_url": "https://www.google.com/generate_204" },
  "proxy": { "override": "localhost;127.0.0.1;<local>" },
  "update": { "enabled": true, "feed_url": "", "project_url": "https://github.com/progressiveSnorlax/ai-link-switch-public", "auto_check": false }
}
```

- 支持的顶层键只有 `relay / expected_exit_ip / gateway / routing / detection / update / ui / probes / proxy`；v1.2 的旧字段名自动迁移为中性名 `ai_*`；未知段丢弃。
- 想换任何本地代理工具：把 `gateway.mixed_port` 改成该工具显示的混合端口即可，面板左卡由红变绿即就绪。
- 改完 `config.json` 后结束所有 `AILinkSwitch.exe` 再重新打开。

---

## 安装与使用

- 程序：`%LOCALAPPDATA%\Programs\AILinkSwitch\AILinkSwitch.exe`（单文件 Windows x64，无需 Python；源码运行需 Python 3.11+）
- 配置：`%LOCALAPPDATA%\Programs\AILinkSwitch\config.json`（含上游凭据，明文保存在本机，不要上传/分享）
- 日志：`%LOCALAPPDATA%\Programs\AILinkSwitch\logs\`（`relay.log` / `app.log`；relay 日志超过 2MB 轮转）
- 桌面/开始菜单快捷方式：**AI 串联开关**
- **默认不自动开机自启**：未开启分流且退出程序时无后台残留。按默认 `ui.close_action=tray`，点 × 只是收起到系统托盘，程序继续运行（正在开启的分流不断）；托盘右键选「断开分流并退出」或把配置改为 `disconnect_exit` 则关闭即断开并退出。若重启后系统代理仍指向本程序，再次打开面板会自动补启 relay。
- 只修改当前用户 WinINET 代理键，不需要管理员权限；不改代理软件、系统路由、TUN/虚拟网卡或 Winsock。退出程序时可选择是否立即撤销本程序设置的代理。

### 运行环境

- Windows 10 / 11 x64；Python 3.11+（仅源码运行/构建需要）
- 依赖：`httpx`、`Pillow`、`pystray`（托盘支持；见 `requirements.txt`）
- 预检会访问 Cloudflare trace、ip-api.com、gstatic/Cloudflare 204 以及各 AI 探测端点；请确保网络策略允许。

## 排错速查

| 现象 | 处理 |
| --- | --- |
| 左卡红「未连接 / 未检测到本地代理通道」 | 当前模式需要 gateway，但该端口不可用：打开本地代理工具、确认混合端口，或改 `ai_exit=direct`（若当前网络可直连）。 |
| 左卡红「未连接 / 当前节点不可用」 | 端口通但走它访问测试地址失败：在代理工具换节点/重连，或检查 `gateway.test_urls`。 |
| 右卡红「未连通 / 本地代理通道未连接」 | 当前模式需要的本地通道没通；先在代理工具确认混合端口。 |
| 右卡红「未连通 / 优选出口连接失败」 | `upstream` 不可达、认证失败或套餐/网络异常；`gateway`/`direct` 则为默认出口不可用。 |
| 红「出口 IP 异常」 | 实际出口与 `expected_exit_ip` 不同：检查入口/出口或留空该字段。 |
| 红「可用性待确认 / AI 可用…不可用」 | 该出口下必需 AI 探针未通过；换出口、改 `required_services` 或关闭 `detection.enabled`。 |
| 红「有标记」（仅 `block_flagged_exit=true`） | 出口 IP 被标为代理/机房；如确认可信可设回 `false`，默认已允许并只展示特征。 |
| 开启失败且 relay 未监听 | 预检未通过或启动失败；底部红色通知条给出原因，看 `logs\relay.log` / `logs\app.log`。 |
| 开启报路由校验失败 | 已保护性回滚；确认所选 AI 出口与默认出口真实可用且规则正确。 |

开启后状态端点（仅绑定回环）：`GET http://127.0.0.1:<实际端口>/__ailink/status`，返回服务标识、版本、PID、实际监听、AI/默认出口、规则计数、运行时长；**不返回任何凭据**。关闭或直连模式未写代理时，仅当 relay 运行时才可访问。

---

## 开发与测试

```powershell
python -m pip install -r requirements-dev.txt
python tests\test_core.py          # 9 项离线核心单元测试，不联网、不需要真实配置/凭据
python tests\test_settings.py      # 设置向导离线测试
python -m py_compile ailink_core.py ailink_ui.py ailink_settings.py ailink_light.py ai_link_switch.py

python -m PyInstaller --noconfirm --clean --onefile --windowed `
  --name AILinkSwitch --icon assets\app.ico --add-data "assets;assets" `
  --collect-all httpx --collect-all httpcore --collect-all h11 --collect-all anyio `
  --collect-all certifi --hidden-import sniffio --hidden-import idna --hidden-import pystray --hidden-import pystray._win32 ai_link_switch.py
```

项目结构：

```
ai_link_switch.py   入口：无参数 GUI；--relay 后台分流服务
ailink_core.py      配置归一化/迁移、RelayServer 三路路由、WinINET 开关、relay 进程管理、
                    probe_gateway、detect_exit、evaluate_exit_state、full_precheck、verify_relay_routes
ailink_ui.py        Tkinter 窗口、托盘与按需状态循环、内嵌通知条、设置保存回调
ailink_light.py     Pillow 自绘浅色主题（主面板 + 内嵌通知条 + 窗口标题栏）
ailink_settings.py  图形化设置向导（Python 标准库 Tkinter，支持首次引导、真实探测、保存并应用）
assets/             图标资源
tests/test_core.py  离线核心单元测试（路由/探测评估/预检/配置迁移）
tests/test_settings.py 设置向导离线单元测试
screenshots/        合成演示截图（非真实数据）
config.example.json 纯占位示例配置
```

更详细的变更见 [CHANGELOG.md](CHANGELOG.md)，安全边界见 [SECURITY.md](SECURITY.md)，参与贡献见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 设计原则与隐私

- **不附带真实数据**：仓库不含任何真实账号、密码、token、订阅、节点、上游地址、出口 IP 或用户日志；示例全部是保留占位值。
- **只在本机监听**：relay 默认只绑定 `127.0.0.1`；不要改为公网/局域网可访问地址。
- **不绑定供应商**：支持任意本地混合端口 + 任意标准认证 HTTP 上游；`direct` 模式零依赖可用。
- **探针不花钱**：AI 检测只用硬编码的无效占位 Key，不会使用你的账号或额度；检测会访问公开诊断端点，可配置或关闭。
- **MIT 许可**：详见 [LICENSE](LICENSE)。

> **English summary** — AI Link Switch is a Windows desktop panel that routes selected AI domains through a chosen exit (an authenticated HTTP upstream, a local HTTP/SOCKS mixed-port gateway, or direct). Everything else stays direct or goes through the configured default exit. It is vendor-neutral, listens on loopback only, contains no bundled nodes or real data, validates the selected exit before enabling, and supports one-click rollback. See [README.en.md](README.en.md) for details.
