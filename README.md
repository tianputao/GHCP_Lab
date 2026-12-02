# GHCP_Lab · GitHub Copilot 高级实战与 SDD 独立实验

> 一个**完全独立、可编程验证、可复制离线展示、同时支持云端 GitHub 联动**的 GitHub Copilot 高级能力实战仓库（对齐 **2026-11**）。  
> 远端仓库：`https://github.com/tianputao/GHCP_Lab`

---

## 仓库结构（两大独立实验板块）

```text
GHCP_Lab/
├── GHCP_Lab_Guide.html                        # 单文件全套离线教程（合并总教学指南、实验环境准备、Labs 01–05 与 SDD 专题）
├── README.md                                  # 本总指南
├── COMPATIBILITY-2026.md                      # 2026-11 新旧功能替代与迁移对照表
├── pyproject.toml & uv.lock                   # uv Workspace 统一环境与锁定依赖（零手动配 venv）
├── scripts/run_all.py                         # 一键全量验收、测试、SDD 对比与重置编排器
├── .github/
│   ├── workflows/ci.yml                       # GitHub Actions (uv) 自动验证全部 6 个子工程
│   ├── workflows/codeql.yml                   # Lab 04 CodeQL (Python) + Copilot Autofix 云端安全扫描
│   ├── ISSUE_TEMPLATE/                        # 供 Cloud Agent 与 SDD 委派实验使用的 Issue 模板
│   └── pull_request_template.md               # 含 Responsible AI 披露模板
│
├── labs/                                      # 【板块一】GitHub Copilot 高级能力实战（5 个独立子工程）
│   ├── README.md                              # Labs 01–05 导览
│   ├── lab01-agent-plan-and-autopilot/        # FastAPI · Plan -> Agent/Autopilot、Task-Aware Auto/Copilot Fusion、CLI & Cloud Agent
│   ├── lab02-customization-skills-hooks/      # 纯标准库 Python · Instructions、2026 Agent Skills、只读 Agent、确定性 Hooks、Spaces
│   ├── lab03-mcp-server-and-tools/            # 官方 Python mcp SDK · 自建企业 stdio MCP Server（替代旧 Extensions/Skillsets）
│   ├── lab04-testing-security-and-review/     # Python 内置 sqlite3 · AI TDD、假测试识破、真实 SQLi & eval()、Code Review & Autofix
│   └── lab05-enterprise-governance-and-capstone/ # FastAPI · Content Exclusions、IP Indemnity、AI Credits 优化 & 8步 Capstone
│
└── SDD/                                       # 【板块二】独立 SDD 深度对比实验（Vibe Coding vs OpenSpec · FastAPI）
    ├── README.md                              # 3 分钟讲师演示 + 30 分钟用户 Playground 实战手册
    ├── openspec/                              # 真实 OpenSpec 2.1 工件链（内置纯 Python 严格校验 + 可选 npx 交叉校验）
    ├── .agents/skills/ & .github/             # OpenSpec 官方技能 + grill-me / sdd-apply-tdd / sdd-verify + 只读评审 Agent
    ├── base_app/                              # Brownfield 干净起点
    ├── track_a_vibe_coding/                   # 对照组 A（自身测试全绿，企业 12 项契约惨败）
    ├── track_b_sdd/                           # 实验组 B（严格按 SDD 实施，12/12 全绿 + 100% REQ 追溯）
    └── evaluator/                             # 自动化黑盒验收对比评分卡
```

---

## 环境前置要求（完整安装与校验清单）

### 1. 基础必备（所有本地实验均需准备）
- **Git**：确认终端可执行 `git --version`
  - macOS：`xcode-select --install` 或 `brew install git`
  - Windows：`winget install Git.Git`
  - Ubuntu / Debian：`sudo apt update && sudo apt install git`
