"""Upstream existence and merged-feature wording gate for PatchForge."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from typing import Callable

from patchforge.gate import GateError
from patchforge.spec import TaskSpec

_GENERIC_TERMS = {
    "param",
    "type",
    "types",
    "info",
    "click",
    "parameter",
    "option",
    "command",
    "group",
    "context",
}


def derive_search_terms(names: list[str]) -> list[str]:
    """Split CamelCase and UPPER_CASE names into lowercase >=5-char non-generic terms."""
    terms: set[str] = set()
    for name in names:
        spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
        spaced = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", spaced)
        for part in re.split(r"[^A-Za-z0-9]+", spaced):
            w = part.lower()
            if len(w) >= 5 and w not in _GENERIC_TERMS:
                terms.add(w)
    return sorted(terms)


def _git_logged(
    args: list[str],
    log_cmd: Callable[[list[str]], None],
) -> subprocess.CompletedProcess[str]:
    cmd = ["git", *args]
    log_cmd(cmd)
    return subprocess.run(cmd, capture_output=True, text=True)


def check_upstream(
    spec: TaskSpec,
    cache_dir: Path,
    log_cmd: Callable[[list[str]], None],
    *,
    skip: bool = False,
) -> dict[str, object]:
    """Check upstream default branch, newest tag, and base tag for public_names + new_symbols."""
    if skip:
        return {
            "skipped": True,
            "manual_intervention": "upstream gate skipped by flag",
            "upstream_head": None,
            "upstream_date": None,
            "default_branch": None,
            "newest_tag": None,
            "checked_refs": [],
            "checked_names": [],
            "derived_terms": [],
            "hit_counts": {},
            "warnings": [],
        }

    upstream_dir = cache_dir / "upstream-click"
    cache_dir.mkdir(parents=True, exist_ok=True)

    if not (upstream_dir.is_dir() and (upstream_dir / "HEAD").is_file()):
        if upstream_dir.exists():
            shutil.rmtree(upstream_dir)
        res = _git_logged(
            ["clone", "--bare", "--filter=blob:none", spec.repo.url, str(upstream_dir)],
            log_cmd,
        )
        if res.returncode != 0:
            if upstream_dir.exists():
                shutil.rmtree(upstream_dir)
            res = _git_logged(["clone", "--bare", spec.repo.url, str(upstream_dir)], log_cmd)
            if res.returncode != 0:
                err = (res.stderr or res.stdout).strip()
                raise GateError("upstream_unchecked", f"Failed to clone upstream {spec.repo.url}: {err}")

    fetch_res = _git_logged(
        ["-C", str(upstream_dir), "fetch", "--tags", "--force", "origin", "+refs/heads/*:refs/heads/*"],
        log_cmd,
    )
    if fetch_res.returncode != 0:
        err = (fetch_res.stderr or fetch_res.stdout).strip()
        raise GateError("upstream_unchecked", f"Failed to fetch upstream {spec.repo.url}: {err}")

    sym = _git_logged(["-C", str(upstream_dir), "symbolic-ref", "--short", "HEAD"], log_cmd)
    default_branch = sym.stdout.strip() if sym.returncode == 0 and sym.stdout.strip() else "main"

    head_res = _git_logged(["-C", str(upstream_dir), "rev-parse", default_branch], log_cmd)
    if head_res.returncode != 0:
        raise GateError("upstream_unchecked", f"git rev-parse {default_branch} failed: {head_res.stderr.strip()}")
    upstream_head = head_res.stdout.strip()

    date_res = _git_logged(["-C", str(upstream_dir), "show", "-s", "--format=%ci", default_branch], log_cmd)
    upstream_date = date_res.stdout.strip() if date_res.returncode == 0 else ""

    tag_res = _git_logged(["-C", str(upstream_dir), "tag", "--sort=-creatordate"], log_cmd)
    tags = [t.strip() for t in tag_res.stdout.splitlines() if t.strip()]
    newest_tag = tags[0] if tags else spec.repo.tag

    checked_refs: list[str] = []
    for ref in (default_branch, newest_tag, spec.repo.tag):
        if ref and ref not in checked_refs:
            checked_refs.append(ref)

    checked_names = list(dict.fromkeys([*spec.public_names, *spec.new_symbols]))
    hit_counts: dict[str, dict[str, dict[str, int]]] = {}
    src_hits_upstream: list[str] = []
    doc_hits_upstream: list[str] = []

    for ref in checked_refs:
        hit_counts[ref] = {}
        is_upstream_ref = ref in (default_branch, newest_tag)
        for name in checked_names:
            src_res = _git_logged(["-C", str(upstream_dir), "grep", "-w", "-n", name, ref, "--", "src"], log_cmd)
            src_lines = [ln for ln in src_res.stdout.splitlines() if ln.strip()] if src_res.returncode == 0 else []

            doc_res = _git_logged(
                ["-C", str(upstream_dir), "grep", "-w", "-n", name, ref, "--", "docs", "CHANGES.rst"],
                log_cmd,
            )
            doc_lines = [ln for ln in doc_res.stdout.splitlines() if ln.strip()] if doc_res.returncode == 0 else []

            hit_counts[ref][name] = {"src": len(src_lines), "docs": len(doc_lines)}
            if is_upstream_ref:
                for ln in src_lines:
                    src_hits_upstream.append(f"{ref}: {ln}")
                for ln in doc_lines:
                    doc_hits_upstream.append(f"{ref}: {ln}")

    terms = derive_search_terms(checked_names)
    print(f"DERIVED UPSTREAM TERMS: {terms}")
    warnings: list[str] = []
    for term in terms:
        log_res = _git_logged(
            ["-C", str(upstream_dir), "log", "-n", "300", default_branch, "--oneline", "-i", f"--grep={term}"],
            log_cmd,
        )
        matches = [ln.strip() for ln in log_res.stdout.splitlines() if ln.strip()] if log_res.returncode == 0 else []
        for match in matches[:3]:
            msg = f"WARNING upstream log --grep={term}: {match}"
            print(msg)
            warnings.append(msg)

    if src_hits_upstream:
        raise GateError(
            "exists_upstream",
            "Public name(s) found in upstream src/:\n" + "\n".join(src_hits_upstream[:20]),
        )
    if doc_hits_upstream:
        raise GateError(
            "mentioned_upstream",
            "Public name(s) mentioned in upstream docs/CHANGES.rst:\n" + "\n".join(doc_hits_upstream[:20]),
        )

    return {
        "skipped": False,
        "manual_intervention": None,
        "upstream_head": upstream_head,
        "upstream_date": upstream_date,
        "default_branch": default_branch,
        "newest_tag": newest_tag,
        "checked_refs": checked_refs,
        "checked_names": checked_names,
        "derived_terms": terms,
        "hit_counts": hit_counts,
        "warnings": warnings,
    }
