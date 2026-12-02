# Lab 03 · 自建企业 MCP Server（替代旧 Copilot Extensions / Skillsets）

> **项目与业务背景**：本工程是一个**企业 IT 运维与发布辅助工具服务（Enterprise Ops MCP Server）**，对接公司内部三套高频运维数据与规则：① 数据中心硬件库存台账（`data/inventory.json`）、② 生产发布审批人数与月结封网窗口策略（`data/deploy-policies.json`）、③ 需人工审批的补货采购草稿单。目标是让 Copilot 跨出代码仓库，安全串联内部运维流程，并亲手扩展第 4 个“补货预算估算”工具。  
> **预计时长**：30–35 分钟（含 MCP 工具交互工作台实时试跑与扩展验收）  
> **2026 架构演进**：传统 GH-300 课程中的 GitHub App Copilot Extensions / Skillsets 已被开放标准 **MCP（Model Context Protocol）** 与 **Copilot Connectors** 取代。本实验提供一个**完整可运行、带真实 stdio 协议集成测试**的企业运维 MCP Server。

---

## 0. 验证 MCP Server 协议握手 & 打开企业运维交互工作台

> **终端目录提示**：先进入本实验目录再执行下方命令；工作台会占用当前终端，后续新开终端执行 `uv run pytest` 等本实验命令前请先 `cd labs/lab03-mcp-server-and-tools`（`uv run ghcp-lab ...` 任意目录可用）。

```bash
cd labs/lab03-mcp-server-and-tools
uv run mypy src tests && uv run pytest   # 自动拉起 Python stdio MCP Server 子进程并调用全部 3 个工具做断言测试

# 启动企业运维 MCP 工具可视化工作台（浏览器访问 http://127.0.0.1:8003）
uv run python scripts/demo_ui.py
# 实验结束后，关闭本实验 Web 服务（也可在启动终端按 Ctrl+C）：
uv run ghcp-lab stop-preview lab03
```

**Before → After 直观观察**：打开 `http://127.0.0.1:8003`，可直接在线体验现有 3 个企业工具（标红零库存 GPU、评估生产发布拦截原因、生成待确认采购草稿），同时看到第 4 个工具 `estimate_restock_budget` 处于虚线 **⏳ 待扩展** 状态；完成 Task 2 后点右上角 **“🔄 重新扫描 MCP 工具”**，第 4 个工具立刻亮绿并展示实时预算结果！

你会看到端到端测试完成：
- `query_inventory`：筛选低于补货阈值的库存项（`SKU-GPU-A100`、`SKU-SWITCH-400G`）
- `check_deploy_policy`：校验生产发布审批人数、变更单、安全扫描与月结封网窗口
- `create_reorder_draft`：生成需人工确认的采购草稿并计算总监审批阈值

---

## Task 1：在 VS Code Copilot 中加载并调用本机 MCP Server

1. 先在终端激活 Lab 03 的 MCP Server 配置，让当前 VS Code 根目录窗口自动发现 `enterprise-ops`（若已单独打开本目录可跳过此步）：
   ```bash
   uv run ghcp-lab use lab03
   ```
2. 打开命令面板运行 **Chat: Open Customizations → MCP Servers**（或打开根目录 `.mcp.json` 点击上方 **Start**），确认 `enterprise-ops` 状态为 Running。
3. 在 Copilot Chat（选择 **Copilot** 目标与 **Agent/Interactive** 模式）提问：
   ```text
   帮我查一下目前有哪些低库存的硬件 SKU，然后给库存为 0 的那一款生成一份补货 10 台的采购草稿（申请人写 zhangsan@corp.example），最后评估如果今晚把 payments-api 发布到 production（目前只有 1 个审批人，安全扫描已通过，变更单 CHG-2026）是否合规。
   ```
4. **安全审批观察点**：
   - 每次 MCP 工具调用都会触发权限确认对话框，请展开参数确认无误后再点 Allow；
   - 观察 `create_reorder_draft` 刻意设计为“只生成 `DRAFT_PENDING_HUMAN_CONFIRMATION` 草稿，不直接下单”，体现企业 Agent 工具的**非破坏性设计原则**。

---

## Task 2：扩展第 4 个企业工具（Agent 实战）

让 Copilot Agent 自行阅读现有 MCP Server 结构，扩展一个全新工具并补齐端到端协议测试：

```text
请为 #file:src/logic.py 与 #file:src/server.py 新增第 4 个 MCP 工具 estimate_restock_budget：
- 功能：汇总所有低于补货阈值的 SKU，计算将每个 SKU 补齐到 reorderThreshold * 2 所需的数量与总预算分值
- 在 #file:tests/test_mcp_client.py 中补充一条真实 MCP 客户端端到端测试
- 完成后运行 uv run mypy src tests && uv run pytest 确保全部通过
```

完成后在 **Chat: Open Customizations → MCP Servers** 面板重启 `enterprise-ops`（或先停再点 **Start**，让新注册的第 4 个工具生效），随后在 Copilot Chat（Agent 模式）中发送以下提示词测试你刚扩展的新工具：

```text
请调用 enterprise-ops 的 estimate_restock_budget 工具，帮我汇总当前所有低库存硬件补齐到 2 倍补货阈值各自需要补多少台，以及总预算明细（按分和美元同时展示）。
```

> **预期效果**：Copilot 会弹出 `estimate_restock_budget` 工具调用确认框，点击 **Allow** 后返回低库存明细（`SKU-GPU-A100` 需补 `16` 台、`SKU-SWITCH-400G` 需补 `10` 台，总计 `26,800,000` cents，即 `$268,000`）；同时回到网页工作台 `http://127.0.0.1:8003` 点 **“🔄 重新扫描 MCP 工具”**，第 4 张工具卡片会立刻从虚线变绿！

---

## 工程最佳实践备忘

- **永远不要在 stdio MCP Server 中向 `stdout` 打印普通日志（`print(...)`）**：`stdout` 专用于 JSON-RPC 帧，诊断日志一律走 `print(..., file=sys.stderr)`。
- **统一使用 `.mcp.json`（避免重复配置与迁移告警）**：2026 版 Copilot Agent Host、VS Code 与 Copilot CLI 已统一推荐仓库根目录的 `.mcp.json`（顶层键名 `mcpServers`）；旧版 `.vscode/mcp.json`（顶层键名 `servers`）会触发 `Migration available` 迁移提示，**切勿在同一个工作区同时保留两份同名配置**。另外建议 `command` 直接指向项目 `.venv` 里的 Python 绝对路径（如 `uv run ghcp-lab use lab03` 自动生成的配置），避免非交互进程找不到 `~/.local/bin/uv`。
- **最小权限与人工确认**：企业写操作优先设计为“草稿 / 变更提案”，由人类审核后提交。

---

## 完成后关闭体验台与清理现场

```bash
uv run ghcp-lab stop-preview lab03   # 关闭 Lab 03 MCP 交互工作台 Web 服务（:8003）
uv run ghcp-lab use none             # 卸载根目录临时挂载的 Lab 03 MCP 配置
uv run ghcp-lab reset lab03          # 可选：将 src/ 与 tests/ 还原到初始状态
```
