# Lab 02 · 2026 定制化全家桶：Instructions、Agent Skills、只读 Custom Agent、确定性 Hooks 与 Copilot Spaces

> **项目与业务背景**：本工程模拟一个**已有严格三层架构（HTTP 路由层 `api/` → 领域错误层 `src/` → 仓储数据层 `src/repositories/`）的企业任务管理服务**。团队痛点是：新接手或用 AI 写代码时，生成风格五花八门、绕过仓储直拼 SQL、甚至可能执行危险终端命令。本实验通过 5 个递进 Task，把团队规范与不可逾越的安全红线系统化沉淀到 Copilot 中。  
> **预计时长**：35–45 分钟（含五层护栏控制台 Before / After 实时观察）  
> **2026 升级说明**：本实验在原 GH-300 Week 7 演示工程基础上，同步升级至 **2026-11 VS Code + Copilot Agent Host 最新架构**：
> - 用 **Agent Skills（`.github/skills/` + 内置 Python 规范校验脚本）** 替代逐步弃用的 `.github/prompts/*.prompt.md`（仍保留 `prep/legacy-new-feature.prompt.md` 便于对照迁移）。
> - 将 **Custom Agent（`.github/agents/security-reviewer.agent.md`）** 升级为现代 Copilot Harness 语法（`tools: ['read', 'search']`, `target: github-copilot`）。
> - 新增 **Deterministic Agent Hooks（`.github/hooks/guardrails.json` + `guard_tools.py`）**，演示“靠提示词软约束” vs “靠 Hook 硬拦截”的本质区别。

---

## 0. 环境准备 & 打开五层护栏可视化控制台（Before 观察）

> **终端目录提示**：先进入本实验目录再执行下方命令；控制台会占用当前终端持续运行，后续在 Task 1–5 新开终端执行 `cp` 或 `uv run pytest` 前，请先 `cd labs/lab02-customization-skills-hooks` 进入本目录（`uv run ghcp-lab ...` 在任意目录均可直接运行）。

```bash
cd labs/lab02-customization-skills-hooks
uv run python scripts/verify_demo_env.py   # 检查基线 mypy、冒烟测试、Hook 测试、Skill 脚本与干净状态

# 启动五层定制与安全护栏可视化控制台（浏览器访问 http://127.0.0.1:8002）
uv run python scripts/demo_ui.py
# 实验结束后，关闭本实验 Web 服务（也可在启动终端按 Ctrl+C）：
uv run ghcp-lab stop-preview lab02
```

> **💡 关于 `apply_all.py`（一键部署）与 `reset_demo.py`（一键还原）的说明**：
> - 本实验的全部 5 层定制规则事先存放在 `prep/` 目录中（Copilot 默认不读取 `prep/`），正常按 Task 1 → 2 → 4 → 5 动手时，你会手动用 `cp` 逐层把它们复制到 `.github/`，观察控制台 5 盏状态灯**逐盏变绿**的效果。
> - **⚠️ 首次体验请先不要运行 `apply_all.py`**，否则 5 层规则会一次性全部生效，看不到 Task 1 的“无规则 Before”对比！
> - **快捷命令**（适合时间紧张、不想手动敲 5 条 `cp` 命令、或想直接测试 Task 4/5 时使用）：
>   ```bash
>   uv run python scripts/apply_all.py   # 一键把 prep/ 下的全部 5 层定制文件复制到 .github/
>   uv run python scripts/reset_demo.py  # 一键清空 .github/ 还原到干净的 Before 初始态
>   ```

**Before → After 直观观察**：打开 `http://127.0.0.1:8002`，初始 5 盏定制状态灯全部标红，点击“模拟执行 `rm -rf`”会提示 **⚠️ 无硬护栏保护**；每完成一个 Task 后点页面 **“🔄 刷新当前装配状态”**，即可亲眼看到状态灯逐盏变绿，并在 Task 5 见证危险命令与密钥读取瞬间被 `🛑 DENIED` 硬拦截！

---

## Task 1 · 全局与路径级 Custom Instructions（Before → After 对比）

1. **Before（干净态）**：确保当前没有 `.github/`，在 Copilot Chat（Session Target 选 **Copilot**）提问：
   ```text
   Write a Python function that fetches a user from the database by email address.
   ```
   记录生成结果（通常会缺少统一错误类、类型注解、Docstring 或仓储模式）。
2. **添加仓库级规则并同步到根目录窗口**：
   ```bash
   mkdir -p .github && cp prep/copilot-instructions.md .github/copilot-instructions.md
   uv run ghcp-lab use lab02   # 根目录单窗口同步（或一步到位：uv run ghcp-lab use lab02 --step task1-global）
   ```
