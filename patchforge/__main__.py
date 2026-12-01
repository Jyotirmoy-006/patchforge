"""CLI entrypoint for PatchForge (`python -m patchforge`)."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from patchforge.audit import run_instruction_audit
from patchforge.author import run_author
from patchforge.baseline import build_image, derive_fail_to_pass, ensure_baseline
from patchforge.gate import (
    GateError,
    check_clone,
    check_new_tests_absent,
    check_patch_applies,
    check_patch_paths,
    check_public_names_unused,
)
from patchforge.harbor_runner import run_harbor_lint, run_harbor_trial
from patchforge.judge import verify_manifest
from patchforge.llm import load_provider
from patchforge.llm.check import aggregate_models_used, rescore_llm_check, run_llm_check
from patchforge.mutation import run_all_mutants
from patchforge.offline import build_verifier_image, run_network_control, run_offline_replay
from patchforge.render import render_task
from patchforge.report import format_mutation_summary, write_validation_bundle
from patchforge.spec import SpecError, TaskSpec, load_spec
from patchforge.upstream import check_upstream


def _make_cmd_logger(log_path: Path):
    log_path.parent.mkdir(parents=True, exist_ok=True)

    def _log(cmd: list[str]) -> None:
        with log_path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(" ".join(cmd) + "\n")

    return _log


def _write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(data, indent=2) + "\n").encode("utf-8"))


def run_package(
    spec: TaskSpec,
    repo_dir: Path,
    *,
    root_dir: Path,
    tasks_root: Path | None = None,
    skip_upstream: bool = False,
) -> tuple[Path, str, str]:
    """Execute P1-P5 and return (task_dir, agent_image, agent_image_id)."""
    t_pkg_start = time.monotonic()
    evidence_dir = root_dir / "evidence" / spec.id
    log_cmd = _make_cmd_logger(evidence_dir / "commands.log")

    # P1 & P2: gates before writing anything under tasks/
    t_gates_start = time.monotonic()
    check_clone(repo_dir, spec.repo.base_commit)

    patch_text = spec.solution_patch_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    check_patch_paths(patch_text)
    check_new_tests_absent(repo_dir, spec.repo.base_commit, [tp.name for tp in spec.test_paths])
    collision_names = list(dict.fromkeys([*spec.public_names, *spec.new_symbols]))
    check_public_names_unused(repo_dir, spec.repo.base_commit, collision_names)

    upstream_info = check_upstream(spec, root_dir / "cache", log_cmd, skip=skip_upstream)
    _write_json(evidence_dir / "upstream.json", upstream_info)

    audit_info = run_instruction_audit(spec, patch_text)
    _write_json(evidence_dir / "audit.json", audit_info)

    templates_dir = root_dir / "templates" / "click-task"
    agent_tag = f"patchforge-{spec.id}-agent"

    with tempfile.TemporaryDirectory(prefix=f"pf-{spec.id}-") as tmp:
        stage_dir = Path(tmp) / spec.id
        render_task(spec, stage_dir, templates_dir)
        agent_img_id = build_image(
            stage_dir / "environment",
            stage_dir / "environment" / "Dockerfile",
            agent_tag,
            log_cmd,
        )
        check_patch_applies(agent_tag, patch_text, log_cmd)
        gates_sec = round(time.monotonic() - t_gates_start, 3)

        t_base_start = time.monotonic()
        ensure_baseline(spec, agent_tag, root_dir / "cache", stage_dir, log_cmd)
        derive_fail_to_pass(spec, agent_tag, stage_dir, log_cmd)
        baseline_sec = round(time.monotonic() - t_base_start, 3)

        dest_root = tasks_root if tasks_root is not None else (root_dir / "tasks")
        task_dir = dest_root / spec.id
        if task_dir.exists():
            shutil.rmtree(task_dir)
        task_dir.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(stage_dir, task_dir)

    package_sec = round(time.monotonic() - t_pkg_start, 3)
    _write_json(
        evidence_dir / "package_timings.json",
        {"gates_sec": gates_sec, "baseline_sec": baseline_sec, "package_sec": package_sec},
    )
    print(f"PACKAGED: {task_dir} (agent={agent_tag}, package={package_sec}s)")
    return task_dir, agent_tag, agent_img_id


def run_validate(
    spec: TaskSpec,
    *,
    root_dir: Path,
    agent_image: str | None = None,
    agent_image_id: str | None = None,
) -> tuple[str, list[str]]:
    """Execute V1-V5 and return (status, reasons)."""
    t_val_start = time.monotonic()
    task_dir = root_dir / "tasks" / spec.id
    if not task_dir.is_dir():
        raise FileNotFoundError(f"Packaged task not found: {task_dir}")

    evidence_dir = root_dir / "evidence" / spec.id
    log_cmd = _make_cmd_logger(evidence_dir / "commands.log")

    if agent_image is None or agent_image_id is None:
        agent_image = f"patchforge-{spec.id}-agent"
        agent_image_id = build_image(
            task_dir / "environment",
            task_dir / "environment" / "Dockerfile",
            agent_image,
            log_cmd,
        )

    # V1: harbor lint
    t0 = time.monotonic()
    lint_exit, lint_output = run_harbor_lint(task_dir, log_cmd)
    lint_sec = round(time.monotonic() - t0, 3)

    # V2: harbor nop x2, oracle x2
    jobs_root = root_dir / "out" / f"pf_{spec.id}"
    harbor_dir = evidence_dir / "harbor"
    harbor_runs: list[dict[str, object]] = []
    for agent, label in [("nop", "nop-1"), ("nop", "nop-2"), ("oracle", "oracle-1"), ("oracle", "oracle-2")]:
        t_h = time.monotonic()
        r = run_harbor_trial(task_dir, agent, label, jobs_root, harbor_dir, log_cmd)
        r["duration_sec"] = round(time.monotonic() - t_h, 3)
        harbor_runs.append(r)

    # V3: offline replay + network control
    verifier_image, verifier_image_id = build_verifier_image(task_dir, spec.id, log_cmd)
    replay_dir = evidence_dir / "offline-replay"

    def _timed_replay(mode: str) -> dict[str, object]:
        t_r = time.monotonic()
        rep = run_offline_replay(task_dir, verifier_image, mode, replay_dir, log_cmd)
        rep["duration_sec"] = round(time.monotonic() - t_r, 3)
        return rep

    replay_nop_1 = _timed_replay("nop")
    replay_nop_2 = _timed_replay("nop")
    replay_oracle_1 = _timed_replay("oracle")
    replay_oracle_2 = _timed_replay("oracle")
    network_control = run_network_control(verifier_image, log_cmd)

    # V4: mutants (auto + targeted)
    mutants = run_all_mutants(spec, agent_image, log_cmd)

    validate_sec = round(time.monotonic() - t_val_start, 3)
    pkg_timings_path = evidence_dir / "package_timings.json"
    pkg_sec = 0.0
    if pkg_timings_path.is_file():
        pkg_sec = float(json.loads(pkg_timings_path.read_text(encoding="utf-8")).get("package_sec", 0.0))

    timings: dict[str, object] = {
        "lint_sec": lint_sec,
        "harbor_runs_sec": {str(r["run"]): r["duration_sec"] for r in harbor_runs},
        "offline_replays_sec": {
            "nop_1": replay_nop_1["duration_sec"],
            "nop_2": replay_nop_2["duration_sec"],
            "oracle_1": replay_oracle_1["duration_sec"],
            "oracle_2": replay_oracle_2["duration_sec"],
        },
        "mutation_sec": mutants["timings"],
        "validate_sec": validate_sec,
        "total_sec": round(pkg_sec + validate_sec, 3),
    }

    # V5: report & policy
    status, reasons = write_validation_bundle(
        spec=spec,
        evidence_dir=evidence_dir,
        agent_image=agent_image,
        agent_image_id=agent_image_id,
        verifier_image=verifier_image,
        verifier_image_id=verifier_image_id,
        lint_exit=lint_exit,
        lint_output=lint_output,
        harbor_runs=harbor_runs,
        replay_nop_1=replay_nop_1,
        replay_nop_2=replay_nop_2,
        replay_oracle_1=replay_oracle_1,
        replay_oracle_2=replay_oracle_2,
        network_control=network_control,
        mutants=mutants,
        timings=timings,
    )
    print(format_mutation_summary(mutants))
    print(f"VALIDATION STATUS: {status}")
    if reasons:
        for r in reasons:
            print(f"  REASON: {r}")
    return status, reasons


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="patchforge", description="PatchForge deterministic task pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    p_pkg = sub.add_parser("package", help="Validate gates and package a Harbor task")
    p_pkg.add_argument("spec", type=Path)
    p_pkg.add_argument("--repo", type=Path, required=True)
    p_pkg.add_argument("--out-dir", type=Path, default=None, help="Override tasks/ root directory")
    p_pkg.add_argument("--skip-upstream", action="store_true", help="Skip upstream existence gate")

    p_val = sub.add_parser("validate", help="Validate an already-packaged Harbor task")
    p_val.add_argument("spec", type=Path)

    p_run = sub.add_parser("run", help="Package and validate a Harbor task")
    p_run.add_argument("spec", type=Path)
    p_run.add_argument("--repo", type=Path, required=True)
    p_run.add_argument("--skip-upstream", action="store_true", help="Skip upstream existence gate")
    p_run.add_argument("--require-clean", action="store_true", help="Exit 2 if git working tree is dirty")

    p_chk = sub.add_parser("llm-check", help="Benchmark candidate LLM models and update config/llm.json")
    p_chk.add_argument("--models", type=str, default=None, help="Comma-separated model list")
    p_chk.add_argument("--max-requests", type=int, default=25)
    p_chk.add_argument("--rescore", type=Path, default=None, help="Rescore saved transcripts without API calls")

    p_auth = sub.add_parser("author", help="Propose, implement, package, and validate tasks via LLM")
    p_auth.add_argument("--n", type=int, required=True)
    p_auth.add_argument("--repo", type=Path, required=True)
    p_auth.add_argument("--run-id", type=str, required=True)
    p_auth.add_argument("--replay", type=Path, default=None)
    p_auth.add_argument("--skip-upstream", action="store_true")
    p_auth.add_argument("--require-clean", action="store_true", help="Exit 2 if git working tree is dirty")
    p_auth.add_argument("--max-requests", type=int, default=60, help="Max HTTP requests per run (1..60)")
    p_auth.add_argument("--resume-spec", type=Path, default=None, help="Resume repair from an existing generated spec dir")
    p_auth.add_argument("--repair-goal", type=str, default="", help="Optional repair goal when using --resume-spec")
    p_auth.add_argument(
        "--exclude-spec",
        action="append",
        type=Path,
        default=[],
        help="Exclude an already-accepted spec from proposals (repeatable)",
    )

    p_ask = sub.add_parser("llm-ask", help="Send a prompt using the configured LLM or replay directory")
    p_ask.add_argument("prompt", type=str)
    p_ask.add_argument("--run-id", type=str, default=None)
    p_ask.add_argument("--replay", type=Path, default=None)

    sub.add_parser("models-used", help="Aggregate transcripts/*/ledger.json into docs/models-used.json")

    p_judge = sub.add_parser("judge-verify", help="Verify all submission manifest packages with Harbor")
    p_judge.add_argument("--manifest", type=Path, default=Path("docs/manifest.json"), help="Path to manifest JSON")
    p_judge.add_argument("--out-dir", type=Path, default=Path("out/judge-verify"), help="Output evidence directory")
    p_judge.add_argument("--skip-agent-check", action="store_true", help="Skip agent image leak check")

    args = parser.parse_args(argv)
    root_dir = Path.cwd()

    try:
        if getattr(args, "require_clean", False):
            st_res = subprocess.run(["git", "-C", str(root_dir), "status", "--porcelain"], capture_output=True, text=True)
            if st_res.stdout.strip():
                print("GATE REJECTED: [dirty_workspace] Working tree is not clean (--require-clean)", file=sys.stderr)
                return 2
        if args.command == "llm-check":
            if args.rescore is not None:
                rescore_llm_check(args.rescore, root_dir=root_dir)
                return 0
            mlist = [m.strip() for m in args.models.split(",") if m.strip()] if args.models else None
            run_llm_check(root_dir=root_dir, models=mlist, max_requests=args.max_requests)
            return 0
        if args.command == "author":
            if args.max_requests < 1 or args.max_requests > 60:
                print("GATE REJECTED: [invalid_max_requests] --max-requests must be between 1 and 60", file=sys.stderr)
                return 2
            return run_author(
                n=args.n,
                repo_dir=args.repo,
                run_id=args.run_id,
                root_dir=root_dir,
                replay_dir=args.replay,
                skip_upstream=args.skip_upstream,
                max_requests=args.max_requests,
                resume_spec=args.resume_spec,
                exclude_specs=args.exclude_spec,
                repair_goal=args.repair_goal,
            )
        if args.command == "llm-ask":
            rid = args.run_id or ("ask-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
            mode = "replay" if args.replay is not None else "live"
            provider, ledger = load_provider(mode, rid, replay_dir=args.replay, root_dir=root_dir)
            res = provider.generate("llm-ask", args.prompt)
            print(res.text)
            print(f"MODEL: {res.model} (modelVersion={res.model_version})")
            print(f"LEDGER: {json.dumps(ledger.summary())}")
            return 0
        if args.command == "models-used":
            aggregate_models_used(root_dir)
            return 0
        if args.command == "judge-verify":
            rc, _ = verify_manifest(
                manifest_path=args.manifest,
                root_dir=root_dir,
                out_dir=args.out_dir,
                skip_agent_check=args.skip_agent_check,
            )
            return rc

        spec = load_spec(args.spec)
        inv_log = root_dir / "evidence" / spec.id / "commands.log"
        inv_log.parent.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(timezone.utc).isoformat()
        with inv_log.open("a", encoding="utf-8", newline="\n") as f:
            f.write(f"# invocation: {' '.join(sys.argv)} {ts}\n")

        if args.command == "package":
            run_package(spec, args.repo, root_dir=root_dir, tasks_root=args.out_dir, skip_upstream=args.skip_upstream)
            return 0
        if args.command == "validate":
            status, _ = run_validate(spec, root_dir=root_dir)
            return 0 if status == "ACCEPTED" else 1
        if args.command == "run":
            _, agent_img, agent_id = run_package(spec, args.repo, root_dir=root_dir, skip_upstream=args.skip_upstream)
            status, _ = run_validate(
                spec, root_dir=root_dir, agent_image=agent_img, agent_image_id=agent_id
            )
            return 0 if status == "ACCEPTED" else 1
    except (SpecError, GateError) as exc:
        print(f"GATE REJECTED: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
