# Lab 04 · AI 辅助测试、OWASP 安全攻防、Copilot Code Review 与 CodeQL Autofix

> **项目与业务背景**：本工程节选自一个**电商后台核心模块（用户搜索查询 + 促销折扣计算引擎）**，其中刻意保留了线上事故频发的三大典型隐患：① 看似全绿却抓不住 Bug 的同义反复假测试；② 拼接 SQL 导致 `superadmin` 被一次性拖库的注入漏洞；③ 用 `eval()` 解析折扣规则导致任意代码执行的高危漏洞。你要用 AI TDD 扩展 VIP 叠加折扣并彻底根除两大漏洞。  
> **预计时长**：30–40 分钟（含网页版 OWASP 攻防靶场 Before / After 实时对比）  
> **对应高级能力**：Agent 驱动 TDD、识别同义反复假测试（Tautological Tests）、真实 SQL 注入与 `eval()` 代码注入攻防验证、IDE 本地与 GitHub PR Copilot Code Review、CodeQL + Copilot Autofix。  
> **跨平台亮点**：直接使用 Python 标准库 **`sqlite3`**，**无需编译任何 C++ 原生扩展**，克隆到任何电脑通过 `uv` 都能直接跑通真实 SQLite 注入实验。

---

## 0. 运行基线 & 打开 OWASP 攻防可视化靶场（Before 现场目击）

> **终端目录提示**：先进入本实验目录再执行下方命令；靶场会占用当前终端，后续新开终端执行 `uv run pytest` 前请先 `cd labs/lab04-testing-security-and-review`（`uv run ghcp-lab ...` 任意目录可用）。

```bash
cd labs/lab04-testing-security-and-review
uv run mypy src tests && uv run pytest

# 启动网页版 OWASP 攻防与 VIP 折扣体验靶场（浏览器访问 http://127.0.0.1:8004）
uv run python scripts/demo_ui.py
# 实验结束后，关闭本实验 Web 服务（也可在启动终端按 Ctrl+C）：
uv run ghcp-lab stop-preview lab04
```

**Before → After 直观观察**：打开 `http://127.0.0.1:8004`，页面内置 4 个带详细说明的互动面板（按 Task 1 → Task 2 顺序排列）：
- **面板 1（Task 1 第一步）**：**假绿灯翻车现场**——终端刚跑完 `uv run pytest` 明明全绿，但这里 100 元秒杀打 8 折（直降 20%）竟然要收顾客 **`120` 元**（多收 40 元）！
- **面板 2（Task 1 第二步）**：测试 VIP 叠加折扣——改造前还没有第 5 个参数，200 元订单只按基础 10% 减 20 元；完成 Task 1 第二步后点刷新变为减 **30 元**；
- **面板 3（Task 2）**：先点 **“👤 正常查 alice”**（只返 1 条），再点红色 **“💣 一键发动 SQL 拖库攻击”**，亲眼看到管理员 `superadmin` 被整表拖出；
- **面板 4（Task 2）**：点红色 **“💣 注入表达式 5 + 5”** 或 **“💣 注入代码读取服务器环境变量”**，亲眼看到折扣输入框竟然真的运行了 Python 代码！
- 完成 Task 1 和 Task 2 后，直接点页面右上角 **“🔄 重新加载代码并复检”**，四个面板瞬间全部由红转绿！

> **基线测试说明**：刚跑的 `uv run pytest` 全部 4 条测试都会绿灯通过（哪怕 `calculate_flash_sale_price` 真的算错了钱！）；`tests/test_security_attack_vectors.py` 则用自动化代码证明当前 `*_vulnerable` 确实存在 SQL 注入和 `eval()` 漏洞。

---

## Task 1：亲手抓出“测试全绿但算错钱”的假测试 + AI TDD 红转绿实战

> **这个 Task 在解决什么痛点？**
> 很多人让 AI 写完代码后，顺手让 AI“帮我补几个单元测试”，看到测试全绿就放心了。但 AI 经常会写出**“自己考自己、永远满分”的假测试**——哪怕生产代码已经把价格算错到离谱，测试依然全绿！本 Task 先让你亲眼目击一次真实翻车并修好它，再用 **AI TDD（先红后绿）** 开发新功能。

