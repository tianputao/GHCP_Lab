"""INTENTIONALLY VULNERABLE OFFLINE TEACHING ADAPTER (Lab 04 Task 4 · CodeQL & Copilot Autofix).

DO NOT deploy or expose to any network interface.
Exposes FastAPI route handlers that pass HTTP query inputs into the Lab 04 training
functions (`search_users_vulnerable` and `apply_discount_vulnerable`) so GitHub CodeQL
can trace real source-to-sink data flow (`py/sql-injection` & `py/code-injection`)
and demonstrate Copilot Autofix in Security → Code scanning.
"""

from __future__ import annotations

from fastapi import FastAPI

from .discount_eval_bug import apply_discount_vulnerable
from .user_search_sql_demo import UserRow, create_demo_users_db, search_users_vulnerable

app = FastAPI(title="Lab 04 CodeQL & Autofix Training Adapter (Offline Only)")


@app.get("/users/search")
def search_users_endpoint(username: str) -> dict[str, list[UserRow]]:
    """Trace HTTP query parameter `username` into vulnerable SQLite query."""
    conn = create_demo_users_db()
    try:
        rows = search_users_vulnerable(conn, username)
        return {"users": rows}
    finally:
        conn.close()


@app.get("/discounts/preview")
def preview_discount_endpoint(amount: float, rule: str) -> dict[str, float]:
    """Trace HTTP query parameter `rule` into vulnerable eval() discount rule."""
    total = apply_discount_vulnerable(amount, rule)
    return {"total": total}
