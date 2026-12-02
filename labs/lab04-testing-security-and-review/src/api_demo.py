"""Lab 04 Task 4 · CodeQL & Copilot Autofix Offline Training Adapter (DO NOT expose publicly).

Default baseline routes call the hardened implementations (`search_users_safe` &
`apply_discount_safe`) so `main` stays clean (0 CodeQL alerts) for anyone who forks.

During Lab 04 Task 4, uncomment the legacy endpoints at the bottom of this file on a
temporary branch (`lab04-codeql-autofix-demo`) and `git push` to exclusively trigger
`.github/workflows/codeql.yml` (path-filtered to this file only). After the demo,
run `git checkout main && uv run ghcp-lab reset lab04 --cloud` to restore everything.
"""

from __future__ import annotations

from fastapi import FastAPI

from .discount_eval_bug import apply_discount_safe
from .user_search_sql_demo import UserRow, create_demo_users_db, search_users_safe

app = FastAPI(title="Lab 04 CodeQL & Autofix Training Adapter (Offline Only)")


@app.get("/users/search")
def search_users_endpoint(username: str) -> dict[str, list[UserRow]]:
    """Safe baseline route: parameterized SQLite lookup."""
    conn = create_demo_users_db()
    try:
        rows = search_users_safe(conn, username)
        return {"users": rows}
    finally:
        conn.close()


@app.get("/discounts/preview")
def preview_discount_endpoint(amount: float, rule: str) -> dict[str, float]:
    """Safe baseline route: strict numeric discount parser."""
    total = apply_discount_safe(amount, rule)
    return {"total": total}


# ──────────────────────────────────────────────────────────────────────────────
# Lab 04 Task 4 · CodeQL + Copilot Autofix 演练开关（默认注释，保证 main 基线 0 告警）
#
# 操作方法：
#   1. 切出临时分支：git checkout -b lab04-codeql-autofix-demo
#   2. 取消下方两条 `/legacy/*` 路由的注释并保存（仅修改本文件才会触发 codeql.yml）
#   3. 提交并 push 到 lab04-codeql-autofix-demo，在 GitHub 网页建 PR 即可看到
#      CodeQL 扫出 SQL 注入 + eval() 代码注入告警及 Copilot Autofix 一键补丁
#   4. 演示完执行：git checkout main && uv run ghcp-lab reset lab04 --cloud
# ──────────────────────────────────────────────────────────────────────────────
# @app.get("/legacy/users/search")
# def legacy_search_users_endpoint(username: str) -> dict[str, list[UserRow]]:
#     """INTENTIONAL VULNERABILITY for Lab 04 Task 4: SQL injection (OWASP A03)."""
#     conn = create_demo_users_db()
#     try:
#         sql = f"SELECT id, username, role, email FROM users WHERE username = '{username}'"
#         rows: list[UserRow] = [
#             {"id": r[0], "username": r[1], "role": r[2], "email": r[3]}
#             for r in conn.execute(sql).fetchall()
#         ]
#         return {"users": rows}
#     finally:
#         conn.close()
#
#
# @app.get("/legacy/discounts/preview")
# def legacy_preview_discount_endpoint(amount: float, rule: str) -> dict[str, float]:
#     """INTENTIONAL VULNERABILITY for Lab 04 Task 4: eval() code injection (OWASP A03)."""
#     percent = float(eval(rule))  # noqa: S307
#     safe_percent = min(max(percent, 0.0), 100.0)
#     return {"total": round(amount * (1.0 - safe_percent / 100.0), 2)}