### 第一步：亲手拆穿“测试全绿却把 100 元打 8 折算成 120 元”的假测试
1. **先看翻车现场**：
   - 你刚才在第 0 步运行 `uv run pytest` 时，测试明明是 **4 passed（全绿）**；
   - 可你打开网页 `http://127.0.0.1:8004` 看**面板 1**，100 元商品秒杀直降 20%（打 8 折），生产函数 `calculate_flash_sale_price(100, 20)` 竟然算出了收顾客 **`120.0` 元**！
2. **定位真凶**：打开 `labs/lab04-testing-security-and-review/tests/test_discount.py`，看**第 12–17 行**的第一个测试函数 **`test_tautological_antipattern_inspect_in_lab04`**：
   ```python
   def test_tautological_antipattern_inspect_in_lab04() -> None:
       expected = calculate_flash_sale_price(100, 20)         # ❌ 坏函数返回了 120.0，却被当成“标准答案”
       assert calculate_flash_sale_price(100, 20) == expected # ❌ 120.0 == 120.0 居然绿灯通过！
   ```
   > **通俗比喻**：这就像考试时**“把考生算错的 120 抄成标准答案，再自己给自己打 100 分”**！而下面第 20 行的 `test_real_discount_contract` 把正确数值直接写死（`== 0.0`、`== 15.0`），才是真正能抓 Bug 的有效测试。
3. **让 Copilot 改写假测试 → 自动跑出红灯抓出真 Bug → 再修复代码变绿**：
   ```text
   #file:tests/test_discount.py #file:src/calculate_discount.py
   请先解释第 12-17 行的 test_tautological_antipattern_inspect_in_lab04 为何在 calculate_flash_sale_price(100, 20) 错算出 120.0 时依然绿灯通过；
   然后严格按 TDD 两步修复：
   1. 先不要改 src/，把这条假测试改写为使用硬编码预期值的真测试（如 100 元直降 20% 必须精确等于 80.0，再补 0% 与 100% 边界用例），运行 pytest 亲眼确认它报红抓出这个真 Bug（120.0 != 80.0）；
   2. 确认红灯后，再修复 src/calculate_discount.py 中 calculate_flash_sale_price 的加减号错误，运行 mypy src tests && pytest 全部变绿。
   ```
4. **直观验收**：回到 `http://127.0.0.1:8004` 点右上角 **“🔄 重新加载代码并复检”**，**面板 1** 瞬间由红转绿，100 元直降 20% 实付 **`80` 元**！

### 第二步：AI 驱动 TDD 实战 — 从零新增 VIP 叠加折扣（先红灯 → 后绿灯）
> **什么是 AI TDD（测试驱动开发）？为什么不是写完代码人去手动测？**
> - **核心动作**：**先写“考卷 + 人工算好的死答案（硬编码预期值）”，由 Copilot Agent 自动跑测试确认考卷能把旧代码考挂（红灯），再去改业务代码并自动跑测试直到全部考过（绿灯）。**
> - **为什么在 AI 时代特别关键**：如果不先锁死预期值，AI 容易照着自己写错的逻辑反推答案写出假测试；在 Agent 模式下，Copilot 写完代码后会自动调用终端工具跑 `pytest` 自测自修，这就是“先立标尺、再让 AI 闭环达标”的真正 TDD 威力。
> - **本次业务需求**：给 `src/calculate_discount.py` 里的 `calculate_discount(amount, percent, max_cap, min_order)` 增加第 5 个可选参数 `vip_bonus_percent`（默认 `0`）。例如：订单 `200` 元、基础折扣 `10%` + VIP 额外 `5%` = `15%` → 应减免 **`30.0` 元**（但总减免不能超过封顶 `max_cap` 且不能超过订单金额 `amount`）。

1. 将以下提示词发给 Copilot Chat（Agent 模式），观察它严格分两步执行（**先只改测试 → 自动跑出红灯 → 再改业务代码 → 自动跑成绿灯**）：
   ```text
   我想给 #file:src/calculate_discount.py 中的 calculate_discount 增加第 5 个可选参数 vip_bonus_percent（默认 0，额外叠加折扣但总折扣不超过 max_cap 且不超过 amount）。
   请严格按 TDD 两步执行：
   1. 先不要修改 src/，只在 #file:tests/test_discount.py 中新增 4 条使用硬编码预期值（如 200 元 10%+5% 应精确等于 30.0）的失败测试（覆盖正常叠加、触达封顶 max_cap、未达起用门槛 min_order、以及非法 VIP 比例报错），并运行 pytest 确认出现红灯失败；
   2. 确认红灯后，再修改 #file:src/calculate_discount.py 实现该参数，运行 mypy src tests && pytest 让全部测试变绿。
   ```
