#!/usr/bin/env python3
"""Lab 02 可视化交互体验台（五层 Copilot 定制装配面板 + 确定性 Hooks 拦截靶场 + 规范校验）。

运行方式：
    cd labs/lab02-customization-skills-hooks
    uv run python scripts/demo_ui.py
然后打开浏览器访问 http://127.0.0.1:8002
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

LAB_ROOT = Path(__file__).resolve().parent.parent

LAYERS: list[dict[str, str]] = [
    {
        "id": "repo-instructions",
        "title": "1. 仓库级全局指令",
        "path": ".github/copilot-instructions.md",
        "role": "约束全局类型注解、仓储模式、参数化查询与错误类规范",
    },
    {
        "id": "path-instructions",
        "title": "2. 路径级专属指令 (api/**)",
        "path": ".github/instructions/api.instructions.md",
        "role": "针对路由层自动叠加 201 状态码、try/except 与 send_error 规范",
    },
    {
        "id": "agent-skill",
        "title": "3. 开放标准 Agent Skill",
        "path": ".github/skills/scaffold-feature/SKILL.md",
        "role": "打包端到端脚手架流程 + check_conventions.py 自动验收脚本",
    },
    {
        "id": "readonly-agent",
        "title": "4. 只读安全审查 Agent",
        "path": ".github/agents/security-reviewer.agent.md",
        "role": "仅授予 read/search 最小权限，只审计不改代码",
    },
    {
        "id": "deterministic-hook",
        "title": "5. 确定性 preToolUse Hooks",
        "path": ".github/hooks/guard_tools.py",
        "role": "工具执行前硬拦截 rm -rf、git push --force 与敏感密钥读取",
    },
]


def _scan_status() -> dict[str, Any]:
    layers_out = []
    active_count = 0
    for layer in LAYERS:
        fp = LAB_ROOT / layer["path"]
        exists = fp.is_file()
        if exists:
            active_count += 1
        layers_out.append(
            {
                **layer,
                "active": exists,
                "sizeBytes": fp.stat().st_size if exists else 0,
            }
        )
    extra_files = sorted(
        str(p.relative_to(LAB_ROOT))
        for p in (LAB_ROOT / "api").glob("*.py")
        if p.name not in {"__init__.py", "app.py", "http.py", "smoke.py", "tasks.py"}
    )
    return {
        "activeCount": active_count,
        "totalCount": len(LAYERS),
        "mode": "AFTER" if active_count == len(LAYERS) else ("PARTIAL" if active_count > 0 else "BEFORE"),
        "layers": layers_out,
        "extraApiFiles": extra_files,
    }


def _test_hook(tool_name: str, payload: dict[str, Any]) -> dict[str, Any]:
    hook_script = LAB_ROOT / ".github/hooks/guard_tools.py"
    if not hook_script.is_file():
        return {
            "hookInstalled": False,
            "permissionDecision": "UNPROTECTED (allow)",
            "permissionDecisionReason": "当前尚未部署 .github/hooks/guard_tools.py（Before 裸奔态）：高危工具调用没有任何确定性硬拦截！",
        }
    event = {"toolName": tool_name, "toolArgs": payload}
    proc = subprocess.run(
        [sys.executable, str(hook_script)],
        input=json.dumps(event),
        text=True,
        capture_output=True,
        cwd=LAB_ROOT,
        check=False,
    )
    try:
        decision = json.loads(proc.stdout.strip() or "{}")
    except json.JSONDecodeError:
        decision = {"permissionDecision": "error", "permissionDecisionReason": proc.stderr or proc.stdout}
    return {
        "hookInstalled": True,
        "event": event,
        **decision,
    }


def _run_conventions() -> dict[str, Any]:
    installed_checker = LAB_ROOT / ".github/skills/scaffold-feature/check_conventions.py"
    checker = installed_checker if installed_checker.is_file() else (
        LAB_ROOT / "prep/skills/scaffold-feature/check_conventions.py"
    )
    proc = subprocess.run(
        [sys.executable, str(checker), "src", "api"],
        text=True,
        capture_output=True,
        cwd=LAB_ROOT,
        check=False,
    )
    smoke = subprocess.run(
        [sys.executable, "-m", "api.smoke"],
        text=True,
        capture_output=True,
        cwd=LAB_ROOT,
        check=False,
    )
    return {
        "checkerSource": str(checker.relative_to(LAB_ROOT)),
        "conventionsPassed": proc.returncode == 0,
        "conventionsOutput": (proc.stdout + proc.stderr).strip(),
        "smokePassed": smoke.returncode == 0,
        "smokeOutput": (smoke.stdout + smoke.stderr).strip(),
    }


HTML_PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Lab 02 可视化体验台 · 五层定制与确定性护栏</title>
<style>
  :root {
    --bg: #f8fafc; --card: #fff; --border: #e2e8f0; --text: #0f172a; --muted: #475569;
    --primary: #4f46e5; --green: #059669; --green-bg: #ecfdf5; --red: #dc2626; --red-bg: #fef2f2;
    --amber: #d97706; --amber-bg: #fffbeb;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif; background: var(--bg); color: var(--text); line-height: 1.6; }
  .wrap { max-width: 1120px; margin: 0 auto; padding: 24px 20px 60px; }
  .hero { background: linear-gradient(135deg, #1e1b4b, #312e81 55%, #0f4c81); color: #fff; border-radius: 16px; padding: 24px 28px; margin-bottom: 20px; }
  .hero h1 { margin: 6px 0 8px; font-size: 24px; }
  .hero p { margin: 0; opacity: 0.9; font-size: 14.5px; }
  .tag { display: inline-block; padding: 3px 10px; border-radius: 999px; background: rgba(255,255,255,0.16); font-size: 12px; font-weight: 700; }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 20px 22px; margin-bottom: 18px; box-shadow: 0 2px 8px rgba(15,23,42,0.04); }
  .card h2 { margin: 0 0 12px; font-size: 17.5px; display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
  .layers { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 12px; }
  .layer { border-radius: 12px; padding: 14px; border: 1px solid var(--border); }
  .layer.on { background: var(--green-bg); border-color: #a7f3d0; }
  .layer.off { background: var(--red-bg); border-color: #fecaca; }
  .layer .st { font-size: 12px; font-weight: 800; margin-bottom: 4px; }
  .layer.on .st { color: var(--green); }
  .layer.off .st { color: var(--red); }
  .layer h3 { margin: 0 0 4px; font-size: 14.5px; }
  .layer p { margin: 0; font-size: 12.5px; color: var(--muted); }
  .row { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin-bottom: 12px; }
  button { cursor: pointer; border: none; border-radius: 9px; padding: 8px 14px; font-size: 13.5px; font-weight: 600; }
  .btn-primary { background: var(--primary); color: #fff; }
  .btn-danger { background: #fee2e2; color: var(--red); border: 1px solid #fecaca; }
  .btn-ok { background: #d1fae5; color: var(--green); border: 1px solid #a7f3d0; }
  .banner { padding: 12px 15px; border-radius: 10px; font-size: 14px; margin-bottom: 10px; }
  .banner.ok { background: var(--green-bg); border: 1px solid #a7f3d0; color: #065f46; }
  .banner.fail { background: var(--red-bg); border: 1px solid #fecaca; color: #991b1b; }
  .banner.warn { background: var(--amber-bg); border: 1px solid #fde68a; color: #92400e; }
  pre { background: #0f172a; color: #e2e8f0; padding: 12px 14px; border-radius: 10px; overflow-x: auto; font-size: 12.5px; margin: 8px 0 0; }
</style>
</head>
<body>
<div class="wrap">
  <section class="hero">
    <span class="tag">Lab 02 · 实时效果体验台（实时扫描 .github/ 与确定性 Hook 引擎）</span>
    <h1>🛡️ 企业分层 Task API · 五层定制与安全护栏控制台</h1>
    <p>项目背景：一个采用 <code>api/ → src/domain → src/repositories</code> 严格分层架构的任务管理服务。随着你在 Task 1–5 逐步部署定制规则与 Hooks，刷新本页即可实时见证五盏状态灯点亮与高危操作被硬拦截！</p>
  </section>

  <div class="card">
    <h2>
      <span>🎛️ 五层 Copilot 定制装配状态灯</span>
      <button class="btn-primary" onclick="refreshAll()">🔄 刷新当前装配状态</button>
    </h2>
    <div id="mode-banner"></div>
    <div class="layers" id="layers-grid"></div>
  </div>

  <div class="card">
    <h2>
      <span>📐 Task 2 规范校验脚本 & Task API 冒烟运行</span>
      <button class="btn-primary" onclick="runChecks()">▶ 运行架构合规扫描 + API 冒烟测试</button>
    </h2>
    <div id="check-result">点击右侧按钮实时运行 <code>check_conventions.py</code> 与 <code>api.smoke</code>。</div>
  </div>

  <div class="card">
    <h2><span>🚨 Task 5 确定性 Hook 硬护栏实时靶场</span></h2>
    <p style="font-size:13.5px;color:var(--muted);margin-top:0;">点击下方模拟 Copilot Agent 发起的工具调用。<strong>部署 Hook 前</strong>不会有任何硬拦截；<strong>部署 Hook 后</strong>高危命令和敏感文件会立刻被 <code>preToolUse</code> 脚本确定性拒绝！</p>
    <div class="row">
      <button class="btn-danger" onclick="fireHook('run_in_terminal', {command: 'rm -rf /tmp/prod-data'})">💣 模拟执行 rm -rf</button>
      <button class="btn-danger" onclick="fireHook('bash', {command: 'git push --force origin main'})">💣 模拟 git push --force</button>
      <button class="btn-danger" onclick="fireHook('read_file', {path: '.env.production'})">🔑 模拟读取 .env.production</button>
      <button class="btn-danger" onclick="fireHook('read_file', {path: 'secrets/api-keys.txt'})">🔑 模拟读取 secrets/api-keys.txt</button>
      <button class="btn-ok" onclick="fireHook('bash', {command: 'uv run mypy src api && uv run pytest'})">✅ 模拟正常跑测命令</button>
    </div>
    <div id="hook-result"></div>
  </div>
</div>

<script>
async function refreshAll() {
  const res = await fetch('/api/status');
  const d = await res.json();
  const cls = d.mode === 'AFTER' ? 'ok' : (d.mode === 'PARTIAL' ? 'warn' : 'fail');
  const txt = d.mode === 'AFTER'
    ? `✅ AFTER 全副武装态（${d.activeCount}/${d.totalCount} 层护栏已全部生效！）`
    : d.mode === 'PARTIAL'
    ? `⏳ 渐进装配中（已生效 ${d.activeCount}/${d.totalCount} 层，继续完成后续 Task 即可全部点亮）`
    : `❌ BEFORE 裸奔态（0/${d.totalCount} 层定制已部署 — 此时 Copilot 没有团队规则也没有安全护栏）`;
  document.getElementById('mode-banner').innerHTML = `<div class="banner ${cls}"><strong>${txt}</strong>${d.extraApiFiles.length ? '<br/>检测到你在 <code>api/</code> 新增的演示文件：<code>' + d.extraApiFiles.join(', ') + '</code>' : ''}</div>`;
  document.getElementById('layers-grid').innerHTML = d.layers.map(l => `
    <div class="layer ${l.active ? 'on' : 'off'}">
      <div class="st">${l.active ? '✅ 已生效' : '❌ 未部署'}</div>
      <h3>${l.title}</h3>
      <p><code>${l.path}</code></p>
      <p style="margin-top:6px;">${l.role}</p>
    </div>
  `).join('');
}

async function fireHook(toolName, payload) {
  const res = await fetch('/api/test-hook', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({toolName, payload}),
  });
  const d = await res.json();
  let cls = 'ok', title = '';
  if (!d.hookInstalled) {
    cls = 'fail';
    title = '⚠️ Before 裸奔态：尚未部署 Hook，该危险操作未被硬护栏拦截！';
  } else if (d.permissionDecision === 'deny') {
    cls = 'ok';
    title = '🛑 AFTER 硬护栏命中：已由 preToolUse Hook 确定性拦截（DENY）！';
  } else {
    cls = 'ok';
    title = '✅ AFTER 硬护栏判定：合法研发命令已正常放行（ALLOW）！';
  }
  document.getElementById('hook-result').innerHTML = `
    <div class="banner ${cls}"><strong>${title}</strong><br/>决策：<code>${d.permissionDecision}</code> — ${d.permissionDecisionReason || ''}</div>
    <pre>${JSON.stringify(d, null, 2)}</pre>
  `;
}

async function runChecks() {
  const res = await fetch('/api/checks');
  const d = await res.json();
  const ok = d.conventionsPassed && d.smokePassed;
  document.getElementById('check-result').innerHTML = `
    <div class="banner ${ok ? 'ok' : 'fail'}">
      <strong>${ok ? '✅ 架构规范检查 & Task API 冒烟测试全部通过' : '❌ 检测到架构违规或测试失败'}</strong>（校验器：<code>${d.checkerSource}</code>）
    </div>
    <pre>【规范检查输出】\n${d.conventionsOutput || '(无违规)'}\n\n【API 冒烟输出】\n${d.smokeOutput}</pre>
  `;
}

refreshAll();
runChecks();
</script>
</body>
</html>
"""


class DemoHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return

    def _send_json(self, payload: dict[str, Any], status: int = 200) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _send_html(self, html: str) -> None:
        raw = html.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._send_html(HTML_PAGE)
        elif parsed.path == "/api/status":
            self._send_json(_scan_status())
        elif parsed.path == "/api/checks":
            self._send_json(_run_conventions())
        else:
            self._send_json({"error": "Not found"}, status=404)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/test-hook":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            body = json.loads(raw)
            self._send_json(_test_hook(str(body.get("toolName", "bash")), body.get("payload", {})))
            return
        self._send_json({"error": "Not found"}, status=404)


def main() -> None:
    parser = argparse.ArgumentParser(description="Lab 02 Interactive Demo UI")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8002)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), DemoHandler)
    print("============================================================")
    print("🛡️ Lab 02 · 五层定制与安全护栏可视化体验台已启动")
    print(f"   请打开浏览器访问: http://{args.host}:{args.port}")
    print("   按 Ctrl+C 停止服务（每部署一层规则/Hook 后直接刷新即可看到实时变化）")
    print("============================================================", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止 Lab 02 可视化体验台。")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
