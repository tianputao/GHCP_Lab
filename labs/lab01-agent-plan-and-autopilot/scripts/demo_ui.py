#!/usr/bin/env python3
"""Lab 01 可视化交互体验台（团队任务管理 API：游标分页 + 滑动窗口限流 Before / After 实时对比）。

运行方式：
    cd labs/lab01-agent-plan-and-autopilot
    uv run python scripts/demo_ui.py
然后打开浏览器访问 http://127.0.0.1:8001
"""

from __future__ import annotations

import argparse
import importlib
import json
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

LAB_ROOT = Path(__file__).resolve().parent.parent
if str(LAB_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB_ROOT))

_RELOAD_LOCK = threading.Lock()


def _fresh_client() -> TestClient:
    """Purge cached `src.*` modules and build a fresh FastAPI TestClient from current disk code."""
    with _RELOAD_LOCK:
        for name in list(sys.modules):
            if name == "src" or name.startswith("src."):
                sys.modules.pop(name, None)
        importlib.invalidate_caches()
        app_mod = importlib.import_module("src.app")
        return TestClient(app_mod.create_app())


def _inspect_capabilities() -> dict[str, Any]:
    """Run live non-destructive checks against current src/ to detect Before vs After state."""
    client = _fresh_client()
    # 1. Check pagination on GET /tasks?limit=5
    res = client.get("/tasks?limit=5")
    body = res.json() if res.headers.get("content-type", "").startswith("application/json") else {}
    data = body.get("data", []) if isinstance(body, dict) else []
    has_pagination_fields = isinstance(body, dict) and "nextCursor" in body and "hasMore" in body
    respects_limit = isinstance(data, list) and len(data) == 5

    # Check invalid limit validation
    bad_limit = client.get("/tasks?limit=999")
    rejects_bad_limit = bad_limit.status_code == 400

    # Check invalid cursor validation
    bad_cursor = client.get("/tasks?cursor=not-a-valid-cursor-xyz")
    rejects_bad_cursor = bad_cursor.status_code == 400

    pagination_ready = has_pagination_fields and respects_limit and rejects_bad_limit and rejects_bad_cursor

    # 2. Check rate limit headers & 429 behavior
    headers_lower = {k.lower(): v for k, v in res.headers.items()}
    has_rate_headers = "x-ratelimit-limit" in headers_lower and "x-ratelimit-remaining" in headers_lower

    return {
        "pagination": {
            "ready": pagination_ready,
            "hasFields": has_pagination_fields,
            "respectsLimit": respects_limit,
            "returnedCountForLimit5": len(data) if isinstance(data, list) else 0,
            "rejectsBadLimit": rejects_bad_limit,
            "badLimitStatus": bad_limit.status_code,
            "rejectsBadCursor": rejects_bad_cursor,
            "badCursorStatus": bad_cursor.status_code,
        },
        "rateLimit": {
            "hasHeaders": has_rate_headers,
            "headers": {
                k: v
                for k, v in res.headers.items()
                if k.lower().startswith("x-ratelimit") or k.lower() == "retry-after"
            },
        },
    }


def _run_rate_limit_burst(count: int) -> dict[str, Any]:
    client = _fresh_client()
    ok_count = 0
    limited_count = 0
    first_429_at: int | None = None
    first_429_body: Any = None
    sample_headers: dict[str, str] = {}
    retry_after: str | None = None

    for idx in range(1, count + 1):
        r = client.get("/tasks?limit=1")
        if idx == 1:
            sample_headers = {
                k: v for k, v in r.headers.items() if k.lower().startswith("x-ratelimit")
            }
        if r.status_code == 429:
            limited_count += 1
            if first_429_at is None:
                first_429_at = idx
                retry_after = r.headers.get("retry-after") or r.headers.get("Retry-After")
                try:
                    first_429_body = r.json()
                except Exception:
                    first_429_body = r.text
        elif 200 <= r.status_code < 300:
            ok_count += 1

    health_after = client.get("/health")
    return {
        "totalSent": count,
        "okCount": ok_count,
        "limitedCount": limited_count,
        "first429At": first_429_at,
        "first429Body": first_429_body,
        "retryAfter": retry_after,
        "sampleRateHeaders": sample_headers,
        "healthAfterBurstStatus": health_after.status_code,
        "passed": limited_count > 0 and health_after.status_code == 200 and bool(sample_headers),
    }