- **[`uv`](https://docs.astral.sh/uv/getting-started/installation/)（核心依赖管理工具）**：会按 `.python-version` 自动下载并管理 Python 3.12 虚拟环境，**无需手动安装 Python、conda 或 Node.js**
  - macOS / Linux：`curl -LsSf https://astral.sh/uv/install.sh | sh`
  - Windows PowerShell：`powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
  - 验证：`uv --version`
- **IDE / 桌面客户端 + 扩展（二选一，推荐 VS Code）**：
  - **VS Code**（最新稳定版）+ 安装 **GitHub Copilot**（含 Copilot Chat）与 **Python** 扩展，登录 GitHub 账号；
  - 或 **GitHub Copilot 桌面应用（GHCP App）**（绝大多数实验均可完成；仅 Lab 04 本地 Source Control 行内 Review 为 VS Code 专属 UI）。

### 2. 云端实验与终端 CLI 必备（Lab 01 Task 3–4、Lab 04 Task 3B–4、一键 Fork 与云端复位）
- **GitHub CLI（`gh`，建议 2026-03 之后的新版本，如 `v2.88+`）**（用于一键 Fork、云端委派 Cloud Agent、创建 PR `--reviewer @copilot`、以及 `ghcp-lab reset --cloud` 云端清理）：
  - **macOS**：安装 `brew install gh` ｜ 已有旧版升级：`brew upgrade gh`
  - **Windows**：安装 `winget install --id GitHub.cli` ｜ 升级：`winget upgrade --id GitHub.cli`（安装/升级后请**重开终端**刷新 PATH）
  - **Ubuntu / Debian**（⚠️ **切勿**未配源直接跑 `sudo apt install gh`，系统默认源里的 `2.4.0` 过于陈旧已失效；必须先添加官方 APT 源，若老机器升级遇 PGP 密钥报错重新执行 keyring 下载即可）：
    ```bash
    sudo mkdir -p -m 755 /etc/apt/keyrings \
      && out=$(mktemp) && wget -nv -O"$out" https://cli.github.com/packages/githubcli-archive-keyring.gpg \
      && cat "$out" | sudo tee /etc/apt/keyrings/githubcli-archive-keyring.gpg > /dev/null \
      && sudo chmod go+r /etc/apt/keyrings/githubcli-archive-keyring.gpg \
      && echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" | sudo tee /etc/apt/sources.list.d/github-cli.list > /dev/null \
      && sudo apt update && sudo apt install -y gh
    # 已配过官方源的旧版升级：sudo apt update && sudo apt install --only-upgrade gh
    ```
  - 登录与版本验证：
    ```bash
    gh --version      # 确认版本为 2026-03 之后的新版（否则 --reviewer @copilot 会报 not found）
    gh auth login     # 选择 GitHub.com → HTTPS → 浏览器登录授权
    gh auth status    # 确认已登录成功
    ```
- **GitHub Copilot CLI（独立 `copilot` 命令，用于 Lab 01 Task 3）**：
  - macOS / Linux 一键安装脚本：`curl -fsSL https://gh.io/copilot-install | bash`（或 Homebrew：`brew install --cask copilot-cli`）
  - Windows：`winget install GitHub.Copilot`
  - 跨平台（已有 Node.js 22+ 时可选）：`npm install -g @github/copilot`
  - 首次登录与验证：运行 `copilot` 后在交互框输入 `/login` 完成 GitHub 授权，并用 `copilot --version` 确认安装成功。
- **GitHub 账号与 Copilot 订阅说明**：
  - 全部本地实验（Lab 01 Task 1–2、Lab 02 Task 1–2/4–5、Lab 03、Lab 04 Task 1–2、Lab 05 本地 Task、SDD 本地实战）仅需有效的 Copilot 账号即可；
  - 云端进阶练习（Cloud Agent、Copilot Spaces、PR Code Review、CodeQL Autofix）需要付费 Copilot 计划，并提前 **Fork 本仓库到自己账号 + 在 Actions 页签启用 Workflows**。

---

## 1 分钟快速验收与一键命令（先 Fork 再 Clone）

> **⚠️ 重要提示（动手前必看：先 Fork 再 Clone）**
> - **如果要体验完整实验（含 Lab 01 Cloud Agent、Lab 04 PR Code Review 与 CodeQL Autofix，强烈推荐）**：请务必**先将本仓库 Fork 到你自己的 GitHub 账号**，再 Clone 你自己的 Fork 仓库。直接 Clone 原仓库无法 `git push`，也无权给 Issue 分配 `@copilot` 或查看 CodeQL 安全告警。
> - **Fork 后开启 Actions**：GitHub 默认会暂停 Fork 仓库的工作流。Fork 完成后，请打开你自己仓库的 **Actions** 页签，点击 **“I understand my workflows, go ahead and enable them”**，CI 与 CodeQL 扫描才会运行。
> - **仅做本地实验（不推送、不跑云端练习）**：可直接 `git clone https://github.com/tianputao/GHCP_Lab.git`。

```bash
# 1. 先 Fork 到你自己的 GitHub 账号并克隆到本地（二选一）
# 方式 A（推荐，已装 gh CLI 时一行搞定 Fork + Clone）：
gh repo fork tianputao/GHCP_Lab --clone
cd GHCP_Lab

# 方式 B（网页手动 Fork）：打开 https://github.com/tianputao/GHCP_Lab 点右上角 Fork，再克隆你自己的仓库：
# git clone https://github.com/<你的GitHub用户名>/GHCP_Lab.git
# cd GHCP_Lab

# 2. 一键同步全部 6 个子工程依赖（uv 自动准备好 Python 3.12 与 .venv）
uv sync --all-packages

# 3. 一键运行全部 6 个子工程的 mypy 静态类型检查、pytest 测试、MCP 协议 E2E 测试、Hook 测试、OpenSpec 严格校验与 SDD 对比评分卡
uv run ghcp-lab verify

# 4. 启动任意实验的可视化网页体验台（直观对比改造前 Before → 改造后 After 效果）
uv run ghcp-lab preview lab01   # 也支持 lab02 | lab03 | lab04 | lab05 | sdd（端口 8001–8006）
uv run ghcp-lab stop-preview lab01   # 关闭指定体验台 Web 服务（不带参数或传 all 可关闭全部）

# 5. 单窗口一键切换实验上下文（无需为 Lab 02 / Lab 03 / SDD 重开 VS Code 窗口！）
uv run ghcp-lab use lab02            # 把 Lab 02 当前已启用的规则/Skill/Agent/Hook 挂载到根目录（也支持 --step task1|task2|task4|task5|all）
uv run ghcp-lab use lab03            # 把 Lab 03 的 enterprise-ops MCP Server 挂载到根目录
uv run ghcp-lab use sdd              # 把 SDD 的 OpenSpec Skills 与只读评审 Agent 挂载到根目录
uv run ghcp-lab use none             # 一键卸载根目录临时挂载（恢复默认干净态）

# 6. 单独运行最具震撼力的 SDD vs Vibe Coding 对比评分卡
uv run ghcp-lab sdd-compare

# 7. 演示结束后一键关闭 Web 服务并还原现场（支持仅本地或加 --cloud 联动清理云端实验 Issue/PR/分支）
uv run ghcp-lab stop-preview                 # 关闭全部运行中的体验台 Web 服务
uv run ghcp-lab reset                        # 还原 Lab 02 干净态 & 重置 SDD/playground/
uv run ghcp-lab reset lab01                  # 仅还原单个实验的本地代码（支持 lab01..lab05 | sdd | all）
uv run ghcp-lab reset lab01 --cloud --dry-run # 预览本地 + 云端将关闭的实验 Issue/PR/临时分支（不真删）
uv run ghcp-lab reset lab01 --cloud          # 一键还原 Lab 01 本地代码 + 关闭云端实验 Issue/PR 并删临时分支
uv run ghcp-lab reset all --cloud            # 一键全量还原本地 6 个实验 + 清理云端全部实验 Issue/PR/临时分支
```

---

## 动手顺序

> **项目背景说明**：本仓库不是从 Lab 01 一直累加到 Lab 05 的单一巨型工程，而是 **6 个彼此独立的轻量级企业后端业务场景**（团队任务管理 API、分层任务服务、企业 IT 运维 MCP 工具、电商折扣与搜索模块、企业订单服务 Capstone、订单部分退款升级）。每个实验均自带**可视化网页体验台**（`uv run ghcp-lab preview <lab>` 或实验内 `uv run python scripts/demo_ui.py`），改造前打开看原始状态/漏洞，完成后点刷新即可肉眼看到 Before → After 变化，无需只靠看 `git diff` 对比。

### 路线一：GitHub Copilot 高级工程能力（2.5–3.5 小时）
1. **[Lab 01 · Plan / Agent / Autopilot / Cloud Agent](labs/lab01-agent-plan-and-autopilot/README.md)**（30–40 min）：**团队任务管理 API**——体验 Plan → Agent（推荐）/ Autopilot（可选）闭环、Task-Aware Auto/Copilot Fusion，在网页体验台（`:8001`）实时对比游标分页与 65 次限流压测，并体验 Cloud Agent。
2. **[Lab 02 · 2026 定制化全家桶](labs/lab02-customization-skills-hooks/README.md)**（35–45 min）：**企业分层任务 API**——在根目录直接用 `uv run ghcp-lab use lab02` 切换上下文（无需重开 VS Code），通过网页控制台（`:8002`）点亮五层定制状态灯，现场验证确定性 `preToolUse` Hooks 硬拦截危险命令与 Copilot Spaces。
3. **[Lab 03 · 自建企业 MCP Server](labs/lab03-mcp-server-and-tools/README.md)**（30–35 min）：**企业 IT 运维与发布辅助工具**——运行 `uv run ghcp-lab use lab03` 挂载 MCP 配置，用 Agent 调用库存、发布封网与采购草稿工具，并在网页工作台（`:8003`）见证第 4 个预算估算工具从“待扩展”变为实时可用。
4. **[Lab 04 · AI 测试质量、OWASP 安全攻防与 Code Review](labs/lab04-testing-security-and-review/README.md)**（30–40 min）：**电商用户搜索与促销折扣引擎**——在攻防靶场网页（`:8004`）亲眼看到 SQL 注入拖库与 `eval()` 注入在修复前后的反差，并完成 VIP 折扣 TDD 与双端 Code Review / CodeQL Autofix。
5. **[Lab 05 · 企业治理、AI Credits 成本优化与 Capstone](labs/lab05-enterprise-governance-and-capstone/README.md)**（35–45 min）：**企业订单服务 Capstone**——在验收仪表盘（`:8005`）直观查看 AI Credits 省流柱状图，并完成 `POST /orders` 上线、假测试改写与 `eval()` 漏洞根除。

### 路线二：SDD 规格驱动开发专题（50–65 分钟）
> **什么是 SDD（规格驱动开发，Specification-Driven Development）？** 一种“先写结构化版本化规格契约（如 `REQ-01..REQ-12`），再让 AI 严格按规格实现代码与验收”的工程方法，从源头消除 Vibe Coding 的需求遗漏与架构漂移。

- 直接进入 **[SDD/README.md](SDD/README.md)**（**已上线电商订单服务的“部分退款”高合规升级**）：
  - 先跑 `uv run ghcp-lab sdd-compare` 或打开可视化对比大屏（`uv run ghcp-lab preview sdd`，`:8006`），直观展示 Vibe Coding“自身测试全绿但企业 12 项契约大面积踩坑” vs SDD“OpenSpec + Skills + TDD 一次性 12/12 全绿”；
  - 再运行 `uv run ghcp-lab use sdd` 将 SDD 技能与只读评审 Agent 挂载到根目录（无需重开 VS Code），在 `SDD/playground/` 中亲手完成从 Vibe Coding 到 `/grill-me` → `SDD Architect` → `/sdd-apply-tdd` → `/sdd-verify` 的完整逆转，并在大屏上一键重置与实时跑分！

---

## 离线拷贝与跨机展示说明

- **单文件离线教程**：根目录的 **[GHCP_Lab_Guide.html](GHCP_Lab_Guide.html)** 已将课程总教学指南、实验环境准备、Labs 01–05 与 SDD 专题全部合并为**单个零外链依赖的 HTML 文件**，可直接发给用户双击浏览器离线阅读；各目录的 `README.md` 同步保留供 GitHub 与编辑器浏览。
- 整个仓库**纯 Python + `uv` 零 Node.js 硬依赖**，并自带锁定的 `uv.lock`；用户在 Windows / macOS / Linux 克隆后，执行 `uv sync --all-packages && uv run ghcp-lab verify` 即可开箱跑通全部本地实验与对比评测。
- 每个子工程都带有独立的 `pyproject.toml`，既支持在根目录统一运行，也支持把单个子工程独立拷贝出去运行。
- 云端能力（Cloud Agent、Code Review、CodeQL Autofix、Copilot Spaces）已全部预先配置好模板、Workflow 与知识库文档，**Fork 到你自己的 GitHub 账号并在 Actions 页签启用工作流后**即可直接演示。
- 详细的新旧功能替代说明请先阅读 **[COMPATIBILITY-2026.md](COMPATIBILITY-2026.md)**。
