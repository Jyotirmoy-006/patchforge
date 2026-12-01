"""LLM-driven feature authoring stage (Part B) for PatchForge."""

from __future__ import annotations

import ast
import hashlib
import json
import re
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

TEST_ONLY_REPAIR_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "mode": {"type": "STRING", "enum": ["test_only", "instruction_and_test", "full_repair"]},
        "contract_explanation": {"type": "STRING"},
        "test_file_text": {"type": "STRING"},
        "instruction_md": {"type": "STRING"},
        "edits": IMPLEMENT_SCHEMA["properties"]["edits"],
        "equivalent_mutants": IMPLEMENT_SCHEMA["properties"]["equivalent_mutants"],
    },
    "required": ["mode", "test_file_text"],
}

_PROMPT_REPR_RULES = (
    "- Implement EVERY behavior promised in `instruction_md` genuinely end-to-end: NEVER return hardcoded "
    "dummy/sample values, NEVER write no-op `__enter__`/`__exit__` context managers, and NEVER add passive "
    "attributes or callback lists that are not actually invoked.\n"
    "- Tests MUST verify real behavior across distinct/dynamic inputs (e.g., temporary files via `tmp_path`, "
    "prefix filtering, active vs exited context-manager state, or invoked callbacks) so stubs or hardcoded "
    "constants cannot pass.\n"
    "- Tests MUST collect cleanly at BOTH the pinned base commit (without solution.patch) AND the patched commit.\n"
    "- NEVER import newly introduced symbols at module top level (for example, do not write top-level "
    "`from click.types import NewSymbol`). Import newly introduced symbols inside each test function or resolve "
    "them through an existing module inside the test (e.g. `import click` at top level and `click.NewSymbol` "
    "or `from click.types import NewSymbol` inside `def test_...()`).\n"
    "- Specify and test every public attribute/type name (such as `.name`), default error diagnostic content "
    "(including formatted input/pattern values), and public representation (`__repr__`) in `instruction_md` and "
    "`test_file_text`, without adding requirements about private implementation details.\n"
    "- Derive expected Python representations from input values using repr() or !r when representation "
    "is part of the contract; avoid hardcoding escaped strings.\n"
    "- For diagnostics whose exact wording is unspecified, test the exception type and required content "
    "rather than brittle full-message formatting.\n"
    "- Preserve assertions that verify the feature's behavior; never delete a failing test, mark it "
    "skipped, or change an expectation solely to match observed output."
)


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


_STOP_TOKENS = frozenset(
    {
        "click",
        "allows",
        "allow",
        "feature",
        "parameter",
        "option",
        "command",
        "value",
        "values",
        "with",
        "that",
        "from",
        "this",
        "into",
        "when",
        "type",
        "support",
        "adds",
        "add",
        "provides",
        "provide",
        "using",
    }
)


_CONCEPT_FAMILIES: dict[str, tuple[str, ...]] = {
    "json_parsing": ("json",),
    "regex_validation": ("regex", "regexp", "regular expression"),
}


def _proposal_families(prop: dict[str, Any]) -> set[str]:
    names = " ".join(str(x) for x in [*(prop.get("public_names") or []), *(prop.get("new_symbols") or [])])
    hay = f"{prop.get('slug', '')} {prop.get('title', '')} {prop.get('behavior', '')} {names}".lower()
    fams: set[str] = set()
    for fam, kws in _CONCEPT_FAMILIES.items():
        if any(re.search(rf"\b{re.escape(kw)}\b" if " " not in kw else re.escape(kw), hay) for kw in kws):
            fams.add(fam)
    return fams


def _behavior_tokens(prop: dict[str, Any]) -> set[str]:
    text = f"{prop.get('title', '')} {prop.get('behavior', '')}".lower()
    return {w for w in re.findall(r"[a-z0-9]{4,}", text) if w not in _STOP_TOKENS}


def _is_duplicate_behavior(cand: dict[str, Any], existing: list[dict[str, Any]]) -> bool:
    c_fams = _proposal_families(cand)
    c_toks = _behavior_tokens(cand)
    for prev in existing:
        if c_fams & _proposal_families(prev):
            return True
        if not c_toks:
            continue
        p_toks = _behavior_tokens(prev)
        if not p_toks:
            continue
        inter = len(c_toks & p_toks)
        union = len(c_toks | p_toks)
        jacc = inter / union if union else 0.0
        if jacc >= 0.6 or (cand.get("category") == prev.get("category") and jacc >= 0.5):
            return True
    return False


