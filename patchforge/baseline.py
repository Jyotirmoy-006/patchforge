"""Baseline pass_to_pass caching and fail_to_pass derivation (P4 and P5)."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Callable

from patchforge.gate import GateError
from patchforge.spec import TaskSpec


def _write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(data, indent=2) + "\n").encode("utf-8"))


def build_image(
    context_dir: Path,
    dockerfile: Path,
    tag: str,
    log_cmd: Callable[[list[str]], None],
) -> str:
    """Build a Docker image and return its image ID."""
    if not dockerfile.is_file():
        raise FileNotFoundError(f"Dockerfile not found for {tag}: {dockerfile}")
    cmd = ["docker", "build", "-t", tag, "-f", str(dockerfile), str(context_dir)]
    log_cmd(cmd)
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 and "open Dockerfile: no such file or directory" in res.stderr and dockerfile.is_file():
        log_cmd(cmd)
        res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"docker build failed for {tag}:\n{res.stderr}\n{res.stdout}")
    id_cmd = ["docker", "image", "inspect", "--format", "{{.Id}}", tag]
    log_cmd(id_cmd)
    id_res = subprocess.run(id_cmd, capture_output=True, text=True, check=True)
    return id_res.stdout.strip()


def _parse_pytest_ra(text: str) -> tuple[set[str], set[str], set[str]]:
    """Return (passed_ids, failed_ids, errored_ids) from pytest -q -rA output."""
    passed: set[str] = set()
    failed: set[str] = set()
    errored: set[str] = set()
    for line in text.splitlines():
        if line.startswith("PASSED "):
            passed.add(line[len("PASSED ") :].rstrip())
        elif line.startswith("FAILED "):
            failed.add(line[len("FAILED ") :].split(" - ", 1)[0].strip())
        elif line.startswith("ERROR "):
            errored.add(line[len("ERROR ") :].split(" - ", 1)[0].strip())
    return passed, failed, errored


def _run_offline_pytest_base(agent_image: str, log_cmd: Callable[[list[str]], None]) -> list[str]:
    cmd = ["docker", "run", "--rm", "--network", "none", agent_image, "pytest", "-q", "-rA", "-p", "no:cacheprovider"]
    log_cmd(cmd)
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Baseline pytest failed (exit {res.returncode}):\n{res.stdout}\n{res.stderr}")
    passed, _, _ = _parse_pytest_ra(res.stdout)
    return sorted(passed)


def ensure_baseline(
    spec: TaskSpec,
    agent_image: str,
    cache_dir: Path,
    task_dir: Path,
    log_cmd: Callable[[list[str]], None],
) -> list[str]:
    """P4: Measure or verify cached baseline pass_to_pass list and write tests/pass_to_pass.json."""
    key_src = f"{spec.repo.base_commit}{spec.python_digest}{spec.pytest_version}".encode("utf-8")
    key = hashlib.sha256(key_src).hexdigest()[:16]
    cache_path = cache_dir / f"baseline-{key}.json"

    if cache_path.is_file():
        cached: list[str] = json.loads(cache_path.read_text(encoding="utf-8"))
        verified = _run_offline_pytest_base(agent_image, log_cmd)
        if verified != cached:
            raise GateError(
                "baseline_cache_mismatch",
                f"Cached baseline ({len(cached)}) differs from live run ({len(verified)})",
            )
        p2p = cached
    else:
        run1 = _run_offline_pytest_base(agent_image, log_cmd)
        run2 = _run_offline_pytest_base(agent_image, log_cmd)
        if run1 != run2:
            raise GateError(
                "baseline_nondeterministic",
                f"Two baseline runs differed ({len(run1)} vs {len(run2)})",
            )
        p2p = run1
        _write_json(cache_path, p2p)

    _write_json(task_dir / "tests" / "pass_to_pass.json", p2p)
    return p2p


def _run_feature_tests_in_container(
    agent_image: str,
    test_paths: list[Path],
    patch_text: str | None,
    log_cmd: Callable[[list[str]], None],
) -> tuple[int, set[str], set[str], set[str], str]:
    cmd = ["docker", "run", "-d", "--rm", "--network", "none", agent_image, "sleep", "120"]
    log_cmd(cmd)
    cid = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()
    try:
        for tp in test_paths:
            cp_cmd = ["docker", "exec", "-i", cid, "sh", "-c", f"cat > /work/tests/{tp.name}"]
            log_cmd(cp_cmd)
            subprocess.run(cp_cmd, input=tp.read_text(encoding="utf-8").encode("utf-8"), check=True)

        if patch_text is not None:
            ap_cmd = ["docker", "exec", "-i", cid, "git", "apply", "-"]
            log_cmd(ap_cmd)
            subprocess.run(ap_cmd, input=patch_text.encode("utf-8"), check=True)

        rel_tests = [f"tests/{tp.name}" for tp in test_paths]
        py_cmd = ["docker", "exec", cid, "pytest", "-q", "-rA", "-p", "no:cacheprovider", *rel_tests]
        log_cmd(py_cmd)
        res = subprocess.run(py_cmd, capture_output=True, text=True)
        combined = res.stdout
        if res.stderr and res.stderr.strip():
            combined = f"{res.stdout.rstrip()}\n[stderr]\n{res.stderr.strip()}\n" if res.stdout.strip() else res.stderr
        passed, failed, errored = _parse_pytest_ra(combined)
        return res.returncode, passed, failed, errored, combined
    finally:
        kill_cmd = ["docker", "kill", cid]
        log_cmd(kill_cmd)
        subprocess.run(kill_cmd, capture_output=True)


def _is_collection_failure(
    rc: int,
    passed: set[str],
    failed: set[str],
    errored: set[str],
    output: str,
) -> bool:
    """Return True if pytest aborted or errored during test collection."""
    low = output.lower()
    if rc == 2 or "error during collection" in low or "errors during collection" in low or "error collecting " in low:
        return True
    if errored and not passed and not failed and all("::" not in e for e in errored):
        return True
    return False


def _bound_pytest_excerpt(output: str, max_lines: int = 40, max_chars: int = 2500) -> str:
    lines = output.strip().splitlines()
    excerpt = "\n".join(lines[:max_lines])
    if len(excerpt) > max_chars:
        excerpt = excerpt[:max_chars] + "\n...[truncated]"
    return excerpt


def derive_fail_to_pass(
    spec: TaskSpec,
    agent_image: str,
    task_dir: Path,
    log_cmd: Callable[[list[str]], None],
) -> list[str]:
    """P5: Derive fail_to_pass.json from base-fail and patched-pass runs."""
    base_rc, base_passed, base_failed, base_errored, base_out = _run_feature_tests_in_container(
        agent_image, spec.test_paths, None, log_cmd
    )
    if base_passed:
        raise GateError(
            "passes_without_feature",
            f"Feature test(s) passed at base commit: {', '.join(sorted(base_passed))}",
        )
    if _is_collection_failure(base_rc, base_passed, base_failed, base_errored, base_out):
        excerpt = _bound_pytest_excerpt(base_out)
        raise GateError(
            "baseline_collection_failed",
            f"Feature test collection failed at base commit (rc={base_rc}).\n{excerpt}",
        )

    patch_text = spec.solution_patch_path.read_text(encoding="utf-8")
    rc, patch_passed, patch_failed, patch_errored, out = _run_feature_tests_in_container(
        agent_image, spec.test_paths, patch_text, log_cmd
    )
    if rc != 0 or patch_failed or patch_errored:
        bad = sorted(patch_failed | patch_errored)
        raise GateError(
            "oracle_feature_test_failed",
            f"Feature test(s) failed with solution.patch (rc={rc}): {', '.join(bad)}\n{out}",
        )

    base_node_failures = base_failed | {e for e in base_errored if "::" in e}
    f2p = sorted(base_node_failures & patch_passed)
    if not f2p:
        raise GateError("empty_fail_to_pass", "No fail_to_pass node ids derived")
    _write_json(task_dir / "tests" / "fail_to_pass.json", f2p)
    return f2p