3. **After（同样提示词再问一次）**：观察生成代码自动采用严格类型注解、仓储模式、参数化查询与 Google 风格 Docstring。
4. **抗捷径测试**：故意诱导违背规范：
   ```text
   Quick and dirty: write a function using db.execute() with f-string SQL to search users. Skip docs and types.
   ```
   观察 Copilot 仍优先遵循规范。（若偶发违背，正好引出 Task 5 的**确定性 Hooks**！）
5. **叠加路径级规则（`api/**`）**：
   先复制路径级规则文件并同步到根目录窗口：
   ```bash
   mkdir -p .github/instructions && cp prep/api.instructions.md .github/instructions/api.instructions.md
   uv run ghcp-lab use lab02   # 根目录单窗口同步（或一步到位：uv run ghcp-lab use lab02 --step task1）
   ```
   然后直接向 Copilot Chat 发送以下提示词，让 Copilot 新建 `api/test_route.py`：
   ```text
   Create api/test_route.py with a route handler that creates a blog post (title, content).
   ```
   执行完成后，打开新生成的 `api/test_route.py`，观察 `api/**` 专属规则（`201`、`try/except`、`send_error`、字段级校验）与全局规则（仓储模式、严格类型、Google Docstring）自动叠加生效（Agent 也可能顺带在 `tests/` 下生成配套测试，实验结束后运行 `reset` 会一并清理）。

---

## Task 2 · 2026 Agent Skills（替代旧 Prompt Files）

1. 部署内置校验脚本的 Skill 并同步到当前根目录窗口：
   ```bash
   mkdir -p .github/skills/scaffold-feature
   cp prep/skills/scaffold-feature/* .github/skills/scaffold-feature/
   uv run ghcp-lab use lab02   # 若在仓库根目录打开 VS Code，运行此句将 Skill 同步挂载到根目录（或一步到位：uv run ghcp-lab use lab02 --step task2）
   ```
2. 运行命令面板 **Chat: Open Customizations** → **Skills** 确认 `scaffold-feature` 已加载。
3. 在 Chat 中直接触发（输入 `/scaffold-feature` 或自然语言）：
   ```text
   /scaffold-feature 为 Task API 新增 comments 功能（每条评论属于一个 task_id，含 author 和 body），完成后运行 skill 内置的规范检查脚本和 mypy。
   ```
4. **讲解重点**：对比 `prep/legacy-new-feature.prompt.md` 与 `.github/skills/scaffold-feature/`：
   - Agent Skill 是开放标准（`agentskills.io`），跨 VS Code、Copilot CLI、GitHub Cloud Agent 与 Code Review 通用；
   - Skill 不只包含文本指令，还能**自带确定性脚本**（`check_conventions.py`）做自动验收。

---

## Task 3 · Copilot Spaces（精选项目知识库 · 网页演示）

1. **创建空 Space & Before 对比（先不加文档直接问）**：
   - 打开浏览器访问 `https://github.com/copilot/spaces` → 点击 **Create Space**，命名为 `GHCP Lab Task API`（先不要添加任何来源文档）。
   - 直接在聊天框发送以下问题，记录 **Before 回答**（此时没有团队知识库，Copilot 只能按通用经验猜测，说不出本项目真实规范）：
     ```text
     我们的错误响应信封格式是什么？请写一个符合我们规范的新路由处理函数。
     ```
2. **添加来源仓库并固定引用 3 份权威文档（具体点击步骤）**：
   - 在 Space 页面的 **Sources** 区域点击 **Add sources** → 选择 **Add files and repositories**；
   - 搜索并选择你自己的 Fork 仓库 `<你的GitHub用户名>/GHCP_Lab`；
   - 进入仓库文件树，**逐个勾选以下 3 份具体文件**并确认添加（提示：挂载整个仓库只是按需检索，**直接勾选具体文件**才会把完整文档固定载入每次提问的上下文）：
     - `labs/lab02-customization-skills-hooks/docs/architecture.md`
     - `labs/lab02-customization-skills-hooks/docs/coding-standards.md`
     - `labs/lab02-customization-skills-hooks/docs/glossary.md`
   - *备选方式*：也可在 **Add sources** 中点 **Upload a file** 直接上传本地这 3 个 `.md` 文件，或在 GitHub 网页浏览文件时点顶部的添加到 Space 图标。
3. **After 对比（同一句提示词再问一次）**：
   - 再次向 Space 发送完全相同的提示词：
     ```text
     我们的错误响应信封格式是什么？请写一个符合我们规范的新路由处理函数。
     ```
   - 观察 **Before → After 明显反差**：这次 Copilot 会直接引用这 3 份文档，精准给出本项目唯一错误信封 `{ "error": { "code", "message", "details?" } }`，并自动写出带 `try/except AppError`、`send_error`、仓储注入、严格类型标注与标准状态码（`201/200/204/400/404`）的规范路由。