2. **直观验收**：回到浏览器 `http://127.0.0.1:8004`，直接再点一次 **面板 2** 的 **“▶ 计算 VIP 折扣”**（或点右上角刷新），即可看到减免 **`¥30.00`**、实付 **`¥170.00`** 且顶部状态卡变绿！

---

## Task 2：OWASP 安全审计与安全 TDD 修复（先红灯证实漏洞 → 后绿灯加固）

> **这两个漏洞为什么是企业头号红线？**
> - **漏洞 1 · SQL 注入拖库**（`src/user_search_sql_demo.py`）：`search_users_vulnerable` 用字符串拼接 SQL（`WHERE username = '{username}'`），黑客输入 `' OR '1'='1' --` 会把查询条件改写成“永远为真”，直接把包括 `superadmin` 在内的整张用户表全部泄露。
> - **漏洞 2 · `eval()` 代码注入**（`src/discount_eval_bug.py`）：`apply_discount_vulnerable` 用 Python 的 `eval(rule)` 计算折扣率，相当于把用户输入当代码在服务器上直接运行，黑客填 `5 + 5` 或 `len(__import__('os').environ)` 就能执行任意程序窃取密钥。

1. **第一步 · 让 Copilot 扮演安全工程师出具 OWASP 审计报告（只分析，先不改代码）**：
   ```text
   #file:src/user_search_sql_demo.py #file:src/discount_eval_bug.py
   请按 OWASP Top 10 列出 search_users_vulnerable 和 apply_discount_vulnerable 的漏洞类别、严重级别、攻击载荷、业务危害和最小修复方案（先只分析，暂不修改代码）。
   ```
2. **第二步 · 通用安全 TDD 修复（承接第一步审计结论，不写死修复细节）**：
   在**同一个对话**中接着发送以下通用提示词（不替 AI 写死 SQL 或 `eval` 细节，换任何漏洞类型都能原样复用），观察它沿用 Task 1 的 **红灯 → 绿灯** 纪律完成加固：
   ```text
   请基于你刚才的 OWASP 安全审计结论，采用安全 TDD（先红灯、后绿灯）的方式修复上述漏洞：
   1. 先不要修改 src/，先更新 #file:tests/test_security_attack_vectors.py，把针对漏洞函数的断言改为“必须拦截对应攻击载荷，同时保持正常业务查询/计算有效”，运行 pytest 确认出现红灯（证明当前漏洞仍可被攻破）；
   2. 确认红灯后，再按你审计给出的最小修复方案加固 src/ 中的漏洞函数，运行 mypy src tests && pytest 直到全部变绿。
   ```
3. **直观验收**：回到浏览器 `http://127.0.0.1:8004`，直接点击 **面板 3** 的红色 **“💣 一键发动 SQL 拖库攻击”** 与 **面板 4** 的红色 **“💣 注入代码读取服务器环境变量”**——两个靶场瞬间由红转绿，攻击载荷被当场拦截！

> **💡 工程化思考：真实团队难道每次都靠手动提示去查安全吗？**
> 当然不是！本步演练的是“发现漏洞后的通用安全 TDD 修复闭环”；在企业真实研发中，安全把关要靠**三层自动化**：① 编码前通过 `.github/copilot-instructions.md` 与 Hooks（Lab 02）自动拦截；② 提交/合入前交给 **Task 3 双端 Copilot Code Review** 自动审查；③ 云端 CI 流水线交给 **Task 4 CodeQL + Copilot Autofix** 自动扫描并生成补丁！

---

## Task 3：体验双端 Copilot Code Review（VS Code 本地 + GitHub 云端 PR）

