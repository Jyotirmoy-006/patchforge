"""CLI entrypoint for PatchForge (`python -m patchforge`)."""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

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
from patchforge.mutation import run_all_mutants
from patchforge.offline import build_verifier_image, run_network_control, run_offline_replay
from patchforge.render import render_task
from patchforge.report import write_validation_bundle
from patchforge.spec import SpecError, TaskSpec, load_spec


def _make_cmd_logger(log_path: Path):
    log_path.parent.mkdir(parents=True, exist_ok=True)

    def _log(cmd: list[str]) -> None:
        with log_path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(" ".join(cmd) + "\n")

    return _log


def run_package(
    spec: TaskSpec,
    repo_dir: Path,
    *,
    root_dir: Path,
    tasks_root: Path | None = None,
) -> tuple[Path, str, str]:
    """Execute P1-P5 and return (task_dir, agent_image, agent_image_id)."""
    evidence_dir = root_dir / "evidence" / spec.id
    log_cmd = _make_cmd_logger(evidence_dir / "commands.log")

    # P1: clone check
    check_clone(repo_dir, spec.repo.base_commit)

    # P2: static gates before writing anything under tasks/
    patch_text = spec.solution_patch_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    check_patch_paths(patch_text)
    check_new_tests_absent(repo_dir, spec.repo.base_commit, [tp.name for tp in spec.test_paths])
    check_public_names_unused(repo_dir, spec.repo.base_commit, spec.public_names)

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
        ensure_baseline(spec, agent_tag, root_dir / "cache", stage_dir, log_cmd)
        derive_fail_to_pass(spec, agent_tag, stage_dir, log_cmd)

        dest_root = tasks_root if tasks_root is not None else (root_dir / "tasks")
        task_dir = dest_root / spec.id
        if task_dir.exists():
            shutil.rmtree(task_dir)
        task_dir.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(stage_dir, task_dir)

    print(f"PACKAGED: {task_dir} (agent={agent_tag})")
    return task_dir, agent_tag, agent_img_id


def run_validate(
    spec: TaskSpec,
    *,
    root_dir: Path,
    agent_image: str | None = None,
    agent_image_id: str | None = None,
) -> tuple[str, list[str]]:
    """Execute V1-V5 and return (status, reasons)."""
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
    lint_exit, lint_output = run_harbor_lint(task_dir, log_cmd)

    # V2: harbor nop x2, oracle x2
    jobs_root = root_dir / "out" / f"pf_{spec.id}"
    harbor_dir = evidence_dir / "harbor"
    harbor_runs = [
        run_harbor_trial(task_dir, "nop", "nop-1", jobs_root, harbor_dir, log_cmd),
        run_harbor_trial(task_dir, "nop", "nop-2", jobs_root, harbor_dir, log_cmd),
        run_harbor_trial(task_dir, "oracle", "oracle-1", jobs_root, harbor_dir, log_cmd),
        run_harbor_trial(task_dir, "oracle", "oracle-2", jobs_root, harbor_dir, log_cmd),
    ]

    # V3: offline replay + network control
    verifier_image, verifier_image_id = build_verifier_image(task_dir, spec.id, log_cmd)
    replay_dir = evidence_dir / "offline-replay"
    replay_nop_1 = run_offline_replay(task_dir, verifier_image, "nop", replay_dir, log_cmd)
    replay_nop_2 = run_offline_replay(task_dir, verifier_image, "nop", replay_dir, log_cmd)
    replay_oracle_1 = run_offline_replay(task_dir, verifier_image, "oracle", replay_dir, log_cmd)
    replay_oracle_2 = run_offline_replay(task_dir, verifier_image, "oracle", replay_dir, log_cmd)
    network_control = run_network_control(verifier_image, log_cmd)

    # V4: mutants
    mutants = run_all_mutants(spec, agent_image, log_cmd)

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
    )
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

    p_val = sub.add_parser("validate", help="Validate an already-packaged Harbor task")
    p_val.add_argument("spec", type=Path)

    p_run = sub.add_parser("run", help="Package and validate a Harbor task")
    p_run.add_argument("spec", type=Path)
    p_run.add_argument("--repo", type=Path, required=True)

    args = parser.parse_args(argv)
    root_dir = Path.cwd()

    try:
        spec = load_spec(args.spec)
        if args.command == "package":
            run_package(spec, args.repo, root_dir=root_dir, tasks_root=args.out_dir)
            return 0
        if args.command == "validate":
            status, _ = run_validate(spec, root_dir=root_dir)
            return 0 if status == "ACCEPTED" else 1
        if args.command == "run":
            _, agent_img, agent_id = run_package(spec, args.repo, root_dir=root_dir)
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
