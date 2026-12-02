#!/usr/bin/env python3
"""Lab 03 可视化交互体验台（企业运维 MCP Server：硬件库存、发布封网、采购草稿与第 4 工具实时检测）。

运行方式：
    cd labs/lab03-mcp-server-and-tools
    uv run python scripts/demo_ui.py
然后打开浏览器访问 http://127.0.0.1:8003
"""

from __future__ import annotations

import argparse
import importlib
import json
import re
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

LAB_ROOT = Path(__file__).resolve().parent.parent
if str(LAB_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB_ROOT))

_RELOAD_LOCK = threading.Lock()


def _fresh_logic() -> Any:
    with _RELOAD_LOCK:
        for name in list(sys.modules):
            if name == "src" or name.startswith("src."):
                sys.modules.pop(name, None)
        importlib.invalidate_caches()
        return importlib.import_module("src.logic")


def _discover_registered_tools() -> list[str]:
    server_src = (LAB_ROOT / "src/server.py").read_text(encoding="utf-8")
    return re.findall(r'@mcp\.tool\([^)]*name="([^"]+)"', server_src, re.S)


def _inspect_tools() -> dict[str, Any]:
    tools = _discover_registered_tools()
    logic = _fresh_logic()
    has_4th = "estimate_restock_budget" in tools or hasattr(logic, "estimate_restock_budget")
    budget_preview: Any = None
    if hasattr(logic, "estimate_restock_budget"):
        try:
            budget_preview = logic.estimate_restock_budget()
        except Exception as exc:
            budget_preview = {"error": str(exc)}
    return {
        "tools": tools,
        "toolCount": len(tools),
        "hasFourthTool": has_4th,
        "budgetPreview": budget_preview,
    }