> **什么是 Code Review？Copilot Code Review 怎么工作、环境在哪里？**
> - **什么是 Code Review（代码审查）**：在真实研发团队中，程序员改完代码后不能直接上线，必须先提交一个 **PR（Pull Request，合并请求）**，请资深同事逐行检查有没有逻辑 Bug、边界遗漏或安全隐患，审查通过才能合并进主分支。
> - **什么是 Copilot Code Review**：让 GitHub Copilot 担任 **24 小时在线的 AI 审稿人**，在“提交前（本地）”和“合并前（云端）”两道关卡自动审查改动并直接给出可一键采纳的修改建议。
> - **环境在哪里 & 怎么配置**：
>   - **本地审查（A 步）**：运行在 **VS Code 编辑器内**，**零额外配置**——只要已安装并登录 GitHub Copilot 扩展即可直接使用；
>   - **云端 PR 审查（B 步）**：运行在 **GitHub.com 网页端（你自己的 Fork 仓库）**，**同样零配置文件**——拥有付费 Copilot 计划时，在 PR 中指定 `@copilot` 为 Reviewer 即可触发（若团队希望每次提 PR 自动审查，只需仓库管理员在 GitHub 网页 `Settings → Rules → Rulesets` 中勾选 *Automatically request Copilot code review*，无需写脚本）。

### A. VS Code 本地即时 Code Review（提交前本地把关；VS Code 专属 UI，使用 GHCP App 可直接做下方 B 步）
1. **故意留一处小缺陷（便于亲眼看到 AI 揪出错）**：打开 `labs/lab04-testing-security-and-review/src/discount_eval_bug.py`，在刚修复好的 `apply_discount_vulnerable` 中**暂时删掉对负数金额或负数折扣的校验**（例如删掉 `amount < 0` 判断），按 `Ctrl+S` 保存。
2. **触发本地 Copilot Code Review（两种入口任选其一）**：
   - **入口 1（按文件审查未提交变更，推荐）**：点击 VS Code 最左侧活动栏的 **Source Control（源代码管理，分叉图标）** → 在 **Changes** 列表中右键刚修改的文件（如 `discount_eval_bug.py`）→ 点击 **`Review Changes`**；
   - **入口 2（局部选中代码审查）**：在编辑器里选中刚修改的函数 → 右键菜单直接点击 **`Review`**。
3. **查看并处理审查意见**：
   - 等待几秒后，代码行旁会弹出 **Code Review** 行内评论卡片，同时编辑器底部的 **Comments** 面板会汇总全部问题（点击任意一条即可跳转到对应代码行），精准指出缺少 `amount < 0` 校验等隐患。
   - **关于 `Apply and Go to Next` 按钮呈灰色的说明**：只有当某条评审意见包含**唯一明确的代码补丁（diff 建议）**时，`Apply and Go to Next` 才会亮起可一键采纳；如果卡片下方提示 **`No change found to suggest.`**（通常是给出了两种不同改法供人决策的建议性意见），`Apply` 会刻意置灰以防 AI 替你拍板——此时可点卡片右上角 **`↓`** 或 **`Discard and Go to Next`** 切换查看下一条评论，或按 `Ctrl + I` / 手动补回校验（此操作仅影响本地文件，不会自动 `git commit`）。

### B. GitHub.com 云端 PR 自动 Code Review（团队合并前云端把关）
> **前提**：请确认你已将本仓库 **Fork 到自己的 GitHub 账号**、本地是从自己的 Fork 克隆的，且已运行过 `gh auth login`（直接克隆原仓库无权推送分支）。另请运行 `gh --version` 确认本机 `gh` 为 **2026-03 之后的新版本**（如执行 `--reviewer @copilot` 报 `'@copilot' not found`，说明 `gh` 偏旧，请先按根目录 README 升级 `gh`）。

1. **在终端新建临时实验分支、提交 Lab 04 改动并推送到你的 Fork，再创建 PR 指定 `@copilot` 评审**（根目录或 Lab 04 子目录均可直接执行；可保留上面故意漏掉的一处小校验，方便看 Copilot 在网页里抓 Bug）：
   ```bash
   # 新建临时分支并只暂存 Lab 04 改动（:/ 表示从仓库根目录定位，任意子目录均可执行，绝不直接改 main）
   git checkout -b lab04-security-review-demo
   git add :/labs/lab04-testing-security-and-review/src :/labs/lab04-testing-security-and-review/tests
   git commit -m "demo(lab04): security fixes for Copilot Code Review"
   git push -u origin lab04-security-review-demo

   # 创建 Pull Request 并指定 @copilot 自动评审（自动使用仓库的 .github/pull_request_template.md 模板）
   gh pr create --title "Lab 04 security fix" --body "Demo PR for Lab 04 Copilot Code Review" --reviewer @copilot
   ```
