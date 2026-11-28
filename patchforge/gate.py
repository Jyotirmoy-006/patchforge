"""Pre-packaging deterministic gates (P1 and P2) for PatchForge."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Callable


class GateError(RuntimeError):
    """Raised when a packaging gate rejects a spec or repository state."""

    def __init__(self, gate_name: str, reason: str) -> None:
        self.gate_name = gate_name
        self.reason = reason
        super().__init__(f"[{gate_name}] {reason}")


def _git(repo_dir: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo_dir), *args],
        capture_output=True,
        text=True,
    )


def check_clone(repo_dir: Path, base_commit: str) -> None:
    """P1: Verify clone HEAD matches base_commit and working tree is clean."""
    if not repo_dir.is_dir():
        raise GateError("clone_missing", f"Repository directory not found: {repo_dir}")

    head_res = _git(repo_dir, "rev-parse", "HEAD")
    if head_res.returncode != 0:
        raise GateError("clone_git_error", head_res.stderr.strip() or "git rev-parse HEAD failed")
    head = head_res.stdout.strip()
    if head != base_commit:
        raise GateError(
            "base_commit_mismatch",
            f"Clone HEAD {head} does not match spec.repo.base_commit {base_commit}",
        )

    status_res = _git(repo_dir, "status", "--porcelain")
    if status_res.returncode != 0:
        raise GateError("clone_git_error", status_res.stderr.strip() or "git status failed")
    if status_res.stdout.strip():
        raise GateError("clone_dirty", f"Clone has uncommitted changes:\n{status_res.stdout.strip()}")


def check_patch_paths(patch_text: str) -> list[str]:
    """P2a: Ensure every modified/added file in solution.patch starts with src/."""
    paths: list[str] = []
    for line in patch_text.splitlines():
        m = re.match(r"^diff --git a/(.+?) b/(.+)$", line)
        if m:
            a_path, b_path = m.group(1), m.group(2)
            for p in (a_path, b_path):
                if not p.startswith("src/"):
                    raise GateError(
                        "path_outside_src",
                        f"Patch touches '{p}', which is outside src/",
                    )
            paths.append(b_path)
    if not paths:
        raise GateError("empty_patch", "Patch contains no diff --git headers")
    return paths


def check_new_tests_absent(repo_dir: Path, base_commit: str, test_names: list[str]) -> None:
    """P2b: Ensure none of the new test files exist at base_commit."""
    for name in test_names:
        rel = f"tests/{name}"
        res = _git(repo_dir, "ls-tree", "-r", "--name-only", base_commit, "--", rel)
        if res.returncode != 0:
            raise GateError("git_ls_tree_error", res.stderr.strip() or "git ls-tree failed")
        if res.stdout.strip():
            raise GateError(
                "test_already_exists",
                f"Test file '{rel}' already exists at {base_commit}",
            )


def check_public_names_unused(repo_dir: Path, base_commit: str, public_names: list[str]) -> None:
    """P2c: Ensure none of public_names occur as identifiers in src/ at base_commit."""
    for name in public_names:
        res = _git(repo_dir, "grep", "-n", "-w", name, base_commit, "--", "src/")
        if res.returncode == 0 and res.stdout.strip():
            raise GateError(
                "public_name_exists",
                f"Public name '{name}' already exists in src/ at {base_commit}:\n{res.stdout.strip()}",
            )
        if res.returncode not in (0, 1):
            raise GateError("git_grep_error", res.stderr.strip() or "git grep failed")


def check_patch_applies(
    agent_image: str,
    patch_text: str,
    log_cmd: Callable[[list[str]], None],
) -> None:
    """P2d: Verify solution.patch applies cleanly inside the offline agent image."""
    cmd = ["docker", "run", "--rm", "-i", "--network", "none", agent_image, "git", "apply", "--check", "-"]
    log_cmd(cmd)
    res = subprocess.run(cmd, input=patch_text.encode("utf-8"), capture_output=True)
    if res.returncode != 0:
        err = res.stderr.decode("utf-8", errors="replace").strip()
        raise GateError("patch_does_not_apply", f"git apply --check failed: {err}")
