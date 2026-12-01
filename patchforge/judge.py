"""Judge verification runner for PatchForge submission manifests."""

from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from patchforge.baseline import build_image
from patchforge.harbor_runner import run_harbor_lint, run_harbor_trial
from patchforge.report import _hash_tree
from patchforge.spec import load_spec


def _verify_package_hashes(
    pkg: dict[str, Any],
    base_commit: str,
    root_dir: Path,
) -> tuple[bool, str]:
    """Verify spec, task tree, and optional evidence hashes against manifest entry."""
    pkg_id = str(pkg.get("id", "")).strip()
    if not pkg_id:
        return False, "manifest entry missing id"
    spec_dir = root_dir / "specs" / pkg_id
    spec_json_path = spec_dir / "spec.json"
    task_dir = root_dir / "tasks" / pkg_id
    if not spec_json_path.is_file():
        return False, f"missing spec.json at {spec_json_path}"
    if not task_dir.is_dir():
        return False, f"missing task directory at {task_dir}"
    try:
        spec = load_spec(spec_json_path)
    except Exception as exc:
        return False, f"invalid spec.json for {pkg_id}: {exc}"
    if base_commit and spec.repo.base_commit != base_commit:
        return False, f"base_commit mismatch for {pkg_id}: {spec.repo.base_commit} != {base_commit}"

    actual_spec_sha = hashlib.sha256(spec_json_path.read_bytes()).hexdigest()
    expected_spec_sha = pkg.get("spec_sha256")
    if expected_spec_sha and actual_spec_sha != expected_spec_sha:
        return False, f"spec_sha256 mismatch for {pkg_id}: {actual_spec_sha} != {expected_spec_sha}"

    actual_tree = _hash_tree(task_dir)
    expected_tree = pkg.get("task_tree_sha256")
    if isinstance(expected_tree, dict) and expected_tree:
        if actual_tree != expected_tree:
            return False, f"task_tree_sha256 mismatch for {pkg_id}"
    return True, "ok"


def check_agent_environment(
    task_dir: Path,
    task_id: str,
    test_file: str,
    log_cmd: Callable[[list[str]], None],
) -> tuple[bool, str]:
    """Build agent image and verify /work has neither solution.patch nor feature tests."""
    env_dir = task_dir / "environment"
    df_path = env_dir / "Dockerfile"
    if not df_path.is_file():
        return False, f"missing agent Dockerfile at {df_path}"
    tag = f"patchforge-{task_id}-agent"
    build_image(env_dir, df_path, tag, log_cmd)

    rel_test = test_file.lstrip("/")
    probe = (
        "import pathlib, sys; "
        "bad = []; "
        "for p in ['/work/solution.patch', '/solution', '/tests', f'/work/{sys.argv[1]}']: "
        "  if pathlib.Path(p).exists(): bad.append(p); "
        "print('CLEAN' if not bad else 'LEAK:' + ','.join(bad)); "
        "sys.exit(0 if not bad else 1)"
    )
    cmd = ["docker", "run", "--rm", tag, "python", "-c", probe, rel_test]
    log_cmd(cmd)
    res = subprocess.run(cmd, capture_output=True, text=True)
    out = (res.stdout + "\n" + res.stderr).strip()
    if res.returncode != 0:
        return False, f"agent environment leak check failed: {out}"
    return True, out


