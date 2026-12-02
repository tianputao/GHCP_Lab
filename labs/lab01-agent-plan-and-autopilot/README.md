# Lab 01 · Plan Mode、Agent / Autopilot、Auto 路由与 Cloud Agent 委派

> **项目与业务背景**：本工程是一个**团队内部任务管理后端服务（Task API）**，已内置 25 条预设任务和基础增删改查接口。但直接上线前缺少两项必备生产能力：① 列表接口目前会把全量数据一次性返回，需要改造为**游标分页**；② 缺少防刷保护，需要新增**滑动窗口限流中间件**。  
> **对应高级能力**：Plan → 人工审批 → Agent（Interactive，推荐）/ Autopilot（可选）闭环、Task-Aware Auto 模型路由/Copilot Fusion、多文件错误自愈、现代 Copilot CLI、GitHub Issue → Copilot Cloud Agent 云端异步交付。  
> **预计时长**：30–40 分钟（含可视化体验台 Before / After 直观对比）

---

## 0. 启动前验证基线 & 打开可视化体验台（Before 观察）

在终端进入本目录并验证环境（**提示**：体验台会占用当前终端持续运行，后续若新开终端执行 `uv run pytest` 等本实验命令，请先执行 `cd labs/lab01-agent-plan-and-autopilot` 进入本目录；`uv run ghcp-lab ...` 在任意目录均可直接运行）：

```bash
cd labs/lab01-agent-plan-and-autopilot
uv run mypy src tests && uv run pytest   # 运行严格静态类型检查 + pytest 基线测试

# 启动本地可视化体验台（浏览器访问 http://127.0.0.1:8001，热加载你的最新 src/ 代码）
uv run python scripts/demo_ui.py
# 如需关闭体验台 Web 服务，可在终端按 Ctrl+C，或在新终端执行：
uv run ghcp-lab stop-preview lab01
```

**Before 直观观察**：打开 `http://127.0.0.1:8001`，点“加载第 1 页”与“连续发送 65 次请求”，可以看到当前系统既没有游标分页、也没有限流保护（65 次全 200 放行）。完成 Task 1 和 Task 2 后，**无需重启服务，直接点页面右上角“🔄 重新加载代码并检测”**即可肉眼见证分页翻页按钮生效、非法参数拦截与第 61 次请求触发 `429`！

预期结果：类型检查和全部测试通过（默认内置 25 条确定性种子任务）。

---

## Task 1：Plan Mode → 人工审批 → Agent / Autopilot（可选）实施游标分页

### 为什么要先 Plan 再执行？
直接让 Agent 开写容易忽略边界（排序稳定性、非法参数返回码、向后兼容性）。2026 年推荐的标准节奏是：**先在 Plan Mode 审阅方案 → 以 Interactive / Agent（推荐）或 Autopilot（可选）执行实施 → 最后由人审查改动和测试**。

### 操作步骤
1. 打开 VS Code Copilot Chat，在底部 **Session Target** 优先选择 **Copilot**（Agent Host 模式；若你的环境仍为旧 Local，请参考根目录 `COMPATIBILITY-2026.md`）。
2. 模型选择器先保持 **Auto**（Task-Aware Auto/Copilot Fusion，观察它在规划与实现阶段自动选用的模型）。
3. 将模式切换到 **Plan**，粘贴以下需求：

```text
请先只读分析 #file:src/routes/tasks.py、#file:src/store.py、#file:src/models.py 和 #file:tests/test_tasks.py，
给出为 GET /tasks 增加游标分页（cursor-based pagination）的详细实施计划，先不要修改代码。

需求与验收标准：
1. 查询参数：limit（整数，默认 10，最小 1，最大 50）和可选 cursor（base64 编码的 task id）。
2. 排序规则：按 createdAt 降序，时间相同按 id 降序保证稳定分页。
3. 响应结构：{ data: Task[], nextCursor: string | null, hasMore: boolean }。
4. 非法 limit（非整数、<=0、>50）或无效/不存在的 cursor 返回 HTTP 400，使用项目现有错误格式 { error: { code, message } }。
5. 不破坏现有 POST / PATCH / DELETE / GET /{task_id} 接口。
6. 更新并补充 tests/test_tasks.py，覆盖第 1 页、第 2 页、末页、非法参数和空结果。
```

4. **人工审核计划**：检查计划是否明确覆盖了“末页 `nextCursor: null, hasMore: false`”以及“非法 cursor 返回 400”。如有遗漏，先在 Plan 模式补充要求。
5. **以 Interactive / Agent 模式执行实施（推荐默认）**：确认计划无误后，点击 Plan 下方的 **Start Implementation with Plan（Interactive / Agent）**，让 Agent 按计划完成多文件修改 → 运行 `mypy` 与 `pytest` → 读取报错自修 → 直到全部验收通过。遇到超出计划范围的改动或终端命令时，界面会直接弹窗让你点击确认，可控且最稳。
   > **可选对比：Autopilot 模式（二选一，不要重复执行）**：如果想体验全程无人值守闭环，也可在第 5 步改选 **Autopilot**。注意 Autopilot 内置严格的安全门禁（Assisted Permissions），一旦模型尝试修改计划外文件或执行需授权的命令会直接拦截且不弹窗，因此更适合范围非常明确的任务。两种执行模式二选一即可，代码改完后无需重复执行。
