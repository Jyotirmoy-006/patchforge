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


def _load_optional_json(path: Path) -> dict[str, object] | None:
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return None


def evaluate_status(
    *,
    spec: TaskSpec,
    lint_exit: int,
    harbor_runs: list[dict[str, object]],
    replay_nop_1: dict[str, object],
    replay_nop_2: dict[str, object],
    replay_oracle_1: dict[str, object],
    replay_oracle_2: dict[str, object],
    network_control: dict[str, object],
    mutants: dict[str, object],
) -> tuple[str, list[str], int]:
    """Apply V5 acceptance policy and return (status, reasons, equivalent_exception_count)."""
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

    auto_list: list[dict[str, object]] = list(mutants.get("auto", []))  # type: ignore[arg-type]
    targ_list: list[dict[str, object]] = list(mutants.get("targeted", []))  # type: ignore[arg-type]
    all_muts = auto_list + targ_list

    equiv_count = 0
    if not all_muts:
        reasons.append("no mutants defined")
    else:
        not_applied = [str(m["id"]) for m in all_muts if not m["applied"]]
        survivors: list[str] = []
        for m in all_muts:
            if m["applied"] and not m["killed"]:
                mid = str(m["id"])
                if mid in spec.equivalent_mutants:
                    equiv_count += 1
                else:
                    survivors.append(mid)
        if not_applied:
            reasons.append(f"mutants NOT APPLIED: {', '.join(not_applied)}")
        if survivors:
            reasons.append(f"surviving mutants: {', '.join(survivors)}")

    return ("ACCEPTED" if not reasons else "REJECTED"), reasons, equiv_count