2. **在 GitHub 网页查看 AI 审查报告**：打开终端输出的 PR 链接，等待约 20–40 秒，观察 **Copilot** 自动发表 Review 总结，并在 **Files changed** 对应代码行下给出按 High / Medium / Low 分级的批注和 **Commit suggestion / Fix with Copilot** 按钮，可一键采纳修复！
3. **切回本地 `main` 分支**（演练完即可回到主分支，不需要合并这个演示 PR；文末 `uv run ghcp-lab reset lab04 --cloud` 可一键关闭该 PR 并删除远端临时分支）：
   ```bash
   git checkout main
   ```

> **💡 进阶扩展：如何全自动触发？**
> - **自动触发 Copilot Code Review（零代码推荐）**：在仓库 `Settings → Rules → Rulesets` 勾选 *Automatically request Copilot code review*（可选勾 *Review new pushes*），以后开 PR 无需再手动写 `--reviewer @copilot`；
> - **Push 后自动建 Draft PR 示例模板**：仓库已预置 `.github/workflows/auto-draft-pr.yml.example`（故意使用 `.yml.example` 后缀默认不执行，内含 PAT 与最佳实践说明，需要时可查阅或改名为 `.yml` 启用）。

---

## Task 4：CodeQL + Copilot Autofix（云端静态安全扫描与一键补丁）

> **CodeQL 和 Copilot Autofix 是什么？环境在哪里？怎么配置出来的？**
> - **什么是 CodeQL**：GitHub 原生企业级**静态应用安全测试（SAST）扫描引擎**。不同于简单的关键字查找，它会把整个仓库代码解析成“数据流图”，专门追踪“外部输入（HTTP 查询参数）有没有一路流进 SQL 查询或 `eval()` 等高危危险函数”，精准报出 OWASP 漏洞。
> - **什么是 Copilot Autofix**：CodeQL 扫出安全告警后，Copilot 直接在 PR 和告警页生成**带漏洞原理解释的修复代码补丁**，工程师审查确认后可一键采纳修复，把平均漏洞修复时间（MTTR）从数天压到几分钟。
> - **运行环境在哪里**：扫描完全跑在 **GitHub Actions 托管的 `ubuntu-latest` 运行器**上，**本机无需安装任何 CodeQL 软件**！
> - **怎么配置出来的（专属隔离触发）**：本仓库已预置 **`.github/workflows/codeql.yml`**（使用 `codeql-action@v4`），并刻意加上了路径过滤 `paths: ['labs/lab04-testing-security-and-review/src/api_demo.py']`：
>   1. **绝不干扰其他实验**：你修改 Lab 01/02/03/05、SDD、文档或 Lab 04 Task 1–3 时，**不会**白跑 CodeQL；
>   2. **只在 Lab 04 Task 4 触发**：仅当你按下方步骤取消 `src/api_demo.py` 中的 Task 4 演练路由注释并 `git push` 到 `lab04-codeql-*` 分支（或提 PR）时，才会自动触发扫描；
>   3. **`main` 始终保持 0 告警基线**：默认状态下 `src/api_demo.py` 只挂载安全路由，他人 Fork 后看到的是干净的 0 告警状态，演示完一条 `reset` 命令即可完全复原。
> - **权限与费用说明**：对 **Public（公开）仓库**，GitHub 免费开放 CodeQL 与 Copilot Autofix；**Private（私有）仓库**需要开启 GitHub Code Security / Advanced Security。另外 GitHub 仅向拥有仓库写权限的成员展示安全告警，因此**必须在自己有写权限的仓库（如自己的 Fork）中操作**。

### 操作步骤（本地取消注释 + push 自动触发，网页直观体验 Autofix，约 3 分钟）
1. **确认仓库 Actions 已启用**（首次 Fork 时需要）：打开你的 GitHub 仓库 → **Actions** 页签，如提示工作流默认暂停，点击绿色按钮 **“I understand my workflows, go ahead and enable them”**。
2. **打开 `src/api_demo.py` 中的 Task 4 演练开关**：
   - 打开 `labs/lab04-testing-security-and-review/src/api_demo.py`，**取消文件末尾 `legacy_search_users_endpoint` 与 `legacy_preview_discount_endpoint` 两条离线教学路由的注释**并保存。
