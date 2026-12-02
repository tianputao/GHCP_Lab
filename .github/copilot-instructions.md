# GHCP_Lab Repository Environment Instructions

This repository is a Python 3.11+ `uv` workspace with 6 independent sub-projects under `labs/lab01..lab05` and `SDD/`.

## Python Environment & Verification Commands

- All dependencies (`fastapi`, `pytest`, `mypy`, `httpx`, `ruff`, etc.) are **already installed** in the repository-root virtual environment `.venv/`.
- Non-interactive agent shells may **not** have `uv` (`~/.local/bin/uv`) or `.venv/bin` on `$PATH`. **Do NOT create temporary virtual environments or run `pip install`.**
- Run checks directly with the workspace `.venv` executables:
  - **From `labs/<lab-dir>/`** (Linux/macOS):
    ```bash
    ../../.venv/bin/mypy src tests && ../../.venv/bin/pytest
    ```
  - **From `SDD/`** (Linux/macOS):
    ```bash
    ../.venv/bin/pytest
    ```
  - **From repository root** (Linux/macOS):
    ```bash
    .venv/bin/python -m pytest labs/lab01-agent-plan-and-autopilot/tests
    # or if uv is available:
    ~/.local/bin/uv run ghcp-lab verify
    ```
  - **On Windows**, replace `.venv/bin/` with `.venv/Scripts/`.

## Scope Discipline

- Stay strictly within the files and requirements approved by the user's prompt or plan.
- If you discover an unrelated or out-of-scope pre-existing issue in another file, note it briefly in your final summary instead of modifying unapproved files.
