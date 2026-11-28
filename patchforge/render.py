"""Deterministic template rendering (P3) for PatchForge."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from patchforge.spec import TaskSpec


def _write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = text.replace("\r\n", "\n")
    path.write_bytes(normalized.encode("utf-8"))


def _render_template(template_path: Path, replacements: dict[str, str]) -> str:
    text = template_path.read_text(encoding="utf-8")
    for key, val in replacements.items():
        text = text.replace(f"{{{{{key}}}}}", val)
    return text


def render_task(spec: TaskSpec, out_dir: Path, templates_dir: Path) -> None:
    """Render a complete Harbor task directory from templates and spec."""
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    copy_cmds = "\n".join(
        f"cp /tests/{tp.name} /work/tests/{tp.name}" for tp in spec.test_paths
    )
    replacements = {
        "TASK_NAME": spec.name,
        "TASK_DESCRIPTION": spec.title,
        "KEYWORDS_JSON": json.dumps(spec.keywords),
        "BASE_COMMIT": spec.repo.base_commit,
        "REPO_URL": spec.repo.url,
        "LICENSE": spec.repo.license,
        "PYTHON_DIGEST": spec.python_digest,
        "PYTEST_VERSION": spec.pytest_version,
        "COPY_TESTS_CMDS": copy_cmds,
    }

    _write_lf(out_dir / "task.toml", _render_template(templates_dir / "task.toml", replacements))
    _write_lf(out_dir / "instruction.md", spec.instruction_path.read_text(encoding="utf-8"))
    _write_lf(
        out_dir / "environment" / "Dockerfile",
        _render_template(templates_dir / "environment" / "Dockerfile", replacements),
    )
    _write_lf(
        out_dir / "tests" / "Dockerfile",
        _render_template(templates_dir / "tests" / "Dockerfile", replacements),
    )
    _write_lf(
        out_dir / "tests" / "test.sh",
        _render_template(templates_dir / "tests" / "test.sh", replacements),
    )
    _write_lf(
        out_dir / "tests" / "score.py",
        (templates_dir / "tests" / "score.py").read_text(encoding="utf-8"),
    )
    _write_lf(
        out_dir / "solution" / "solve.sh",
        (templates_dir / "solution" / "solve.sh").read_text(encoding="utf-8"),
    )
    _write_lf(
        out_dir / "solution" / "solution.patch",
        spec.solution_patch_path.read_text(encoding="utf-8"),
    )
    for tp in spec.test_paths:
        _write_lf(out_dir / "tests" / tp.name, tp.read_text(encoding="utf-8"))
