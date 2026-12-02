# GitHub Copilot 高级能力实战实验室（Labs 01–05 · Python + uv）

本目录收录了 5 个彼此解耦、可独立运行与重置的进阶实验（**已剔除基础 Inline Suggestion 等入门内容**，全部使用 Python 3.11+ 与 `uv` 管理环境，并按 2026-11 最新产品形态完成替换与升级）。

## 实验路线图

> **业务场景与可视化验收说明**：以下 5 个实验各自对应一个独立的真实企业后端微工程，均内置**本地可视化网页体验台**（`scripts/demo_ui.py`）。建议每个实验都先启动体验台看一眼 **Before 现状**，做完后再点页面刷新直观验收 **After 效果**。

| 编号 | 目录 | 业务项目背景 & 核心能力 | 预计时长 | 可视化体验台 | 独立验证命令 |
|---|---|---|---|---|---|
| **Lab 01** | [lab01-agent-plan-and-autopilot](lab01-agent-plan-and-autopilot/README.md) | **团队任务管理 API** · Plan → Agent / Autopilot（可选）、Task-Aware Auto/Copilot Fusion、CLI & Cloud Agent | 30–40 min | `uv run ghcp-lab preview lab01` (`:8001`) | `uv run --directory labs/lab01-agent-plan-and-autopilot pytest` |
| **Lab 02** | [lab02-customization-skills-hooks](lab02-customization-skills-hooks/README.md) | **企业分层任务 API** · Instructions、**Agent Skills**、只读 Agent、**确定性 Hooks**、Spaces | 35–45 min | `uv run ghcp-lab preview lab02` (`:8002`) | `uv run --directory labs/lab02-customization-skills-hooks python scripts/verify_demo_env.py` |
| **Lab 03** | [lab03-mcp-server-and-tools](lab03-mcp-server-and-tools/README.md) | **企业 IT 运维 MCP 工具服务** · 自建 stdio MCP Server + 协议 E2E + 扩展第 4 工具 | 30–35 min | `uv run ghcp-lab preview lab03` (`:8003`) | `uv run --directory labs/lab03-mcp-server-and-tools pytest` |
| **Lab 04** | [lab04-testing-security-and-review](lab04-testing-security-and-review/README.md) | **电商搜索与促销折扣引擎** · AI TDD、假测试识破、SQLi & `eval()` 攻防、Code Review & Autofix | 30–40 min | `uv run ghcp-lab preview lab04` (`:8004`) | `uv run --directory labs/lab04-testing-security-and-review pytest` |
| **Lab 05** | [lab05-enterprise-governance-and-capstone](lab05-enterprise-governance-and-capstone/README.md) | **企业订单服务 Capstone** · Content Exclusions、IP Indemnity、**AI Credits 优化** & 8 步闭环 | 35–45 min | `uv run ghcp-lab preview lab05` (`:8005`) | `uv run --directory labs/lab05-enterprise-governance-and-capstone pytest` |

> **单窗口一键切换（推荐，无需重开 VS Code）**：全程只需在 VS Code（或 GHCP App）打开仓库根目录 `GHCP_Lab` 一个窗口！做 Lab 02、Lab 03 或 SDD 时，在终端执行 `uv run ghcp-lab use lab02` / `use lab03` / `use sdd` 即可把该实验的 `.github/`、Skills、Hooks 或 `.mcp.json` 精准挂载到根目录；做完后运行 `uv run ghcp-lab use none` 即可一键卸载（也依然兼容单独打开对应子文件夹的方式）。
>
> **关闭体验台 Web 服务**：每个实验演示结束后，可随时在新终端运行 `uv run ghcp-lab stop-preview <lab01|lab02|lab03|lab04|lab05|sdd>` 关闭单个服务，或直接运行 `uv run ghcp-lab stop-preview` 一键关闭全部体验台 Web 服务。

完成 Labs 01–05 后，可以进入压轴专题 **[SDD 规格驱动开发深度对比实验](../SDD/README.md)**，把前面学到的 Instructions、Skills、只读 Agent 与 TDD 融会贯通。