def _evaluate_breakdown(
    trial: dict[str, Any],
    mode: str,
    evidence_dir: Path,
) -> tuple[bool, dict[str, Any], str]:
    """Validate reward and score_breakdown.json for nop or oracle trial."""
    reward = trial.get("reward")
    bd_path = evidence_dir / mode / "score_breakdown.json"
    if not bd_path.is_file():
        return False, {}, f"{mode}: missing score_breakdown.json (reward={reward})"
    try:
        bd = json.loads(bd_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return False, {}, f"{mode}: unreadable score_breakdown.json: {exc}"
    if bd.get("crash"):
        return False, bd, f"{mode}: verifier crashed ({bd.get('reason', 'unknown')})"

    p2p_total = int(bd.get("p2p_total", 0))
    p2p_passed = int(bd.get("p2p_passed", 0))
    p2p_failed = bd.get("p2p_failed", [])
    f2p_total = int(bd.get("f2p_total", 0))
    f2p_passed = int(bd.get("f2p_passed", 0))

    if p2p_total <= 0 or p2p_failed or p2p_passed != p2p_total:
        return False, bd, f"{mode}: baseline regression failed ({p2p_passed}/{p2p_total}, failed={p2p_failed})"

    expected_reward = 0.0 if mode == "nop" else 1.0
    if reward != expected_reward:
        return False, bd, f"{mode}: expected reward={expected_reward}, got {reward}"
    if mode == "oracle" and (f2p_total <= 0 or f2p_passed != f2p_total):
        return False, bd, f"{mode}: feature tests failed ({f2p_passed}/{f2p_total})"
    if mode == "nop" and f2p_passed != 0:
        return False, bd, f"{mode}: expected 0 feature tests passing before patch, got {f2p_passed}/{f2p_total}"
    return True, bd, "ok"


def verify_manifest(
    manifest_path: Path,
    root_dir: Path,
    out_dir: Path,
    skip_agent_check: bool = False,
) -> tuple[int, dict[str, Any]]:
    """Verify all packages in a submission manifest and write concise raw evidence."""
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    packages = manifest.get("packages")
    if not isinstance(packages, list) or not packages:
        raise ValueError("Manifest contains no packages")
    base_commit = str(manifest.get("base_commit", ""))

    out_dir.mkdir(parents=True, exist_ok=True)
    cmd_log_path = out_dir / "commands.log"

    def log_cmd(cmd: list[str]) -> None:
        with cmd_log_path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(" ".join(cmd) + "\n")

    results: list[dict[str, Any]] = []
    all_ok = True

    for pkg in packages:
        pkg_id = str(pkg.get("id", ""))
        task_dir = root_dir / "tasks" / pkg_id
        pkg_out = out_dir / pkg_id
        pkg_harbor = pkg_out / "harbor"
        pkg_jobs = pkg_out / "jobs"
        entry: dict[str, Any] = {"id": pkg_id, "passed": False}

        ok_hash, hash_msg = _verify_package_hashes(pkg, base_commit, root_dir)
        if not ok_hash:
            all_ok = False
            entry["error"] = hash_msg
            results.append(entry)
            print(f"FAIL {pkg_id}: {hash_msg}")
            continue

        if not skip_agent_check:
            test_file = str(pkg.get("test_file", ""))
            ok_env, env_msg = check_agent_environment(task_dir, pkg_id, test_file, log_cmd)
            entry["agent_clean"] = ok_env
            if not ok_env:
                all_ok = False
                entry["error"] = env_msg
                results.append(entry)
                print(f"FAIL {pkg_id}: {env_msg}")
                continue
        else:
            entry["agent_clean"] = None

        lint_rc, lint_out = run_harbor_lint(task_dir, log_cmd)
        entry["lint_rc"] = lint_rc
        if lint_rc != 0:
            all_ok = False
            entry["error"] = f"harbor lint failed ({lint_rc}): {lint_out}"
            results.append(entry)
            print(f"FAIL {pkg_id}: {entry['error']}")
            continue

        nop_trial = run_harbor_trial(task_dir, "nop", "nop", pkg_jobs, pkg_harbor, log_cmd)
        ok_nop, nop_bd, nop_msg = _evaluate_breakdown(nop_trial, "nop", pkg_harbor)
        entry["nop"] = {
            "reward": nop_trial.get("reward"),
            "f2p_passed": nop_bd.get("f2p_passed"),
            "f2p_total": nop_bd.get("f2p_total"),
            "p2p_passed": nop_bd.get("p2p_passed"),
            "p2p_total": nop_bd.get("p2p_total"),
        }
        if not ok_nop:
            all_ok = False
            entry["error"] = nop_msg
            results.append(entry)
            print(f"FAIL {pkg_id}: {nop_msg}")
            continue

        oracle_trial = run_harbor_trial(task_dir, "oracle", "oracle", pkg_jobs, pkg_harbor, log_cmd)
        ok_oracle, oracle_bd, oracle_msg = _evaluate_breakdown(oracle_trial, "oracle", pkg_harbor)
        entry["oracle"] = {
            "reward": oracle_trial.get("reward"),
            "f2p_passed": oracle_bd.get("f2p_passed"),
            "f2p_total": oracle_bd.get("f2p_total"),
            "p2p_passed": oracle_bd.get("p2p_passed"),
            "p2p_total": oracle_bd.get("p2p_total"),
        }
        if not ok_oracle:
            all_ok = False
            entry["error"] = oracle_msg
            results.append(entry)
            print(f"FAIL {pkg_id}: {oracle_msg}")
            continue

        entry["passed"] = True
        results.append(entry)
        print(
            f"PASS {pkg_id}: "
            f"nop={entry['nop']['reward']} (f2p={entry['nop']['f2p_passed']}/{entry['nop']['f2p_total']}, "
            f"p2p={entry['nop']['p2p_passed']}/{entry['nop']['p2p_total']}) "
            f"oracle={entry['oracle']['reward']} (f2p={entry['oracle']['f2p_passed']}/{entry['oracle']['f2p_total']}, "
            f"p2p={entry['oracle']['p2p_passed']}/{entry['oracle']['p2p_total']}) "
            f"agent_clean={entry['agent_clean']}"
        )

    summary = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "manifest": str(manifest_path),
        "all_passed": all_ok,
        "passed_count": sum(1 for r in results if r.get("passed")),
        "total_count": len(results),
        "packages": results,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return (0 if all_ok else 1), summary
