"""Validation status policy and evidence reporting (V5) for PatchForge."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from patchforge.harbor_runner import find_harbor_exe
from patchforge.spec import TaskSpec


def _tool_version(cmd: list[str]) -> str:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True)
        return (res.stdout.strip() or res.stderr.strip()).splitlines()[0]
    except Exception as exc:
        return f"unknown ({exc})"


def evaluate_status(
    *,
    lint_exit: int,
    harbor_runs: list[dict[str, object]],
    replay_nop_1: dict[str, object],
    replay_nop_2: dict[str, object],
    replay_oracle_1: dict[str, object],
    replay_oracle_2: dict[str, object],
    network_control: dict[str, object],
    mutants: list[dict[str, object]],
) -> tuple[str, list[str]]:
    """Apply V5 acceptance policy and return (status, reasons)."""
    reasons: list[str] = []

    if lint_exit != 0:
        reasons.append(f"harbor lint exited {lint_exit}")

    for r in harbor_runs:
        expected = 0.0 if r["agent"] == "nop" else 1.0
        if r["exit_code"] != 0 or r["reward"] != expected:
            reasons.append(
                f"harbor {r['run']} ({r['agent']}): exit={r['exit_code']}, reward={r['reward']} (expected {expected})"
            )

    for label, rep, expected in [
        ("offline nop #1", replay_nop_1, 0.0),
        ("offline nop #2", replay_nop_2, 0.0),
        ("offline oracle #1", replay_oracle_1, 1.0),
        ("offline oracle #2", replay_oracle_2, 1.0),
    ]:
        if rep["exit_code"] != 0 or rep["reward"] != expected:
            reasons.append(f"{label}: exit={rep['exit_code']}, reward={rep['reward']} (expected {expected})")

    if not network_control.get("behaved"):
        reasons.append("offline network control failed to behave")

    if not mutants:
        reasons.append("no mutants defined")
    else:
        not_applied = [str(m["id"]) for m in mutants if not m["applied"]]
        survivors = [str(m["id"]) for m in mutants if m["applied"] and not m["killed"]]
        if not_applied:
            reasons.append(f"mutants NOT APPLIED: {', '.join(not_applied)}")
        if survivors:
            reasons.append(f"surviving mutants: {', '.join(survivors)}")

    return ("ACCEPTED" if not reasons else "REJECTED"), reasons


def write_validation_bundle(
    *,
    spec: TaskSpec,
    evidence_dir: Path,
    agent_image: str,
    agent_image_id: str,
    verifier_image: str,
    verifier_image_id: str,
    lint_exit: int,
    lint_output: str,
    harbor_runs: list[dict[str, object]],
    replay_nop_1: dict[str, object],
    replay_nop_2: dict[str, object],
    replay_oracle_1: dict[str, object],
    replay_oracle_2: dict[str, object],
    network_control: dict[str, object],
    mutants: list[dict[str, object]],
    manual_interventions: str = "none",
) -> tuple[str, list[str]]:
    """Write evidence/<id>/validation.json and evidence/<id>/validation.md."""
    status, reasons = evaluate_status(
        lint_exit=lint_exit,
        harbor_runs=harbor_runs,
        replay_nop_1=replay_nop_1,
        replay_nop_2=replay_nop_2,
        replay_oracle_1=replay_oracle_1,
        replay_oracle_2=replay_oracle_2,
        network_control=network_control,
        mutants=mutants,
    )

    harbor_ver = _tool_version([find_harbor_exe(), "--version"])
    docker_ver = _tool_version(["docker", "--version"])
    timestamp = datetime.now(timezone.utc).isoformat()

    payload = {
        "task_id": spec.id,
        "task_name": spec.name,
        "spec_sha256": spec.spec_sha256,
        "base_commit": spec.repo.base_commit,
        "harbor_version": harbor_ver,
        "docker_version": docker_ver,
        "images": {
            "agent": {"tag": agent_image, "id": agent_image_id},
            "verifier": {"tag": verifier_image, "id": verifier_image_id},
        },
        "lint": {"exit_code": lint_exit, "output": lint_output},
        "harbor_runs": harbor_runs,
        "offline_replay": {
            "nop_1": replay_nop_1,
            "nop_2": replay_nop_2,
            "oracle_1": replay_oracle_1,
            "oracle_2": replay_oracle_2,
        },
        "network_control": network_control,
        "mutants": mutants,
        "status": status,
        "reasons": reasons,
        "manual_interventions": manual_interventions,
        "timestamp_utc": timestamp,
    }

    evidence_dir.mkdir(parents=True, exist_ok=True)
    (evidence_dir / "validation.json").write_bytes((json.dumps(payload, indent=2) + "\n").encode("utf-8"))

    applied = sum(1 for m in mutants if m["applied"])
    killed = sum(1 for m in mutants if m["applied"] and m["killed"])
    md = [
        f"# Validation Report: {spec.id}",
        "",
        f"- **Status**: `{status}`",
        f"- **Reasons**: {', '.join(reasons) if reasons else 'none'}",
        f"- **Spec SHA-256**: `{spec.spec_sha256}`",
        f"- **Base Commit**: `{spec.repo.base_commit}`",
        f"- **Harbor Version**: `{harbor_ver}`",
        f"- **Docker Version**: `{docker_ver}`",
        f"- **Agent Image**: `{agent_image}` (`{agent_image_id}`)",
        f"- **Verifier Image**: `{verifier_image}` (`{verifier_image_id}`)",
        f"- **Timestamp (UTC)**: `{timestamp}`",
        f"- **MANUAL INTERVENTIONS**: {manual_interventions}",
        "",
        "## Harbor Runs",
        "| Run | Agent | Exit | Reward |",
        "|---|---|---|---|",
    ]
    for r in harbor_runs:
        md.append(f"| {r['run']} | {r['agent']} | {r['exit_code']} | {r['reward']} |")

    md.extend(
        [
            "",
            "## Offline Replay (`--network none`)",
            f"- `nop #1`: exit={replay_nop_1['exit_code']}, reward={replay_nop_1['reward']}",
            f"- `nop #2`: exit={replay_nop_2['exit_code']}, reward={replay_nop_2['reward']}",
            f"- `oracle #1`: exit={replay_oracle_1['exit_code']}, reward={replay_oracle_1['reward']}",
            f"- `oracle #2`: exit={replay_oracle_2['exit_code']}, reward={replay_oracle_2['reward']}",
            f"- Network control behaved: `{network_control.get('behaved')}`",
            "",
            f"## Mutation Results ({killed} / {applied} killed)",
            "| Mutant | Applied | Killed | Failing IDs |",
            "|---|---|---|---|",
        ]
    )
    for m in mutants:
        fids = ", ".join(m["failing_ids"]) if m["failing_ids"] else "-"
        md.append(f"| {m['id']} | {'yes' if m['applied'] else 'no'} | {'yes' if m['killed'] else 'no'} | {fids} |")

    (evidence_dir / "validation.md").write_bytes(("\n".join(md) + "\n").encode("utf-8"))
    return status, reasons