def select_proposals(
    proposals: list[dict[str, Any]],
    n: int,
    repo_dir: Path,
    base_commit: str,
    cache_dir: Path,
    log_cmd: Callable[[list[str]], None],
    *,
    skip_upstream: bool = False,
    exclude_names: set[str] | None = None,
    exclude_props: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """B2: Filter out colliding/duplicate/existing proposals, then select up to N diverse ones."""
    valid: list[dict[str, Any]] = []
    seen_names: set[str] = {nm.lower() for nm in (exclude_names or set())}
    seen_slugs: set[str] = {str(p.get("slug", "")).lower() for p in (exclude_props or []) if p.get("slug")}
    prior_props: list[dict[str, Any]] = list(exclude_props or [])

    for p in proposals:
        names = list(dict.fromkeys([*(p.get("public_names") or []), *(p.get("new_symbols") or [])]))
        if not names:
            continue
        slug = str(p.get("slug", "")).lower()
        lower_names = {nm.lower() for nm in names}
        if (slug and slug in seen_slugs) or (lower_names & seen_names):
            continue
        if _is_duplicate_behavior(p, prior_props):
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
        seen_names.update(lower_names)
        if slug:
            seen_slugs.add(slug)
        prior_props.append(p)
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


def parse_pytest_assertion_failures(reason: str) -> dict[str, Any]:
    """Extract failing test IDs, assertion mismatch lines, and whether AssertionError occurred."""
    failing_ids: list[str] = []
    m_hdr = re.search(r"\(rc=\d+\):\s*([^\n]+)", reason)
    if m_hdr:
        failing_ids = [x.strip() for x in m_hdr.group(1).split(",") if x.strip()]
    for ln in reason.splitlines():
        if ln.startswith("FAILED "):
            nid = ln[len("FAILED ") :].split(" - ", 1)[0].strip()
            if nid and nid not in failing_ids:
                failing_ids.append(nid)

    mismatch_lines = [
        ln
        for ln in reason.splitlines()
        if ln.startswith(("> ", "E       assert", "E        +", "E         -", "E         +", "E         ?"))
    ]
    is_assertion = ("AssertionError" in reason) or any("E       assert" in ln for ln in reason.splitlines())
    return {
        "failing_ids": failing_ids,
        "mismatch_lines": mismatch_lines,
        "is_assertion": is_assertion,
    }


def build_test_repair_prompt(
    *,
    prop: dict[str, Any],
    instruction_md: str,
    test_file_text: str,
    reason: str,
    parsed: dict[str, Any],
    recurring_ids: list[str],
    available_anchors: str,
) -> str:
    """Build focused repair prompt for oracle_feature_test_failed assertion failures."""
    failing_ids = parsed.get("failing_ids") or []
    mismatch_lines = parsed.get("mismatch_lines") or []
    tail = "\n".join(reason.splitlines()[-40:])
    parts = [
        "Focused repair for oracle_feature_test_failed (assertion failure(s) with solution.patch applied).",
        f"Failing test IDs: {', '.join(failing_ids) if failing_ids else '(see pytest output)'}",
        "Expected/actual mismatches from pytest:\n" + ("\n".join(mismatch_lines) if mismatch_lines else "(see tail)"),
        f"Feature contract:\nBehavior: {prop.get('behavior', '')}\n\ninstruction.md:\n{instruction_md}",
        f"Current test_file_text:\n{test_file_text}",
        f"Last 40 lines of pytest output:\n{tail}",
        (
            "Instructions:\n"
            "- If the implementation already matches the feature contract, return mode='test_only' with only "
            "the revised test_file_text (instruction.md and solution.patch will be preserved unchanged).\n"
            "- If the failure requires an implementation change, return mode='full_repair', explain in "
            "contract_explanation which contract requirement the implementation violates, and provide "
            "revised edits, instruction_md, and test_file_text.\n"
            f"{_PROMPT_REPR_RULES}"
        ),
    ]
    if recurring_ids:
        parts.insert(
            2,
            f"RECURRENCE WARNING: These exact test(s) failed again from the previous round: {', '.join(recurring_ids)}. "
            "You must either fix the failing expectation (e.g. using repr()/!r instead of hardcoded escaped strings) "
            "or return mode='full_repair' and explain in contract_explanation which contract requirement the "
            "implementation violates.",
        )
    if available_anchors:
        parts.append(f"Valid anchor lines if mode='full_repair' (position must be 'before' or 'after'):\n{available_anchors}")
    return "\n\n".join(parts)


def build_collection_repair_prompt(
    *,
    prop: dict[str, Any],
    instruction_md: str,
    test_file_text: str,
    reason: str,
) -> str:
    """Build focused test-only repair prompt for baseline_collection_failed errors."""
    location_lines = [
        ln
        for ln in reason.splitlines()
        if ln.startswith(("ERROR collecting", "E   ", "tests/")) or re.search(r"tests/[^\s:]+:\d+:", ln)
    ]
    parts = [
        "Focused repair for baseline_collection_failed (pytest failed to collect tests at the pinned base commit).",
        "Import/collection error details:\n" + ("\n".join(location_lines) if location_lines else reason),
        f"Pytest output:\n{reason}",
        f"Feature contract:\nBehavior: {prop.get('behavior', '')}\n\ninstruction.md:\n{instruction_md}",
        f"Current test_file_text:\n{test_file_text}",
        (
            "Instructions:\n"
            "- Return mode='test_only' with only the revised test_file_text (instruction.md and solution.patch "
            "will be preserved unchanged).\n"
            "- Move imports of newly introduced symbols inside each test function or resolve them through an "
            "existing module inside the test so pytest collects all tests at both the pinned base commit and "
            "the patched commit.\n"
            f"{_PROMPT_REPR_RULES}"
        ),
    ]
    return "\n\n".join(parts)


def build_mutation_repair_prompt(
    *,
    prop: dict[str, Any],
    instruction_md: str,
    test_file_text: str,
    reasons: list[str],
    survivors: list[dict[str, Any]],
    available_anchors: str,
    regression_details: str = "",
) -> str:
    """Build focused repair prompt for surviving mutants from validation."""
    surv_lines = []
    for s in survivors:
        surv_lines.append(
            f"- {s.get('id')}: operator={s.get('operator')} site={s.get('file')}:{s.get('line')}:{s.get('col')} "
            f"before={s.get('old_text')!r} after={s.get('new_text')!r}"
        )
    inst_excerpt = "\n".join(instruction_md.strip().splitlines()[:30])
    test_excerpt = "\n".join(test_file_text.strip().splitlines()[:80])
    parts = [
        "Focused repair for surviving mutants (validation status: REJECTED).",
        f"Rejection reasons: {'; '.join(reasons)}",
        "Surviving mutants (site, before, after):\n" + ("\n".join(surv_lines) if surv_lines else "(none)"),
        f"Feature contract:\nBehavior: {prop.get('behavior', '')}\n\nRelevant instruction_md excerpt:\n{inst_excerpt}",
        f"Relevant test_file_text excerpt:\n{test_excerpt}",
        (
            "Instructions:\n"
            "- For each surviving mutant, specify in contract_explanation the public observable behavior that "
            "changed between `before` and `after`, and write an assertion backed by `instruction_md` that "
            "distinguishes it.\n"
            "- When `instruction_md` already specifies that public behavior, return mode='test_only' with only "
            "the revised `test_file_text` (preserving `instruction.md` and `solution.patch`).\n"
            "- When `solution.patch` already implements the clarified public behavior (for example, a validated "
            "checkpoint that passed Harbor and offline replay) and only `instruction.md` and `test_file_text` need "
            "alignment around the observable type `.name`, default diagnostic, or `__repr__`, return "
            "mode='instruction_and_test' with revised `instruction_md` and `test_file_text` (preserving "
            "`solution.patch` unchanged).\n"
            "- When `solution.patch` itself must change (or a surviving mutant touches dead/unreachable code that should be simplified while preserving public behavior), return mode='full_repair' to align `instruction_md`, "
            "`edits`, and `test_file_text`.\n"
            "- Avoid requirements about private implementation details added solely to kill a mutant.\n"
            "- Preserve all existing behavioral coverage and assertions.\n"
            f"{_PROMPT_REPR_RULES}"
        ),
    ]
    if regression_details.strip():
        parts.insert(
            2,
            "Previous candidate regressed and was rolled back to the last verified checkpoint. "
            "Regression test IDs / build error details:\n" + regression_details.strip(),
        )
    if available_anchors:
        parts.append(f"Valid anchor lines if mode='full_repair' (position must be 'before' or 'after'):\n{available_anchors}")
    return "\n\n".join(parts)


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


def _verify_accepted_evidence(spec_id: str, base_commit: str, root_dir: Path) -> tuple[bool, str]:
    """Verify spec, base commit, ACCEPTED validation.json, and task_tree_sha256 hashes on disk."""
    spec_json_path = root_dir / "specs" / spec_id / "spec.json"
    if not spec_json_path.is_file():
        return False, f"missing spec.json for {spec_id}"
    try:
        spec = load_spec(spec_json_path)
    except Exception as exc:
        return False, f"invalid spec for {spec_id}: {exc}"
    if spec.repo.base_commit != base_commit:
        return False, f"base_commit mismatch for {spec_id}"
    val_path = root_dir / "evidence" / spec_id / "validation.json"
    if not val_path.is_file():
        return False, f"missing validation.json for {spec_id}"
    try:
        val_json = json.loads(val_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return False, f"unreadable validation.json for {spec_id}: {exc}"
    if val_json.get("status") != "ACCEPTED":
        return False, f"status={val_json.get('status')} (expected ACCEPTED)"
    if val_json.get("task_id") != spec_id or val_json.get("base_commit") != base_commit:
        return False, f"task_id or base_commit mismatch in validation.json for {spec_id}"
    actual_spec_sha = hashlib.sha256(spec_json_path.read_bytes()).hexdigest()
    if val_json.get("spec_sha256") != actual_spec_sha:
        return False, f"spec_sha256 mismatch for {spec_id}"
    tree_hashes = val_json.get("task_tree_sha256")
    if not isinstance(tree_hashes, dict) or not tree_hashes:
        return False, f"missing task_tree_sha256 for {spec_id}"
    task_dir = root_dir / "tasks" / spec_id
    for rel, expected_sha in tree_hashes.items():
        fp = task_dir / rel
        if not fp.is_file():
            return False, f"missing task file {rel} for {spec_id}"
        if hashlib.sha256(fp.read_bytes()).hexdigest() != expected_sha:
            return False, f"hash mismatch for {rel} in {spec_id}"
    return True, "verified"


def _check_python_syntax(files_to_check: dict[str, str]) -> dict[str, Any] | None:
    """Syntax-check Python source/test files before Docker validation; return error details or None."""
    for rel_path, content in files_to_check.items():
        if not rel_path.endswith(".py"):
            continue
        try:
            ast.parse(content, filename=rel_path)
        except SyntaxError as exc:
            lineno = exc.lineno or 1
            lines = content.splitlines()
            start = max(0, lineno - 6)
            end = min(len(lines), lineno + 5)
            nearby = "\n".join(
                f"{'>>>' if (i + 1) == lineno else '   '} L{i + 1}: {lines[i]}"
                for i in range(start, end)
            )
            return {
                "file": rel_path,
                "line": lineno,
                "offset": exc.offset,
                "message": f"{type(exc).__name__}: {exc.msg}",
                "nearby_source": nearby,
            }
    return None


def _validate_llm_payload(phase_kind: str, obj: Any) -> str | None:
    """Validate parsed JSON structure before writing candidate files; return error string or None."""
    if not isinstance(obj, dict):
        return "top-level JSON must be an object"
    if phase_kind == "propose":
        props = obj.get("proposals")
        if not isinstance(props, list) or not props:
            return "proposals must be a non-empty list"
        for i, p in enumerate(props):
            if not isinstance(p, dict):
                return f"proposals[{i}] must be an object"
            for k in ("slug", "title", "category", "target_file", "model_after", "behavior"):
                if not isinstance(p.get(k), str) or not p[k].strip():
                    return f"proposals[{i}].{k} missing or empty"
            if not isinstance(p.get("public_names"), list) or not isinstance(p.get("new_symbols"), list):
                return f"proposals[{i}] public_names/new_symbols must be lists"
        return None
    if phase_kind == "implement":
        if not isinstance(obj.get("instruction_md"), str) or not obj["instruction_md"].strip():
            return "instruction_md missing or empty"
        if not isinstance(obj.get("test_file_text"), str) or not obj["test_file_text"].strip():
            return "test_file_text missing or empty"
        edits = obj.get("edits")
        if not isinstance(edits, list) or not edits:
            return "edits must be a non-empty list"
        for i, ed in enumerate(edits):
            if not isinstance(ed, dict) or not all(isinstance(ed.get(k), str) for k in ("file", "position", "anchor", "new_text")):
                return f"edits[{i}] invalid edit object"
        return None
    if phase_kind == "repair":
        rmode = obj.get("mode")
        if rmode not in ("test_only", "instruction_and_test", "full_repair"):
            return f"invalid repair mode {rmode!r}"
        if not isinstance(obj.get("test_file_text"), str) or not obj["test_file_text"].strip():
            return "test_file_text missing or empty"
        if rmode == "instruction_and_test" and (not isinstance(obj.get("instruction_md"), str) or not obj["instruction_md"].strip()):
            return "instruction_md missing for instruction_and_test"
        if rmode == "full_repair":
            edits = obj.get("edits")
            if not isinstance(edits, list) or not edits:
                return "edits must be a non-empty list for full_repair"
        return None
    return None


def _generate_validated_json(
    provider: Any,
    purpose: str,
    prompt: str,
    *,
    json_schema: dict[str, Any],
    phase_kind: str,
    compact_prompt: str,
    repair_log: Path | None = None,
    max_output_tokens: int = 8192,
) -> tuple[dict[str, Any] | None, str | None]:
    """Call provider.generate, validate output, and retry once with a compact prompt on malformed/truncated output."""

    def _check(res: Any) -> tuple[dict[str, Any] | None, str | None]:
        if getattr(res, "finish_reason", None) == "MAX_TOKENS":
            return None, "finish_reason=MAX_TOKENS"
        raw = getattr(res, "text", None) or ""
        if not raw.strip():
            return None, "empty_response"
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError as exc:
            return None, f"malformed_json: {exc}"
        err = _validate_llm_payload(phase_kind, obj)
        if err is not None:
            return None, f"invalid_payload: {err}"
        return obj, None

    def _log_err(phase: str, res: Any, err: str) -> None:
        msg = f"MODEL OUTPUT ERROR: phase={phase} model={getattr(res, 'model', None)} finish_reason={getattr(res, 'finish_reason', None)} error={err}"
        print(msg)
        if repair_log is not None:
            repair_log.parent.mkdir(parents=True, exist_ok=True)
            with repair_log.open("a", encoding="utf-8", newline="\n") as rf:
                rf.write(f"=== {msg} ===\n")

    res1 = provider.generate(purpose, prompt, json_schema=json_schema, max_output_tokens=max_output_tokens)
    obj1, err1 = _check(res1)
    if obj1 is not None:
        return obj1, None
    _log_err(purpose, res1, err1 or "unknown")

    retry_purpose = f"{purpose}-compact"
    res2 = provider.generate(retry_purpose, compact_prompt, json_schema=json_schema, max_output_tokens=max_output_tokens)
    obj2, err2 = _check(res2)
    if obj2 is not None:
        print(f"MODEL OUTPUT RECOVERED: phase={retry_purpose} model={getattr(res2, 'model', None)}")
        return obj2, None
    _log_err(retry_purpose, res2, err2 or "unknown")
    return None, f"model_output_invalid ({purpose}, model={getattr(res2, 'model', None)}, finish_reason={getattr(res2, 'finish_reason', None)}): {err2}"


def _load_excluded_specs(
    exclude_specs: list[Path],
    base_commit: str,
    root_dir: Path,
) -> tuple[set[str], list[dict[str, Any]]]:
    """Verify excluded accepted specs on base_commit and return (excluded_names, excluded_props)."""
    ex_names: set[str] = set()
    ex_props: list[dict[str, Any]] = []
    for raw_p in exclude_specs:
        resolved = raw_p if raw_p.is_absolute() else (root_dir / raw_p)
        spec_json_path = resolved / "spec.json" if resolved.is_dir() else resolved
        if not spec_json_path.is_file():
            raise GateError("exclude_spec_missing", f"Excluded spec not found: {spec_json_path}")
        spec = load_spec(spec_json_path)
        if spec.repo.base_commit != base_commit:
            raise GateError(
                "exclude_base_mismatch",
                f"Excluded spec {spec.id} base_commit {spec.repo.base_commit} != {base_commit}",
            )
        alt_root = spec_json_path.parent.parent.parent
        ok, reason = _verify_accepted_evidence(spec.id, base_commit, root_dir)
        if not ok and alt_root != root_dir:
            ok, reason = _verify_accepted_evidence(spec.id, base_commit, alt_root)
        if not ok:
            raise GateError("exclude_evidence_invalid", f"Excluded spec {spec.id} lacks valid ACCEPTED evidence: {reason}")
        ex_names.update(spec.public_names)
        ex_names.update(spec.new_symbols)
        ex_props.append(
            {
                "id": spec.id,
                "slug": spec.id,
                "title": spec.title,
                "category": spec.category,
                "public_names": list(spec.public_names),
                "new_symbols": list(spec.new_symbols),
                "behavior": spec.instruction_path.read_text(encoding="utf-8").strip(),
            }
        )
    return ex_names, ex_props


def _is_harbor_and_replay_passing(val_json: dict[str, Any]) -> bool:
    """Return True iff Harbor nop=0.0, oracle=1.0 and offline replay + network control pass."""
    h_runs = {r.get("run"): r for r in val_json.get("harbor_runs", []) if isinstance(r, dict)}
    for name, exp_reward in (("nop-1", 0.0), ("nop-2", 0.0), ("oracle-1", 1.0), ("oracle-2", 1.0)):
        run = h_runs.get(name)
        if not run or float(run.get("reward", -1.0)) != exp_reward:
            return False
    rep = val_json.get("offline_replay", {})
    for name, exp_reward in (("nop_1", 0.0), ("nop_2", 0.0), ("oracle_1", 1.0), ("oracle_2", 1.0)):
        r = rep.get(name)
        if not isinstance(r, dict) or float(r.get("reward", -1.0)) != exp_reward:
            return False
    return bool(val_json.get("network_control"))


def _extract_oracle_regression_details(pytest_output_path: Path) -> str:
    """Extract failing test IDs and assertion lines from offline oracle pytest output."""
    if not pytest_output_path.is_file():
        return ""
    lines = pytest_output_path.read_text(encoding="utf-8", errors="replace").splitlines()
    picked = [
        ln
        for ln in lines
        if ln.startswith(("FAILED ", "ERROR ", "E   ", ">   ", "___"))
    ]
    if not picked:
        picked = lines[-40:]
    out = "\n".join(picked[:50])
    return out[:2500] + ("\n...[truncated]" if len(out) > 2500 else "")


def _load_resume_seed(
    resume_spec: Path,
    repo_dir: Path,
    root_dir: Path,
    base_commit: str,
) -> dict[str, Any]:
    """Load and verify a source generated spec and its matching validation evidence without modifying them."""
    resolved = resume_spec if resume_spec.is_absolute() else (root_dir / resume_spec)
    spec_json_path = resolved / "spec.json" if resolved.is_dir() else resolved
    if not spec_json_path.is_file():
        raise GateError("resume_spec_missing", f"Resume spec not found: {spec_json_path}")
    spec = load_spec(spec_json_path)
    if spec.repo.base_commit != base_commit:
        raise GateError(
            "resume_base_mismatch",
            f"Resume spec base_commit {spec.repo.base_commit} != repo HEAD {base_commit}",
        )
    val_path = root_dir / "evidence" / spec.id / "validation.json"
    if not val_path.is_file():
        alt_val = spec_json_path.parent.parent.parent / "evidence" / spec.id / "validation.json"
        if alt_val.is_file():
            val_path = alt_val
        else:
            raise GateError("resume_evidence_missing", f"Matching validation.json not found: {val_path}")
    val_json = json.loads(val_path.read_text(encoding="utf-8"))
    actual_sha = hashlib.sha256(spec_json_path.read_bytes()).hexdigest()
    if (
        val_json.get("task_id") != spec.id
        or val_json.get("base_commit") != base_commit
        or val_json.get("spec_sha256") != actual_sha
    ):
        raise GateError(
            "resume_provenance_mismatch",
            f"Validation evidence {val_path} does not match {spec_json_path} at {base_commit}",
        )
    tree_hashes = val_json.get("task_tree_sha256")
    if not isinstance(tree_hashes, dict):
        raise GateError(
            "resume_provenance_mismatch",
            f"Validation evidence {val_path} is missing task_tree_sha256 for {spec.id}",
        )
    seed_files: list[tuple[str, Path]] = [
        ("instruction.md", spec.instruction_path),
        ("solution/solution.patch", spec.solution_patch_path),
        *[(f"tests/{tp.name}", tp) for tp in spec.test_paths],
    ]
    for rel_key, fp in seed_files:
        expected_hash = tree_hashes.get(rel_key)
        actual_file_hash = hashlib.sha256(fp.read_bytes()).hexdigest() if fp.is_file() else None
        if not expected_hash or actual_file_hash != expected_hash:
            raise GateError(
                "resume_provenance_mismatch",
                f"Seed artifact {rel_key} ({fp}) does not match validation evidence {val_path}",
            )
    patch_text = spec.solution_patch_path.read_text(encoding="utf-8")
    target_file = "src/click/types.py"
    for m in re.finditer(r"^diff --git a/(src/[^\s]+) b/", patch_text, flags=re.MULTILINE):
        cand = m.group(1)
        if cand != "src/click/__init__.py":
            target_file = cand
            break
    survivors = [m for m in val_json.get("mutants", {}).get("auto", []) if m.get("applied") and not m.get("killed")]
    return {
        "spec": spec,
        "val_json": val_json,
        "target_file": target_file,
        "instruction_md": spec.instruction_path.read_text(encoding="utf-8"),
        "solution_patch": patch_text,
        "test_name": spec.test_paths[0].name,
        "test_file_text": spec.test_paths[0].read_text(encoding="utf-8"),
        "survivors": survivors,
        "reasons": list(val_json.get("reasons") or []),
        "harbor_and_replay_ok": _is_harbor_and_replay_passing(val_json),
    }


def run_author(
    *,
    n: int,
    repo_dir: Path,
    run_id: str,
    root_dir: Path,
    replay_dir: Path | None = None,
    skip_upstream: bool = False,
    max_requests: int = 60,
    resume_spec: Path | None = None,
    exclude_specs: list[Path] | None = None,
    repair_goal: str = "",
) -> int:
    """Run the full LLM authoring, packaging, validation, and repair loop."""
    from patchforge.__main__ import run_package, run_validate
    from patchforge.llm.types import LLMError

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
        purpose_group="author",
    )
    if getattr(provider, "models", None):
        print(f"AUTHOR MODEL ORDER: {json.dumps(list(provider.models))}")

    state_path = cache_dir / f"author-{run_id}.json"
    state: dict[str, Any] = json.loads(state_path.read_text(encoding="utf-8")) if state_path.is_file() else {"done": []}
    if "done" not in state:
        state["done"] = []

    def _save_state() -> None:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_bytes((json.dumps(state, indent=2) + "\n").encode("utf-8"))

    target_n = 1 if resume_spec is not None else n
    resume_seed: dict[str, Any] | None = None
    stop_reason = "completed"
    excluded_names, excluded_props = _load_excluded_specs(exclude_specs or [], base_commit, root_dir)
    exclusion_block = ""
    if excluded_props:
        ex_lines = [
            f"- {ep['id']} (names={ep['public_names']}): {ep['behavior'][:180]}"
            for ep in excluded_props
        ]
        exclusion_block = (
            "EXCLUDED ALREADY-ACCEPTED FEATURES (do NOT propose these names, behaviors, or renamed equivalents):\n"
            + "\n".join(ex_lines)
            + "\n"
        )

    if resume_spec is not None:
        resume_seed = _load_resume_seed(resume_spec, repo_dir, root_dir, base_commit)
        src_spec: TaskSpec = resume_seed["spec"]
        queue: list[dict[str, Any]] = [
            {
                "idx": 1,
                "spec_id": f"gen-{run_id}-1",
                "status": "pending",
                "reason": "",
                "prop": {
                    "slug": resume_seed["test_name"].removeprefix("test_").removesuffix(".py").replace("_", "-"),
                    "title": src_spec.title,
                    "category": src_spec.category,
                    "target_file": resume_seed["target_file"],
                    "model_after": "Choice",
                    "public_names": list(src_spec.public_names),
                    "new_symbols": list(src_spec.new_symbols),
                    "behavior": resume_seed["instruction_md"],
                },
            }
        ]
    else:
        saved_queue = state.get("queue") if state.get("base_commit") in (None, base_commit) else None
        if isinstance(saved_queue, list) and saved_queue:
            queue = saved_queue
        else:
            propose_count = max(12, target_n * 3)
            propose_prompt = (
                f"Propose {propose_count} distinct new feature ideas for pallets/click (base {base_commit}).\n"
                f"Allowed categories: {CATEGORIES}\n"
                f"{exclusion_block}"
                f"Available src/click modules: {json.dumps([m['file'] + ':' + ','.join(m['public_names'][:8]) for m in repomap['modules']])}\n"
                "Prioritize different Click behaviors, categories, and modules. Avoid duplicate or renamed variants "
                "of the same behavior. Choose focused, self-contained features that can be genuinely implemented "
                "end-to-end without OS-wide monkeypatching or stubbed I/O. Each behavior <= 120 words. Return JSON matching the schema."
            )
            compact_propose = (
                f"Propose 8 distinct new Click feature ideas (base {base_commit}), categories {CATEGORIES}. "
                f"{exclusion_block}Keep each behavior <= 40 words. Return compact JSON matching schema."
            )
            try:
                prop_obj, prop_err = _generate_validated_json(
                    provider,
                    "author-propose",
                    propose_prompt,
                    json_schema=PROPOSE_SCHEMA,
                    phase_kind="propose",
                    compact_prompt=compact_propose,
                )
            except LLMError as exc:
                stop_reason = f"proposal_error: {exc}"
                print(f"AUTHOR BATCH SUMMARY: accepted=0/{target_n} shortfall={target_n} reason={stop_reason}")
                print(f"AUTHOR LEDGER: {json.dumps(ledger.summary())}")
                return 1
            if prop_obj is None:
                stop_reason = f"proposal_error: {prop_err}"
                print(f"AUTHOR BATCH SUMMARY: accepted=0/{target_n} shortfall={target_n} reason={stop_reason}")
                print(f"AUTHOR LEDGER: {json.dumps(ledger.summary())}")
                return 1
            proposals = prop_obj.get("proposals", [])
            chosen = select_proposals(
                proposals,
                len(proposals),
                repo_dir,
                base_commit,
                cache_dir,
                lambda c: None,
                skip_upstream=skip_upstream,
                exclude_names=excluded_names,
                exclude_props=excluded_props,
            )
            queue = [
                {"idx": i, "spec_id": f"gen-{run_id}-{i}", "status": "pending", "reason": "", "prop": p}
                for i, p in enumerate(chosen, 1)
            ]
            state["base_commit"] = base_commit
            state["queue"] = queue
            _save_state()
            if not queue:
                stop_reason = "no_valid_proposals"
                print(f"AUTHOR BATCH SUMMARY: accepted=0/{target_n} shortfall={target_n} reason={stop_reason}")
                print(f"AUTHOR LEDGER: {json.dumps(ledger.summary())}")
                return 1

    # Verify any previously accepted entries (and legacy 'done' entries) against ACCEPTED evidence + hashes
    accepted_ids: set[str] = set()
    if resume_spec is None:
        legacy_done = set(state.get("done") or [])
        for entry in queue:
            sid = entry["spec_id"]
            if entry.get("status") == "accepted" or sid in legacy_done:
                ok, vreason = _verify_accepted_evidence(sid, base_commit, root_dir)
                if ok:
                    entry["status"] = "accepted"
                    entry["reason"] = "verified"
                    accepted_ids.add(sid)
                else:
                    if entry.get("status") == "accepted" or sid in legacy_done:
                        entry["status"] = "pending"
                        entry["reason"] = f"stale_or_missing_evidence: {vreason}"
                        if sid in state["done"]:
                            state["done"].remove(sid)
        # Also verify any legacy 'done' IDs that are not in queue
        for sid in list(state.get("done") or []):
            if sid not in {e["spec_id"] for e in queue}:
                ok, _ = _verify_accepted_evidence(sid, base_commit, root_dir)
                if ok:
                    accepted_ids.add(sid)
                else:
                    state["done"].remove(sid)
        _save_state()

    accepted_count = len(accepted_ids)
    replenish_attempts = 0
    q_idx = 0
    while accepted_count < target_n:
        if q_idx >= len(queue):
            if resume_spec is not None or replenish_attempts >= 1:
                stop_reason = "proposal_queue_exhausted"
                break
            replenish_attempts += 1
            used_names = set(excluded_names) | {
                nm
                for e in queue
                for nm in [*(e["prop"].get("public_names") or []), *(e["prop"].get("new_symbols") or [])]
            }
            used_props = list(excluded_props) + [e["prop"] for e in queue]
            rep_prompt = (
                f"Propose 10 additional distinct new feature ideas for pallets/click (base {base_commit}).\n"
                f"Allowed categories: {CATEGORIES}\n"
                f"{exclusion_block}"
                f"Do NOT reuse any of these names or behaviors: {json.dumps(sorted(used_names))}.\n"
                f"Available src/click modules: {json.dumps([m['file'] + ':' + ','.join(m['public_names'][:8]) for m in repomap['modules']])}\n"
                "Each behavior <= 120 words. Return JSON matching the schema."
            )
            compact_rep = (
                f"Propose 6 distinct Click feature ideas (base {base_commit}), categories {CATEGORIES}. "
                f"Exclude names: {json.dumps(sorted(used_names))}. Keep behavior <= 40 words. Return compact JSON."
            )
            try:
                rep_obj, rep_err = _generate_validated_json(
                    provider,
                    f"author-propose-extra-{replenish_attempts}",
                    rep_prompt,
                    json_schema=PROPOSE_SCHEMA,
                    phase_kind="propose",
                    compact_prompt=compact_rep,
                )
            except LLMError as exc:
                stop_reason = f"llm_stopped: {exc}"
                break
            if rep_obj is None:
                stop_reason = f"proposal_refill_error: {rep_err}"
                break
            more = select_proposals(
                rep_obj.get("proposals", []),
                10,
                repo_dir,
                base_commit,
                cache_dir,
                lambda c: None,
                skip_upstream=skip_upstream,
                exclude_names=used_names,
                exclude_props=used_props,
            )
            if not more:
                stop_reason = "no_more_distinct_proposals"
                break
            start_idx = len(queue) + 1
            for offset, p in enumerate(more):
                queue.append(
                    {
                        "idx": start_idx + offset,
                        "spec_id": f"gen-{run_id}-{start_idx + offset}",
                        "status": "pending",
                        "reason": "",
                        "prop": p,
                    }
                )
            state["queue"] = queue
            _save_state()

        entry = queue[q_idx]
        q_idx += 1
        if entry.get("status") in ("accepted", "rejected"):
            continue
        idx = entry["idx"]
        prop = entry["prop"]
        spec_id = entry["spec_id"]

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
            f"{_PROMPT_REPR_RULES}\n"
        )

        spec_dir = root_dir / "specs" / spec_id
        spec_dir.mkdir(parents=True, exist_ok=True)
        repair_log = root_dir / "evidence" / spec_id / "repair.log"
        repair_log.parent.mkdir(parents=True, exist_ok=True)
        feedback = ""
        focused_prompt: str | None = None
        last_impl: dict[str, Any] | None = None
        verified_checkpoint: dict[str, Any] | None = None
        prev_failing_ids: list[str] = []
        test_name = f"test_{prop['slug'].replace('-', '_')}.py"

        if resume_seed is not None:
            (spec_dir / "instruction.md").write_bytes(resume_seed["instruction_md"].replace("\r\n", "\n").encode("utf-8"))
            (spec_dir / "solution.patch").write_bytes(resume_seed["solution_patch"].replace("\r\n", "\n").encode("utf-8"))
            (spec_dir / test_name).write_bytes(resume_seed["test_file_text"].replace("\r\n", "\n").encode("utf-8"))
            last_impl = {
                "instruction_md": resume_seed["instruction_md"],
                "edits": [],
                "test_file_text": resume_seed["test_file_text"],
                "equivalent_mutants": [],
            }
            if resume_seed["harbor_and_replay_ok"]:
                verified_checkpoint = {
                    "instruction_md": resume_seed["instruction_md"],
                    "solution_patch": resume_seed["solution_patch"],
                    "test_file_text": resume_seed["test_file_text"],
                    "edits": [],
                    "survivors": list(resume_seed["survivors"]),
                    "reasons": ([repair_goal] if repair_goal else []) + list(resume_seed["reasons"]),
                }
            focused_prompt = build_mutation_repair_prompt(
                prop=prop,
                instruction_md=resume_seed["instruction_md"],
                test_file_text=resume_seed["test_file_text"],
                reasons=([repair_goal] if repair_goal else []) + resume_seed["reasons"],
                survivors=resume_seed["survivors"],
                available_anchors=anchor_ctx,
            )

        def _restore_checkpoint() -> None:
            nonlocal last_impl
            if verified_checkpoint is None:
                return
            (spec_dir / "instruction.md").write_bytes(
                verified_checkpoint["instruction_md"].replace("\r\n", "\n").encode("utf-8")
            )
            (spec_dir / "solution.patch").write_bytes(
                verified_checkpoint["solution_patch"].replace("\r\n", "\n").encode("utf-8")
            )
            (spec_dir / test_name).write_bytes(
                verified_checkpoint["test_file_text"].replace("\r\n", "\n").encode("utf-8")
            )
            last_impl = {
                "instruction_md": verified_checkpoint["instruction_md"],
                "edits": list(verified_checkpoint["edits"]),
                "test_file_text": verified_checkpoint["test_file_text"],
                "equivalent_mutants": [],
            }

        cand_accepted = False
        cand_last_reason = "exhausted_repair_rounds"
        aborted_by_llm = False
        for round_idx in range(1, 5):  # initial + up to 3 repair rounds (<= 4 calls)
            try:
                if focused_prompt is not None:
                    compact_repair = (
                        f"Return compact JSON matching schema for {prop['title']} ({req_names}). "
                        "Keep explanations <= 30 words and return only the minimal valid repair."
                    )
                    rep_obj, rep_err = _generate_validated_json(
                        provider,
                        f"author-impl-{idx}-r{round_idx}",
                        focused_prompt,
                        json_schema=TEST_ONLY_REPAIR_SCHEMA,
                        phase_kind="repair",
                        compact_prompt=compact_repair,
                        repair_log=repair_log,
                    )
                    if rep_obj is None:
                        _restore_checkpoint()
                        cand_last_reason = rep_err or "model_output_invalid"
                        continue
                    focused_prompt = None
                    rmode = rep_obj.get("mode")
                    if rmode == "test_only" and last_impl is not None:
                        (spec_dir / test_name).write_bytes(rep_obj["test_file_text"].replace("\r\n", "\n").encode("utf-8"))
                        last_impl["test_file_text"] = rep_obj["test_file_text"]
                        impl = last_impl
                        skip_patch_regen = True
                    elif rmode == "instruction_and_test" and last_impl is not None and (spec_dir / "solution.patch").is_file():
                        new_inst = rep_obj.get("instruction_md") or last_impl.get("instruction_md", "")
                        (spec_dir / "instruction.md").write_bytes(new_inst.replace("\r\n", "\n").encode("utf-8"))
                        (spec_dir / test_name).write_bytes(rep_obj["test_file_text"].replace("\r\n", "\n").encode("utf-8"))
                        last_impl = {
                            "instruction_md": new_inst,
                            "edits": list(last_impl.get("edits", [])),
                            "test_file_text": rep_obj["test_file_text"],
                            "equivalent_mutants": rep_obj.get("equivalent_mutants") or [],
                        }
                        impl = last_impl
                        skip_patch_regen = True
                    else:
                        impl = {
                            "instruction_md": rep_obj.get("instruction_md") or (last_impl or {}).get("instruction_md", ""),
                            "edits": rep_obj.get("edits") or (last_impl or {}).get("edits", []),
                            "test_file_text": rep_obj["test_file_text"],
                            "equivalent_mutants": rep_obj.get("equivalent_mutants") or [],
                        }
                        last_impl = impl
                        skip_patch_regen = False
                else:
                    prompt = impl_prompt if not feedback else f"{impl_prompt}\n\n{feedback}"
                    compact_impl = (
                        f"Implement {prop['title']} ({req_names}) in {target_file}. "
                        "Keep instruction_md <= 80 words, concise edits (position before/after), and 3-5 pytest functions. "
                        "Return compact JSON matching schema."
                    )
                    impl, impl_err = _generate_validated_json(
                        provider,
                        f"author-impl-{idx}-r{round_idx}",
                        prompt,
                        json_schema=IMPLEMENT_SCHEMA,
                        phase_kind="implement",
                        compact_prompt=compact_impl,
                        repair_log=repair_log,
                    )
                    if impl is None:
                        _restore_checkpoint()
                        cand_last_reason = impl_err or "model_output_invalid"
                        continue
                    last_impl = impl
                    skip_patch_regen = False
            except LLMError as exc:
                cand_last_reason = f"llm_stopped: {exc}"
                stop_reason = cand_last_reason
                aborted_by_llm = True
                break

            if not skip_patch_regen:
                (spec_dir / "instruction.md").write_bytes(impl["instruction_md"].replace("\r\n", "\n").encode("utf-8"))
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
                    if verified_checkpoint is not None:
                        _restore_checkpoint()
                        focused_prompt = build_mutation_repair_prompt(
                            prop=prop,
                            instruction_md=verified_checkpoint["instruction_md"],
                            test_file_text=verified_checkpoint["test_file_text"],
                            reasons=verified_checkpoint["reasons"],
                            survivors=verified_checkpoint["survivors"],
                            available_anchors=anchor_ctx,
                            regression_details=f"edit_apply failed: {exc}",
                        )
                    else:
                        feedback = build_repair_feedback(
                            "edit_apply", str(exc), previous_attempt=last_impl, available_anchors=anchor_ctx
                        )
                    with repair_log.open("a", encoding="utf-8", newline="\n") as rf:
                        rf.write(f"=== round {round_idx}: edit_apply ===\n{exc}\n")
                    continue
                files_to_syntax_check = dict(modified)
            else:
                files_to_syntax_check = {}

            files_to_syntax_check[test_name] = (spec_dir / test_name).read_text(encoding="utf-8")
            syn_err = _check_python_syntax(files_to_syntax_check)
            if syn_err is not None:
                syn_msg = (
                    f"{syn_err['file']}:{syn_err['line']}: {syn_err['message']}\n"
                    f"Nearby source:\n{syn_err['nearby_source']}"
                )
                cand_last_reason = f"syntax_check: {syn_err['file']}:{syn_err['line']}: {syn_err['message']}"
                if verified_checkpoint is not None:
                    _restore_checkpoint()
                    focused_prompt = build_mutation_repair_prompt(
                        prop=prop,
                        instruction_md=verified_checkpoint["instruction_md"],
                        test_file_text=verified_checkpoint["test_file_text"],
                        reasons=verified_checkpoint["reasons"],
                        survivors=verified_checkpoint["survivors"],
                        available_anchors=anchor_ctx,
                        regression_details=f"Syntax check failed:\n{syn_msg}",
                    )
                else:
                    feedback = build_repair_feedback(
                        "syntax_check",
                        f"Invalid Python syntax at {syn_err['file']}:{syn_err['line']} ({syn_err['message']})",
                        test_output=syn_msg,
                        previous_attempt=last_impl,
                        available_anchors=anchor_ctx,
                    )
                with repair_log.open("a", encoding="utf-8", newline="\n") as rf:
                    rf.write(f"=== round {round_idx}: syntax_check ===\n{syn_msg}\n")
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
                    cand_accepted = True
                    cand_last_reason = "ACCEPTED"
                    with repair_log.open("a", encoding="utf-8", newline="\n") as rf:
                        rf.write(f"=== round {round_idx}: ACCEPTED ===\n")
                    break
                cand_last_reason = "; ".join(reasons) if reasons else "REJECTED"
                val_json = json.loads((root_dir / "evidence" / spec_id / "validation.json").read_text(encoding="utf-8"))
                survs = [m for m in val_json["mutants"]["auto"] if m["applied"] and not m["killed"]]
                if _is_harbor_and_replay_passing(val_json):
                    verified_checkpoint = {
                        "instruction_md": (spec_dir / "instruction.md").read_text(encoding="utf-8"),
                        "solution_patch": (spec_dir / "solution.patch").read_text(encoding="utf-8"),
                        "test_file_text": (spec_dir / test_name).read_text(encoding="utf-8"),
                        "edits": list((last_impl or {}).get("edits", [])),
                        "survivors": survs,
                        "reasons": list(reasons),
                    }
                    if survs:
                        focused_prompt = build_mutation_repair_prompt(
                            prop=prop,
                            instruction_md=verified_checkpoint["instruction_md"],
                            test_file_text=verified_checkpoint["test_file_text"],
                            reasons=reasons,
                            survivors=survs,
                            available_anchors=anchor_ctx,
                        )
                    else:
                        feedback = build_repair_feedback(
                            "validate",
                            "; ".join(reasons),
                            survivors=survs,
                            previous_attempt=last_impl,
                            available_anchors=anchor_ctx,
                        )
                elif verified_checkpoint is not None:
                    reg_details = _extract_oracle_regression_details(
                        root_dir / "evidence" / spec_id / "offline-replay" / "oracle" / "pytest-output.txt"
                    )
                    _restore_checkpoint()
                    focused_prompt = build_mutation_repair_prompt(
                        prop=prop,
                        instruction_md=verified_checkpoint["instruction_md"],
                        test_file_text=verified_checkpoint["test_file_text"],
                        reasons=reasons,
                        survivors=verified_checkpoint["survivors"],
                        available_anchors=anchor_ctx,
                        regression_details=reg_details or "; ".join(reasons),
                    )
                elif survs:
                    focused_prompt = build_mutation_repair_prompt(
                        prop=prop,
                        instruction_md=(spec_dir / "instruction.md").read_text(encoding="utf-8"),
                        test_file_text=(spec_dir / test_name).read_text(encoding="utf-8"),
                        reasons=reasons,
                        survivors=survs,
                        available_anchors=anchor_ctx,
                    )
                else:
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
                cand_last_reason = f"{exc.gate_name}: {exc.reason.splitlines()[0] if exc.reason else ''}"
                if exc.gate_name == "baseline_collection_failed":
                    focused_prompt = build_collection_repair_prompt(
                        prop=prop,
                        instruction_md=(spec_dir / "instruction.md").read_text(encoding="utf-8"),
                        test_file_text=(spec_dir / test_name).read_text(encoding="utf-8"),
                        reason=exc.reason,
                    )
                    with repair_log.open("a", encoding="utf-8", newline="\n") as rf:
                        rf.write(f"=== round {round_idx}: {exc.gate_name} (focused) ===\n{exc.reason}\n")
                    continue

                if exc.gate_name == "oracle_feature_test_failed":
                    parsed = parse_pytest_assertion_failures(exc.reason)
                    if parsed["is_assertion"]:
                        cur_ids = parsed["failing_ids"]
                        recurring = sorted(set(prev_failing_ids) & set(cur_ids))
                        prev_failing_ids = cur_ids
                        focused_prompt = build_test_repair_prompt(
                            prop=prop,
                            instruction_md=(spec_dir / "instruction.md").read_text(encoding="utf-8"),
                            test_file_text=(spec_dir / test_name).read_text(encoding="utf-8"),
                            reason=exc.reason,
                            parsed=parsed,
                            recurring_ids=recurring,
                            available_anchors=anchor_ctx,
                        )
                        with repair_log.open("a", encoding="utf-8", newline="\n") as rf:
                            rf.write(f"=== round {round_idx}: {exc.gate_name} (focused) ===\n{exc.reason}\n")
                        continue

                cand_last_reason = f"{exc.gate_name}: {exc.reason.splitlines()[0] if exc.reason else ''}"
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

        if cand_accepted:
            accepted_count += 1
            entry["status"] = "accepted"
            entry["reason"] = "ACCEPTED"
            if spec_id not in state["done"]:
                state["done"].append(spec_id)
        elif not aborted_by_llm:
            entry["status"] = "rejected"
            entry["reason"] = cand_last_reason
        else:
            entry["status"] = "pending"
            entry["reason"] = cand_last_reason
        if resume_spec is None:
            state["queue"] = queue
            _save_state()
        if aborted_by_llm:
            break

    shortfall = max(0, target_n - accepted_count)
    if shortfall == 0:
        stop_reason = "completed"
    print(f"AUTHOR BATCH SUMMARY: accepted={accepted_count}/{target_n} shortfall={shortfall} reason={stop_reason}")
    print(f"AUTHOR LEDGER: {json.dumps(ledger.summary())}")
    return 0 if shortfall == 0 else 1
