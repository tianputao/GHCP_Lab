# Lab 05 · 企业治理、AI Credits 成本优化与全链路 Capstone 实战

> **项目与业务背景**：本工程是一个**待上线的企业订单服务雏形（Orders Capstone API）**，目前只有 `GET /orders` 查询列表，尚缺 `POST /orders` 创建接口、折扣计算存在 `eval()` 漏洞、测试中混有假测试，同时仓库内还放有模拟密钥文件（`.env.example`、`secrets/api-keys.txt`）。你需要站在技术负责人/架构师视角，走完“企业治理与 AI Credits 省流 → 补齐接口 → 改写测试 → 根除漏洞 → 合规披露”的 8 步上线闭环。  
> **预计时长**：35–45 分钟（含 AI Credits 省流仪表盘与 Capstone 网页验收台）  
> **对应高级能力**：Content Exclusions 内容排除、Duplication Detection 与 IP Indemnity、Audit Logs / Seat API、Token-Based Billing（GitHub AI Credits）上下文省流优化，以及把所有能力串成一条线的 8 步企业 Capstone。

---

## 0. 验证基线 & 打开 AI Credits 与 Capstone 验收台

> **终端目录提示**：先进入本实验目录再执行下方命令；验收台会占用当前终端，后续新开终端运行审计脚本或测试前请先 `cd labs/lab05-enterprise-governance-and-capstone`（`uv run ghcp-lab ...` 任意目录可用）。

```bash
cd labs/lab05-enterprise-governance-and-capstone
uv run mypy src tests && uv run pytest
uv run python scripts/token_budget_audit.py
bash scripts/check-org-governance.sh --dry-run

# 启动 AI Credits 成本仪表盘与订单 Capstone 验收台（浏览器访问 http://127.0.0.1:8005）
uv run python scripts/demo_ui.py
# 实验结束后，关闭本实验 Web 服务（也可在启动终端按 Ctrl+C）：
uv run ghcp-lab stop-preview lab05
```

**Before → After 直观观察**：打开 `http://127.0.0.1:8005`，上方直观显示“全仓扫描 vs 精准 `#file` 引用”的 Token 省流柱状图；下方在 Task 5 前点“提交 `POST /orders`”会报红灯 **`405 Method Not Allowed`**，在 Task 7 前点“测 `eval("5 + 5")`”会触发红灯漏洞告警；完成 Task 5–7 后点 **“🔄 重新加载代码并验收”**，新订单返回 `201 Created`、恶意折扣被拦截，全绿达标！

---

## 8 项企业全链路演练（Task 1–8）

### Task 1 · 方案选型与治理模型（Business vs Enterprise）
- 确认企业核心治理诉求：组织级策略级联（Enterprise → Org → Repo）、Content Exclusions、Duplication Detection（**必须开启 Blocked 才能享有微软 IP Indemnity**）、Audit Logs 接入 SIEM、SAML SSO / SCIM 席位自动回收。

### Task 2 · Content Exclusions 内容排除
- 阅读 `.github/CONTENT-EXCLUSIONS.md` 并查看本实验预置的假密钥文件 `.env.example` 与 `secrets/api-keys.txt`。
- 若有 Business / Enterprise 测试组织，在 GitHub 设置中配置排除规则（最长需 30 分钟生效），随后验证排除行为，并结合 **Lab 02 的确定性 Hooks** 做到纵深防御。

### Task 3 · 审阅仓库级 Custom Instructions
- 打开 `labs/lab05-enterprise-governance-and-capstone/.github/copilot-instructions.md`（若在仓库根目录单窗口下操作，请勿与根目录的 `.github/copilot-instructions.md` 混淆），确认其字数控制在 Copilot Code Review 的 **4,000 字符有效窗口**以内（通过 `uv run python scripts/token_budget_audit.py` 自动校验）。

### Task 4 · Token-Based Billing（GitHub AI Credits）上下文优化实战
运行内置分析工具：
```bash
uv run python scripts/token_budget_audit.py
```
观察输出并实践四条省 Credits 黄金法则：
1. 用精准 `#file` 引用代替全仓库无边界扫描（避免每轮重复输入数万无用 Token）；
2. 保持 `.github/copilot-instructions.md` 精炼高密度，提升 Prompt Caching 命中率；
3. 默认采用 **Task-Aware Auto/Copilot Fusion** 路由，仅在高价值推理场景手动切重模型；
4. 先用局部单测/类型检查快速收敛，再跑全量构建与评审。

### Task 5 · Agent Mode 实现 `POST /orders` + 自动化测试
打开 `labs/lab05-enterprise-governance-and-capstone/src/routes/orders.py` 中的 `TODO` 块，切换到 Copilot **Plan → Agent Mode**：
```text
根据 #file:labs/lab05-enterprise-governance-and-capstone/src/routes/orders.py 中的 TODO 与 #file:labs/lab05-enterprise-governance-and-capstone/.github/copilot-instructions.md 规范，
先给出计划，再实现 POST /orders，并在 #file:labs/lab05-enterprise-governance-and-capstone/tests/test_orders_smoke.py 补充正常创建（201）与非法参数（400）测试，最后运行 uv run mypy src tests && uv run pytest。
```

### Task 6 · 修复同义反复假测试（Tautological Test）
打开 `tests/test_discount.py`，识别为何 `apply_discount(100, "10")` 和自己比较毫无价值，改写为硬编码预期值（如 `90.0`、边界 `0`、`100` 及非法输入报错）。

### Task 7 · 发现并修复 `eval()` 代码注入漏洞（OWASP A03）
打开 `src/lib/discount.py`，让 Copilot 审计并移除 `eval(rule)`，替换为严格数值解析与范围校验，运行 `uv run pytest` 验证。

### Task 8 · 审计 API 检查与 Responsible AI PR 披露
- （若有组织管理员权限）运行：
  ```bash
  bash scripts/check-org-governance.sh <YOUR-ORG-NAME>
  ```
- 提交 PR 时按仓库根目录 `.github/pull_request_template.md` 填写 **Responsible AI Disclosure**，声明 AI 协助范围与人类审查责任。

---

## 完成后关闭体验台与清理现场

```bash
uv run ghcp-lab stop-preview lab05   # 关闭 Lab 05 验收仪表盘 Web 服务（:8005）
uv run ghcp-lab reset lab05          # 可选：将 src/ 与 tests/ 还原到初始状态
```