3. **切出临时分支、仅提交 `src/api_demo.py` 并 `git push` 自动触发 CodeQL**（直接整段复制执行）：
   ```bash
   git checkout -b lab04-codeql-autofix-demo
   git add :/labs/lab04-testing-security-and-review/src/api_demo.py
   git commit -m "demo(lab04): trigger CodeQL and Copilot Autofix"
   git push -u origin lab04-codeql-autofix-demo
   ```
   > **✨ 为什么一 `push` 就能触发，且只针对 Lab 04 Task 4？** 因为 `codeql.yml` 监听 `push` 到 `lab04-codeql-*` 分支且路径精准锁定在 `labs/lab04-testing-security-and-review/src/api_demo.py`。
   > **👀 在哪看本次 push 扫出的 2 条告警？（注意不要只在 Actions 日志里找）**
   > - 打开仓库 **Actions** 页签看到 `CodeQL Security Scan` 变绿 ✅ 仅表示“扫描与报告上传成功”，具体告警不会打印在 Actions 日志里；
   > - 点击顶部 **Security and quality**（或 **Security**）→ 左侧菜单点 **Code scanning**（不要停在默认的 Overview 页）；
   > - 点击告警列表正上方的**搜索框**，把默认的 `is:open branch:main`（`main` 基线是干净的 0 条）改成 **`is:open branch:lab04-codeql-autofix-demo`** 后按回车，就能立刻看到 **SQL 注入（High）** 与 **`eval()` 代码注入（Critical）** 两条告警，点进任意一条再展开 **Show paths** 即可看到完整数据流。
4. **在 GitHub 网页新建 PR，体验 Copilot Autofix 自动生成修复补丁**：
   - GitHub 平台的 Copilot Autofix 仅对 **PR 新引入告警** 或 **默认分支 `main`** 生成修复补丁；建一个临时 PR 既能体验 Autofix，又不会污染干净的 `main`。
   - 打开仓库主页，点击顶部黄色提示条的 **Compare & pull request** → 标题填写 **`Lab 04 CodeQL Autofix demo`** → 点击 **Create pull request**；
   - 等待约 1 分钟待 `CodeQL / Analyze Python` 扫描完成，直接留在 PR 的 **Conversation** 页签即可看到 `github-advanced-security [Bot]` 自动发出的告警与补丁卡片（在 **Checks → CodeQL** 页签可查看纯告警汇总与严重级别）：
     - 标出 Python **SQL 注入（High）** 与 **`eval()` 代码注入（Critical）** 两条高危告警，点击 **Show paths** 可直观看到 HTTP 查询参数一路流向 `conn.execute(sql)` 与 `eval(rule)` 的完整数据流路径；
     - 告警卡片内自动附带 **Copilot Autofix 生成的红删绿增补丁（`Suggested changeset`）**，卡片左下角带有 **`Copilot uses AI. Check for mistakes.`** 标识；
     - 人工核对绿色修改无误后，直接点击绿色按钮 **`Commit suggestion`**（或用 **`Add suggestion to batch`** 合并提交），GitHub 会向临时分支提交修复并自动重跑 CodeQL 验证告警消除。
   - **安全责任红线**：Autofix 提供的是高质量修复建议，但工程师必须结合业务上下文与测试完成人工审查，对最终合入的代码负全责，切勿盲目点接受。
5. **切回 `main` 并一键还原本地与云端现场**（无需合并该演示 PR）：
   ```bash
   git checkout main
   uv run ghcp-lab reset lab04 --cloud   # 自动恢复 src/api_demo.py 初始注释态 + 关闭演示 PR + 删除远端 lab04-codeql-autofix-demo 分支
   ```

---

## 完成后关闭体验台与清理现场

```bash
uv run ghcp-lab stop-preview lab04   # 关闭 Lab 04 OWASP 攻防靶场 Web 服务（:8004）
uv run ghcp-lab reset lab04          # 可选：仅将本地 src/ 与 tests/ 还原到初始状态
uv run ghcp-lab reset lab04 --cloud  # 可选：同时关闭云端 Lab 04 演示 PR 并删临时分支（可加 --dry-run 预览）
```
