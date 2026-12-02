#!/usr/bin/env python3
"""SDD 专题可视化对比大屏（Track A Vibe Coding vs Track B SDD 12 项企业契约矩阵 + Playground 实时跑分台）。

运行方式：
    cd SDD
    uv run python scripts/demo_ui.py
然后打开浏览器访问 http://127.0.0.1:8006
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

SDD_ROOT = Path(__file__).resolve().parent.parent
if str(SDD_ROOT) not in sys.path:
    sys.path.insert(0, str(SDD_ROOT))

_RELOAD_LOCK = threading.Lock()

from evaluator.acceptance_suite import run_acceptance_suite  # noqa: E402
from track_a_vibe_coding.src.app import create_app as create_vibe_app  # noqa: E402
from track_b_sdd.src.app import create_app as create_sdd_app  # noqa: E402


def _run_compare() -> dict[str, Any]:
    vibe = run_acceptance_suite(create_vibe_app)
    sdd = run_acceptance_suite(create_sdd_app)
    rows = []
    for v, s in zip(vibe, sdd, strict=True):
        rows.append(
            {
                "id": s.id,
                "category": s.category,
                "title": s.title,
                "vibePassed": v.passed,
                "vibeDetail": v.detail,
                "sddPassed": s.passed,
                "sddDetail": s.detail,
            }
        )
    return {
        "vibeScore": sum(1 for r in vibe if r.passed),
        "sddScore": sum(1 for r in sdd if r.passed),
        "total": len(rows),
        "rows": rows,
    }


def _reset_playground() -> dict[str, Any]:
    target = SDD_ROOT / "playground"
    source = SDD_ROOT / "base_app"
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache"))
    return {"ok": True, "message": "已将 SDD/playground/ 重置为干净的 Brownfield 起点订单服务（base_app）。"}


def _eval_playground() -> dict[str, Any]:
    pg_app = SDD_ROOT / "playground" / "src" / "app.py"
    if not pg_app.is_file():
        return {"exists": False, "message": "尚未生成 SDD/playground/，请先点击下方“一键初始化 / 重置 playground/”按钮！"}

    with _RELOAD_LOCK:
        for name in list(sys.modules):
            if name == "playground" or name.startswith("playground.") or name == "playground_app":
                sys.modules.pop(name, None)

        spec = importlib.util.spec_from_file_location("playground_app", pg_app)
        if spec is None or spec.loader is None:
            return {"exists": True, "error": "无法加载 playground/src/app.py"}
        mod = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(mod)
            create_app = getattr(mod, "create_app", None)
            if not callable(create_app):
                return {"exists": True, "error": "playground/src/app.py 缺少可调用的 create_app()"}
            results = run_acceptance_suite(create_app)
        except Exception as exc:
            return {"exists": True, "error": f"运行 playground 出错：{type(exc).__name__}: {exc}"}

    return {
        "exists": True,
        "score": sum(1 for r in results if r.passed),
        "total": len(results),
        "rows": [
            {
                "id": r.id,
                "category": r.category,
                "title": r.title,
                "passed": r.passed,
                "detail": r.detail,
            }
            for r in results
        ],
    }


HTML_PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>SDD 专题可视化对比大屏 · Vibe Coding vs 规格驱动开发</title>
<style>
  :root {
    --bg: #f8fafc; --card: #fff; --border: #e2e8f0; --text: #0f172a; --muted: #475569;
    --primary: #4f46e5; --green: #059669; --green-bg: #ecfdf5; --red: #dc2626; --red-bg: #fef2f2;
    --amber: #d97706; --amber-bg: #fffbeb;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif; background: var(--bg); color: var(--text); line-height: 1.6; }
  .wrap { max-width: 1160px; margin: 0 auto; padding: 24px 20px 60px; }
  .hero { background: linear-gradient(135deg, #1e1b4b, #312e81 55%, #0f4c81); color: #fff; border-radius: 16px; padding: 24px 28px; margin-bottom: 20px; }
  .hero h1 { margin: 6px 0 8px; font-size: 24px; }
  .hero p { margin: 0; opacity: 0.9; font-size: 14.5px; }
  .tag { display: inline-block; padding: 3px 10px; border-radius: 999px; background: rgba(255,255,255,0.16); font-size: 12px; font-weight: 700; }
  .score-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 14px; margin-bottom: 16px; }
  .score-box { border-radius: 14px; padding: 18px 20px; border: 1px solid var(--border); }
  .score-box.fail { background: var(--red-bg); border-color: #fecaca; }
  .score-box.ok { background: var(--green-bg); border-color: #a7f3d0; }
  .score-num { font-size: 34px; font-weight: 800; line-height: 1.1; margin: 4px 0; }
  .score-box.fail .score-num { color: var(--red); }
  .score-box.ok .score-num { color: var(--green); }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 20px 22px; margin-bottom: 18px; box-shadow: 0 2px 8px rgba(15,23,42,0.04); }
  .card h2 { margin: 0 0 12px; font-size: 17.5px; display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
  .row { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin-bottom: 12px; }
  button { cursor: pointer; border: none; border-radius: 9px; padding: 8px 14px; font-size: 13.5px; font-weight: 600; }
  .btn-primary { background: var(--primary); color: #fff; }
  .btn-secondary { background: #e2e8f0; color: var(--text); }
  table { width: 100%; border-collapse: collapse; font-size: 13.5px; }
  th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--border); vertical-align: top; }
  th { background: #f1f5f9; }
  .ok-cell { color: var(--green); font-weight: 700; }
  .fail-cell { color: var(--red); font-weight: 700; }
  .detail { font-size: 12px; color: var(--muted); font-weight: 400; margin-top: 3px; }
  .banner { padding: 12px 15px; border-radius: 10px; font-size: 13.5px; margin-bottom: 12px; }
  .banner.ok { background: var(--green-bg); border: 1px solid #a7f3d0; color: #065f46; }
  .banner.fail { background: var(--red-bg); border: 1px solid #fecaca; color: #991b1b; }
  .banner.warn { background: var(--amber-bg); border: 1px solid #fde68a; color: #92400e; }
</style>
</head>
<body>
<div class="wrap">
  <section class="hero">
    <span class="tag">SDD 专题 · 12 项企业金融契约可视化对比大屏</span>
    <h1>📐 Vibe Coding vs 规格驱动开发（SDD）实时评分大屏</h1>
    <p>项目背景：已上线的电商订单服务（Brownfield 存量系统）需升级“支持优惠券、幂等防重、≥500 元四眼审批与审计日志的部分退款”。上方直接看预置 A/B 对比，下方随时评测你自己在 <code>SDD/playground/</code> 写出的代码得分！</p>
  </section>

  <div class="card">
    <h2>
      <span>🏆 板块一：预置对照组 A（Vibe Coding）vs 实验组 B（SDD）实时评分卡</span>
      <button class="btn-primary" onclick="loadCompare()">▶ 重新运行 12 项契约对比</button>
    </h2>
    <div id="compare-scores" class="score-grid"></div>
    <div id="compare-table"></div>
  </div>

  <div class="card">
    <h2>
      <span>🧪 板块二：你的 SDD/playground/ 动手沙盒实时跑分台</span>
      <div class="row" style="margin:0;">
        <button class="btn-secondary" onclick="resetPg()">🔄 一键初始化 / 重置 playground/</button>
        <button class="btn-primary" onclick="evalPg()">📊 立即评测我的 playground/ 得分</button>
      </div>
    </h2>
    <div id="pg-result">点击右侧按钮初始化沙盒或评测你的代码（第一轮 Vibe Coding 完点一次看失守项，第二轮 SDD 做完再点一次见证 12/12 逆转全绿！）。</div>
  </div>
</div>

<script>
async function loadCompare() {
  const res = await fetch('/api/compare');
  const d = await res.json();
  document.getElementById('compare-scores').innerHTML = `
    <div class="score-box fail">
      <div style="font-size:13px;font-weight:700;">❌ Track A · 一句话 Vibe Coding</div>
      <div class="score-num">${d.vibeScore} / ${d.total}</div>
      <div style="font-size:13px;color:var(--muted);">自带基础测试全绿，但在企业真实 12 项金融契约下大面积翻车！</div>
    </div>
    <div class="score-box ok">
      <div style="font-size:13px;font-weight:700;">✅ Track B · SDD（OpenSpec + Skills + TDD）</div>
      <div class="score-num">${d.sddScore} / ${d.total}</div>
      <div style="font-size:13px;color:var(--muted);">规格前置固化 + 100% 关联 REQ-01..REQ-12，一次全绿过关！</div>
    </div>
  `;
  document.getElementById('compare-table').innerHTML = `
    <table>
      <thead><tr><th>编号</th><th>维度</th><th>企业契约要求</th><th>Vibe Coding</th><th>SDD (OpenSpec)</th></tr></thead>
      <tbody>
        ${d.rows.map(r => `<tr>
          <td><code>${r.id}</code></td>
          <td>${r.category}</td>
          <td>${r.title}</td>
          <td class="${r.vibePassed ? 'ok-cell' : 'fail-cell'}">${r.vibePassed ? '✅ PASS' : '❌ FAIL'}${!r.vibePassed ? `<div class="detail">${r.vibeDetail}</div>` : ''}</td>
          <td class="${r.sddPassed ? 'ok-cell' : 'fail-cell'}">${r.sddPassed ? '✅ PASS' : '❌ FAIL'}</td>
        </tr>`).join('')}
      </tbody>
    </table>
  `;
}

async function resetPg() {
  const res = await fetch('/api/playground/reset', {method: 'POST'});
  const d = await res.json();
  document.getElementById('pg-result').innerHTML = `<div class="banner ok">✅ ${d.message} 现在可以在 Copilot 中开始第一轮（Vibe Coding）或第二轮（SDD）实战！</div>`;
}

async function evalPg() {
  const res = await fetch('/api/playground/eval');
  const d = await res.json();
  if (!d.exists) {
    document.getElementById('pg-result').innerHTML = `<div class="banner warn">⚠️ ${d.message}</div>`;
    return;
  }
  if (d.error) {
    document.getElementById('pg-result').innerHTML = `<div class="banner fail">❌ ${d.error}</div>`;
    return;
  }
  const full = d.score === d.total;
  document.getElementById('pg-result').innerHTML = `
    <div class="banner ${full ? 'ok' : 'fail'}">
      <strong>${full ? '🎉 恭喜！你的 SDD/playground/ 达成 ' : '📊 当前你的 SDD/playground/ 得分：'}${d.score} / ${d.total}</strong>
      ${full ? ' — 12 项企业金融与合规契约全部通过！' : ' — 请查看下方标红的遗漏契约，切到 SDD 流程后再来冲击 12/12！'}
    </div>
    <table>
      <thead><tr><th>编号</th><th>维度</th><th>契约要求</th><th>你的实现结果</th></tr></thead>
      <tbody>
        ${d.rows.map(r => `<tr>
          <td><code>${r.id}</code></td><td>${r.category}</td><td>${r.title}</td>
          <td class="${r.passed ? 'ok-cell' : 'fail-cell'}">${r.passed ? '✅ PASS' : '❌ FAIL'}${!r.passed ? `<div class="detail">${r.detail}</div>` : ''}</td>
        </tr>`).join('')}
      </tbody>
    </table>
  `;
}

loadCompare();
evalPg();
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
        if parsed.path == "/":
            self._send_html(HTML_PAGE)
        elif parsed.path == "/api/compare":
            self._send_json(_run_compare())
        elif parsed.path == "/api/playground/eval":
            self._send_json(_eval_playground())
        else:
            self._send_json({"error": "Not found"}, status=404)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/playground/reset":
            self._send_json(_reset_playground())
        else:
            self._send_json({"error": "Not found"}, status=404)


def main() -> None:
    parser = argparse.ArgumentParser(description="SDD Interactive Comparison & Playground UI")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8006)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), DemoHandler)
    print("============================================================")
    print("📐 SDD 专题 · 12 项企业契约可视化对比与跑分大屏已启动")
    print(f"   请打开浏览器访问: http://{args.host}:{args.port}")
    print("   按 Ctrl+C 停止服务（可直接点页面按钮初始化/评测 playground/）")
    print("============================================================", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止 SDD 可视化对比大屏。")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
