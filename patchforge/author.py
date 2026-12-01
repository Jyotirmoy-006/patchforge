"""LLM-driven feature authoring stage (Part B) for PatchForge."""

from __future__ import annotations

import ast
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable

from patchforge.gate import GateError, check_public_names_unused
from patchforge.llm import load_provider
from patchforge.spec import TaskSpec, load_spec
from patchforge.upstream import check_upstream

CATEGORIES = [
    "new parameter type",
    "option or argument validation",
    "command behaviour or help formatting",
    "terminal or shell utility",
    "testing utility",
    "decorator or API convenience",
]

PROPOSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "proposals": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "slug": {"type": "STRING"},
                    "title": {"type": "STRING"},
                    "category": {"type": "STRING"},
                    "behavior": {"type": "STRING"},
                    "target_file": {"type": "STRING"},
                    "model_after": {"type": "STRING"},
                    "new_symbols": {"type": "ARRAY", "items": {"type": "STRING"}},
                    "public_names": {"type": "ARRAY", "items": {"type": "STRING"}},
                },
                "required": [
                    "slug",
                    "title",
                    "category",
                    "behavior",
                    "target_file",
                    "model_after",
                    "new_symbols",
                    "public_names",
                ],
            },
        }
    },
    "required": ["proposals"],
}

IMPLEMENT_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "instruction_md": {"type": "STRING"},
        "edits": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "file": {"type": "STRING"},
                    "anchor": {"type": "STRING"},
                    "position": {"type": "STRING", "enum": ["before", "after"]},
                    "new_text": {"type": "STRING"},
                },
                "required": ["file", "anchor", "position", "new_text"],
            },
        },
        "test_file_text": {"type": "STRING"},
        "equivalent_mutants": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "id": {"type": "STRING"},
                    "reason": {"type": "STRING"},
                },
                "required": ["id", "reason"],
            },
        },
    },
    "required": ["instruction_md", "edits", "test_file_text"],
}


def _git_text(repo_dir: Path, *args: str) -> str:
    res = subprocess.run(["git", "-C", str(repo_dir), *args], capture_output=True, text=True, check=True)
    return res.stdout


def build_repo_map(repo_dir: Path, base_commit: str, cache_dir: Path) -> dict[str, Any]:
    """B1: Deterministically build and cache repo map from git at base_commit."""
    cache_path = cache_dir / f"repomap-{base_commit[:12]}.json"
    if cache_path.is_file():
        return json.loads(cache_path.read_text(encoding="utf-8"))

    src_files = sorted(
        ln.strip()
        for ln in _git_text(repo_dir, "ls-tree", "-r", "--name-only", base_commit, "--", "src/click").splitlines()
        if ln.strip().endswith(".py")
    )
    test_files = sorted(
        ln.strip()
        for ln in _git_text(repo_dir, "ls-tree", "-r", "--name-only", base_commit, "--", "tests").splitlines()
        if ln.strip().endswith(".py")
    )

    modules: list[dict[str, Any]] = []
    for rel in src_files:
        text = _git_text(repo_dir, "show", f"{base_commit}:{rel}")
        tree = ast.parse(text)
        names: list[str] = []
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if not node.name.startswith("_"):
                    names.append(node.name)
            elif isinstance(node, ast.Assign):
                for tgt in node.targets:
                    if isinstance(tgt, ast.Name) and not tgt.id.startswith("_"):
                        names.append(tgt.id)
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                if not node.target.id.startswith("_"):
                    names.append(node.target.id)
        modules.append({"file": rel, "lines": len(text.splitlines()), "public_names": names})

    repomap = {
        "base_commit": base_commit,
        "categories": list(CATEGORIES),
        "modules": modules,
        "test_files": test_files,
    }
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_bytes((json.dumps(repomap, indent=2) + "\n").encode("utf-8"))
    return repomap


def extract_symbol_source(source: str, symbol_name: str) -> str:
    """Extract the full source of a top-level class/function using AST."""
    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == symbol_name:
            start = node.lineno - 1
            end = node.end_lineno or node.lineno
            return "".join(lines[start:end])
    return ""


def apply_edits_to_texts(files_map: dict[str, str], edits: list[dict[str, str]]) -> dict[str, str]:
    """B3: Verify each anchor occurs exactly once and apply before/after edits."""
    updated = dict(files_map)
    for idx, edit in enumerate(edits):
        fpath = edit["file"]
        anchor = edit["anchor"]
        pos = edit["position"]
        new_text = edit["new_text"]
        if fpath not in updated:
            raise ValueError(f"Edit {idx}: file '{fpath}' not loaded")
        if pos not in ("before", "after"):
            raise ValueError(f"Edit {idx}: invalid position '{pos}'")
        content = updated[fpath]
        occ = content.count(anchor)
        if occ != 1:
            raise ValueError(f"Edit {idx} ({fpath}): anchor occurred {occ} times (expected 1)")
        if pos == "before":
            replacement = new_text.rstrip("\n") + "\n" + anchor
        else:
            replacement = anchor + "\n" + new_text.lstrip("\n")
        updated[fpath] = content.replace(anchor, replacement, 1)
    return updated


