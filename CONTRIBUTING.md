# Contributing

感谢愿意改进 AI Link Switch。

1. 先开 Issue 说明使用场景或问题；涉及安全的一律不贴真实配置、日志或出口 IP。
2. Fork / 创建特性分支。
3. 遵循以下约束：
   - **不引入任何真实数据**：节点、账号、住宅 IP、Cookie、订阅、凭据、个人代理工具名或真实截图一律不提交；示例只用 `.example`、`YOUR_*` 占位和 RFC 5737 文档地址。
   - **保持 vendor-neutral**：不把程序绑定到特定代理软件品牌、出口供应商或私有后端；只保留通用的本地混合端口 `gateway`、认证 HTTP `upstream` 与 `direct` 三类出口。
   - **只做通用、可复刻的能力**：不加入围绕某一非通用服务设计的专属路由清单、扩展站点包或硬编码供应商流程。AI 服务域名与直连清单应是公开、可解释、可编辑的通用配置。
   - 文案保持中性：只描述网络可达性、AI 可用性与 IP 客观特征；不添加与功能无关的立场性表述、真实位置名称映射或真实个人环境信息。
   - 默认只监听环回地址，不新增开机自启或未使用时的常驻后台逻辑。
   - 界面沿用浅紫渐变 + 白色圆角卡片的现代工作台风格；提示使用内嵌通知条，不使用原生 messagebox；新页面/控件需提供可点击矩形与键盘可达性。
   - 统计与事件只留内存，不上传、不写日志；配置中的密码不得回显或写入状态接口/日志。Python 保持 3.11+；新增第三方依赖必须写入 `requirements.txt`。
4. 本地验证：
   ```powershell
   python tests/test_core.py
   python tests/test_metrics.py
   python tests/test_v2_controller.py
   python tests/test_workbench_polish.py
   python tools/preview_workbench.py
   python -m py_compile ailink_core.py ailink_ui.py ailink_v2.py ailink_workbench.py ai_link_switch.py
   ```
5. 提交信息使用简洁的祈使句；提交前检查 `git status` 与 `git diff --cached`，确认没有 `config.json`、日志、exe、真实 IP 或构建产物。建议 grep 自查真实标识、凭据与禁止项是否意外进入。
6. `config.example.json` 只允许占位凭据、`.example` 主机和 RFC 5737 地址；截图必须由 `tools/preview_workbench.py` 的合成数据生成。

## Development setup

```powershell
python -m venv .venv
. .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python tests/test_core.py
python tests/test_metrics.py
python tests/test_v2_controller.py
python tests/test_workbench_polish.py
```

## Pull requests

- 清晰描述改动目的与验证结果；UI 改动请附重新渲染的合成预览图，不要贴真实桌面或真实账号截屏。
- 保持改动聚焦，避免顺带修改无关代码或文案；涉及移除功能时同时更新 code、config 示例、tests、README 与 CHANGELOG。
- PR 视为同意以 MIT 许可贡献。
