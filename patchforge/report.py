"""Validation status policy and evidence reporting (V5) for PatchForge."""

from __future__ import annotations

import ast
import hashlib
import json
import math
import platform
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


def _hash_tree(root: Path, *, skip_pycache: bool = False) -> dict[str, str]:
    if not root.is_dir():
        return {}
    out: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        if skip_pycache and ("__pycache__" in p.parts or p.suffix == ".pyc"):
            continue
        rel = p.relative_to(root).as_posix()
        out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def _collect_pipeline_provenance(repo_root: Path) -> dict[str, object]:
    commit_res = subprocess.run(["git", "-C", str(repo_root), "rev-parse", "HEAD"], capture_output=True, text=True)
    status_res = subprocess.run(["git", "-C", str(repo_root), "status", "--porcelain"], capture_output=True, text=True)
    return {
        "git_commit": commit_res.stdout.strip() if commit_res.returncode == 0 else "unknown",
        "dirty": bool(status_res.stdout.strip()) if status_res.returncode == 0 else True,
        "python_version": platform.python_version(),
        "patchforge_sha256": _hash_tree(repo_root / "patchforge", skip_pycache=True),
        "templates_sha256": _hash_tree(repo_root / "templates"),
    }


def is_allowed_mutant_excuse(
    mutant: dict[str, object],
    post_patch_sources: dict[str, str] | None = None,
) -> bool:
    """Allow excuses ONLY for str_const mutants inside self.fail(...) or raise ...(...)."""
    if mutant.get("operator") != "str_const":
        return False
    if post_patch_sources is None:
        return bool(mutant.get("in_error_msg", False))
    src = post_patch_sources.get(str(mutant.get("file", "")))
    if not src:
        return False
    line = int(mutant.get("line") or 0)
    col = int(mutant.get("col") or 0)
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return False

    def _in_span(node: ast.AST) -> bool:
        ln = getattr(node, "lineno", 0)
        eln = getattr(node, "end_lineno", 0)
        c = getattr(node, "col_offset", 0)
        ec = getattr(node, "end_col_offset", 0)
        return (ln, c) <= (line, col) <= (eln, ec)

    for node in ast.walk(tree):
        if isinstance(node, ast.Raise) and _in_span(node):
            return True
        if isinstance(node, ast.Call) and _in_span(node):
            func = node.func
            if isinstance(func, ast.Attribute) and func.attr == "fail" and isinstance(func.value, ast.Name) and func.value.id == "self":
                return True
    return False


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
    post_patch_sources: dict[str, str] | None = None,
) -> tuple[str, list[str], int, int, list[str]]:
    """Apply V5 acceptance policy and return (status, reasons, equiv_used, equiv_cap, equiv_warnings)."""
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

    auto_counts: dict[str, object] = dict(mutants.get("auto_counts", {}))  # type: ignore[arg-type]
    valid_auto = int(auto_counts.get("valid", len(auto_list)))  # type: ignore[arg-type]
    equiv_cap = min(5, math.floor(0.15 * valid_auto))

    equiv_count = 0
    equiv_warnings: list[str] = []
    by_id = {str(m["id"]): m for m in all_muts}

    if not all_muts:
        reasons.append("no mutants defined")
    else:
        not_applied = [str(m["id"]) for m in all_muts if not m["applied"]]
        survivors: list[str] = []
        disallowed_excuses: list[str] = []
        for m in all_muts:
            if m["applied"] and not m["killed"]:
                mid = str(m["id"])
                if mid in spec.equivalent_mutants:
                    if is_allowed_mutant_excuse(m, post_patch_sources):
                        equiv_count += 1
                    else:
                        disallowed_excuses.append(mid)
                else:
                    survivors.append(mid)
        if not_applied:
            reasons.append(f"mutants NOT APPLIED: {', '.join(not_applied)}")
        if disallowed_excuses:
            reasons.append(f"disallowed equivalent excuses: {', '.join(disallowed_excuses)}")
        if survivors:
            reasons.append(f"surviving mutants: {', '.join(survivors)}")
        if equiv_count > equiv_cap:
            reasons.append(f"equivalent exceptions exceed cap ({equiv_count} > {equiv_cap})")

    for k in sorted(spec.equivalent_mutants):
        if k not in by_id:
            equiv_warnings.append(f"equivalent_mutants key '{k}' matched no mutant")
        elif by_id[k].get("applied") and by_id[k].get("killed"):
            equiv_warnings.append(f"equivalent_mutants key '{k}' matched a killed mutant")

    return ("ACCEPTED" if not reasons else "REJECTED"), reasons, equiv_count, equiv_cap, equiv_warnings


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
            "| ID | Operator | Site | Old | New | Applied | Killed | Killed By | Failing IDs |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
    )
    for m in auto_list:
        site = f"{m.get('file')}:{m.get('line')}:{m.get('col')}"
        fids = ", ".join(m["failing_ids"]) if m["failing_ids"] else "-"  # type: ignore[arg-type]
        old_s = str(m.get("old_text", "")).replace("|", "\\|").replace("\n", "\\n")
        new_s = str(m.get("new_text", "")).replace("|", "\\|").replace("\n", "\\n")
        lines.append(
            f"| {m['id']} | {m.get('operator')} | {site} | `{old_s}` | `{new_s}` | "
            f"{'yes' if m['applied'] else 'no'} | {'yes' if m['killed'] else 'no'} | "
            f"{m.get('killed_by', 'none')} | {fids} |"
        )

    lines.extend(
        [
            "",
            f"TARGETED MUTANT TABLE ({tc.get('killed', 0)} / {tc.get('applied', 0)} killed):",
            "| ID | Applied | Killed | Killed By | Failing IDs |",
            "|---|---|---|---|---|",
        ]
    )
    for m in targ_list:
        fids = ", ".join(m["failing_ids"]) if m["failing_ids"] else "-"  # type: ignore[arg-type]
        lines.append(
            f"| {m['id']} | {'yes' if m['applied'] else 'no'} | {'yes' if m['killed'] else 'no'} | "
            f"{m.get('killed_by', 'none')} | {fids} |"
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
    status, reasons, equiv_count, equiv_cap, equiv_warnings = evaluate_status(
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

    repo_root = evidence_dir.parent.parent
    pipeline_prov = _collect_pipeline_provenance(repo_root)
    task_tree_sha256 = _hash_tree(repo_root / "tasks" / spec.id)

    harbor_ver = _tool_version([find_harbor_exe(), "--version"])
    docker_ver = _tool_version(["docker", "--version"])
    timestamp = datetime.now(timezone.utc).isoformat()

    payload = {
        "task_id": spec.id,
        "task_name": spec.name,
        "public_names": spec.public_names,
        "new_symbols": spec.new_symbols,
        "spec_sha256": spec.spec_sha256,
        "base_commit": spec.repo.base_commit,
        "harbor_version": harbor_ver,
        "docker_version": docker_ver,
        "pipeline": pipeline_prov,
        "task_tree_sha256": task_tree_sha256,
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
        "equivalent_cap": equiv_cap,
        "equivalent_warnings": equiv_warnings,
        "timings_sec": all_timings,
        "status": status,
        "reasons": reasons,
        "manual_interventions": manual_interventions,
        "timestamp_utc": timestamp,
    }

    evidence_dir.mkdir(parents=True, exist_ok=True)
    (evidence_dir / "validation.json").write_bytes((json.dumps(payload, indent=2) + "\n").encode("utf-8"))

    reasons_line = ", ".join(reasons) if reasons else "none"
    reasons_line += f" (equivalent exceptions: {equiv_count} / cap {equiv_cap})"

    pf_hashes: dict[str, str] = pipeline_prov["patchforge_sha256"]  # type: ignore[assignment]
    tpl_hashes: dict[str, str] = pipeline_prov["templates_sha256"]  # type: ignore[assignment]

    md = [
        f"# Validation Report: {spec.id}",
        "",
        f"- **Status**: `{status}`",
        f"- **Reasons**: {reasons_line}",
        f"- **Public Names**: `{spec.public_names}`",
        f"- **New Symbols**: `{spec.new_symbols}`",
        f"- **Spec SHA-256**: `{spec.spec_sha256}`",
        f"- **Base Commit**: `{spec.repo.base_commit}`",
        f"- **Harbor Version**: `{harbor_ver}`",
        f"- **Docker Version**: `{docker_ver}`",
        f"- **Pipeline Commit**: `{pipeline_prov['git_commit']}` (dirty=`{pipeline_prov['dirty']}`, python=`{pipeline_prov['python_version']}`)",
        f"- **Hashed Files**: patchforge=`{len(pf_hashes)}`, templates=`{len(tpl_hashes)}`, task_tree=`{len(task_tree_sha256)}` (full SHA-256 lists in `validation.json`)",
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
                f"- **Derived Terms**: `{upstream_info.get('derived_terms')}`",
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
            f"- **Used / Cap**: `{equiv_count} / {equiv_cap}`",
        ]
    )
    if spec.equivalent_mutants:
        for mid, just in spec.equivalent_mutants.items():
            md.append(f"- `{mid}`: {just}")
    else:
        md.append("- none")
    if equiv_warnings:
        md.append("- **Warnings**:")
        for w in equiv_warnings:
            md.append(f"  - {w}")

    (evidence_dir / "validation.md").write_bytes(("\n".join(md) + "\n").encode("utf-8"))
    return status, reasons
