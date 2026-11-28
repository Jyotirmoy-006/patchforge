"""Harbor lint and run wrappers (V1 and V2) for PatchForge."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable


def find_harbor_exe() -> str:
    """Locate harbor executable in the active Python environment or PATH."""
    candidate = Path(sys.executable).parent / ("harbor.exe" if sys.platform == "win32" else "harbor")
    if candidate.is_file():
        return str(candidate)
    found = shutil.which("harbor")
    if found:
        return found
    raise FileNotFoundError("harbor executable not found in venv or PATH")


def run_harbor_lint(task_dir: Path, log_cmd: Callable[[list[str]], None]) -> tuple[int, str]:
    """V1: Run `harbor lint <task_dir>` and return (exit_code, output)."""
    harbor = find_harbor_exe()
    cmd = [harbor, "lint", str(task_dir)]
    log_cmd(cmd)
    res = subprocess.run(cmd, capture_output=True, text=True)
    out = (res.stdout + "\n" + res.stderr).strip()
    return res.returncode, out


def run_harbor_trial(
    task_dir: Path,
    agent: str,
    run_label: str,
    jobs_root: Path,
    evidence_harbor_dir: Path,
    log_cmd: Callable[[list[str]], None],
) -> dict[str, object]:
    """V2: Run `harbor run` for nop or oracle and copy evidence files."""
    harbor = find_harbor_exe()
    out_dir = jobs_root / run_label
    if out_dir.exists():
        shutil.rmtree(out_dir)

    cmd = [
        harbor,
        "run",
        "-p",
        str(task_dir),
        "-a",
        agent,
        "-k",
        "1",
        "-o",
        str(out_dir),
        "--no-delete",
        "-y",
    ]
    log_cmd(cmd)
    res = subprocess.run(cmd, capture_output=True, text=True)

    dst = evidence_harbor_dir / run_label
    dst.mkdir(parents=True, exist_ok=True)

    reward_val: float | None = None
    reward_files = list(out_dir.rglob("reward.txt")) if out_dir.exists() else []
    breakdown_files = list(out_dir.rglob("score_breakdown.json")) if out_dir.exists() else []
    job_dirs = [p for p in out_dir.iterdir() if p.is_dir()] if out_dir.exists() else []
    result_files = [d / "result.json" for d in job_dirs if (d / "result.json").is_file()]

    if reward_files:
        shutil.copy2(reward_files[0], dst / "reward.txt")
        try:
            reward_val = float(reward_files[0].read_text(encoding="utf-8").strip())
        except ValueError:
            reward_val = None
    if breakdown_files:
        shutil.copy2(breakdown_files[0], dst / "score_breakdown.json")
    if result_files:
        shutil.copy2(result_files[0], dst / "result.json")

    return {
        "run": run_label,
        "agent": agent,
        "exit_code": res.returncode,
        "reward": reward_val,
    }