HTML_PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Lab 03 可视化体验台 · 企业运维 MCP 工具工作台</title>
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
  .tool-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }
  .tool-card { border-radius: 12px; padding: 14px; border: 1px solid var(--border); background: var(--green-bg); border-color: #a7f3d0; }
  .tool-card.pending { background: var(--amber-bg); border-style: dashed; border-color: #fcd34d; }
  .row { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin-bottom: 10px; }
  button { cursor: pointer; border: none; border-radius: 9px; padding: 8px 14px; font-size: 13.5px; font-weight: 600; }
  .btn-primary { background: var(--primary); color: #fff; }
  .btn-secondary { background: #e2e8f0; color: var(--text); }
  input, select { padding: 7px 10px; border-radius: 8px; border: 1px solid #cbd5e1; font-size: 13.5px; }
  table { width: 100%; border-collapse: collapse; font-size: 13.5px; margin-top: 8px; }
  th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); }
  th { background: #f1f5f9; }
  .low { background: #fef2f2; color: var(--red); font-weight: 700; }
  .banner { padding: 12px 15px; border-radius: 10px; font-size: 14px; margin-bottom: 10px; }
  .banner.ok { background: var(--green-bg); border: 1px solid #a7f3d0; color: #065f46; }
  .banner.fail { background: var(--red-bg); border: 1px solid #fecaca; color: #991b1b; }
  pre { background: #0f172a; color: #e2e8f0; padding: 12px 14px; border-radius: 10px; overflow-x: auto; font-size: 12.5px; margin: 8px 0 0; }
</style>
</head>
<body>
<div class="wrap">
  <section class="hero">
    <span class="tag">Lab 03 · 实时效果体验台（热加载 src/server.py 与 src/logic.py）</span>
    <h1>🔌 企业运维 MCP Server 交互工作台</h1>
    <p>项目背景：企业 IT 运维与发布辅助服务，把内部硬件库存台账、生产发布封网/审批策略、以及非破坏性补货采购草稿暴露给 Copilot Agent。完成 Task 2 扩展第 4 个预算估算工具后刷新即可点亮并直接试跑！</p>
  </section>

  <div class="card">
    <h2>
      <span>🧰 已注册 MCP 工具清单（Before 3 个 → After 4 个）</span>
      <button class="btn-primary" onclick="refreshAll()">🔄 重新扫描 MCP 工具</button>
    </h2>
    <div id="tools-grid" class="tool-grid"></div>
    <div id="budget-box" style="margin-top:12px;"></div>
  </div>

  <div class="card">
    <h2><span>📦 工具 1：硬件库存查询（query_inventory）</span></h2>
    <div class="row">
      <input id="inv-q" placeholder="搜索 SKU / 名称 / 仓库（留空查全部）" style="width:260px" />
      <label><input type="checkbox" id="inv-low" /> 仅显示低库存告警项</label>
      <button class="btn-primary" onclick="loadInventory()">🔍 查询库存</button>
    </div>
    <div id="inv-table"></div>
  </div>

  <div class="card">
    <h2><span>🚦 工具 2：生产发布合规评估（check_deploy_policy）</span></h2>
    <div class="row">
      <label>服务名：<input id="dep-svc" value="payments-api" style="width:140px" /></label>
      <label>环境：<select id="dep-env"><option value="production">production</option><option value="staging">staging</option><option value="dev">dev</option></select></label>
      <label>审批人数：<input id="dep-app" type="number" value="1" min="0" max="5" style="width:66px" /></label>
      <label>变更单：<input id="dep-chg" value="CHG-2026" style="width:110px" /></label>
      <label><input type="checkbox" id="dep-sec" checked /> 安全扫描通过</label>
      <button class="btn-primary" onclick="checkDeploy()">▶ 评估发布合规性</button>
    </div>
    <div id="dep-result"></div>
  </div>

  <div class="card">
    <h2><span>📝 工具 3：非破坏性补货采购草稿（create_reorder_draft）</span></h2>
    <div class="row">
      <label>SKU：<input id="ord-sku" value="SKU-GPU-A100" style="width:150px" /></label>
      <label>补货数量：<input id="ord-qty" type="number" value="10" min="1" style="width:76px" /></label>
      <label>申请人：<input id="ord-req" value="zhangsan@corp.example" style="width:200px" /></label>
      <button class="btn-primary" onclick="createDraft()">▶ 生成采购草稿</button>
    </div>
    <div id="ord-result"></div>
  </div>
</div>

<script>
async function refreshAll() {
  const res = await fetch('/api/tools');
  const d = await res.json();
  const cards = d.tools.map((name, i) => `
    <div class="tool-card">
      <div style="font-size:12px;font-weight:800;color:var(--green);">✅ 已注册工具 #${i + 1}</div>
      <div style="font-weight:700;margin-top:4px;"><code>${name}</code></div>
    </div>
  `);
  if (!d.hasFourthTool) {
    cards.push(`
      <div class="tool-card pending">
        <div style="font-size:12px;font-weight:800;color:var(--amber);">⏳ Before 态 · 待扩展第 4 个工具</div>
        <div style="font-weight:700;margin-top:4px;"><code>estimate_restock_budget</code></div>
        <div style="font-size:12.5px;color:var(--muted);margin-top:4px;">完成 Task 2 后点右上角刷新即可自动点亮并输出实时预算！</div>
      </div>
    `);
  }
  document.getElementById('tools-grid').innerHTML = cards.join('');
  document.getElementById('budget-box').innerHTML = d.hasFourthTool
    ? `<div class="banner ok"><strong>🎉 After 态已达成！检测到第 4 个工具 <code>estimate_restock_budget</code> 实时输出：</strong></div><pre>${JSON.stringify(d.budgetPreview, null, 2)}</pre>`
    : '';
}

async function loadInventory() {
  const q = encodeURIComponent(document.getElementById('inv-q').value.trim());
  const low = document.getElementById('inv-low').checked ? '1' : '0';
  const res = await fetch(`/api/inventory?q=${q}&low=${low}`);
  const d = await res.json();
  document.getElementById('inv-table').innerHTML = `
    <table>
      <thead><tr><th>SKU</th><th>设备名称</th><th>仓库</th><th>当前库存</th><th>补货阈值</th><th>状态</th></tr></thead>
      <tbody>
        ${d.items.map(it => `<tr class="${it.needsReorder ? 'low' : ''}">
          <td><code>${it.sku}</code></td><td>${it.name}</td><td>${it.warehouse}</td>
          <td><strong>${it.stock}</strong></td><td>${it.reorderThreshold}</td>
          <td>${it.needsReorder ? '🚨 需补货' : '✅ 充足'}</td>
        </tr>`).join('')}
      </tbody>
    </table>
  `;
}

async function checkDeploy() {
  const res = await fetch('/api/deploy', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      service: document.getElementById('dep-svc').value,
      environment: document.getElementById('dep-env').value,
      human_approvals: Number(document.getElementById('dep-app').value),
      change_ticket: document.getElementById('dep-chg').value,
      security_scan_passed: document.getElementById('dep-sec').checked,
    }),
  });
  const d = await res.json();
  document.getElementById('dep-result').innerHTML = `
    <div class="banner ${d.allowed ? 'ok' : 'fail'}">
      <strong>${d.allowed ? '✅ 允许发布' : '🛑 发布被策略拦截'}</strong>
      ${d.blockingReasons && d.blockingReasons.length ? '<br/>原因：' + d.blockingReasons.join('；') : ''}
    </div>
    <pre>${JSON.stringify(d, null, 2)}</pre>
  `;
}

async function createDraft() {
  const res = await fetch('/api/draft', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      sku: document.getElementById('ord-sku').value,
      quantity: Number(document.getElementById('ord-qty').value),
      requested_by: document.getElementById('ord-req').value,
    }),
  });
  const d = await res.json();
  document.getElementById('ord-result').innerHTML = `
    <div class="banner ok"><strong>📝 非破坏性安全设计演示</strong>：只生成 <code>${d.status || 'DRAFT'}</code> 草稿等待人工审批，绝不直接向供应商下真实订单！</div>
    <pre>${JSON.stringify(d, null, 2)}</pre>
  `;
}

refreshAll();
loadInventory();
</script>
</body>
</html>
"""


class DemoHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return

    def _send_json(self, payload: Any, status: int = 200) -> None:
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
        try:
            if parsed.path == "/":
                self._send_html(HTML_PAGE)
            elif parsed.path == "/api/tools":
                self._send_json(_inspect_tools())
            elif parsed.path == "/api/inventory":
                qs = parse_qs(parsed.query)
                q = qs.get("q", [""])[0] or None
                low = qs.get("low", ["0"])[0] == "1"
                logic = _fresh_logic()
                self._send_json(logic.query_inventory(query=q, only_low_stock=low))
            else:
                self._send_json({"error": "Not found"}, status=404)
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=500)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        try:
            logic = _fresh_logic()
            if parsed.path == "/api/deploy":
                self._send_json(
                    logic.check_deploy_policy(
                        service=str(body.get("service", "payments-api")),
                        environment=str(body.get("environment", "production")),
                        human_approvals=int(body.get("human_approvals", 0)),
                        change_ticket=body.get("change_ticket"),
                        security_scan_passed=bool(body.get("security_scan_passed", True)),
                    )
                )
            elif parsed.path == "/api/draft":
                self._send_json(
                    logic.create_reorder_draft(
                        sku=str(body.get("sku", "SKU-GPU-A100")),
                        quantity=int(body.get("quantity", 1)),
                        requested_by=str(body.get("requested_by", "user@corp.example")),
                    )
                )
            else:
                self._send_json({"error": "Not found"}, status=404)
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=400)


def main() -> None:
    parser = argparse.ArgumentParser(description="Lab 03 Interactive Demo UI")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8003)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), DemoHandler)
    print("============================================================")
    print("🔌 Lab 03 · 企业运维 MCP 工具可视化体验台已启动")
    print(f"   请打开浏览器访问: http://{args.host}:{args.port}")
    print("   按 Ctrl+C 停止服务（扩展第 4 个工具后直接点页面刷新即可看到效果）")
    print("============================================================", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止 Lab 03 可视化体验台。")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