def generate_patch_from_git_repo(repo_dir: Path, modified_files: dict[str, str]) -> str:
    """Write modified_files into a git working tree and return `git diff`."""
    for rel, text in modified_files.items():
        p = repo_dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))
    res = subprocess.run(["git", "-C", str(repo_dir), "diff"], capture_output=True, text=True, check=True)
    return res.stdout


def select_proposals(
    proposals: list[dict[str, Any]],
    n: int,
    repo_dir: Path,
    base_commit: str,
    cache_dir: Path,
    log_cmd: Callable[[list[str]], None],
    *,
    skip_upstream: bool = False,
) -> list[dict[str, Any]]:
    """B2: Filter out proposals whose names exist at base or upstream, then select N diverse ones."""
    valid: list[dict[str, Any]] = []
    for p in proposals:
        names = list(dict.fromkeys([*(p.get("public_names") or []), *(p.get("new_symbols") or [])]))
        if not names:
            continue
        try:
            check_public_names_unused(repo_dir, base_commit, names)
        except GateError:
            continue
        if not skip_upstream:
            # Build minimal synthetic TaskSpec for upstream check
            try:
                with tempfile.TemporaryDirectory() as td:
                    tdir = Path(td)
                    (tdir / "inst.md").write_text("x", encoding="utf-8")
                    (tdir / "sol.patch").write_text("diff --git a/src/x.py b/src/x.py\n", encoding="utf-8")
                    (tdir / "t.py").write_text("x", encoding="utf-8")
                    sp = tdir / "spec.json"
                    sp.write_text(
                        json.dumps(
                            {
                                "id": "chk",
                                "title": p["title"],
                                "category": "feature",
                                "repo": {
                                    "url": "https://github.com/pallets/click",
                                    "base_commit": base_commit,
                                    "tag": "8.5.1",
                                    "license": "BSD-3-Clause",
                                    "license_file": "LICENSE.txt",
                                },
                                "image": {"python_digest": "sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016"},
                                "versions": {"pytest": "9.2.0"},
                                "instruction": "inst.md",
                                "solution_patch": "sol.patch",
                                "tests": ["t.py"],
                                "public_names": p["public_names"],
                                "new_symbols": p["new_symbols"],
                                "mutants": [],
                            }
                        ),
                        encoding="utf-8",
                    )
                    spec_obj = load_spec(sp)
                    check_upstream(spec_obj, cache_dir, log_cmd, skip=False)
            except GateError:
                continue
        valid.append(p)

    selected: list[dict[str, Any]] = []
    used_cats: set[str] = set()
    used_files: set[str] = set()
    for p in valid:
        if len(selected) >= n:
            break
        if p["category"] not in used_cats and p["target_file"] not in used_files:
            selected.append(p)
            used_cats.add(p["category"])
            used_files.add(p["target_file"])
    for p in valid:
        if len(selected) >= n:
            break
        if p not in selected and p["category"] not in used_cats:
            selected.append(p)
            used_cats.add(p["category"])
    for p in valid:
        if len(selected) >= n:
            break
        if p not in selected:
            selected.append(p)
    return selected


def build_repair_feedback(
    stage: str,
    error_msg: str,
    test_output: str = "",
    survivors: list[dict[str, Any]] | None = None,
    previous_attempt: dict[str, Any] | None = None,
    available_anchors: str = "",
) -> str:
    """B5: Format exact gate/test/survivor feedback, previous attempt context, and anchors for repair."""
    parts = [f"Repair required (failed stage: {stage}).", f"Error: {error_msg}"]
    if test_output.strip():
        tail = "\n".join(test_output.splitlines()[-40:])
        parts.append(f"Last 40 lines of test output:\n{tail}")
    if survivors:
        surv_lines = []
        for s in survivors:
            surv_lines.append(
                f"- {s.get('id')}: operator={s.get('operator')} site={s.get('file')}:{s.get('line')}:{s.get('col')} "
                f"old={s.get('old_text')!r} new={s.get('new_text')!r}"
            )
        parts.append("Surviving mutants:\n" + "\n".join(surv_lines))
    if previous_attempt is not None:
        prev_summary = {
            "instruction_md": previous_attempt.get("instruction_md", ""),
            "edits": previous_attempt.get("edits", []),
            "test_file_text": previous_attempt.get("test_file_text", ""),
        }
        parts.append("Previous attempt (revise to fix the failure above):\n" + json.dumps(prev_summary, indent=2))
    if available_anchors:
        parts.append(f"Valid anchor lines you may use (position must be 'before' or 'after' only):\n{available_anchors}")
    return "\n\n".join(parts)


