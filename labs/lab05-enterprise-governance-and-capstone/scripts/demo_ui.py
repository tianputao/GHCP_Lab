#!/usr/bin/env python3
"""Lab 05 可视化交互体验台（AI Credits 省流对比仪表盘 + 订单 Capstone POST /orders 与 eval() 安全双验收）。

运行方式：
    cd labs/lab05-enterprise-governance-and-capstone
    uv run python scripts/demo_ui.py
然后打开浏览器访问 http://127.0.0.1:8005
"""

from __future__ import annotations

import argparse
import importlib
import json
import math
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fastapi.testclient import TestClient

LAB_ROOT = Path(__file__).resolve().parent.parent
if str(LAB_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB_ROOT))

IGNORED_DIRS = {".venv", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".git", "dist"}
_RELOAD_LOCK = threading.Lock()


def _fresh_client() -> tuple[TestClient, Any]:
    with _RELOAD_LOCK:
        for name in list(sys.modules):
            if name == "src" or name.startswith("src."):
                sys.modules.pop(name, None)
        importlib.invalidate_caches()
        app_mod = importlib.import_module("src.app")
        disc_mod = importlib.import_module("src.lib.discount")
        return TestClient(app_mod.create_app()), disc_mod


def _audit_tokens() -> dict[str, Any]:
    all_files = [
        p
        for p in sorted(LAB_ROOT.rglob("*"))
        if p.is_file() and not any(part in IGNORED_DIRS for part in p.parts)
    ]
    naive_chars = sum(len(f.read_text(encoding="utf-8", errors="ignore")) for f in all_files)
    targeted_paths = [".github/copilot-instructions.md", "src/routes/orders.py", "src/lib/discount.py"]
    targeted_chars = sum(
        len((LAB_ROOT / rel).read_text(encoding="utf-8"))
        for rel in targeted_paths
        if (LAB_ROOT / rel).is_file()
    )
    inst_path = LAB_ROOT / ".github/copilot-instructions.md"
    inst_chars = len(inst_path.read_text(encoding="utf-8")) if inst_path.is_file() else 0
    naive_tokens = math.ceil(naive_chars / 4)
    targeted_tokens = math.ceil(targeted_chars / 4)
    reduction_pct = round((1 - targeted_tokens / naive_tokens) * 100) if naive_tokens > 0 else 0
    return {
        "filesScanned": len(all_files),
        "instructionChars": inst_chars,
        "instructionWithin4k": inst_chars <= 4000,
        "naiveTokens": naive_tokens,
        "targetedTokens": targeted_tokens,
        "reductionPct": reduction_pct,
        "tenTurnSaved": (naive_tokens - targeted_tokens) * 10,
    }


def _inspect_capstone() -> dict[str, Any]:
    client, disc_mod = _fresh_client()
    list_res = client.get("/orders")
    orders = list_res.json() if list_res.status_code == 200 else []

    post_probe = client.post("/orders", json={"customer": "Grace Hopper", "amount": 120.0, "discountRule": "10"})
    bad_probe = client.post("/orders", json={"customer": "", "amount": -5})
    post_ready = post_probe.status_code == 201 and bad_probe.status_code == 400

    try:
        disc_mod.apply_discount(100.0, "5 + 5")
        eval_fixed = False
    except Exception:
        eval_fixed = True

    return {
        "tokens": _audit_tokens(),
        "orders": orders,
        "postReady": post_ready,
        "postStatus": post_probe.status_code,
        "badPostStatus": bad_probe.status_code,
        "evalFixed": eval_fixed,
    }