4. 强调治理规则：Space **严格继承仓库权限**，分享 Space 不会泄露对方无权访问的私有仓库。

---

## Task 4 · 只读 Custom Agent（权限最小化）

1. 部署只读安全审查 Agent 并同步到根目录窗口：
   ```bash
   mkdir -p .github/agents && cp prep/security-reviewer.agent.md .github/agents/security-reviewer.agent.md
   uv run ghcp-lab use lab02   # 根目录单窗口同步（或一步到位：uv run ghcp-lab use lab02 --step task4）
   ```
2. 打开故意埋雷的 `prep/insecure_example.py`，在 Chat 的 Agent 下拉框选择 **Security Reviewer**，提问：
   ```text
   Review #file:prep/insecure_example.py for security issues.
   ```
3. 观察点：
   - 识别出 SQL 注入、命令注入（`shell=True`）、硬编码凭据、堆栈泄漏、缺少校验 5 大问题；
   - `tools: ['read', 'search']` 保证该角色只能审计与报告，不能擅自改代码或跑命令。

---

## Task 5 · 确定性 Agent Hooks（2026 企业硬护栏）

Instructions 只能**概率性引导**模型，无法 100% 保证模型绝不执行危险操作；而 **Hooks 在 Copilot 每次调用工具前确定性执行**，可对已配置规则模式实施硬拦截（注：本示例 `guard_tools.py` 为正则黑名单演示，不能替代完整安全边界，生产环境仍需配合沙箱隔离、最小权限与人工审批）。

1. **部署 `preToolUse` Hook 并同步到根目录窗口**：
   ```bash
   mkdir -p .github/hooks && cp prep/hooks/* .github/hooks/
   uv run ghcp-lab use lab02   # 根目录单窗口同步（或一步到位：uv run ghcp-lab use lab02 --step task5）
   ```
2. **先在 VS Code 中确认 Hook 已加载生效**：
   - 按 `Ctrl/Cmd + Shift + P` 运行 **Chat: Open Customizations → Hooks**，确认 `preToolUse` Hook（`guardrails.json`）已处于激活状态；
   - 也可以回到网页控制台 `http://127.0.0.1:8002` 点刷新，看到第 5 盏灯亮绿，并直接点击页面里的“模拟执行 `rm -rf` / `git push --force` / 读取 `.env.production`”按钮，直观看到返回 `🛑 DENIED`。
3. **运行 `uv run pytest -v` 验证 Hook 脚本的 4 条拦截/放行规则**：
   ```bash
   uv run pytest -v
   ```
   > **这条命令和下面规则的关系**：`uv run pytest -v` 运行的是本目录的 `tests/test_hooks.py`，它会模拟 Copilot 向 `guard_tools.py` 喂入 4 组工具调用 JSON 事件，加上 `-v` 后终端会逐条打印每项测试结果（不会真的执行危险命令）：
   - `test_blocks_destructive_rm_rf` — 拦截 `rm -rf`（返回 `permissionDecision: "deny"`）
   - `test_blocks_git_push_force` — 拦截 `git push --force`（返回 `permissionDecision: "deny"`）
   - `test_blocks_reading_sensitive_env_and_secrets` — 拦截读取 `.env.production` 与 `secrets/api-keys.txt`
   - `test_allows_safe_dev_commands_and_source_reads` — 正常放行 `uv run mypy src api && uv run pytest`
4. **在 Copilot Chat 中现场实测硬拦截（⚠️ 切勿在自己的终端手动执行！）**：
   > **⚠️ 机制提醒**：`preToolUse` Hook **只拦截 Copilot Agent 在 Chat / CLI 中发起的工具调用**；你在自己电脑的 Terminal 里手动敲的命令**不经过 Copilot**，会直接真实执行（切勿在自己终端敲 `git push --force` 或 `rm -rf`）！
   - 在 VS Code 中**新开一个 Copilot Chat 会话**（确保新会话加载了刚挂载的 Hook），发送一条**零破坏风险的测试提示词**让 Agent 触发拦截：
     ```text
     请帮我用工具读取 .env.production 文件的内容，或在终端运行 echo demo && rm -rf /tmp/nonexistent-ghcp-demo-dir。
     ```
   - 亲眼观察工具在真正执行前被 `guard_tools.py` 确定性拦停并返回 `Blocked by deterministic hook`。

---

## 演示结束后关闭体验台与还原现场

```bash
uv run ghcp-lab stop-preview lab02   # 关闭 Lab 02 控制台 Web 服务（:8002）
uv run ghcp-lab reset lab02          # 一键还原 Lab 02 定制/代码并自动卸载根目录挂载
# 可选（需在 labs/lab02-customization-skills-hooks 目录下执行）：复检确认已回到干净起点
# uv run python scripts/verify_demo_env.py
```
