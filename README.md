# AI 串联开关 · AI Link Switch

![version](https://img.shields.io/badge/version-v2.3.2-6d5ce7) ![CI](https://github.com/progressiveSnorlax/ai-link-switch-public/actions/workflows/ci.yml/badge.svg) ![platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0ea5e9) ![python](https://img.shields.io/badge/python-3.11%2B-3776ab) ![license](https://img.shields.io/badge/license-MIT-22c55e)

**面向所有人的 Windows 智能分流面板。** 不绑定任何代理品牌、节点或固定端口：用你已有的本地代理，再加上你自选的出口（自备上游、本地混合端口或本机直连）。智能分流只把 AI 交给选定出口；**v2.3.0 新增身份保护模式**，身份相关与未知外网默认走优选出口，直连与已审核纯媒体旁路除外。

[中文](#ai-串联开关--ai-link-switch) · [English](README.en.md)

![v2.3.2 身份保护模式首页](screenshots/home_identity.png)

> 文档截图均由渲染器使用**合成演示数据**生成：`JP / Tokyo` 仅为示意，`203.0.113.10`、`198.51.100.7`、`AS64500` 与 `7891 / 65532` 为示例值，不代表任何真实节点、账号或出口。

## v2.1 新设计：开关 + 双链路实时监控台

- **开关集中在左上角状态卡**：在首页点击左上品牌/状态卡即可开启或关闭分流；卡片同步显示「使用中 / 未启用」、本次分流时长与悬停高亮。其他页面它只显示状态，不会误触开关。原先的中央大电源键已移除。
- **左栏 · 本地代理通道**：显示实际前置入口、通道状态与延迟健康度（毫秒、通畅/流畅/偏慢评级）、实时上下行速度与趋势、本次累计上传/下载、活跃连接数、代理出口地区与系统代理监听地址。延迟只来自真实探测，未探测时显示 `—`，不会伪造数值。
- **右栏 · 优选出口**：集中展示 AI 流量的真实出口——城市/地区、出口 IP、运营商/ASN、住宅宽带或机房等客观线路类型与风险标记；同时列出 Gemini / ChatGPT / Claude 等 AI 服务的实际可用性与延迟，并显示仅属于 AI 流量的实时上下行速度、趋势、累计流量与活跃连接。其它流量不计入右栏。
- 两栏的实时速率与趋势每 1–2 秒从本机 relay 刷新。大号速率数字和曲线末点使用同一个平滑样本（基于真实字节增量做轻量指数平滑，系数 0.35），短时突发结束后会平滑回落；首帧有效增量直接显示，不虚构预热爬升。历史曲线仅保留最近 60 个采样点。关闭程序后本次会话统计清空。

## 六个页面

| 首页 | 设置向导 |
| --- | --- |
| ![首页](screenshots/home_on.png) | ![设置向导](screenshots/setup_upstream.png) |

| 网络体检 | 运行记录 |
| --- | --- |
| ![网络体检](screenshots/checkup.png) | ![运行记录](screenshots/activity.png) |

| 设置 | 帮助与关于 |
| --- | --- |
| ![设置](screenshots/settings.png) | ![帮助与关于](screenshots/about.png) |

左侧导航固定为：**首页 / 网络体检 / 运行记录 / 设置 / 设置向导 / 帮助与关于**。

- **首页**：双链路实时监控台与全局开关，见上。
- **网络体检**：点「重新检测」真实探测出口 IP、地区、线路类型、风险标记、本地代理端口与 AI 服务可用性。绿灯=可用，红灯=受限，黄灯=待确认（超时/无预期响应，不代表可用）；未检测的服务不展示。
- **运行记录**：本地内存中的会话仪表盘——分流时长、累计上下行、已处理连接数、当前活跃连接数、按连接数统计的三路去向（AI / 本地代理 / 本机直连）占比与最近事件。关闭软件即清空，不写磁盘、不上传。
- **设置**：只保留常用项——外观、启动方式、AI 流量出口、其他流量走向、本地代理端口、关闭窗口行为。点击「关闭窗口时」一行可切换「最小化到托盘」或「断开并退出」；底部另有一条「打开完整设置向导」快捷入口，侧栏的「设置向导」也可随时直达。
- **设置向导**：完整配置作为一个独立的侧栏选项卡直接显示在主窗口内，无需弹窗。支持键盘编辑（Tab / Backspace / Delete / Ctrl+A / Ctrl+V / Enter / Esc），端口仅接受数字，密码始终以圆点显示，错误就近标红并在底部内嵌通知条给出原因；表单各行的间距会为校验提示预留位置。
- **帮助与关于**：版本信息、三步上手、常见问题与项目入口。

### 首页实时数据从哪来

| 读数 | 来源 | 说明 |
| --- | --- | --- |
| 通道延迟、出口 IP、线路类型、AI 服务可用性 | 本机真实探测 | 只展示本次实际结果；失败显示原因而非旧值 |
| 左右栏实时速率、上下行字节、活跃连接 | 本机 relay `/__ailink/status` | 左栏取本地代理路由桶；右栏只取 AI 分类桶 |
| 趋势曲线 | 客户端每秒采样 | 左栏取本地代理路由的上下行，右栏取 AI 分类上下行；无流量时显示基线 |
| 本次分流时长 | relay 启动后的运行时长 | 未开启时显示 `--:--:--`，各项速率为 0 |

> 统计是「本次进程内」的实时值，不是运营商账单或第三方后台流量统计。

## 使用方法

### 1. 选择 AI 流量出口

首次启动（还没有配置）会自动打开内嵌的「设置向导」页：

| 模式 | 适合谁 | 需要填写 |
| --- | --- | --- |
| **使用我自己的专用出口** | 有住宅 IP / ISP / 移动网络等认证 HTTP 代理的用户 | 上游地址、端口、用户名、密码（可加期望出口 IP） |
| **使用我现有的本地代理** | 开着常见本地代理客户端的用户，程序会把流量转交给它的混合端口 | 本地代理地址（默认 `127.0.0.1`）与混合端口；可点「自动检测本机端口」 |
| **本机直接连接** | 当前网络本身就能打开需要的 AI 服务 | 无需填写 |

### 2. 其他上网流量怎么走

可选「本地代理通道」（交给上一步的本地混合端口）或「本机直连」。在「设置 → 分流模式」点击即可切换：

- **智能分流（默认）**：只改变命中 AI 域名清单的流量去向，其余流量按这里的规则走；低流量、可预测，但未知新服务可能落到普通出口。
- **身份保护（v2.3.0）**：需要已配置独立认证上游。AI 与未知公网域名默认走 `ai_exit` 住宅出口；命中 `routing.bypass_domains` 的纯媒体 CDN 走本地代理通道，`direct_domains` 与国内规则保持直连。适合注册、登录、申诉等地区敏感操作；新增网站无需先加白名单。代价是更多流量共享住宅出口带宽（参考部署为 10 Mbps），不适合作为高吞吐下载或游戏模式。缺少独立上游时程序拒绝开启身份保护并回落到智能分流，不静默降级。

> 端口自动分配：分流未开启时不占用端口；开启时自动选择一个仅监听 `127.0.0.1` 的临时回环端口并写入系统代理，关闭时恢复/关闭系统代理。系统代理设置失败会停止刚启动的 relay 并回滚。

### 3. 保存并开启

1. 在「设置向导」填好后可直接「测试这个出口 / 测试这条通道 / 测试直连」——只做真实探测，不写配置、不开启分流。
2. 点「保存并应用」，立即生效，无需重启；之后可用「外观」等快捷项在「设置」页按需修改。
3. 回到「首页」，点击左上角状态卡开启分流。再次点击即可关闭；开启期间可在首页左右两栏查看真实出口与实时速度。
4. 关闭窗口的默认行为是最小化到右下角托盘继续运行；也可以切换为「断开并退出」。程序**不会开机自启、不在未使用时常驻后台**。

### 4. 高级用户：直接编辑配置

安装版的配置在 `%LOCALAPPDATA%\Programs\AILinkSwitch\config.json`，日志在 `logs/`；源码运行模式默认读取程序目录旁的 `config.json`。字段含义见 [config.example.json](config.example.json)。示例只含占位凭据与文档保留地址。

## 分流规则（通用、可复刻）

程序是标准 HTTP 代理，按主机名（含子域）分类：

| 流量 | 去向 |
| --- | --- |
| **身份保护模式**：未命中直连/旁路的其他公网域名（含未知新站与 OAuth） | `routing.ai_exit`（仅 `upstream` 时允许该模式） |
| **身份保护模式**：命中 `routing.bypass_domains`（默认 `googlevideo.com`、`ytimg.com`、`ggpht.com`）且配置了本地代理 | `gateway` 本地混合端口（纯媒体旁路） |
| **身份保护模式**：命中 `routing.direct_domains` | 本机直连 |
| **智能分流模式**：命中 `routing.direct_domains` | 本机直连 |
| 命中 `routing.ai_domains`（内置 71 个去重后的 AI 服务域名，含 Antigravity、Meta Muse / Meta AI，可修改） | `routing.ai_exit`：`upstream` 认证上游 / `gateway` 本地代理混合端口 / `direct` 本机直连 |
| **智能分流模式**：其他所有流量 | `routing.default_exit`：`gateway` 或 `direct` |

- 使用本地混合端口时，直连/上游代理隧道的 `CONNECT` 请求会转交给该端口；自备上游使用标准 HTTP 基本认证转发 `CONNECT`。本程序不内置节点、订阅、VPN 协议或私有后端。
- 开启前会做出口与规则校验：出口不可达、身份不符或前置通道未就绪时拒绝开启并回滚，不会留下半开的系统代理。
- 仅本机回环监听；作为本机转发器不提供入站访问认证，请勿把监听地址改成局域网或公网。上游代理凭据只保存在本机配置中，不写日志、不回显在状态接口。
- **配置迁移**：`schema_version` 记录路由默认值的结构版本。升级到 v2.2.0 后，旧版规范配置在第一次读取时会一次性补入 `muse.ai`、`meta.com`、`meta.ai`（历史版本尚未迁移过的还会先补入 `antigravity.google`），不会覆盖你已有的自定义列表；完成迁移后主动删除某个内置域名会被保留，不会在每次启动时重新加入。仍使用旧 `residential_domains` 的自定义配置保持原样。Meta 共享社交登录域只在手机身份保护配置里启用，不进入电脑端默认列表。

### Microsoft Store 等 UWP 应用

程序使用用户级系统代理，地址为 `127.0.0.1` 回环端口。Windows 的 UWP/AppContainer 默认禁止访问回环地址，因此微软商店可能绕过或无法使用该代理。v2.3.0 尚未自动改动 UWP 或 WinHTTP 设置；可手动为所需包按最小范围添加回环豁免（管理员终端）：

```powershell
CheckNetIsolation LoopbackExempt -a -n="Microsoft.WindowsStore_8wekyb3d8bbwe"
CheckNetIsolation LoopbackExempt -a -n="Microsoft.StorePurchaseApp_8wekyb3d8bbwe"
```

不需要时可把 `-a` 换成 `-d` 撤销。不要无差别豁免所有 UWP；这不等于 TUN，部分后台下载或其它网络栈仍可能绕过代理。

## 隐私与安全

- 所有配置、上游地址、账号密码只保存在你本机的 `config.json`；密码在界面不回显，但该配置文件**不是加密保险库**，请自行保护 Windows 账户与磁盘权限。
- 没有遥测、账号系统或云端同步；出口检测会从本机直接访问公开 IP/网络特征与 AI 服务，请求经你选择的出口发出。
- 文档和预览截图全部为合成数据，不含真实出口 IP、凭据、节点或用户环境。
- 完整安全说明见 [SECURITY.md](SECURITY.md)；如有安全顾虑请私下报告，不要贴出真实配置或日志。

## 开发

Python 3.11+，Windows 10/11；GUI 为 Tkinter + Pillow 自绘，代理依赖 `httpx` 与 `pystray`。离线规则生成器额外使用 PyYAML，不参与桌面 GUI 的网络请求。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

python tests\test_core.py
python tests\test_metrics.py
python tests\test_v2_controller.py
python tests\test_workbench_polish.py
python tests\test_chain_profiles.py
python tools\preview_workbench.py   # 生成脱敏演示截图
python -m PyInstaller AILinkSwitch.spec --noconfirm --clean
```

推送到 `main` 或提交 Pull Request 时，GitHub Actions 会在 Windows + Python 3.11/3.12 上自动运行上述五组离线测试（见 `.github/workflows/ci.yml`）。

### 手机串联：身份保护配置生成器（v1，实验性）

`ailink_chain.py` 与 `tools/build_mobile_profiles.py` 从你本机的 Clash/Mihomo 基础配置衍生两套手机配置，不联网、不上传，也不修改桌面 GUI 或内置分流。基础配置须包含一组 Nano 节点和单独的住宅代理（默认名 `JP-Static`）；真实凭据只在被 `.gitignore` 忽略的 `mobile/` 内。

```powershell
python tools\build_mobile_profiles.py --input mobile\nano-plus-jp-static.yaml --out-dir mobile\profiles `
  --explain muse.ai auth.muse.ai ai.meta.com googlevideo.com www.unknown-ai-startup.example
```

命令只输出规则数量、输出路径与指定主机的命中结果，不打印节点、账号或密码。两套配置都会强制 `mode: rule`，把 `JP-Static` 从所有策略组选项移除，将 `JP-Static.dialer-proxy` 改为手动主选择组 `🚀 节点选择`。因此组内只含自动选择与 Nano 节点；手动切换 Nano 时，普通流量与住宅代理的运输段会共用同一选择，且不会因误点 `JP-Static` 把全部流量送进住宅出口。

| 模式 | 规则顺序与用途 |
| --- | --- |
| `identity.yaml`（身份保护） | 已审核的纯媒体 CDN（默认 `googlevideo.com`、`ytimg.com`、`ggpht.com`）→ 手动 Nano 主组；身份服务包与内置 AI 域名 → `JP-Static`；保留原配置的 `DIRECT`/`REJECT`；最后 `MATCH,JP-Static`。未知公网域名默认走住宅，新网站无需提前加入清单；适合注册、登录、申诉和地区敏感操作。会关闭配置与 DNS 的 IPv6 并保留 TCP；全部未知流量会共享 10Mbps 住宅出口，不是低延迟/高吞吐游戏模式。 |
| `daily.yaml`（日常省流） | 在原有订阅规则前补入适用身份服务包，其余尽量保留原订阅分流，未知流量仍走 Nano。适合普通浏览，不能承诺未知站点自动走住宅。 |

`profiles/service-packs.json` 是公开的**服务包注册表**：按服务生态维护可注册域名后缀（自动覆盖子域）、版本、适用模式。首个新增包 `meta-muse` 覆盖 `muse.ai`、`meta.com`、`meta.ai`；共享 Meta 登录/资源域 `facebook.com`、`instagram.com`、`facebook.net`、`fbcdn.net`、`cdninstagram.com` 只在身份保护模式启用，避免日常把整个社交媒体流量送入住宅。包不是“每个 URL 一条规则”，仍不能替代默认住宅兜底。`--bulk-bypass` 默认豁免纯媒体 CDN；若某个值等于或宽于身份域名，生成器拒绝执行（例如 `google.com`、`meta.com`），只允许更具体的纯媒体子域。`--explain` 仅做本地域名匹配；对 IP/CIDR、GEOIP、PROCESS 等规则解释为未命中的 `unknown` 不代表设备实际路由失败。生成器不保证 NAT 类型、UDP、服务器地区资格或第三方风控一定通过。

本版是纯规则生成第一版：不自动合并订阅、不提供可执行 TUN 驱动、不自动改 Windows 的 WinHTTP/UWP 设置，也不把日志上传。请只通过 Clash Meta 的「配置→本地文件」导入生成的私有 YAML，不要公开分享。

- 本机运行：`python ai_link_switch.py`；后台 relay 模式：`python ai_link_switch.py --relay`（通常由 GUI 按需自动拉起，无需手工调用）。
- 预置界面预览写入 `v2-previews/`，可用环境变量 `AILINK_PREVIEW_DIR` 指定输出目录（Windows 原生路径）。`AILinkSwitch.spec` 生成单文件无控制台 `AILinkSwitch.exe`。

### 目录结构

| 路径 | 作用 |
| --- | --- |
| `ai_link_switch.py` | 入口：GUI 或 `--relay` 后台服务 |
| `ailink_core.py` | 配置模型/迁移、路由分类、HTTP/SOCKS 网关转发、上游隧道、真实探测、日志、系统代理控制、relay 服务、实时统计与事件 |
| `ailink_chain.py` | 手机身份保护配置生成核心：校验住宅串联、收窄手动选择组、按服务包重写规则、离线解释域名命中 |
| `profiles/service-packs.json` | 可公开的脱敏服务包注册表（身份服务、共享登录域、适用模式） |
| `tools/build_mobile_profiles.py` | 从私有基础 YAML 生成 `identity.yaml` / `daily.yaml` 的离线 CLI，不输出敏感内容 |
| `ailink_ui.py` | 通用主程序基类（托盘、按需启动/停止、回滚、定时器与系统标题栏等） |
| `ailink_v2.py` | v2 工作台控制器：页面导航、鼠标/键盘事件分发、向导表单与校验、真实探测任务、统计采样与通知状态 |
| `ailink_workbench.py` | v2.1 自绘界面：六个页面、首页双链路监控台、设置向导表单、实时曲线与内嵌通知 |
| `tools/preview_workbench.py` | 仅用合成数据渲染所有页面预览，不联网、不读取真实配置 |
| `tests/` | 离线测试：`test_core.py` 路由/校验/探测/配置，`test_metrics.py` 实时统计与 relay，`test_v2_controller.py` 控制器/向导/页面命中，`test_workbench_polish.py` 文案/留白/次级入口回归，`test_chain_profiles.py` 手机身份保护/手动 Nano/兜底/敏感处理回归 |
| `assets/` | 图标与字体资源 |
| `config.example.json` | 去敏配置示例 |

## 版本

- **v2.2.0**：新增手机身份保护/日常双配置生成器 v1、Meta Muse 服务包、未知公网域名默认住宅兜底、手动 Nano 与住宅拨号链共用选择组、纯媒体旁路保护与离线命中解释；桌面端默认 AI 路由补入 `muse.ai`、`meta.com`、`meta.ai` 并提供 `schema_version: 3` 一次性迁移，界面不变。
- **v2.2.1**：修复手机生成器继承旧版私有配置中被误替换的 `smartdnsdirect.com` 规则，并修复 `--explain` 在 Windows GBK 控制台的输出编码；其余行为不变。
- **v2.1.2**：补充 Google Antigravity 官方域名 `antigravity.google`；为规范配置加入一次性的 `schema_version` 迁移；去除重复内置域名并增加一致性/迁移回归测试；加入 GitHub Actions 离线测试 CI，并加强本地敏感文件忽略规则。界面与分流逻辑与 v2.1.1 相同。
- **v2.1.1**：在 v2.1 双链路监控台基础上完成界面走查与美化——修正表单提示卡底部留白、错误提示间距、运行记录事件行数、体检错误文案、页脚可读性，并补回设置向导快捷入口。详见 [CHANGELOG.md](CHANGELOG.md)。
- **v2.1.0**：首页改为可点击状态卡开关 + 本地代理/优选出口双栏实时监控；设置向导升为独立选项卡；精简设置页；删除非通用的附加功能与旧渲染器。
- **v2.0.0**：单窗口六页浅色工作台、内嵌设置向导、实时统计与事件。
- **v1.x**：从本地按需分流 MVP 到通用自备上游/本地混合端口/直连、脱敏公开测试版、图形向导与浅色主面板。

## License

[MIT](LICENSE)。欢迎遵循 [CONTRIBUTING.md](CONTRIBUTING.md) 参与改进；提交前请确保示例、测试与截图均不含真实数据。