def _format_anchor_context(target_file: str, target_src: str, init_src: str) -> str:
    t_lines = target_src.splitlines()
    t_anchors = [
        f"L{i + 1}: {ln}"
        for i, ln in enumerate(t_lines)
        if ln.startswith(("class ", "def ", "from ", "import ")) or i >= max(0, len(t_lines) - 20)
    ]
    i_lines = init_src.splitlines()
    i_anchors = [f"L{i + 1}: {ln}" for i, ln in enumerate(i_lines[:80]) if ln.startswith("from .")]
    return (
        f"[{target_file}] anchors:\n" + "\n".join(t_anchors[-30:])
        + "\n\n[src/click/__init__.py] anchors:\n" + "\n".join(i_anchors[-25:])
    )


def run_author(
    *,
    n: int,
    repo_dir: Path,
    run_id: str,
    root_dir: Path,
    replay_dir: Path | None = None,
    skip_upstream: bool = False,
    max_requests: int = 60,
) -> int:
    """Run the full LLM authoring, packaging, validation, and repair loop."""
    from patchforge.__main__ import run_package, run_validate

    if max_requests < 1 or max_requests > 60:
        raise ValueError(f"--max-requests must be between 1 and 60, got {max_requests}")

    base_commit = _git_text(repo_dir, "rev-parse", "HEAD").strip()
    cache_dir = root_dir / "cache"
    repomap = build_repo_map(repo_dir, base_commit, cache_dir)
    mode = "replay" if replay_dir is not None else "live"
    provider, ledger = load_provider(
        mode,
        run_id,
        replay_dir=replay_dir,
        max_requests=max_requests,
        root_dir=root_dir,
        max_transient_attempts=2,
    )

    state_path = cache_dir / f"author-{run_id}.json"
    state: dict[str, Any] = json.loads(state_path.read_text(encoding="utf-8")) if state_path.is_file() else {"done": []}

    propose_prompt = (
        f"Propose 8 distinct new feature ideas for pallets/click (base {base_commit}).\n"
        f"Allowed categories: {CATEGORIES}\n"
        f"Available src/click modules: {json.dumps([m['file'] + ':' + ','.join(m['public_names'][:8]) for m in repomap['modules']])}\n"
        "Each behavior <= 120 words. Return JSON matching the schema."
    )
    prop_res = provider.generate("author-propose", propose_prompt, json_schema=PROPOSE_SCHEMA)
    proposals = json.loads(prop_res.text).get("proposals", [])
    chosen = select_proposals(proposals, n, repo_dir, base_commit, cache_dir, lambda c: None, skip_upstream=skip_upstream)
    if not chosen:
        print("AUTHOR: No valid proposals survived base/upstream filtering.")
        return 1

    any_accepted = False
    for idx, prop in enumerate(chosen, 1):
        spec_id = f"gen-{run_id}-{idx}"
        if spec_id in state["done"]:
            print(f"SKIP (already finished): {spec_id}")
            continue

        target_file = prop["target_file"]
        target_src = _git_text(repo_dir, "show", f"{base_commit}:{target_file}")
        model_src = extract_symbol_source(target_src, prop["model_after"])
        init_src = _git_text(repo_dir, "show", f"{base_commit}:src/click/__init__.py")
        anchor_ctx = _format_anchor_context(target_file, target_src, init_src)
        req_names = ", ".join(prop["public_names"])
        impl_prompt = (
            f"Implement feature: {json.dumps(prop)}\n"
            f"Target file {target_file} (lines={len(target_src.splitlines())}), model_after source:\n{model_src}\n\n"
            f"{anchor_ctx}\n\n"
            f"RULES:\n"
            f"- Every edit position MUST be strictly 'before' or 'after' (never 'replace').\n"
            f"- Each anchor must be an exact single line from the files above occurring once.\n"
            f"- instruction_md MUST explicitly mention every public name as a whole word: {req_names}.\n"
            f"- test_file_text must have 3 to 8 plain pytest functions, no network, no real credentials.\n"
        )

        spec_dir = root_dir / "specs" / spec_id
        spec_dir.mkdir(parents=True, exist_ok=True)
        repair_log = root_dir / "evidence" / spec_id / "repair.log"
        repair_log.parent.mkdir(parents=True, exist_ok=True)
        feedback = ""
        last_impl: dict[str, Any] | None = None
        for round_idx in range(1, 5):  # initial + up to 3 repair rounds (<= 4 calls)
            prompt = impl_prompt if not feedback else f"{impl_prompt}\n\n{feedback}"
            res = provider.generate(f"author-impl-{idx}-r{round_idx}", prompt, json_schema=IMPLEMENT_SCHEMA)
            impl = json.loads(res.text)
            last_impl = impl
            (spec_dir / "instruction.md").write_bytes(impl["instruction_md"].replace("\r\n", "\n").encode("utf-8"))
            test_name = f"test_{prop['slug'].replace('-', '_')}.py"
            (spec_dir / test_name).write_bytes(impl["test_file_text"].replace("\r\n", "\n").encode("utf-8"))

            try:
                loaded_files = {target_file: target_src, "src/click/__init__.py": init_src}
                modified = apply_edits_to_texts(loaded_files, impl["edits"])
                with tempfile.TemporaryDirectory() as td:
                    tgit = Path(td)
                    subprocess.run(["git", "init"], cwd=tgit, capture_output=True, check=True)
                    for rel, content in loaded_files.items():
                        fp = tgit / rel
                        fp.parent.mkdir(parents=True, exist_ok=True)
                        fp.write_bytes(content.encode("utf-8"))
                    subprocess.run(["git", "-C", str(tgit), "add", "."], capture_output=True, check=True)
                    subprocess.run(["git", "-C", str(tgit), "commit", "-m", "base"], capture_output=True, check=True)
                    patch_text = generate_patch_from_git_repo(tgit, modified)
                (spec_dir / "solution.patch").write_bytes(patch_text.encode("utf-8"))
            except Exception as exc:
                feedback = build_repair_feedback(
                    "edit_apply", str(exc), previous_attempt=last_impl, available_anchors=anchor_ctx
                )
                with repair_log.open("a", encoding="utf-8", newline="\n") as rf:
                    rf.write(f"=== round {round_idx}: edit_apply ===\n{exc}\n")
                continue

            spec_json = {
                "id": spec_id,
                "name": f"patchforge/{spec_id}",
                "title": prop["title"],
                "category": "feature",
                "keywords": ["click", "cli", "python"],
                "repo": {
                    "url": "https://github.com/pallets/click",
                    "base_commit": base_commit,
                    "tag": "8.5.1",
                    "license": "BSD-3-Clause",
                    "license_file": "LICENSE.txt",
                },
                "image": {"python_digest": "sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016"},
                "versions": {"pytest": "9.2.0"},
                "instruction": "instruction.md",
                "solution_patch": "solution.patch",
                "tests": [test_name],
                "public_names": prop["public_names"],
                "new_symbols": prop["new_symbols"],
                "mutants": [],
                "equivalent_mutants": {
                    item["id"]: item["reason"]
                    for item in (impl.get("equivalent_mutants") or [])
                    if isinstance(item, dict) and item.get("id") and item.get("reason")
                },
            }
            (spec_dir / "spec.json").write_bytes((json.dumps(spec_json, indent=2) + "\n").encode("utf-8"))
            try:
                spec_obj = load_spec(spec_dir / "spec.json")
                _, ag_img, ag_id = run_package(spec_obj, repo_dir, root_dir=root_dir, skip_upstream=skip_upstream)
                status, reasons = run_validate(spec_obj, root_dir=root_dir, agent_image=ag_img, agent_image_id=ag_id)
                if status == "ACCEPTED":
                    any_accepted = True
                    with repair_log.open("a", encoding="utf-8", newline="\n") as rf:
                        rf.write(f"=== round {round_idx}: ACCEPTED ===\n")
                    break
                val_json = json.loads((root_dir / "evidence" / spec_id / "validation.json").read_text(encoding="utf-8"))
                survs = [m for m in val_json["mutants"]["auto"] if m["applied"] and not m["killed"]]
                feedback = build_repair_feedback(
                    "validate",
                    "; ".join(reasons),
                    survivors=survs,
                    previous_attempt=last_impl,
                    available_anchors=anchor_ctx,
                )
                with repair_log.open("a", encoding="utf-8", newline="\n") as rf:
                    rf.write(f"=== round {round_idx}: REJECTED ===\n{'; '.join(reasons)}\n")
            except GateError as exc:
                test_out = exc.reason if "\n" in exc.reason else ""
                feedback = build_repair_feedback(
                    exc.gate_name,
                    exc.reason.splitlines()[0],
                    test_output=test_out,
                    previous_attempt=last_impl,
                    available_anchors=anchor_ctx,
                )
                with repair_log.open("a", encoding="utf-8", newline="\n") as rf:
                    rf.write(f"=== round {round_idx}: {exc.gate_name} ===\n{exc.reason}\n")

        state["done"].append(spec_id)
        state_path.write_bytes((json.dumps(state, indent=2) + "\n").encode("utf-8"))

    print(f"AUTHOR LEDGER: {json.dumps(ledger.summary())}")
    return 0 if any_accepted else 1