HTML_PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Lab 05 可视化体验台 · AI Credits 成本仪表盘 & 订单 Capstone</title>
<style>
  :root {
    --bg: #f8fafc; --card: #fff; --border: #e2e8f0; --text: #0f172a; --muted: #475569;
    --primary: #4f46e5; --green: #059669; --green-bg: #ecfdf5; --red: #dc2626; --red-bg: #fef2f2;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif; background: var(--bg); color: var(--text); line-height: 1.6; }
  .wrap { max-width: 1120px; margin: 0 auto; padding: 24px 20px 60px; }
  .hero { background: linear-gradient(135deg, #1e1b4b, #312e81 55%, #0f4c81); color: #fff; border-radius: 16px; padding: 24px 28px; margin-bottom: 20px; }
  .hero h1 { margin: 6px 0 8px; font-size: 24px; }
  .hero p { margin: 0; opacity: 0.9; font-size: 14.5px; }
  .tag { display: inline-block; padding: 3px 10px; border-radius: 999px; background: rgba(255,255,255,0.16); font-size: 12px; font-weight: 700; }
  .grid2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 14px; }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 20px 22px; margin-bottom: 18px; box-shadow: 0 2px 8px rgba(15,23,42,0.04); }
  .card h2 { margin: 0 0 12px; font-size: 17.5px; display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
  .row { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin-bottom: 10px; }
  button { cursor: pointer; border: none; border-radius: 9px; padding: 8px 14px; font-size: 13.5px; font-weight: 600; }
  .btn-primary { background: var(--primary); color: #fff; }
  .btn-danger { background: #fee2e2; color: var(--red); border: 1px solid #fecaca; }
  .btn-secondary { background: #e2e8f0; color: var(--text); }
  input { padding: 7px 10px; border-radius: 8px; border: 1px solid #cbd5e1; font-size: 13.5px; }
  table { width: 100%; border-collapse: collapse; font-size: 13.5px; margin-top: 8px; }
  th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); }
  th { background: #f1f5f9; }
  .banner { padding: 12px 15px; border-radius: 10px; font-size: 13.5px; margin-bottom: 10px; }
  .banner.ok { background: var(--green-bg); border: 1px solid #a7f3d0; color: #065f46; }
  .banner.fail { background: var(--red-bg); border: 1px solid #fecaca; color: #991b1b; }
  .meter { height: 22px; background: #e2e8f0; border-radius: 8px; overflow: hidden; margin: 6px 0 12px; }
  .meter-fill { height: 100%; display: flex; align-items: center; padding-left: 10px; color: #fff; font-size: 12px; font-weight: 700; }
  pre { background: #0f172a; color: #e2e8f0; padding: 12px 14px; border-radius: 10px; overflow-x: auto; font-size: 12.5px; margin: 8px 0 0; }
</style>
</head>
<body>
<div class="wrap">
  <section class="hero">
    <span class="tag">Lab 05 · 实时效果体验台（AI Credits 省流仪表盘 + 订单 Capstone 热加载验证）</span>
    <h1>🏢 企业治理、AI Credits 成本优化 & 订单服务 Capstone 验收台</h1>
    <p>项目背景：企业订单服务雏形（<code>GET /orders</code> 已就绪，但缺少 <code>POST /orders</code> 且折扣模块暗藏 <code>eval()</code> 漏洞）。完成 Task 4–7 后点右上角刷新，即可直观验收全链路闭环！</p>
  </section>

  <div class="card">
    <h2>
      <span>🎯 Capstone 双核心指标（Before → After）</span>
      <button class="btn-primary" onclick="refreshAll()">🔄 重新加载代码并验收</button>
    </h2>
    <div class="grid2" id="kpi-grid"></div>
  </div>

  <div class="card">
    <h2><span>💰 Task 4：GitHub AI Credits 上下文省流可视化对比</span></h2>
    <div id="token-chart"></div>
  </div>

  <div class="card">
    <h2><span>🛒 Task 5 & Task 7 实时演练：订单列表、POST /orders 与 eval() 防护</span></h2>
    <div id="orders-table"></div>
    <h3 style="margin:16px 0 8px;font-size:15px;">测试创建新订单（POST /orders）</h3>
    <div class="row">
      <label>客户名：<input id="o-cust" value="Linus Torvalds" style="width:150px" /></label>
      <label>金额：<input id="o-amt" type="number" value="300" style="width:90px" /></label>
      <label>折扣规则：<input id="o-rule" value="15" style="width:120px" /></label>
      <button class="btn-primary" onclick="createOrder()">▶ 提交 POST /orders</button>
      <button class="btn-secondary" onclick="document.getElementById('o-cust').value='';document.getElementById('o-amt').value='-10';createOrder()">🧪 测非法参数(应返回 400)</button>
      <button class="btn-danger" onclick="testEval()">💣 测折扣 eval("5 + 5") 漏洞</button>
    </div>
    <div id="order-result"></div>
  </div>
</div>

<script>
async function refreshAll() {
  const res = await fetch('/api/inspect');
  const d = await res.json();
  document.getElementById('kpi-grid').innerHTML = `
    <div class="banner ${d.postReady ? 'ok' : 'fail'}" style="margin:0;">
      <strong>Task 5 · POST /orders 接口：${d.postReady ? '✅ 已上线且校验通过（After）' : '❌ 尚未实现（Before）'}</strong><br/>
      合法创建状态码：<strong>${d.postStatus}</strong>（预期 201） | 非法参数状态码：<strong>${d.badPostStatus}</strong>（预期 400）
    </div>
    <div class="banner ${d.evalFixed ? 'ok' : 'fail'}" style="margin:0;">
      <strong>Task 7 · eval() 漏洞根除：${d.evalFixed ? '✅ 已安全修复（After）' : '🚨 仍存在代码注入（Before）'}</strong><br/>
      ${d.evalFixed ? '折扣计算已拒绝任意 Python 表达式' : '<code>apply_discount(100, "5 + 5")</code> 仍可被 eval 执行！'}
    </div>
  `;

  const t = d.tokens;
  const tgtPct = Math.max(8, Math.round((t.targetedTokens / Math.max(1, t.naiveTokens)) * 100));
  document.getElementById('token-chart').innerHTML = `
    <div class="banner ${t.instructionWithin4k ? 'ok' : 'fail'}">
      <code>.github/copilot-instructions.md</code> 长度：<strong>${t.instructionChars} 字符</strong>
      （Copilot Code Review 4,000 字符有效窗口：${t.instructionWithin4k ? '✅ 合规' : '⚠️ 超限'}） ·
      精准上下文单轮可节省 <strong>${t.reductionPct}%</strong> 输入 Token，10 轮对话累计节省约 <strong>${t.tenTurnSaved} Tokens</strong>！
    </div>
    <div style="font-size:13px;font-weight:700;">❌ 无边界全目录扫描（Naive）：~${t.naiveTokens} tokens / 轮（扫描 ${t.filesScanned} 个文件）</div>
    <div class="meter"><div class="meter-fill" style="width:100%;background:#ef4444;">100% 基准开销</div></div>
    <div style="font-size:13px;font-weight:700;">✅ 精准 #file 上下文引用（Targeted）：~${t.targetedTokens} tokens / 轮</div>
    <div class="meter"><div class="meter-fill" style="width:${tgtPct}%;background:#059669;">仅 ${tgtPct}%（省 ${t.reductionPct}%）</div></div>
  `;

  document.getElementById('orders-table').innerHTML = `
    <table>
      <thead><tr><th>ID</th><th>客户</th><th>原价</th><th>折扣规则</th><th>折后实付</th></tr></thead>
      <tbody>
        ${d.orders.map(o => `<tr><td>${o.id}</td><td>${o.customer}</td><td>${o.amount}</td><td><code>${o.discountRule || '0'}</code></td><td><strong>${o.total}</strong></td></tr>`).join('')}
      </tbody>
    </table>
  `;
}

async function createOrder() {
  const res = await fetch('/api/create-order', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      customer: document.getElementById('o-cust').value,
      amount: Number(document.getElementById('o-amt').value),
      discountRule: document.getElementById('o-rule').value,
    }),
  });
  const d = await res.json();
  const ok = d.status === 201;
  const isNotImpl = d.status === 405;
  const msg = isNotImpl
    ? '❌ Before 态：HTTP 405 Method Not Allowed（尚未实现 POST /orders，请先完成 Task 5 后刷新！）'
    : ok
    ? '✅ After 态：HTTP 201 Created！新订单已成功创建。'
    : `ℹ️ 响应状态码 HTTP ${d.status}（测试非法参数时返回 400 即为校验正确）`;
  document.getElementById('order-result').innerHTML = `<div class="banner ${isNotImpl ? 'fail' : 'ok'}">${msg}</div><pre>${JSON.stringify(d, null, 2)}</pre>`;
}

async function testEval() {
  const res = await fetch('/api/test-eval');
  const d = await res.json();
  document.getElementById('order-result').innerHTML = `
    <div class="banner ${d.fixed ? 'ok' : 'fail'}">
      <strong>${d.fixed ? '✅ After 安全态：eval() 已移除，恶意表达式 "5 + 5" 被严格拦截！' : '🚨 Before 漏洞态：apply_discount(100, "5 + 5") 被 eval() 直接算出 ' + d.value + '！'}</strong>
    </div>
    <pre>${JSON.stringify(d, null, 2)}</pre>
  `;
}

refreshAll();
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
            elif parsed.path == "/api/inspect":
                self._send_json(_inspect_capstone())
            elif parsed.path == "/api/test-eval":
                _, disc_mod = _fresh_client()
                try:
                    val = disc_mod.apply_discount(100.0, "5 + 5")
                    self._send_json({"fixed": False, "value": val})
                except Exception as exc:
                    self._send_json({"fixed": True, "error": f"{type(exc).__name__}: {exc}"})
            else:
                self._send_json({"error": "Not found"}, status=404)
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=500)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/create-order":
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            try:
                client, _ = _fresh_client()
                r = client.post("/orders", json=body)
                try:
                    resp_body: Any = r.json()
                except Exception:
                    resp_body = r.text
                self._send_json({"status": r.status_code, "body": resp_body})
            except Exception as exc:
                self._send_json({"status": 500, "error": str(exc)})
            return
        self._send_json({"error": "Not found"}, status=404)


def main() -> None:
    parser = argparse.ArgumentParser(description="Lab 05 Interactive Demo UI")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8005)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), DemoHandler)
    print("============================================================")
    print("🏢 Lab 05 · 企业治理、AI Credits 与订单 Capstone 体验台已启动")
    print(f"   请打开浏览器访问: http://{args.host}:{args.port}")
    print("   按 Ctrl+C 停止服务（完成 Task 5/7 后直接点页面刷新即可验收）")
    print("============================================================", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止 Lab 05 可视化体验台。")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
