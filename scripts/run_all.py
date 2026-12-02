#!/usr/bin/env python3
"""Cross-platform orchestrator for all Python + uv sub-projects inside GHCP_Lab.

Usage:
    uv run ghcp-lab verify
    uv run ghcp-lab test
    uv run ghcp-lab use <lab02|lab03|sdd|none|status> [--step task1-global|task1|task2|task4|task5|all]
    uv run ghcp-lab reset [lab01|lab02|lab03|lab04|lab05|sdd|all] [--cloud] [--dry-run] [--repo OWNER/REPO]
    uv run ghcp-lab sdd-compare
    uv run ghcp-lab preview <lab01|lab02|lab03|lab04|lab05|sdd>
    uv run ghcp-lab stop-preview [lab01|lab02|lab03|lab04|lab05|sdd|all]
    uv run ghcp-lab lab02-apply
    uv run ghcp-lab lab02-reset
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
ACTIVE_STATE_FILE = ROOT / ".github" / ".ghcp-lab-active.json"

PREVIEW_MAP: dict[str, tuple[str, Path, int]] = {
    "lab01": ("Lab 01 可视化体验台", ROOT / "labs/lab01-agent-plan-and-autopilot", 8001),
    "lab02": ("Lab 02 可视化体验台", ROOT / "labs/lab02-customization-skills-hooks", 8002),
    "lab03": ("Lab 03 可视化体验台", ROOT / "labs/lab03-mcp-server-and-tools", 8003),
    "lab04": ("Lab 04 可视化体验台", ROOT / "labs/lab04-testing-security-and-review", 8004),
    "lab05": ("Lab 05 可视化体验台", ROOT / "labs/lab05-enterprise-governance-and-capstone", 8005),
    "sdd": ("SDD 可视化对比大屏", ROOT / "SDD", 8006),
}

PROJECTS: list[dict[str, object]] = [
    {
        "name": "Lab 01 · Agent / Plan / Autopilot",
        "dir": "labs/lab01-agent-plan-and-autopilot",
        "test": [[sys.executable, "-m", "pytest"]],
        "verify": [
            [sys.executable, "-m", "mypy", "src", "tests"],
            [sys.executable, "-m", "pytest"],
        ],
    },
    {
        "name": "Lab 02 · Customization / Skills / Hooks",
        "dir": "labs/lab02-customization-skills-hooks",
        "test": [
            [sys.executable, "-m", "api.smoke"],
            [sys.executable, "-m", "pytest"],
            [
                sys.executable,
                "prep/skills/scaffold-feature/check_conventions.py",
                "src",
                "api",
            ],
        ],
        "verify": [
            [sys.executable, "-m", "mypy", "src", "api", "tests"],
            [sys.executable, "-m", "api.smoke"],
            [sys.executable, "-m", "pytest"],
            [
                sys.executable,
                "prep/skills/scaffold-feature/check_conventions.py",
                "src",
                "api",
            ],
        ],
    },
    {
        "name": "Lab 03 · Custom Enterprise MCP Server",
        "dir": "labs/lab03-mcp-server-and-tools",
        "test": [[sys.executable, "-m", "pytest"]],
        "verify": [
            [sys.executable, "-m", "mypy", "src", "tests"],
            [sys.executable, "-m", "pytest"],
        ],
    },
    {
        "name": "Lab 04 · Testing / Security / Review",
        "dir": "labs/lab04-testing-security-and-review",
        "test": [[sys.executable, "-m", "pytest"]],
        "verify": [
            [sys.executable, "-m", "mypy", "src", "tests"],
            [sys.executable, "-m", "pytest"],
        ],
    },
    {
        "name": "Lab 05 · Governance / AI Credits / Capstone",
        "dir": "labs/lab05-enterprise-governance-and-capstone",
        "test": [[sys.executable, "-m", "pytest"]],
        "verify": [
            [sys.executable, "-m", "mypy", "src", "tests"],
            [sys.executable, "-m", "pytest"],
            [sys.executable, "scripts/token_budget_audit.py"],
            ["bash", "scripts/check-org-governance.sh", "--dry-run"],
        ],
    },
    {
        "name": "SDD    · Vibe Coding vs SDD (OpenSpec)",
        "dir": "SDD",
        "test": [[sys.executable, "-m", "pytest"]],
        "verify": [
            [sys.executable, "scripts/validate_openspec.py"],
            [
                sys.executable,
                "-m",
                "mypy",
                "base_app",
                "track_a_vibe_coding",
                "track_b_sdd",
                "evaluator",
            ],
            [sys.executable, "-m", "pytest"],
            [sys.executable, "-m", "evaluator.compare"],
        ],
    },
]


def run_step(label: str, cwd: Path, cmd: list[str]) -> None:
    rel_cwd = cwd.relative_to(ROOT) if cwd != ROOT else Path(".")
    print("\n============================================================")
    print(f"▶ {label}")
    print(f"  cwd: {rel_cwd}")
    print(f"  cmd: {' '.join(cmd)}")
    print("============================================================", flush=True)
    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(cwd) if not existing_pp else f"{cwd}{os.pathsep}{existing_pp}"
    result = subprocess.run(cmd, cwd=cwd, env=env, check=False)
    if result.returncode != 0:
        print(f'\n❌ Failed in "{label}" (exit code {result.returncode})', file=sys.stderr)
        sys.exit(result.returncode)


def _match_preview_key(cmdline: list[str], cwd: Path | None) -> str | None:
    """Identify which lab preview server a running Python demo_ui.py process belongs to."""
    if not cmdline:
        return None
    exe_name = Path(cmdline[0]).name.lower()
    if "python" not in exe_name:
        return None
    script_arg = next((arg for arg in cmdline[1:] if "demo_ui.py" in arg), None)
    if script_arg is None:
        return None

    candidates: list[Path] = []
    if cwd is not None:
        candidates.append(cwd)
        script_path = Path(script_arg)
        candidates.append(script_path if script_path.is_absolute() else cwd / script_path)
    else:
        candidates.append(Path(script_arg))

    resolved_candidates: list[Path] = []
    for cand in candidates:
        try:
            resolved_candidates.append(cand.resolve())
        except OSError:
            continue

    for key, (_label, proj_dir, _port) in PREVIEW_MAP.items():
        resolved_dir = proj_dir.resolve()
        for rc in resolved_candidates:
            if rc == resolved_dir or resolved_dir in rc.parents:
                return key
    return None


def _find_preview_pids(targets: set[str]) -> list[tuple[int, str]]:
    """Find running demo_ui.py processes for the requested lab keys."""
    found: list[tuple[int, str]] = []
    seen_pids: set[int] = set()
    my_pid = os.getpid()

    if os.name == "nt":
        ps_cmd = (
            "Get-CimInstance Win32_Process | "
            "Where-Object { $_.CommandLine -like '*demo_ui.py*' } | "
            "Select-Object ProcessId, CommandLine | ConvertTo-Json -Compress"
        )
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            capture_output=True,
            text=True,
            check=False,
        )
        raw = res.stdout.strip()
        if raw:
            try:
                parsed = json.loads(raw)
                items = parsed if isinstance(parsed, list) else [parsed]
            except json.JSONDecodeError:
                items = []
            for item in items:
                pid = int(item.get("ProcessId", 0))
                cmdline_str = str(item.get("CommandLine", ""))
                if not pid or pid == my_pid or pid in seen_pids:
                    continue
                matched_key: str | None = None
                for key, (_label, proj_dir, port) in PREVIEW_MAP.items():
                    if proj_dir.name in cmdline_str or f"--port {port}" in cmdline_str:
                        matched_key = key
                        break
                if matched_key is None and len(targets) == len(PREVIEW_MAP):
                    matched_key = "all"
                if matched_key in targets or (matched_key == "all" and len(targets) == len(PREVIEW_MAP)):
                    seen_pids.add(pid)
                    found.append((pid, matched_key))
        return found

    proc_root = Path("/proc")
    if proc_root.is_dir():
        for entry in proc_root.iterdir():
            if not entry.name.isdigit():
                continue
            pid = int(entry.name)
            if pid == my_pid or pid in seen_pids:
                continue
            try:
                raw_cmd = (entry / "cmdline").read_bytes()
            except OSError:
                continue
            if not raw_cmd or b"demo_ui.py" not in raw_cmd:
                continue
            cmdline = [part.decode("utf-8", errors="ignore") for part in raw_cmd.split(b"\x00") if part]
            try:
                cwd = Path(os.readlink(entry / "cwd"))
            except OSError:
                cwd = None
            key = _match_preview_key(cmdline, cwd)
            if key in targets:
                seen_pids.add(pid)
                found.append((pid, key))
        return found

    # macOS / BSD fallback via lsof + ps
    for key in sorted(targets):
        _label, _proj_dir, port = PREVIEW_MAP[key]
        res = subprocess.run(
            ["lsof", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN", "-t"],
            capture_output=True,
            text=True,
            check=False,
        )
        for line in res.stdout.splitlines():
            line = line.strip()
            if not line.isdigit():
                continue
            pid = int(line)
            if pid == my_pid or pid in seen_pids:
                continue
            ps_out = subprocess.run(
                ["ps", "-p", str(pid), "-o", "command="],
                capture_output=True,
                text=True,
                check=False,
            ).stdout
            if "demo_ui.py" in ps_out:
                seen_pids.add(pid)
                found.append((pid, key))
    return found


def _terminate_pid(pid: int) -> bool:
    if os.name == "nt":
        res = subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, check=False)
        return res.returncode == 0
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False

    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.1)

    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    return True


def _stop_preview_servers(target: str) -> None:
    if target in ("", "all"):
        targets = set(PREVIEW_MAP.keys())
        scope_label = "全部"
    elif target in PREVIEW_MAP:
        targets = {target}
        scope_label = PREVIEW_MAP[target][0]
    else:
        print(
            "Usage: uv run ghcp-lab stop-preview [lab01|lab02|lab03|lab04|lab05|sdd|all]",
            file=sys.stderr,
        )
        sys.exit(1)

    matches = _find_preview_pids(targets)
    if not matches:
        print(f"ℹ️  当前没有运行中的 {scope_label} Web 服务。")
        return

    stopped = 0
    for pid, key in matches:
        if key in PREVIEW_MAP:
            label, _proj_dir, port = PREVIEW_MAP[key]
            desc = f"{label} (端口 :{port}, PID {pid})"
        else:
            desc = f"可视化体验台 (PID {pid})"
        if _terminate_pid(pid):
            print(f"✅ 已关闭 {desc}")
            stopped += 1
        else:
            print(f"⚠️  未能关闭 {desc}（请手动在对应终端按 Ctrl+C）", file=sys.stderr)

    print(f"\n✅ 共关闭 {stopped} 个体验台 Web 服务。")


def _parse_github_repo_from_origin() -> str | None:
    res = subprocess.run(
        ["git", "remote", "get-url", "origin"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        return None
    url = res.stdout.strip()
    m = re.search(r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?$", url)
    return m.group(1) if m else None


def _run_gh_json(cmd: list[str]) -> Any:
    res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        err = res.stderr.strip() or res.stdout.strip()
        raise RuntimeError(f"命令执行失败：{' '.join(cmd)}\n{err}")
    raw = res.stdout.strip()
    return json.loads(raw) if raw else []


def _resolve_cloud_repo(explicit_repo: str | None) -> tuple[str, str]:
    """Resolve target GitHub owner/repo and its protected default branch."""
    if shutil.which("gh") is None:
        print(
            "❌ 未检测到 GitHub CLI (`gh`)。请先安装最新官方版本（建议 2026-03+）并登录：\n"
            "   • macOS: brew install gh\n"
            "   • Windows: winget install --id GitHub.cli（安装后请重开终端）\n"
            "   • Ubuntu/Debian: 需先配置官方 APT 源（切勿直接 apt 装旧版 2.4.0），详见 README.md 或 https://cli.github.com/\n"
            "   然后运行：gh --version && gh auth login",
            file=sys.stderr,
        )
        sys.exit(1)

    target_repo = explicit_repo or _parse_github_repo_from_origin()
    view_cmd = ["gh", "repo", "view"]
    if target_repo:
        view_cmd.append(target_repo)
    view_cmd.extend(["--json", "nameWithOwner,defaultBranchRef"])
    try:
        info = _run_gh_json(view_cmd)
    except RuntimeError as exc:
        print(f"❌ 无法访问 GitHub 仓库（请确认已执行 `gh auth login` 且 origin 指向你的 Fork）：\n{exc}", file=sys.stderr)
        sys.exit(1)

    repo_name = str(info.get("nameWithOwner") or target_repo or "")
    default_branch = str((info.get("defaultBranchRef") or {}).get("name") or "main")
    if not repo_name:
        print("❌ 无法自动识别 GitHub 仓库，请通过 --repo <owner>/<repo> 指定。", file=sys.stderr)
        sys.exit(1)
    return repo_name, default_branch


def _reset_cloud_resources(scope: str, *, dry_run: bool, explicit_repo: str | None) -> None:
    if scope in ("lab02", "lab03", "lab05"):
        print(f"\nℹ️  {scope} 不会在 GitHub 仓库自动创建实验 Issue/PR，无需云端仓库清理。")
        if scope == "lab02":
            print("   提示：如果你在 Lab 02 Task 3 创建了 Copilot Space，可在 https://github.com/copilot/spaces 手动管理。")
        return

    repo, default_branch = _resolve_cloud_repo(explicit_repo)
    protected_branches = {default_branch, "main", "master"}

    print("\n============================================================")
    print(f"☁️  Cloud Reset · {repo} (scope={scope}{', DRY-RUN 预览' if dry_run else ''})")
    print("============================================================", flush=True)

    issues_raw = _run_gh_json(
        ["gh", "issue", "list", "--repo", repo, "--state", "open", "--limit", "100", "--json", "number,title,labels"]
    )
    prs_raw = _run_gh_json(
        ["gh", "pr", "list", "--repo", repo, "--state", "open", "--limit", "100", "--json", "number,title,headRefName"]
    )
    branches_raw = _run_gh_json(["gh", "api", f"repos/{repo}/branches?per_page=100"])

    def _issue_matches(issue: dict[str, Any]) -> bool:
        title_l = str(issue.get("title") or "").strip().lower()
        labels = {str(lbl.get("name") or "").lower() for lbl in (issue.get("labels") or []) if isinstance(lbl, dict)}
        is_lab01 = title_l.startswith("[cloud agent lab]") or bool(labels & {"cloud-agent", "copilot-lab"})
        is_lab04 = "lab 04" in title_l or "lab04" in title_l
        is_sdd = title_l.startswith("[sdd]") or bool(labels & {"sdd", "spec-first", "openspec"})
        if scope == "lab01":
            return is_lab01
        if scope == "lab04":
            return is_lab04
        if scope == "sdd":
            return is_sdd
        return is_lab01 or is_lab04 or is_sdd

    def _pr_matches(pr: dict[str, Any]) -> bool:
        title_l = str(pr.get("title") or "").strip().lower()
        head = str(pr.get("headRefName") or "")
        head_l = head.lower()
        is_lab01 = head_l.startswith("copilot/") or "[cloud agent lab]" in title_l
        is_lab04 = "lab 04" in title_l or "lab04" in head_l or "lab-04" in head_l
        is_sdd = "[sdd]" in title_l or head_l.startswith(("sdd/", "openspec/"))
        if scope == "lab01":
            return is_lab01
        if scope == "lab04":
            return is_lab04
        if scope == "sdd":
            return is_sdd
        return is_lab01 or is_lab04 or is_sdd

    matched_issues = [i for i in issues_raw if isinstance(i, dict) and _issue_matches(i)]
    matched_prs = [p for p in prs_raw if isinstance(p, dict) and _pr_matches(p)]

    all_remote_branches = {
        str(b.get("name")) for b in branches_raw if isinstance(b, dict) and b.get("name")
    }
    matched_branches: set[str] = set()
    for pr in matched_prs:
        head = str(pr.get("headRefName") or "")
        if head and head not in protected_branches and head in all_remote_branches:
            matched_branches.add(head)
    for br in all_remote_branches:
        if br in protected_branches:
            continue
        br_l = br.lower()
        if scope in ("lab01", "all") and br_l.startswith("copilot/"):
            matched_branches.add(br)
        if scope in ("lab04", "all") and ("lab04" in br_l or "lab-04" in br_l):
            matched_branches.add(br)
        if scope in ("sdd", "all") and br_l.startswith(("sdd/", "openspec/")):
            matched_branches.add(br)

    if not matched_issues and not matched_prs and not matched_branches:
        print(f"ℹ️  远端仓库 {repo} 中未发现匹配 {scope} 的待清理实验 Issue、PR 或临时分支。")
        return

    print(f"发现匹配项：PR {len(matched_prs)} 个 | Issue {len(matched_issues)} 个 | 远端临时分支 {len(matched_branches)} 个")
    for pr in matched_prs:
        print(f"  • PR #{pr['number']}: {pr['title']} (branch: {pr['headRefName']})")
    for issue in matched_issues:
        print(f"  • Issue #{issue['number']}: {issue['title']}")
    for br in sorted(matched_branches):
        print(f"  • Remote branch: {br}")

    if dry_run:
        print("\n🔎 DRY-RUN 模式：以上项目仅作预览，未对 GitHub 远端做任何修改。")
        return

    for pr in matched_prs:
        num = str(pr["number"])
        res = subprocess.run(
            ["gh", "pr", "close", num, "--repo", repo, "--comment", "Closed by `ghcp-lab reset --cloud`."],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0:
            print(f"✅ 已关闭 PR #{num}")
        else:
            print(f"⚠️  关闭 PR #{num} 失败：{res.stderr.strip()}", file=sys.stderr)

    for br in sorted(matched_branches):
        encoded_ref = quote(br, safe="/")
        res = subprocess.run(
            ["gh", "api", "-X", "DELETE", f"repos/{repo}/git/refs/heads/{encoded_ref}"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0:
            print(f"✅ 已删除远端临时分支 {br}")
        else:
            print(f"⚠️  删除远端分支 {br} 失败：{res.stderr.strip()}", file=sys.stderr)

    for issue in matched_issues:
        num = str(issue["number"])
        res = subprocess.run(
            ["gh", "issue", "close", num, "--repo", repo, "--comment", "Closed by `ghcp-lab reset --cloud`."],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0:
            print(f"✅ 已关闭 Issue #{num}")
        else:
            print(f"⚠️  关闭 Issue #{num} 失败：{res.stderr.strip()}", file=sys.stderr)

    print(f"\n✅ 云端清理完成（保护默认分支 `{default_branch}` 未改动；GitHub 平台保留 Closed 历史记录）。")


def _parse_reset_args(raw_args: list[str]) -> tuple[str, bool, bool, str | None]:
    target = ""
    cloud = False
    dry_run = False
    repo: str | None = None
    idx = 0
    while idx < len(raw_args):
        token = raw_args[idx]
        if token == "--cloud":
            cloud = True
        elif token == "--dry-run":
            dry_run = True
        elif token == "--repo":
            if idx + 1 >= len(raw_args):
                print("Usage: --repo requires <owner>/<repo>", file=sys.stderr)
                sys.exit(1)
            repo = raw_args[idx + 1]
            idx += 1
        elif token.startswith("--repo="):
            repo = token.split("=", 1)[1]
        elif token.startswith("-"):
            print(
                f"Unknown option for reset: {token}\n"
                "Usage: uv run ghcp-lab reset [lab01|lab02|lab03|lab04|lab05|sdd|all] [--cloud] [--dry-run] [--repo OWNER/REPO]",
                file=sys.stderr,
            )
            sys.exit(1)
        elif not target:
            target = token.lower()
        else:
            print(f"Unexpected argument: {token}", file=sys.stderr)
            sys.exit(1)
        idx += 1
    return target, cloud, dry_run, repo


def _load_active_context() -> dict[str, Any] | None:
    if not ACTIVE_STATE_FILE.exists():
        return None
    try:
        data = json.loads(ACTIVE_STATE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _save_active_context(lab: str, mounted_paths: list[str]) -> None:
    ACTIVE_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    payload = {"lab": lab, "paths": mounted_paths}
    ACTIVE_STATE_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _cleanup_empty_dirs(dirs: list[Path]) -> None:
    for d in dirs:
        try:
            if d.is_dir() and not any(d.iterdir()):
                d.rmdir()
        except OSError:
            pass


def _unmount_root_context(*, quiet: bool = False) -> str | None:
    state = _load_active_context()
    prev_lab = str(state.get("lab")) if state and state.get("lab") else None
    recorded = [str(p) for p in (state.get("paths") or [])] if state else []

    # Always remove recorded managed paths; also clean standard mounted subpaths safely.
    candidates: list[str] = list(dict.fromkeys(recorded))
    for rel in candidates:
        target = (ROOT / rel).resolve()
        if ROOT.resolve() not in target.parents:
            continue
        if target.is_dir() and not target.is_symlink():
            shutil.rmtree(target, ignore_errors=True)
        elif target.exists() or target.is_symlink():
            try:
                target.unlink()
            except OSError:
                pass

    if ACTIVE_STATE_FILE.exists():
        ACTIVE_STATE_FILE.unlink()

    _cleanup_empty_dirs(
        [
            ROOT / ".github" / "instructions",
            ROOT / ".github" / "skills",
            ROOT / ".github" / "agents",
            ROOT / ".github" / "hooks",
            ROOT / ".agents" / "skills",
            ROOT / ".agents",
            ROOT / ".vscode",
        ]
    )

    if not quiet:
        if prev_lab:
            print(f"✅ 已卸载根目录挂载的 `{prev_lab}` 实验定制，仓库根目录已恢复干净状态。")
        else:
            print("ℹ️  根目录当前未挂载任何实验定制。")
    return prev_lab


def _wrap_instruction_frontmatter(content: str, apply_to: str, note: str) -> str:
    stripped = content.lstrip()
    if stripped.startswith("---"):
        parts = stripped.split("---", 2)
        if len(parts) == 3:
            body = parts[2].lstrip("\r\n")
            return f'---\napplyTo: "{apply_to}"\n---\n\n> {note}\n\n{body}'
    return f'---\napplyTo: "{apply_to}"\n---\n\n> {note}\n\n{content}'


def _deploy_lab02_step(step: str) -> None:
    lab02_dir = ROOT / "labs/lab02-customization-skills-hooks"
    step_aliases = {
        "demo1-global": "task1-global",
        "demo1": "task1",
        "demo2": "task2",
        "demo4": "task4",
        "demo5": "task5",
    }
    normalized = step_aliases.get(step, step)
    step_files: dict[str, list[tuple[str, str]]] = {
        "task1-global": [("prep/copilot-instructions.md", ".github/copilot-instructions.md")],
        "task1": [
            ("prep/copilot-instructions.md", ".github/copilot-instructions.md"),
            ("prep/api.instructions.md", ".github/instructions/api.instructions.md"),
        ],
        "task2": [
            ("prep/skills/scaffold-feature/SKILL.md", ".github/skills/scaffold-feature/SKILL.md"),
            ("prep/skills/scaffold-feature/check_conventions.py", ".github/skills/scaffold-feature/check_conventions.py"),
        ],
        "task4": [("prep/security-reviewer.agent.md", ".github/agents/security-reviewer.agent.md")],
        "task5": [
            ("prep/hooks/guardrails.json", ".github/hooks/guardrails.json"),
            ("prep/hooks/guard_tools.py", ".github/hooks/guard_tools.py"),
        ],
    }
    if normalized == "all":
        pairs = [pair for key in ("task1", "task2", "task4", "task5") for pair in step_files[key]]
    elif normalized in step_files:
        pairs = step_files[normalized]
    else:
        print(
            f"Unknown Lab 02 step: {step}. Supported: task1-global | task1 | task2 | task4 | task5 | all",
            file=sys.stderr,
        )
        sys.exit(1)

    for src_rel, dst_rel in pairs:
        dst = lab02_dir / dst_rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(lab02_dir / src_rel, dst)
    print(f"✅ 已将 Lab 02 `{normalized}` 定制文件部署到 labs/lab02-customization-skills-hooks/.github/")


def _mount_lab02_to_root(step: str | None) -> None:
    if step:
        _deploy_lab02_step(step)

    _unmount_root_context(quiet=True)
    lab02_gh = ROOT / "labs/lab02-customization-skills-hooks/.github"
    mounted: list[str] = []

    global_src = lab02_gh / "copilot-instructions.md"
    if global_src.exists():
        dst_rel = ".github/instructions/lab02-global.instructions.md"
        dst = ROOT / dst_rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        wrapped = _wrap_instruction_frontmatter(
            global_src.read_text(encoding="utf-8"),
            "**",
            "Mounted from `labs/lab02-customization-skills-hooks/.github/copilot-instructions.md` via `ghcp-lab use lab02`.",
        )
        dst.write_text(wrapped, encoding="utf-8")
        mounted.append(dst_rel)

    api_src = lab02_gh / "instructions/api.instructions.md"
    if api_src.exists():
        dst_rel = ".github/instructions/lab02-api.instructions.md"
        dst = ROOT / dst_rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        wrapped = _wrap_instruction_frontmatter(
            api_src.read_text(encoding="utf-8"),
            "**/api/**",
            "Mounted from `labs/lab02-customization-skills-hooks/.github/instructions/api.instructions.md` via `ghcp-lab use lab02`.",
        )
        dst.write_text(wrapped, encoding="utf-8")
        mounted.append(dst_rel)

    skill_src = lab02_gh / "skills/scaffold-feature"
    if skill_src.is_dir():
        dst_rel = ".github/skills/scaffold-feature"
        dst = ROOT / dst_rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(skill_src, dst, dirs_exist_ok=True)
        mounted.append(dst_rel)

    agent_src = lab02_gh / "agents/security-reviewer.agent.md"
    if agent_src.exists():
        dst_rel = ".github/agents/security-reviewer.agent.md"
        dst = ROOT / dst_rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(agent_src, dst)
        mounted.append(dst_rel)

    hooks_src = lab02_gh / "hooks"
    if hooks_src.is_dir() and any(hooks_src.iterdir()):
        dst_rel = ".github/hooks"
        dst = ROOT / dst_rel
        dst.mkdir(parents=True, exist_ok=True)
        for item in sorted(hooks_src.iterdir()):
            if item.is_file():
                shutil.copy2(item, dst / item.name)
                mounted.append(f"{dst_rel}/{item.name}")

    if not mounted:
        print("ℹ️  Lab 02 当前处于干净 Before 状态（labs/lab02-customization-skills-hooks/.github/ 为空），根目录未挂载额外规则。")
        print("   提示：按步骤手动复制规则后再执行 `uv run ghcp-lab use lab02`，或直接运行：")
        print("         uv run ghcp-lab use lab02 --step task1-global | task1 | task2 | task4 | task5 | all")
        return

    _save_active_context("lab02", mounted)
    print("✅ 已将 Lab 02 当前启用的定制层挂载到仓库根目录（无需重开 VS Code 窗口）：")
    for p in mounted:
        print(f"   • {p}")
    print("\n💡 提示：在当前 VS Code 根目录窗口按 Ctrl/Cmd+Shift+P → `Chat: Open Customizations` 即可直接看到已加载的项。")
    print("   做完 Lab 02 后运行 `uv run ghcp-lab use none`（或 `uv run ghcp-lab reset lab02`）即可一键卸载。")


def _mount_lab03_to_root() -> None:
    _unmount_root_context(quiet=True)
    # Also remove any leftover .vscode/mcp.json from earlier mounts/migrations to avoid duplicate entries.
    legacy_vscode_mcp = ROOT / ".vscode/mcp.json"
    if legacy_vscode_mcp.exists():
        legacy_vscode_mcp.unlink()
        _cleanup_empty_dirs([ROOT / ".vscode"])

    mounted: list[str] = []
    server_script = "labs/lab03-mcp-server-and-tools/src/server.py"
    # Use the active workspace venv Python directly so Copilot Agent Host can spawn the MCP server
    # even when non-interactive PATH does not include ~/.local/bin/uv.
    python_exe = sys.executable

    mcp_json = {
        "mcpServers": {
            "enterprise-ops": {
                "type": "local",
                "command": python_exe,
                "args": [server_script],
                "tools": ["*"],
            }
        }
    }

    (ROOT / ".mcp.json").write_text(json.dumps(mcp_json, indent=2) + "\n", encoding="utf-8")
    mounted.append(".mcp.json")

    _save_active_context("lab03", mounted)
    print("✅ 已将 Lab 03 企业 MCP Server (`enterprise-ops`) 挂载到仓库根目录（无需重开 VS Code 窗口）：")
    for p in mounted:
        print(f"   • {p}  (command: {python_exe} {server_script})")
    print("\n💡 提示：在当前 VS Code 窗口打开 `Chat: Open Customizations → MCP Servers` 点击 Start 即可启动。")
    print("   做完 Lab 03 后运行 `uv run ghcp-lab use none` 即可一键卸载。")


def _mount_sdd_to_root() -> None:
    _unmount_root_context(quiet=True)
    sdd_dir = ROOT / "SDD"
    mounted: list[str] = []

    sdd_instr = sdd_dir / ".github/copilot-instructions.md"
    if sdd_instr.exists():
        dst_rel = ".github/instructions/sdd-constitution.instructions.md"
        dst = ROOT / dst_rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        wrapped = _wrap_instruction_frontmatter(
            sdd_instr.read_text(encoding="utf-8"),
            "**",
            "Mounted from `SDD/.github/copilot-instructions.md` via `ghcp-lab use sdd`. Note: SDD artifacts live under `SDD/`.",
        )
        dst.write_text(wrapped, encoding="utf-8")
        mounted.append(dst_rel)

    sdd_skills = sdd_dir / ".github/skills"
    if sdd_skills.is_dir():
        for skill_dir in sorted(sdd_skills.iterdir()):
            if skill_dir.is_dir():
                dst_rel = f".github/skills/{skill_dir.name}"
                shutil.copytree(skill_dir, ROOT / dst_rel, dirs_exist_ok=True)
                mounted.append(dst_rel)

    sdd_agent_skills = sdd_dir / ".agents/skills"
    if sdd_agent_skills.is_dir():
        for item in sorted(sdd_agent_skills.iterdir()):
            dst_rel = f".agents/skills/{item.name}"
            dst = ROOT / dst_rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if item.is_dir():
                shutil.copytree(item, dst, dirs_exist_ok=True)
            else:
                shutil.copy2(item, dst)
            mounted.append(dst_rel)

    sdd_agents = sdd_dir / ".github/agents"
    if sdd_agents.is_dir():
        for agent_file in sorted(sdd_agents.glob("*.agent.md")):
            dst_rel = f".github/agents/{agent_file.name}"
            dst = ROOT / dst_rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(agent_file, dst)
            mounted.append(dst_rel)

    _save_active_context("sdd", mounted)
    print("✅ 已将 SDD 专题的全部 OpenSpec Skills、自定义 Skills 与只读评审 Agent 挂载到仓库根目录（无需重开 VS Code 窗口）：")
    for p in mounted:
        print(f"   • {p}")
    print("\n💡 提示：现在可直接在当前 VS Code 窗口使用 `/grill-me`、`/sdd-apply-tdd`、`/sdd-verify` 与 `SDD Architect` / `SDD QA Auditor`。")
    print("   做完 SDD 专题后运行 `uv run ghcp-lab use none` 即可一键卸载。")


def _handle_use_command(raw_args: list[str]) -> None:
    target = ""
    step: str | None = None
    idx = 0
    while idx < len(raw_args):
        token = raw_args[idx]
        if token == "--step":
            if idx + 1 >= len(raw_args):
                print("Usage: --step requires a value (task1-global|task1|task2|task4|task5|all)", file=sys.stderr)
                sys.exit(1)
            step = raw_args[idx + 1].lower()
            idx += 1
        elif token.startswith("--step="):
            step = token.split("=", 1)[1].lower()
        elif token.startswith("-"):
            print(
                f"Unknown option for use: {token}\n"
                "Usage: uv run ghcp-lab use <lab02|lab03|sdd|none|status> [--step task1-global|task1|task2|task4|task5|all]",
                file=sys.stderr,
            )
            sys.exit(1)
        elif not target:
            target = token.lower()
        else:
            print(f"Unexpected argument: {token}", file=sys.stderr)
            sys.exit(1)
        idx += 1

    if target in ("", "status"):
        state = _load_active_context()
        if not state:
            print("ℹ️  当前仓库根目录未挂载任何实验专属定制（处于默认干净状态）。")
            print("   可用命令：uv run ghcp-lab use <lab02|lab03|sdd|none>")
            return
        print(f"📌 当前根目录已挂载实验上下文：{state.get('lab')}")
        for p in state.get("paths") or []:
            print(f"   • {p}")
        return

    if target in ("none", "off", "clear"):
        _unmount_root_context(quiet=False)
        return
    if target == "lab02":
        _mount_lab02_to_root(step)
        return
    if target == "lab03":
        _mount_lab03_to_root()
        return
    if target == "sdd":
        _mount_sdd_to_root()
        return

    print(
        f"Unknown use target: {target}. Supported: lab02 | lab03 | sdd | none | status",
        file=sys.stderr,
    )
    sys.exit(1)


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    action = args[0] if args else "verify"

    if action == "use":
        _handle_use_command(args[1:])
        return

    if action == "preview":
        target = args[1].lower() if len(args) > 1 else ""
        if target not in PREVIEW_MAP:
            print(
                "Usage: uv run ghcp-lab preview <lab01|lab02|lab03|lab04|lab05|sdd> [--port PORT]",
                file=sys.stderr,
            )
            sys.exit(1)
        label, proj_dir, _port = PREVIEW_MAP[target]
        extra = args[2:]
        run_step(label, proj_dir, [sys.executable, "scripts/demo_ui.py", *extra])
        return

    if action == "stop-preview":
        target = args[1].lower() if len(args) > 1 else "all"
        _stop_preview_servers(target)
        return

    if action == "sdd-compare":
        run_step(
            "SDD vs Vibe Coding Scorecard",
            ROOT / "SDD",
            [sys.executable, "-m", "evaluator.compare"],
        )
        return

    if action == "lab02-apply":
        run_step(
            "Apply Lab 02 Customizations",
            ROOT / "labs/lab02-customization-skills-hooks",
            [sys.executable, "scripts/apply_all.py"],
        )
        state = _load_active_context()
        if state and state.get("lab") == "lab02":
            _mount_lab02_to_root(None)
        return

    if action == "lab02-reset":
        run_step(
            "Reset Lab 02 Customizations",
            ROOT / "labs/lab02-customization-skills-hooks",
            [sys.executable, "scripts/reset_demo.py"],
        )
        state = _load_active_context()
        if state and state.get("lab") == "lab02":
            _unmount_root_context(quiet=False)
        return

    if action == "reset":
        target, cloud, dry_run, explicit_repo = _parse_reset_args(args[1:])
        git_reset_labs: dict[str, tuple[str, Path, list[str]]] = {
            "lab01": ("Lab 01", ROOT / "labs/lab01-agent-plan-and-autopilot", ["src", "tests"]),
            "lab03": ("Lab 03", ROOT / "labs/lab03-mcp-server-and-tools", ["src", "tests"]),
            "lab04": ("Lab 04", ROOT / "labs/lab04-testing-security-and-review", ["src", "tests"]),
            "lab05": ("Lab 05", ROOT / "labs/lab05-enterprise-governance-and-capstone", ["src", "tests"]),
        }
        valid_targets = {"", "lab01", "lab02", "lab03", "lab04", "lab05", "sdd", "all"}
        if target not in valid_targets:
            print(
                f"Unknown reset target: {target}. Supported: lab01 | lab02 | lab03 | lab04 | lab05 | sdd | all",
                file=sys.stderr,
            )
            sys.exit(1)

        def _reset_git_lab(key: str) -> None:
            label, proj_dir, subdirs = git_reset_labs[key]
            if dry_run:
                print(f"🔎 DRY-RUN 本地预览：将还原 {proj_dir.relative_to(ROOT)} 下的 {', '.join(subdirs)}")
                return
            run_step(f"Reset · {label} (restore tracked code)", proj_dir, ["git", "checkout", "--", *subdirs])
            run_step(f"Reset · {label} (remove extra files)", proj_dir, ["git", "clean", "-fd", *subdirs])

        def _reset_lab02() -> None:
            proj_dir = ROOT / "labs/lab02-customization-skills-hooks"
            if dry_run:
                print(f"🔎 DRY-RUN 本地预览：将还原 {proj_dir.relative_to(ROOT)} 的 .github/ 定制与 src/api/tests/docs")
                return
            run_step("Reset · Lab 02 Customization", proj_dir, [sys.executable, "scripts/reset_demo.py"])
            run_step("Reset · Lab 02 (restore src/api/tests/docs)", proj_dir, ["git", "checkout", "--", "src", "api", "tests", "docs"])
            run_step("Reset · Lab 02 (clean extra files)", proj_dir, ["git", "clean", "-fd", "src", "api", "tests", "docs"])

        def _reset_sdd() -> None:
            if dry_run:
                print("🔎 DRY-RUN 本地预览：将重置 SDD/playground/")
                return
            run_step("Reset · SDD Playground", ROOT / "SDD", [sys.executable, "scripts/reset_playground.py"])

        if target == "":
            if dry_run:
                print("🔎 DRY-RUN 本地预览：将还原 Lab 02 定制态并重置 SDD/playground/")
            else:
                run_step(
                    "Reset · Lab 02 Customization",
                    ROOT / "labs/lab02-customization-skills-hooks",
                    [sys.executable, "scripts/reset_demo.py"],
                )
                _reset_sdd()
                _unmount_root_context(quiet=False)
            if cloud:
                _reset_cloud_resources("all", dry_run=dry_run, explicit_repo=explicit_repo)
            if not dry_run:
                print('\n✅ Reset Lab 02 demo state & SDD/playground/ cleanly!')
                print('   Tip: run `uv run ghcp-lab reset lab01` (or `all --cloud`) to also reset code edits / cloud PRs.')
            return

        if target in git_reset_labs:
            _reset_git_lab(target)
        elif target == "lab02":
            _reset_lab02()
        elif target == "sdd":
            _reset_sdd()
        elif target == "all":
            _reset_git_lab("lab01")
            _reset_lab02()
            _reset_git_lab("lab03")
            _reset_git_lab("lab04")
            _reset_git_lab("lab05")
            _reset_sdd()

        if not dry_run:
            state = _load_active_context()
            if state and (target == "all" or state.get("lab") == target):
                _unmount_root_context(quiet=False)

        if cloud:
            _reset_cloud_resources(target, dry_run=dry_run, explicit_repo=explicit_repo)

        if not dry_run:
            print(f'\n✅ Reset "{target}"{" + cloud" if cloud else ""} completed cleanly!')
        return

    if action not in ("test", "verify"):
        print(
            f"Unknown action: {action}. Supported: verify | test | use | reset | sdd-compare | preview | stop-preview | lab02-apply | lab02-reset",
            file=sys.stderr,
        )
        sys.exit(1)

    for project in PROJECTS:
        proj_dir = ROOT / str(project["dir"])
        if not (proj_dir / "pyproject.toml").exists():
            print(f"❌ Missing pyproject.toml in {project['dir']}", file=sys.stderr)
            sys.exit(1)
        cmds = project[action]
        assert isinstance(cmds, list)
        for cmd in cmds:
            run_step(f"{action.title()} · {project['name']}", proj_dir, cmd)

    print(f'\n✅ All "{action}" checks completed cleanly across GHCP_Lab!')


if __name__ == "__main__":
    main()