HTML_PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Lab 01 可视化体验台 · 团队任务管理 API</title>
<style>
  :root {
    --bg: #f8fafc; --card: #ffffff; --border: #e2e8f0; --text: #0f172a; --muted: #475569;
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
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 16px; margin-bottom: 18px; }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 20px 22px; margin-bottom: 18px; box-shadow: 0 2px 8px rgba(15,23,42,0.04); }
  .card h2 { margin: 0 0 12px; font-size: 17.5px; display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
  .pill { display: inline-flex; align-items: center; gap: 5px; padding: 3px 10px; border-radius: 999px; font-size: 12.5px; font-weight: 700; }
  .pill.ok { background: var(--green-bg); color: var(--green); border: 1px solid #a7f3d0; }
  .pill.fail { background: var(--red-bg); color: var(--red); border: 1px solid #fecaca; }
  .pill.warn { background: var(--amber-bg); color: var(--amber); border: 1px solid #fde68a; }
  .row { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin-bottom: 12px; }
  button { cursor: pointer; border: none; border-radius: 9px; padding: 8px 14px; font-size: 13.5px; font-weight: 600; transition: opacity .15s; }
  button:hover { opacity: .9; }
  .btn-primary { background: var(--primary); color: #fff; }
  .btn-secondary { background: #e2e8f0; color: var(--text); }
  .btn-danger { background: #fee2e2; color: var(--red); border: 1px solid #fecaca; }
  input, select { padding: 7px 10px; border-radius: 8px; border: 1px solid #cbd5e1; font-size: 13.5px; }
  table { width: 100%; border-collapse: collapse; font-size: 13.5px; margin-top: 8px; }
  th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); }
  th { background: #f1f5f9; font-weight: 700; }
  pre { background: #0f172a; color: #e2e8f0; padding: 12px 14px; border-radius: 10px; overflow-x: auto; font-size: 12.5px; margin: 10px 0 0; }
  .status-banner { padding: 12px 14px; border-radius: 10px; font-size: 13.5px; margin-bottom: 12px; }
  .status-banner.ok { background: var(--green-bg); border: 1px solid #a7f3d0; color: #065f46; }
  .status-banner.fail { background: var(--red-bg); border: 1px solid #fecaca; color: #991b1b; }
  .bar-track { height: 14px; background: #e2e8f0; border-radius: 999px; overflow: hidden; display: flex; margin: 10px 0; }
  .bar-ok { background: var(--green); height: 100%; }
  .bar-429 { background: var(--red); height: 100%; }
</style>
</head>
<body>
<div class="wrap">
  <section class="hero">
    <span class="tag">Lab 01 · 实时效果体验台（热加载 src/，改完代码直接点刷新即可看变化）</span>
    <h1>📋 团队任务管理 API（Task API）Before → After 效果对比</h1>
    <p>项目背景：公司内部团队任务管理后端已有 25 条预设任务。本体验台直接调用你本地的 <code>src/</code> 真实代码，直观对比“改造前（Before）”与“用 Copilot 实现游标分页 + 滑动窗口限流后（After）”的运行差异。</p>
  </section>

  <div class="card">
    <h2>
      <span>🔍 实时能力体检（自动热加载最新代码）</span>
      <button class="btn-primary" onclick="refreshAll()">🔄 重新加载代码并检测</button>
    </h2>
    <div class="grid" id="summary-grid">
      <div>检测中...</div>
    </div>
  </div>

  <div class="card">
    <h2>
      <span>📄 Task 1 效果验证：GET /tasks 游标分页</span>
      <span id="page-badge" class="pill warn">等待检测</span>
    </h2>
    <div class="row">
      <label>每页条数 <code>limit</code>：<input id="limit-input" type="text" value="5" style="width:76px" /></label>
      <button class="btn-primary" onclick="loadPage(null)">▶ 加载第 1 页</button>
      <button class="btn-secondary" id="next-btn" onclick="loadPage(currentNextCursor)" disabled>下一页（携带 nextCursor）→</button>
      <button class="btn-danger" onclick="testBadLimit()">🧪 测试非法 limit=999</button>
      <button class="btn-danger" onclick="testBadCursor()">🧪 测试无效 cursor</button>
    </div>
    <div id="page-banner"></div>
    <div id="page-table"></div>
    <pre id="page-raw"></pre>
  </div>

  <div class="card">
    <h2>
      <span>⚡ Task 2 效果验证：滑动窗口限流中间件（60 次/分钟）</span>
      <span id="rl-badge" class="pill warn">点击按钮压测</span>
    </h2>
    <div class="row">
      <button class="btn-primary" onclick="runBurst()">⚡ 连续发送 65 次请求（验证第 61 次触发 429）</button>
      <span style="font-size:13px;color:var(--muted);">同时自动验证 <code>/health</code> 探针不受限流影响</span>
    </div>
    <div id="rl-result">点击上方按钮立即对比 Before（全部 200 无保护）与 After（前 60 次放行、第 61 次起返回 429 + Retry-After）。</div>
  </div>
</div>

<script>
let currentNextCursor = null;

async function refreshAll() {
  const res = await fetch('/api/inspect');
  const data = await res.json();
  const p = data.pagination;
  const r = data.rateLimit;
  document.getElementById('summary-grid').innerHTML = `
    <div class="status-banner ${p.ready ? 'ok' : 'fail'}" style="margin:0;">
      <strong>Task 1 · 游标分页：${p.ready ? '✅ 已实现（After 状态）' : '❌ 尚未完成（Before 初始态）'}</strong><br/>
      • 请求 <code>limit=5</code> 实际返回：<strong>${p.returnedCountForLimit5} 条</strong>（预期 5 条）<br/>
      • 包含 <code>nextCursor</code> / <code>hasMore</code>：${p.hasFields ? '✅ 是' : '❌ 否（一次性返回全量 25 条）'}<br/>
      • 非法 <code>limit=999</code> 返回 400：${p.rejectsBadLimit ? '✅ 是 (400)' : '❌ 否 (' + p.badLimitStatus + ')'}<br/>
      • 无效 <code>cursor</code> 返回 400：${p.rejectsBadCursor ? '✅ 是 (400)' : '❌ 否 (' + p.badCursorStatus + ')'}
    </div>
    <div class="status-banner ${r.hasHeaders ? 'ok' : 'fail'}" style="margin:0;">
      <strong>Task 2 · 限流中间件：${r.hasHeaders ? '✅ 已检测到限流响应头（After 状态）' : '❌ 尚未实现限流（Before 初始态）'}</strong><br/>
      • <code>X-RateLimit-*</code> 响应头：${r.hasHeaders ? '✅ ' + JSON.stringify(r.headers) : '❌ 缺失'}<br/>
      • 提示：点击下方“连续发送 65 次请求”可直观看到 429 拦截与 <code>/health</code> 豁免效果。
    </div>
  `;
  const pb = document.getElementById('page-badge');
  pb.className = 'pill ' + (p.ready ? 'ok' : 'fail');
  pb.textContent = p.ready ? '✅ 游标分页已生效' : '❌ 初始全量返回态';
  await loadPage(null);
}

async function callTasks(qs) {
  const res = await fetch('/api/tasks?' + qs);
  const data = await res.json();
  return data;
}

function renderTasksResult(res, label) {
  const body = res.body || {};
  const rows = Array.isArray(body.data) ? body.data : [];
  currentNextCursor = body.nextCursor || null;
  document.getElementById('next-btn').disabled = !currentNextCursor;

  const isPaged = 'nextCursor' in body && 'hasMore' in body;
  const banner = document.getElementById('page-banner');
  if (res.status === 200) {
    banner.innerHTML = `<div class="status-banner ${isPaged ? 'ok' : 'fail'}">
      <strong>${label}</strong> → HTTP <strong>${res.status}</strong> | 返回 <strong>${rows.length} 条</strong> |
      <code>hasMore</code>: <strong>${String(body.hasMore)}</strong> |
      <code>nextCursor</code>: <code>${body.nextCursor ?? 'null'}</code>
      ${!isPaged ? '<br/>⚠️ 当前仍为初始代码：忽略了 limit 参数，一次把 25 条全返回了！完成 Task 1 后刷新即可看到分页。' : ''}
    </div>`;
  } else {
    banner.innerHTML = `<div class="status-banner ${res.status === 400 ? 'ok' : 'fail'}">
      <strong>${label}</strong> → HTTP <strong>${res.status}</strong>（${res.status === 400 ? '✅ 非法参数被正确拦截' : '⚠️ 未按规范返回 400'}）
    </div>`;
  }

  if (rows.length) {
    const preview = rows.slice(0, 8);
    document.getElementById('page-table').innerHTML = `
      <table>
        <thead><tr><th>ID</th><th>标题</th><th>状态</th><th>优先级</th><th>创建时间</th></tr></thead>
        <tbody>
          ${preview.map(t => `<tr><td><code>${t.id}</code></td><td>${t.title}</td><td>${t.status}</td><td>${t.priority}</td><td><code>${t.createdAt}</code></td></tr>`).join('')}
        </tbody>
      </table>
      ${rows.length > 8 ? `<p style="font-size:12.5px;color:var(--muted);">（表格仅预览前 8 条，本次共返回 ${rows.length} 条）</p>` : ''}
    `;
  } else {
    document.getElementById('page-table').innerHTML = '';
  }
  document.getElementById('page-raw').textContent = JSON.stringify({ status: res.status, headers: res.headers, body }, null, 2);
}

async function loadPage(cursor) {
  const limit = document.getElementById('limit-input').value.trim() || '5';
  const params = new URLSearchParams({ limit });
  if (cursor) params.set('cursor', cursor);
  const res = await callTasks(params.toString());
  renderTasksResult(res, cursor ? `下一页请求 (limit=${limit}, cursor=${cursor.slice(0, 12)}...)` : `第 1 页请求 (limit=${limit})`);
}

async function testBadLimit() {
  const res = await callTasks('limit=999');
  renderTasksResult(res, '边界测试：GET /tasks?limit=999');
}

async function testBadCursor() {
  const res = await callTasks('cursor=invalid-cursor-xyz');
  renderTasksResult(res, '边界测试：GET /tasks?cursor=invalid-cursor-xyz');
}

async function runBurst() {
  document.getElementById('rl-result').innerHTML = '⏳ 正在向实时 FastAPI 应用连续发送 65 次请求...';
  const res = await fetch('/api/burst?count=65');
  const d = await res.json();
  const okPct = Math.round((d.okCount / d.totalSent) * 100);
  const limPct = 100 - okPct;
  const badge = document.getElementById('rl-badge');
  badge.className = 'pill ' + (d.passed ? 'ok' : 'fail');
  badge.textContent = d.passed ? '✅ 限流拦截生效' : '❌ 无限流拦截';

  document.getElementById('rl-result').innerHTML = `
    <div class="status-banner ${d.passed ? 'ok' : 'fail'}">
      <strong>${d.passed ? '✅ After 验收通过：滑动窗口限流已生效！' : '❌ Before 状态：65 次请求全部放行，尚无限流保护！'}</strong><br/>
      • 放行（2xx）：<strong>${d.okCount}</strong> 次 | 限流拦截（429）：<strong>${d.limitedCount}</strong> 次 |
      首次触发 429：第 <strong>${d.first429At ?? '无'}</strong> 次请求 |
      <code>Retry-After</code>：<code>${d.retryAfter ?? '无'}</code><br/>
      • 限流触发后 <code>/health</code> 探针状态码：<strong>${d.healthAfterBurstStatus}</strong>（应为 200 不受影响）
    </div>
    <div class="bar-track">
      <div class="bar-ok" style="width:${okPct}%"></div>
      <div class="bar-429" style="width:${limPct}%"></div>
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
        try:
            if parsed.path == "/":
                self._send_html(HTML_PAGE)
                return
            if parsed.path == "/api/inspect":
                self._send_json(_inspect_capabilities())
                return
            if parsed.path == "/api/tasks":
                client = _fresh_client()
                target = "/tasks" + (f"?{parsed.query}" if parsed.query else "")
                r = client.get(target)
                try:
                    body: Any = r.json()
                except Exception:
                    body = {"raw": r.text}
                self._send_json(
                    {
                        "status": r.status_code,
                        "headers": {
                            k: v
                            for k, v in r.headers.items()
                            if k.lower().startswith("x-ratelimit") or k.lower() in {"retry-after", "content-type"}
                        },
                        "body": body,
                    }
                )
                return
            if parsed.path == "/api/burst":
                qs = parse_qs(parsed.query)
                count = min(max(int(qs.get("count", ["65"])[0]), 1), 100)
                self._send_json(_run_rate_limit_burst(count))
                return
            self._send_json({"error": "Not found"}, status=404)
        except Exception as exc:
            self._send_json({"error": f"加载代码出错（请检查 src/ 语法）：{exc}"}, status=500)


def main() -> None:
    parser = argparse.ArgumentParser(description="Lab 01 Interactive Demo UI")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), DemoHandler)
    print("============================================================")
    print("🚀 Lab 01 · 团队任务管理 API 可视化体验台已启动")
    print(f"   请打开浏览器访问: http://{args.host}:{args.port}")
    print("   按 Ctrl+C 停止服务（改完 src/ 代码后直接点页面刷新即可对比 Before / After）")
    print("============================================================", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止 Lab 01 可视化体验台。")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
