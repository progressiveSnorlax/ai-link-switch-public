# Contributing

感谢愿意改进 AI Link Switch。

1. 先开 Issue 说明使用场景或问题；涉及安全的一律不贴真实配置或日志。
2. Fork / 创建特性分支。
3. 遵循以下约束：
   - **不引入任何真实数据**：节点、账号、住宅 IP、Cookie、订阅、凭据、个人代理工具名或真实截图一律不提交；示例只用 `.example`、`YOUR_*` 占位和 RFC 5737 文档地址。
   - **保持 vendored-neutral**：不把程序绑定到特定代理软件品牌或出口供应商；通过通用 `gateway` 混合端口与通用认证 HTTP `upstream` 适配。
   - 文案保持中性：只描述网络可达性、AI 可用性与 IP 客观特征；不添加与功能无关的立场性表述、真实位置名称映射或真实个人环境信息。
   - 默认只监听环回地址，不新增开机自启或常驻后台逻辑。
   - 界面使用深色圆角卡片风格；错误保持内嵌通知条，不使用原生 messagebox。
   - Python 保持 3.11+ 兼容；新增第三方依赖必须写入 `requirements.txt`。
4. 本地验证：
   ```powershell
   python tests\test_core.py
   python tests\test_settings.py
   python -m py_compile ailink_core.py ailink_ui.py ailink_settings.py ailink_light.py ai_link_switch.py
   ```
5. 提交信息使用简洁的祈使句；提交前检查 `git status` 与 `git diff --cached`，确认没有 `config.json`、日志、exe、真实 IP 或构建产物。建议 grep 自查真实标识与禁止项是否意外进入。
6. `config.example.json` 只允许占位凭据、`.example` 主机和 RFC 5737 地址。

## Development setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python tests\test_core.py
python tests\test_settings.py
```

## Pull requests

- 描述改动目的与验证结果；UI 改动请附合成预览图（用渲染函数生成，不要贴真实桌面截屏）。
- 保持改动聚焦，避免顺带修改无关代码或文案。
- PR 视为同意以 MIT 许可贡献。