def format_mutation_summary(mutants: dict[str, object]) -> str:
    """Format automatic and targeted mutation tables, counts, per-operator rates, and cap."""
    ac: dict[str, object] = dict(mutants.get("auto_counts", {}))  # type: ignore[arg-type]
    tc: dict[str, object] = dict(mutants.get("targeted_counts", {}))  # type: ignore[arg-type]
    per_op: dict[str, dict[str, object]] = dict(mutants.get("per_operator", {}))  # type: ignore[arg-type]
    auto_list: list[dict[str, object]] = list(mutants.get("auto", []))  # type: ignore[arg-type]
    targ_list: list[dict[str, object]] = list(mutants.get("targeted", []))  # type: ignore[arg-type]

    lines: list[str] = [
        f"AUTO MUTANTS: generated={ac.get('generated', 0)}, invalid={ac.get('invalid', 0)}, "
        f"valid={ac.get('valid', 0)}, cap={ac.get('cap', 60)}, k={ac.get('k', 1)}, "
        f"selected={ac.get('selected', 0)}, applied={ac.get('applied', 0)}, "
        f"killed={ac.get('killed', 0)}, survived={ac.get('survived', 0)}",
        "PER-OPERATOR RATES:",
        "| Operator | Generated | Invalid | Applied | Killed | Survived | Kill Rate |",
        "|---|---|---|---|---|---|---|",
    ]
    for op, stats in sorted(per_op.items()):
        app = int(stats.get("applied", 0))
        kil = int(stats.get("killed", 0))
        rate = f"{(100.0 * kil / app):.1f}%" if app > 0 else "n/a"
        lines.append(
            f"| {op} | {stats.get('generated', 0)} | {stats.get('invalid', 0)} | "
            f"{app} | {kil} | {stats.get('survived', 0)} | {rate} |"
        )

    lines.extend(
        [
            "",
            f"AUTO MUTANT TABLE ({ac.get('killed', 0)} / {ac.get('applied', 0)} killed):",
            "| ID | Operator | Site | Old | New | Applied | Killed | Failing IDs |",
            "|---|---|---|---|---|---|---|---|",
        ]
    )
    for m in auto_list:
        site = f"{m.get('file')}:{m.get('line')}:{m.get('col')}"
        fids = ", ".join(m["failing_ids"]) if m["failing_ids"] else "-"  # type: ignore[arg-type]
        old_s = str(m.get("old_text", "")).replace("|", "\\|").replace("\n", "\\n")
        new_s = str(m.get("new_text", "")).replace("|", "\\|").replace("\n", "\\n")
        lines.append(
            f"| {m['id']} | {m.get('operator')} | {site} | `{old_s}` | `{new_s}` | "
            f"{'yes' if m['applied'] else 'no'} | {'yes' if m['killed'] else 'no'} | {fids} |"
        )

    lines.extend(
        [
            "",
            f"TARGETED MUTANT TABLE ({tc.get('killed', 0)} / {tc.get('applied', 0)} killed):",
            "| ID | Applied | Killed | Failing IDs |",
            "|---|---|---|---|",
        ]
    )
    for m in targ_list:
        fids = ", ".join(m["failing_ids"]) if m["failing_ids"] else "-"  # type: ignore[arg-type]
        lines.append(
            f"| {m['id']} | {'yes' if m['applied'] else 'no'} | {'yes' if m['killed'] else 'no'} | {fids} |"
        )
    return "\n".join(lines)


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
    mutants: dict[str, object],
    timings: dict[str, object],
    manual_interventions: str | None = None,
) -> tuple[str, list[str]]:
    """Write evidence/<id>/validation.json and evidence/<id>/validation.md."""
    status, reasons, equiv_count = evaluate_status(
        spec=spec,
        lint_exit=lint_exit,
        harbor_runs=harbor_runs,
        replay_nop_1=replay_nop_1,
        replay_nop_2=replay_nop_2,
        replay_oracle_1=replay_oracle_1,
        replay_oracle_2=replay_oracle_2,
        network_control=network_control,
        mutants=mutants,
    )

    upstream_info = _load_optional_json(evidence_dir / "upstream.json")
    audit_info = _load_optional_json(evidence_dir / "audit.json")
    pkg_timings = _load_optional_json(evidence_dir / "package_timings.json")

    if manual_interventions is None:
        if upstream_info and upstream_info.get("skipped"):
            manual_interventions = str(upstream_info.get("manual_intervention") or "upstream gate skipped by flag")
        else:
            manual_interventions = "none"

    all_timings: dict[str, object] = {}
    if pkg_timings:
        all_timings.update(pkg_timings)
    all_timings.update(timings)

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
        "upstream": upstream_info,
        "instruction_audit": audit_info,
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
        "equivalent_mutants": spec.equivalent_mutants,
        "equivalent_exceptions_count": equiv_count,
        "timings_sec": all_timings,
        "status": status,
        "reasons": reasons,
        "manual_interventions": manual_interventions,
        "timestamp_utc": timestamp,
    }

    evidence_dir.mkdir(parents=True, exist_ok=True)
    (evidence_dir / "validation.json").write_bytes((json.dumps(payload, indent=2) + "\n").encode("utf-8"))

    reasons_line = ", ".join(reasons) if reasons else "none"
    reasons_line += f" (equivalent exceptions: {equiv_count})"

    md = [
        f"# Validation Report: {spec.id}",
        "",
        f"- **Status**: `{status}`",
        f"- **Reasons**: {reasons_line}",
        f"- **Spec SHA-256**: `{spec.spec_sha256}`",
        f"- **Base Commit**: `{spec.repo.base_commit}`",
        f"- **Harbor Version**: `{harbor_ver}`",
        f"- **Docker Version**: `{docker_ver}`",
        f"- **Agent Image**: `{agent_image}` (`{agent_image_id}`)",
        f"- **Verifier Image**: `{verifier_image}` (`{verifier_image_id}`)",
        f"- **Timestamp (UTC)**: `{timestamp}`",
        f"- **MANUAL INTERVENTIONS**: {manual_interventions}",
        "",
        "## Stage Timings (seconds)",
        "| Stage | Duration (s) |",
        "|---|---|",
    ]
    for k, v in all_timings.items():
        if isinstance(v, dict):
            for sk, sv in v.items():
                md.append(f"| {k}.{sk} | {sv} |")
        else:
            md.append(f"| {k} | {v} |")

    if upstream_info is not None:
        md.extend(
            [
                "",
                "## Upstream Gate",
                f"- **Skipped**: `{upstream_info.get('skipped')}`",
                f"- **Upstream HEAD**: `{upstream_info.get('upstream_head')}` ({upstream_info.get('upstream_date')})",
                f"- **Newest Tag**: `{upstream_info.get('newest_tag')}`",
                f"- **Checked Refs**: `{upstream_info.get('checked_refs')}`",
            ]
        )

    if audit_info is not None:
        md.extend(
            [
                "",
                "## Instruction Audit",
                f"- **Passed**: `{audit_info.get('passed')}`",
                f"- **Found**: `{audit_info.get('found')}`",
                f"- **Missing**: `{audit_info.get('missing')}`",
            ]
        )

    md.extend(
        [
            "",
            "## Harbor Runs",
            "| Run | Agent | Exit | Reward | Duration (s) |",
            "|---|---|---|---|---|",
        ]
    )
    for r in harbor_runs:
        md.append(f"| {r['run']} | {r['agent']} | {r['exit_code']} | {r['reward']} | {r.get('duration_sec', '-')} |")

    md.extend(
        [
            "",
            "## Offline Replay (`--network none`)",
            f"- `nop #1`: exit={replay_nop_1['exit_code']}, reward={replay_nop_1['reward']}, duration={replay_nop_1.get('duration_sec', '-')}s",
            f"- `nop #2`: exit={replay_nop_2['exit_code']}, reward={replay_nop_2['reward']}, duration={replay_nop_2.get('duration_sec', '-')}s",
            f"- `oracle #1`: exit={replay_oracle_1['exit_code']}, reward={replay_oracle_1['reward']}, duration={replay_oracle_1.get('duration_sec', '-')}s",
            f"- `oracle #2`: exit={replay_oracle_2['exit_code']}, reward={replay_oracle_2['reward']}, duration={replay_oracle_2.get('duration_sec', '-')}s",
            f"- Network control behaved: `{network_control.get('behaved')}`",
            "",
            "## Mutation Results",
            format_mutation_summary(mutants),
            "",
            "## EQUIVALENT MUTANT EXCEPTIONS",
        ]
    )
    if spec.equivalent_mutants:
        for mid, just in spec.equivalent_mutants.items():
            md.append(f"- `{mid}`: {just}")
    else:
        md.append("- none")

    (evidence_dir / "validation.md").write_bytes(("\n".join(md) + "\n").encode("utf-8"))
    return status, reasons
