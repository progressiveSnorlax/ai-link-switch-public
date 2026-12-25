# Changelog

本项目按语义化版本记录变更。仓库为完全脱敏的公开源码，不含任何真实配置、账号、密钥、节点、个人工具信息或出口 IP。

## [1.3.0] — 2026-12-25

### Added

- **任意网络均可使用**：新增 `routing.ai_exit`（`upstream` / `gateway` / `direct`）与 `routing.default_exit`（`gateway` / `direct`）。`upstream` 可填任意认证 HTTP 出口；`gateway` 仅需本地 HTTP/SOCKS 混合端口；`direct` 零额外依赖（当前网络已能直接访问目标 AI 服务时使用）。上游与本地代理均可留空，程序自动判定可用模式。
- **不绑定 IP 类型的通用出口**：右卡片统一称「优选出口」；IP 特征（住宅宽带 / 移动网络 / 机房或代理标记 / 未知）只做客观展示。默认 `block_flagged_exit=false`，允许机房、ISP、移动等更高质量出口，需要严格时可自行开启。
- **自动端口**：`relay.listen_port: 0` 在需要时挑选空闲回环端口并持久化；界面显示实际端口（未分配时显示「端口按需自动分配」）。
- **完整 AI 覆盖**：内置 AI 域名表覆盖 Gemini、ChatGPT/OpenAI、Claude、Perplexity、Grok、Copilot、Cursor、Mistral、Hugging Face 等常用服务；可选 `ai_extra_domains` 扩展到更多站点。
- **三路分流测试矩阵**与 9 项离线单元测试 `tests/test_core.py`（不联网、不需要真实配置）。

### Changed

- 配置 schema 规范化并去个人化：`routing` 使用 `ai_domains / ai_extra_domains / ai_extra_enabled / ai_exit / default_exit / direct_domains`；旧版 `relay.rules` 及 v1.2 的旧字段名自动迁移为中性规范名。
- 界面文案通用化：「本地代理通道」「优选出口」「AI 流量 · 智能分流」；直连模式显示本地直连可用；无个人代理工具、供应商或固定位置文案。
- 预检/提示只使用中性描述（出口可达性、AI 可用性、IP 特征）；数据来源为公开 trace / IP 数据 / AI 探测端点。
- 公开版所有示例数据均为合成占位：`ZZ` 示意位置码、RFC 5737 文档地址；不包含任何真实账号、主机、上游地址或 IP。

### Fixed

- 旧配置缺省段自动补全；未知段丢弃；带 BOM 的配置读取更稳健。
- `upstream` 不可达时给出明确失败提示；直连模式不强制依赖本地代理通道。

## [1.2.0] — 2026-12-25

### Added

- 通用本地代理前缀 `gateway`（可配置混合端口、测试 URL）；任意本地代理工具均可配合。
- fail-closed 开启前预检、真实路由校验、关闭状态自动出口可用性预览、自动刷新状态、内嵌错误通知条。
- 认证上游 IP 特征与 AI 服务可用性探针（硬编码无效占位 Key，不消耗用户额度）。

## [1.1.1] — 2026-12-25

### Changed

- 错误提示改为面板底部内嵌通知条（约 9 秒自动收起，可点「知道了」或按 Esc），不再使用原生 Windows 消息框。

## [1.1.0] — 2026-12-25

### Changed

- 改为按需启动：不写开机启动项；关闭状态不常驻后台 relay。
- 开启前检测本地代理通道，通道不可用则拒绝开启且不修改系统代理。

## [1.0.0] — 2026-12-25

### Added

- 首个单文件 Windows 桌面版本：深色面板、三路分流出口、系统代理切换、后台 `--relay` 入口、本地状态端点和日志。
