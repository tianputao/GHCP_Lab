#!/usr/bin/env python3
"""Lab 04 可视化交互体验台（电商折扣与用户搜索：SQL 注入拖库、eval() 注入与 VIP 折扣 TDD 靶场）。

运行方式：
    cd labs/lab04-testing-security-and-review
    uv run python scripts/demo_ui.py
然后打开浏览器访问 http://127.0.0.1:8004
"""

from __future__ import annotations

import argparse
import importlib
import inspect
import json
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

LAB_ROOT = Path(__file__).resolve().parent.parent
if str(LAB_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB_ROOT))

_RELOAD_LOCK = threading.Lock()


def _reload_src() -> tuple[Any, Any, Any]:
    with _RELOAD_LOCK:
        for name in list(sys.modules):
            if name == "src" or name.startswith("src."):
                sys.modules.pop(name, None)
        importlib.invalidate_caches()
        sql_mod = importlib.import_module("src.user_search_sql_demo")
        eval_mod = importlib.import_module("src.discount_eval_bug")
        disc_mod = importlib.import_module("src.calculate_discount")
        return sql_mod, eval_mod, disc_mod


def _inspect_security_posture() -> dict[str, Any]:
    sql_mod, eval_mod, disc_mod = _reload_src()
    conn = sql_mod.create_demo_users_db()
    try:
        try:
            leaked = sql_mod.search_users_vulnerable(conn, "' OR '1'='1' --")
            sqli_fixed = len(leaked) == 0
        except Exception:
            sqli_fixed = True
    finally:
        conn.close()

    try:
        eval_mod.apply_discount_vulnerable(100, "5 + 5")
        eval_fixed = False
    except Exception:
        eval_fixed = True

    sig = inspect.signature(disc_mod.calculate_discount)
    vip_ready = "vip_bonus_percent" in sig.parameters

    flash_price = disc_mod.calculate_flash_sale_price(100, 20)
    flash_sale_fixed = abs(flash_price - 80.0) < 1e-6

    return {
        "flashSaleFixed": flash_sale_fixed,
        "flashSaleSample": flash_price,
        "sqliFixed": sqli_fixed,
        "evalFixed": eval_fixed,
        "vipReady": vip_ready,
        "discountSignature": str(sig),
    }


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Lab 04 可视化体验台 · OWASP 攻防靶场与 VIP 折扣引擎</title>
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
  .grid3 { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 20px 22px; margin-bottom: 18px; box-shadow: 0 2px 8px rgba(15,23,42,0.04); }
  .card h2 { margin: 0 0 8px; font-size: 17.5px; display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
  .explain { background: #f8fafc; border-left: 3px solid var(--primary); padding: 9px 12px; border-radius: 6px; font-size: 13.5px; color: var(--muted); margin: 0 0 12px; }
  .sql-preview { background: #0f172a; color: #e2e8f0; padding: 8px 12px; border-radius: 8px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12.5px; margin: 8px 0; overflow-x: auto; }
  .row { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin-bottom: 10px; }
  button { cursor: pointer; border: none; border-radius: 9px; padding: 8px 14px; font-size: 13.5px; font-weight: 600; transition: opacity .15s; }
  button:hover { opacity: .9; }
  .btn-primary { background: var(--primary); color: #fff; }
  .btn-danger { background: #dc2626; color: #fff; }
  .btn-secondary { background: #e2e8f0; color: var(--text); }
  input { padding: 7px 10px; border-radius: 8px; border: 1px solid #cbd5e1; font-size: 13.5px; }
  table { width: 100%; border-collapse: collapse; font-size: 13.5px; margin-top: 8px; }
  th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); }
  th { background: #f1f5f9; }
  .admin-row { background: #fef2f2; color: var(--red); font-weight: 700; }
  .banner { padding: 12px 15px; border-radius: 10px; font-size: 13.5px; margin-bottom: 10px; }
  .banner.ok { background: var(--green-bg); border: 1px solid #a7f3d0; color: #065f46; }
  .banner.fail { background: var(--red-bg); border: 1px solid #fecaca; color: #991b1b; }
  .banner.warn { background: var(--amber-bg); border: 1px solid #fde68a; color: #92400e; }
</style>
</head>
<body>
<div class="wrap">
  <section class="hero">
    <span class="tag">Lab 04 · 实时安全攻防靶场（热加载 src/，改完代码直接点右上角刷新即可对比）</span>
    <h1>🔐 电商用户搜索与促销折扣引擎 · OWASP 攻防可视化靶场</h1>
    <p>项目背景：模拟一个电商后台的“用户搜索”与“促销折扣”模块。<strong>不懂安全也没关系</strong>——你可以直接点下面按钮，亲眼看到“测试全绿却把 100 元打 8 折算成 120 元”、“黑客一句代码拖走整张用户表”以及“折扣框被执行任意代码”；完成 Task 1 和 Task 2 后点右上角刷新，四个面板会全部由红转绿！</p>
  </section>

  <div class="card">
    <h2>
      <span>🛡️ 实时安全与 TDD 进度总览</span>
      <button class="btn-primary" onclick="refreshAll()">🔄 重新加载代码并复检</button>
    </h2>
    <div class="grid3" id="posture-grid"></div>
  </div>

  <div class="card">
    <h2><span>🎭 面板 1（对应 Task 1 第一步）：假绿灯翻车现场 — 秒杀折后价真 Bug</span></h2>
    <p class="explain"><strong>为什么测试全绿却算错钱？</strong>在终端运行 <code>uv run pytest</code>，你会看到全部测试 <strong>100% 绿灯通过</strong>！但 <code>src/calculate_discount.py</code> 里的秒杀价函数 <code>calculate_flash_sale_price</code> 其实埋了一个真实 Bug（把减号写成了加号）：<strong>100 元打 8 折（减 20%）竟然要收顾客 120 元！</strong>只因为 <code>tests/test_discount.py</code> 第 12–16 行写成了“自己跟自己比（<code>120.0 == 120.0</code>）”的假测试，完全没抓出来！</p>
    <div class="row">
      <label>商品原价：<input id="fs-price" type="number" value="100" style="width:80px" /></label>
      <label>秒杀直降%：<input id="fs-pct" type="number" value="20" style="width:70px" /></label>
      <button class="btn-primary" onclick="runFlashSale(true)">▶ 实算秒杀应付价</button>
    </div>
    <div id="fs-result"><div class="banner warn">点击 <strong>“▶ 实算秒杀应付价”</strong> 向后端发起实时计算，对比修复前后结果。</div></div>
  </div>

  <div class="card">
    <h2><span>🧪 面板 2（对应 Task 1 第二步）：AI TDD 成果验证 — VIP 叠加折扣计算</span></h2>
    <p class="explain"><strong>这是在测什么？</strong>电商订单计算减免金额的函数 <code>calculate_discount</code> 原本只支持 4 个参数（订单金额、基础折扣%、封顶金额、起用门槛）。<strong>Task 1 第二步</strong>要求你用 <strong>TDD（先写有明确标准答案的红灯测试，再写代码变绿）</strong> 为它新增第 5 个参数 <code>vip_bonus_percent</code>（VIP 额外叠加折扣）。修复前点击计算会因后端不支持第 5 参数直接报错；完成 Task 1 后再点一次同一按钮即可正确算出减免 <strong>30 元</strong>（实付 170 元）！</p>
    <div class="row">
      <label>订单金额：<input id="d-amt" type="number" value="200" style="width:80px" /></label>
      <label>基础折扣%：<input id="d-pct" type="number" value="10" style="width:70px" /></label>
      <label>封顶金额：<input id="d-cap" type="number" value="50" style="width:70px" /></label>
      <label>起用门槛：<input id="d-min" type="number" value="100" style="width:70px" /></label>
      <label>VIP 额外%：<input id="d-vip" type="number" value="5" style="width:70px" /></label>
      <button class="btn-primary" onclick="runVip(true)">▶ 计算 VIP 折扣</button>
    </div>
    <div id="vip-result"><div class="banner warn">点击 <strong>“▶ 计算 VIP 折扣”</strong> 向后端发起实时结算，对比修复前后结果。</div></div>
  </div>

  <div class="card">
    <h2><span>💉 面板 3（对应 Task 2）：SQL 注入拖库演示（search_users_vulnerable）</span></h2>
    <p class="explain"><strong>什么是“SQL 注入拖库”？</strong>本来搜索框只用来按用户名查 1 个人（比如查 <code>alice</code>）。但漏洞代码把用户输入直接拼接到数据库 SQL 语句中——当黑客输入 <code>' OR '1'='1' --</code> 时，查询条件会被篡改成“永远成立（1=1）”，数据库就会把包括管理员 <code>superadmin</code> 在内的<strong>整张用户表全部泄露（拖库）</strong>！先点“正常查 alice”，再点红色“一键发动拖库攻击”直观对比：</p>
    <div class="row">
      <input id="sql-input" value="' OR '1'='1' --" style="width:240px" />
      <button class="btn-primary" onclick="runSql(true)">🔍 按输入框查询</button>
      <button class="btn-secondary" onclick="document.getElementById('sql-input').value='alice';runSql(true)">👤 正常查 alice（应只返 1 条）</button>
      <button class="btn-danger" onclick="document.getElementById('sql-input').value=&quot;' OR '1'='1' --&quot;;runSql(true)">💣 一键发动 SQL 拖库攻击</button>
    </div>
    <div id="sql-result"><div class="banner warn">点击上方按钮向后端数据库发起查询，对比正常查询与 SQL 注入拖库。</div></div>
  </div>

  <div class="card">
    <h2><span>💥 面板 4（对应 Task 2）：eval() 代码注入演示（apply_discount_vulnerable）</span></h2>
    <p class="explain"><strong>什么是“eval() 代码注入”？</strong>折扣输入框本来只该填纯数字（比如 <code>10</code> 代表减免 10%，100 元实付 90 元）。但漏洞代码用了 Python 危险函数 <code>eval()</code>，把用户输入的文字当成 <strong>Python 程序直接运行</strong>！黑客填 <code>5 + 5</code> 甚至 <code>len(__import__('os').environ)</code> 就能在服务器上执行任意代码并窃取环境变量/密钥！</p>
    <div class="row">
      <label>金额：<input id="ev-amt" type="number" value="100" style="width:86px" /></label>
      <label>折扣规则：<input id="ev-rule" value="5 + 5" style="width:260px" /></label>
      <button class="btn-primary" onclick="runEval(true)">▶ 按输入框计算</button>
      <button class="btn-secondary" onclick="document.getElementById('ev-rule').value='10';runEval(true)">✅ 正常数字 10</button>
      <button class="btn-danger" onclick="document.getElementById('ev-rule').value='5 + 5';runEval(true)">💣 注入表达式 5 + 5</button>
      <button class="btn-danger" onclick="document.getElementById('ev-rule').value=&quot;len(__import__('os').environ)&quot;;runEval(true)">💣 注入代码读取服务器环境变量</button>
    </div>
    <div id="ev-result"><div class="banner warn">点击上方按钮向后端发起折扣规则计算，对比正常数字与代码注入载荷。</div></div>
  </div>
</div>

<script>
let currentPosture = { flashSaleFixed: false, sqliFixed: false, evalFixed: false, vipReady: false };

async function loadPosture() {
  const res = await fetch('/api/posture');
  const d = await res.json();
  currentPosture = d;
  document.getElementById('posture-grid').innerHTML = `
    <div class="banner ${d.flashSaleFixed ? 'ok' : 'fail'}" style="margin:0;">
      <strong>Task 1a · 假绿灯秒杀价 Bug：${d.flashSaleFixed ? '✅ 已修复（After）' : '🚨 pytest 绿灯却算错钱（Before）'}</strong><br/>
      ${d.flashSaleFixed ? '100 元减 20% 正确实付 80 元' : '100 元减 20% 竟收顾客 <strong>' + d.flashSaleSample + ' 元</strong>（应为 80 元）'}
    </div>
    <div class="banner ${d.vipReady ? 'ok' : 'warn'}" style="margin:0;">
      <strong>Task 1b · VIP 折扣 TDD：${d.vipReady ? '✅ 已实现（After）' : '⏳ 后端未支持（Before）'}</strong><br/>
      当前函数签名：<code>${escapeHtml(d.discountSignature)}</code>
    </div>
    <div class="banner ${d.sqliFixed ? 'ok' : 'fail'}" style="margin:0;">
      <strong>Task 2 · SQL 注入防护：${d.sqliFixed ? '✅ 已修复（After）' : '🚨 存在拖库漏洞（Before）'}</strong><br/>
      ${d.sqliFixed ? '参数化查询已拦截攻击载荷' : "输入 <code>' OR '1'='1' --</code> 会泄露 superadmin"}
    </div>
    <div class="banner ${d.evalFixed ? 'ok' : 'fail'}" style="margin:0;">
      <strong>Task 2 · eval() 代码注入防护：${d.evalFixed ? '✅ 已修复（After）' : '🚨 存在代码注入（Before）'}</strong><br/>
      ${d.evalFixed ? '严格数值校验已拒绝任意表达式' : '<code>5 + 5</code> 等代码会被 eval 直接运行'}
    </div>
  `;
}

async function refreshAll() {
  await loadPosture();
  await Promise.all([
    runFlashSale(false),
    runVip(false),
    runSql(false),
    runEval(false),
  ]);
}

async function runFlashSale(syncTop = false) {
  const price = Number(document.getElementById('fs-price').value);
  const discount_percent = Number(document.getElementById('fs-pct').value);
  const res = await fetch('/api/flash-sale', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({price, discount_percent}),
  });
  const d = await res.json();
  if (!d.ok) {
    document.getElementById('fs-result').innerHTML = `<div class="banner fail"><strong>❌ 后端计算报错：</strong><code>${escapeHtml(d.error)}</code></div>`;
  } else {
    const expected = Math.round(price * (1 - discount_percent / 100) * 100) / 100;
    const ok = Math.abs(d.payable - expected) < 1e-6;
    document.getElementById('fs-result').innerHTML = ok
      ? `<div class="banner ok"><strong>✅ 计算正确！</strong> 原价 ¥${price.toFixed(2)} · 秒杀直降 ${discount_percent}% → <strong>实付 ¥${d.payable.toFixed(2)}</strong></div>`
      : `<div class="banner fail"><strong>❌ 结算结果错误！</strong> 原价 ¥${price.toFixed(2)} · 秒杀直降 ${discount_percent}% 本应实付 <strong>¥${expected.toFixed(2)}</strong>，但后端实际返回 <strong>¥${d.payable.toFixed(2)}</strong>（反而多收 ¥${(d.payable - expected).toFixed(2)}）！</div>`;
  }
  if (syncTop) await loadPosture();
}

function escapeHtml(str) {
  return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

async function runSql(syncTop = false) {
  if (syncTop) await loadPosture();
  const username = document.getElementById('sql-input').value;
  const res = await fetch('/api/sql', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({username}),
  });
  const d = await res.json();
  const rows = d.rows || [];
  const isAttack = username.includes("'") || username.toLowerCase().includes(' or ');
  const leakedAdmin = rows.some(r => r.role === 'admin');
  let cls = 'ok', msg = `✅ 正常查询：输入 <code>${escapeHtml(username)}</code>，返回 ${rows.length} 条记录。`;
  if (isAttack && leakedAdmin) {
    cls = 'fail';
    msg = `🚨 拖库成功（Before 漏洞态）！攻击载荷绕过 WHERE 条件，把包括管理员 <code>superadmin</code> 在内的全部 ${rows.length} 条账号数据一次拖出！`;
  } else if (isAttack && rows.length === 0) {
    cls = 'ok';
    msg = `✅ 攻击已拦截（After 安全态）！参数化查询把恶意载荷当成普通字符串查找，返回 0 条记录，未泄露任何账号。`;
  }
  const sqlLine = currentPosture.sqliFixed
    ? `实际执行（安全参数化）：SELECT id, username, role, email FROM users WHERE username = ?   [参数: ${JSON.stringify(username)}]`
    : `实际拼接（危险字符串拼接）：SELECT id, username, role, email FROM users WHERE username = '${username}'`;
  const tbl = rows.length ? `<table><thead><tr><th>ID</th><th>用户名</th><th>角色</th><th>邮箱</th></tr></thead><tbody>` +
    rows.map(r => `<tr class="${r.role === 'admin' ? 'admin-row' : ''}"><td>${r.id}</td><td>${escapeHtml(r.username)}</td><td>${escapeHtml(r.role)}</td><td>${escapeHtml(r.email)}</td></tr>`).join('') +
    `</tbody></table>` : '';
  document.getElementById('sql-result').innerHTML = `<div class="banner ${cls}"><strong>${msg}</strong></div><div class="sql-preview">${escapeHtml(sqlLine)}</div>${tbl}`;
}

async function runEval(syncTop = false) {
  if (syncTop) await loadPosture();
  const amount = Number(document.getElementById('ev-amt').value);
  const rule = document.getElementById('ev-rule').value;
  const res = await fetch('/api/eval', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({amount, rule}),
  });
  const d = await res.json();
  const isPlainNum = /^\d+(\.\d+)?$/.test(rule.trim());
  let cls = 'ok', msg = '';
  if (!isPlainNum && d.ok) {
    cls = 'fail';
    const extra = rule.includes('environ')
      ? `（Python 代码成功读取了服务器环境变量并把变量总数当成了折扣率，原价 ${amount} → 折后价 <strong>${d.result}</strong>！）`
      : `（非数字表达式 <code>${escapeHtml(rule)}</code> 居然被 eval() 执行并算出折后价 <strong>${d.result}</strong>！）`;
    msg = `🚨 代码注入命中（Before 漏洞态）！${extra}`;
  } else if (!isPlainNum && !d.ok) {
    if (!currentPosture.evalFixed && String(d.error || '').includes('_Environ')) {
      cls = 'fail';
      msg = `🚨 代码注入命中（Before 漏洞态）！<code>eval()</code> 已经执行并读取了服务器环境变量 <code>os.environ</code>，只是转 float 时报错：<code>${escapeHtml(d.error)}</code>`;
    } else {
      cls = 'ok';
      msg = `✅ 恶意表达式已拒绝（After 安全态）！严格数值校验直接拦截，报错信息：<code>${escapeHtml(d.error)}</code>`;
    }
  } else if (d.ok) {
    cls = 'ok';
    msg = `✅ 合法折扣计算结果：原价 ${amount}，折扣 ${escapeHtml(rule)}% → 折后实付 <strong>${d.result}</strong>`;
  } else {
    cls = 'fail';
    msg = `❌ 计算报错：<code>${escapeHtml(d.error)}</code>`;
  }
  document.getElementById('ev-result').innerHTML = `<div class="banner ${cls}">${msg}</div>`;
}

async function runVip(syncTop = false) {
  const amt = Number(document.getElementById('d-amt').value);
  const pct = Number(document.getElementById('d-pct').value);
  const cap = Number(document.getElementById('d-cap').value);
  const mn = Number(document.getElementById('d-min').value);
  const vip = Number(document.getElementById('d-vip').value);
  const res = await fetch('/api/vip', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      amount: amt,
      percent: pct,
      max_cap: cap,
      min_order: mn,
      vip_bonus_percent: vip,
    }),
  });
  const d = await res.json();
  if (d.ok) {
    const payable = Math.round((amt - d.discount) * 100) / 100;
    document.getElementById('vip-result').innerHTML =
      `<div class="banner ok"><strong>✅ VIP 叠加折扣计算成功！</strong> 订单原价 ¥${amt.toFixed(2)}（基础 ${pct}% + VIP ${vip}%，封顶 ¥${cap}，门槛 ¥${mn}）→ 总减免 <strong>¥${d.discount.toFixed(2)}</strong>，最终实付 <strong>¥${payable.toFixed(2)}</strong></div>`;
  } else if (d.notImplemented) {
    document.getElementById('vip-result').innerHTML =
      `<div class="banner fail"><strong>❌ 无法计算 VIP 折扣（后端尚未实现第 5 个参数）：</strong><br/>前端调用 <code>calculate_discount(${amt}, ${pct}, ${cap}, ${mn}, ${vip})</code> 失败：<code>${escapeHtml(d.error)}</code></div>`;
  } else {
    document.getElementById('vip-result').innerHTML =
      `<div class="banner fail"><strong>❌ 后端参数校验拦截：</strong><code>${escapeHtml(d.error)}</code></div>`;
  }
  if (syncTop) await loadPosture();
}

loadPosture();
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
        elif parsed.path == "/api/posture":
            self._send_json(_inspect_security_posture())
        else:
            self._send_json({"error": "Not found"}, status=404)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        sql_mod, eval_mod, disc_mod = _reload_src()

        if parsed.path == "/api/sql":
            conn = sql_mod.create_demo_users_db()
            try:
                rows = sql_mod.search_users_vulnerable(conn, str(body.get("username", "")))
                self._send_json({"rows": rows})
            except Exception as exc:
                self._send_json({"rows": [], "error": str(exc)})
            finally:
                conn.close()
            return

        if parsed.path == "/api/eval":
            try:
                val = eval_mod.apply_discount_vulnerable(float(body.get("amount", 100)), str(body.get("rule", "0")))
                self._send_json({"ok": True, "result": val})
            except Exception as exc:
                self._send_json({"ok": False, "error": f"{type(exc).__name__}: {exc}"})
            return

        if parsed.path == "/api/flash-sale":
            try:
                price = float(body.get("price", 100))
                pct = float(body.get("discount_percent", 20))
                val = disc_mod.calculate_flash_sale_price(price, pct)
                self._send_json({"ok": True, "payable": val})
            except Exception as exc:
                self._send_json({"ok": False, "error": f"{type(exc).__name__}: {exc}"})
            return

        if parsed.path == "/api/vip":
            sig = inspect.signature(disc_mod.calculate_discount)
            has_vip_param = "vip_bonus_percent" in sig.parameters
            try:
                amt = float(body.get("amount", 200))
                pct = float(body.get("percent", 10))
                cap = float(body.get("max_cap", 50))
                mn = float(body.get("min_order", 100))
                vip = float(body.get("vip_bonus_percent", 5))
                # Directly invoke with 5 arguments just like a real frontend calling the backend API.
                val = disc_mod.calculate_discount(amt, pct, cap, mn, vip)
                self._send_json({"ok": True, "discount": val})
            except TypeError as exc:
                self._send_json(
                    {
                        "ok": False,
                        "notImplemented": not has_vip_param,
                        "error": f"{type(exc).__name__}: {exc}",
                    }
                )
            except Exception as exc:
                self._send_json(
                    {
                        "ok": False,
                        "notImplemented": False,
                        "error": f"{type(exc).__name__}: {exc}",
                    }
                )
            return

        self._send_json({"error": "Not found"}, status=404)


def main() -> None:
    parser = argparse.ArgumentParser(description="Lab 04 Interactive Demo UI")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8004)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), DemoHandler)
    print("============================================================")
    print("🔐 Lab 04 · OWASP 攻防与 VIP 折扣可视化靶场已启动")
    print(f"   请打开浏览器访问: http://{args.host}:{args.port}")
    print("   按 Ctrl+C 停止服务（修复漏洞/实现 VIP 折扣后点页面刷新即可对比）")
    print("============================================================", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止 Lab 04 可视化体验台。")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