6. **直观验收（网页体验台 + 自动化测试）**：回到浏览器 `http://127.0.0.1:8001` 点击 **“🔄 重新加载代码并检测”**，亲自点击“下一页 →”以及“测试非法 limit=999 / 无效 cursor”按钮验证效果；同时运行终端测试：
   ```bash
   uv run mypy src tests && uv run pytest
   ```

---

## Task 2：观察 Agent 错误自愈循环（限流中间件）

测试 Agent 在遇到类型检查错误或测试失败时的 `Plan → Code → Test → Iterate` 闭环：

```text
在 #file:src/app.py 中增加一个内存滑动窗口限流中间件，并写独立 pytest 测试验证：
- 每个来源 IP 每分钟最多 60 次请求（可通过 create_app 参数配置上限，方便测试）
- 返回标准响应头：X-RateLimit-Limit、X-RateLimit-Remaining、X-RateLimit-Reset
- 超限时返回 429 Too Many Requests，响应体遵循 { error: { code: "RATE_LIMITED", message } } 并带 Retry-After 头
- /health 探针不受限流影响
- 完成后运行 uv run mypy src tests && uv run pytest 确保严格类型检查和全部测试通过
```

观察点：记录 Agent 一共经历了多少次“运行测试 → 读取报错 → 修复 → 重跑”。完成后回到体验台 `http://127.0.0.1:8001` 点击 **“⚡ 连续发送 65 次请求”**，直观看到前 60 次绿色放行、第 61 次起触发红色 `429 Too Many Requests` 且 `/health` 探针仍返回 200！

---

## Task 3：现代 Copilot CLI 终端工作流（可选，需本机已安装 `copilot` CLI）

> 2026 年统一使用独立 `copilot` 命令，不再使用旧版 `gh copilot suggest/explain` 扩展写法。

```bash
# 启动交互式终端助手
copilot

# 常用交互模式（在 copilot 会话内）
@src/routes/tasks.py 解释当前路由校验有哪些重复逻辑
/plan 为 GET /tasks 增加按 status 和 priority 过滤的能力，暂不改文件
# 按 Shift+Tab 切换 standard / plan / autopilot 模式

# 或非交互受限续跑演示（只读分析，不修改代码。在Terminal下直接输入命令执行）
copilot --autopilot --max-autopilot-continues 5 -p "运行 uv run pytest 并总结当前测试覆盖缺口，不修改代码"
```

---

## Task 4：GitHub Issue → Copilot Cloud Agent 云端异步交付

> **前提**：请先将本仓库 **Fork 到你自己的 GitHub 账号**，并在自己仓库的 **Actions** 页签启用工作流（不要直接向原仓库提交 Issue，外部用户无权在原仓库给 Issue 分配 `@copilot`）。

仓库内已预先准备好 Issue 模板与 GitHub Actions CI（`.github/workflows/ci.yml`）：

1. 打开**你自己 Fork 的仓库**的 **Issues → New issue**，选择 **Cloud Agent Task (Lab 01)** 模板提交 Issue。
2. 在 Issue 右侧 **Assignees** 选择 **Copilot**（需要付费 Copilot 计划并启用 Cloud Agent 策略）。
   - 或在本地终端（已克隆你自己 Fork 仓库的目录下）使用 GitHub CLI 触发：
     ```bash
     gh issue edit <ISSUE_NUMBER> --repo <你的GitHub用户名>/GHCP_Lab --add-assignee "@copilot"
     ```
3. 观察 Cloud Agent 自动创建分支、编写代码、运行测试并创建 Draft PR。
4. 打开 PR 检查 GitHub Actions CI 结果，评论 `@copilot` 提出一轮修改意见，体验异步迭代与人工 Merge 门禁。

---

## 完成后关闭体验台与清理现场（本地 + 云端一键还原）

直接运行一键关闭与复位命令，停止本实验 Web 服务并将 Lab 01 的 `src/` 与 `tests/` 还原到初始干净基线；如果还做了 Task 4 的云端 Cloud Agent 演示，加上 `--cloud` 即可一并关闭远端实验 Issue / PR 并删除 `copilot/*` 临时分支（永远保护 `main` 不动）：

```bash
uv run ghcp-lab stop-preview lab01            # 关闭 Lab 01 体验台 Web 服务（:8001）
uv run ghcp-lab reset lab01                   # 仅还原 Lab 01 本地代码与测试到初始基线
uv run ghcp-lab reset lab01 --cloud --dry-run # 先预览将被清理的云端 Issue / PR / 临时分支
uv run ghcp-lab reset lab01 --cloud           # 一键还原 Lab 01 本地代码 + 清理云端实验 Issue / PR / 分支
uv run pytest                                 # 在 labs/lab01-agent-plan-and-autopilot 内复检（仓库根目录请加 --directory labs/lab01-agent-plan-and-autopilot）
```
