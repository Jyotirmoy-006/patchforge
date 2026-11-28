"""Spec loading and strict schema validation for PatchForge."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_TOP_REQUIRED = {
    "id",
    "title",
    "category",
    "repo",
    "image",
    "versions",
    "instruction",
    "solution_patch",
    "tests",
    "public_names",
    "mutants",
}
_TOP_OPTIONAL = {"name", "keywords", "new_symbols", "equivalent_mutants"}
_REPO_REQUIRED = {"url", "base_commit", "tag", "license", "license_file"}
_IMAGE_REQUIRED = {"python_digest"}
_VERSIONS_REQUIRED = {"pytest"}
_MUTANT_REQUIRED = {"id", "file", "old", "new"}


class SpecError(ValueError):
    """Raised when a spec.json fails schema or path validation."""


@dataclass(frozen=True)
class RepoSpec:
    url: str
    base_commit: str
    tag: str
    license: str
    license_file: str


@dataclass(frozen=True)
class MutantSpec:
    id: str
    file: str
    old: str
    new: str


@dataclass(frozen=True)
class TaskSpec:
    id: str
    name: str
    title: str
    category: str
    keywords: list[str]
    repo: RepoSpec
    python_digest: str
    pytest_version: str
    instruction_path: Path
    solution_patch_path: Path
    test_paths: list[Path]
    public_names: list[str]
    new_symbols: list[str]
    mutants: list[MutantSpec]
    equivalent_mutants: dict[str, str]
    spec_path: Path
    spec_sha256: str


def _check_keys(obj: dict[str, Any], required: set[str], optional: set[str], ctx: str) -> None:
    keys = set(obj.keys())
    missing = sorted(required - keys)
    unknown = sorted(keys - required - optional)
    if missing:
        raise SpecError(f"{ctx}: missing required field(s): {', '.join(missing)}")
    if unknown:
        raise SpecError(f"{ctx}: unknown field(s): {', '.join(unknown)}")


def _require_str(obj: dict[str, Any], key: str, ctx: str, *, allow_empty: bool = False) -> str:
    val = obj[key]
    if not isinstance(val, str) or (not allow_empty and not val):
        raise SpecError(f"{ctx}.{key}: must be a {'string' if allow_empty else 'non-empty string'}")
    return val


def load_spec(spec_path: Path) -> TaskSpec:
    """Load, validate, and resolve a spec.json file."""
    resolved = spec_path.resolve()
    raw_bytes = resolved.read_bytes()
    spec_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    try:
        data = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SpecError(f"{spec_path}: invalid JSON: {exc}") from exc

    if not isinstance(data, dict):
        raise SpecError(f"{spec_path}: top-level JSON must be an object")

    _check_keys(data, _TOP_REQUIRED, _TOP_OPTIONAL, "spec")

    task_id = _require_str(data, "id", "spec")
    title = _require_str(data, "title", "spec")
    category = _require_str(data, "category", "spec")
    name = data.get("name")
    if name is None:
        name = f"patchforge/{task_id}"
    elif not isinstance(name, str) or "/" not in name:
        raise SpecError("spec.name: must be in 'org/name' format")

    keywords = data.get("keywords", ["click", "cli", "python"])
    if not isinstance(keywords, list) or not all(isinstance(k, str) for k in keywords):
        raise SpecError("spec.keywords: must be a list of strings")

    repo_raw = data["repo"]
    if not isinstance(repo_raw, dict):
        raise SpecError("spec.repo: must be an object")
    _check_keys(repo_raw, _REPO_REQUIRED, set(), "spec.repo")
    base_commit = _require_str(repo_raw, "base_commit", "spec.repo")
    if len(base_commit) != 40:
        raise SpecError(f"spec.repo.base_commit: must be 40 hex chars, got {len(base_commit)}")
    repo = RepoSpec(
        url=_require_str(repo_raw, "url", "spec.repo"),
        base_commit=base_commit,
        tag=_require_str(repo_raw, "tag", "spec.repo"),
        license=_require_str(repo_raw, "license", "spec.repo"),
        license_file=_require_str(repo_raw, "license_file", "spec.repo"),
    )

    image_raw = data["image"]
    if not isinstance(image_raw, dict):
        raise SpecError("spec.image: must be an object")
    _check_keys(image_raw, _IMAGE_REQUIRED, set(), "spec.image")
    python_digest = _require_str(image_raw, "python_digest", "spec.image")

    versions_raw = data["versions"]
    if not isinstance(versions_raw, dict):
        raise SpecError("spec.versions: must be an object")
    _check_keys(versions_raw, _VERSIONS_REQUIRED, set(), "spec.versions")
    pytest_version = _require_str(versions_raw, "pytest", "spec.versions")

    base_dir = resolved.parent
    instruction_path = (base_dir / _require_str(data, "instruction", "spec")).resolve()
    solution_patch_path = (base_dir / _require_str(data, "solution_patch", "spec")).resolve()
    for label, p in [("instruction", instruction_path), ("solution_patch", solution_patch_path)]:
        if not p.is_file():
            raise SpecError(f"spec.{label}: file not found: {p}")

    tests_raw = data["tests"]
    if not isinstance(tests_raw, list) or not tests_raw or not all(isinstance(t, str) and t for t in tests_raw):
        raise SpecError("spec.tests: must be a non-empty list of file paths")
    test_paths: list[Path] = []
    for rel in tests_raw:
        tp = (base_dir / rel).resolve()
        if not tp.is_file():
            raise SpecError(f"spec.tests: file not found: {tp}")
        test_paths.append(tp)

    public_names = data["public_names"]
    if not isinstance(public_names, list) or not all(isinstance(n, str) and n for n in public_names):
        raise SpecError("spec.public_names: must be a list of non-empty strings")

    if "new_symbols" in data:
        new_symbols = data["new_symbols"]
        if not isinstance(new_symbols, list) or not all(isinstance(n, str) and n for n in new_symbols):
            raise SpecError("spec.new_symbols: must be a list of non-empty strings")
    else:
        new_symbols = list(public_names)

    mutants_raw = data["mutants"]
    if not isinstance(mutants_raw, list):
        raise SpecError("spec.mutants: must be a list")
    mutants: list[MutantSpec] = []
    for idx, m in enumerate(mutants_raw):
        if not isinstance(m, dict):
            raise SpecError(f"spec.mutants[{idx}]: must be an object")
        _check_keys(m, _MUTANT_REQUIRED, set(), f"spec.mutants[{idx}]")
        mutants.append(
            MutantSpec(
                id=_require_str(m, "id", f"spec.mutants[{idx}]"),
                file=_require_str(m, "file", f"spec.mutants[{idx}]"),
                old=_require_str(m, "old", f"spec.mutants[{idx}]"),
                new=_require_str(m, "new", f"spec.mutants[{idx}]", allow_empty=True),
            )
        )

    equiv_raw = data.get("equivalent_mutants", {})
    if not isinstance(equiv_raw, dict):
        raise SpecError("spec.equivalent_mutants: must be an object mapping mutant_id -> justification")
    equivalent_mutants: dict[str, str] = {}
    for k, v in equiv_raw.items():
        if not isinstance(k, str) or not k:
            raise SpecError("spec.equivalent_mutants: keys must be non-empty strings")
        if not isinstance(v, str) or len(v.strip()) < 30:
            raise SpecError(
                f"spec.equivalent_mutants[{k!r}]: justification must be a string with at least 30 characters"
            )
        equivalent_mutants[k] = v

    return TaskSpec(
        id=task_id,
        name=name,
        title=title,
        category=category,
        keywords=keywords,
        repo=repo,
        python_digest=python_digest,
        pytest_version=pytest_version,
        instruction_path=instruction_path,
        solution_patch_path=solution_patch_path,
        test_paths=test_paths,
        public_names=public_names,
        new_symbols=new_symbols,
        mutants=mutants,
        equivalent_mutants=equivalent_mutants,
        spec_path=resolved,
        spec_sha256=spec_sha256,
    )
