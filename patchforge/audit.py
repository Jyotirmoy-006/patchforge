"""Instruction audit gate (C1-C2) for PatchForge."""

from __future__ import annotations

import re

from patchforge.gate import GateError
from patchforge.spec import TaskSpec


def _owner_modules(patch_text: str) -> list[str]:
    mods: list[str] = []
    for line in patch_text.splitlines():
        m = re.match(r"^diff --git a/(.+?) b/(.+)$", line)
        if not m:
            continue
        b_path = m.group(2)
        if b_path.startswith("src/") and b_path.endswith(".py"):
            mod = b_path.removeprefix("src/").removesuffix(".py").replace("/", ".")
            if mod.endswith(".__init__"):
                mod = mod.removesuffix(".__init__")
            if mod and mod not in mods:
                mods.append(mod)
            parts = mod.split(".")
            if len(parts) > 1 and parts[-1] not in mods:
                mods.append(parts[-1])
    return mods


def run_instruction_audit(spec: TaskSpec, patch_text: str) -> dict[str, object]:
    """Verify public_names in instruction.md, no leaks, and test file references."""
    inst_text = spec.instruction_path.read_text(encoding="utf-8")

    found: list[str] = []
    missing: list[str] = []
    for name in spec.public_names:
        if re.search(rf"\b{re.escape(name)}\b", inst_text):
            found.append(name)
        else:
            missing.append(name)

    violations: list[str] = []
    if missing:
        violations.append(f"missing public_names in instruction.md: {', '.join(missing)}")

    tests_path_hits = re.findall(r"(?:^|[\s`\"'(])(tests/\S+)", inst_text)
    if tests_path_hits:
        violations.append(f"instruction.md mentions tests/ path(s): {', '.join(tests_path_hits)}")

    if re.search(r"\bhidden\s+tests?\b", inst_text, re.IGNORECASE):
        violations.append("instruction.md mentions 'hidden test'")

    owner_mods = _owner_modules(patch_text)
    test_checks: dict[str, bool] = {}
    for tp in spec.test_paths:
        t_text = tp.read_text(encoding="utf-8")
        ok = any(n in t_text for n in spec.public_names) or any(m in t_text for m in owner_mods)
        test_checks[tp.name] = ok
        if not ok:
            violations.append(f"test file {tp.name} references no public_name or owner module ({', '.join(owner_mods)})")

    result = {
        "passed": len(violations) == 0,
        "found": found,
        "missing": missing,
        "violations": violations,
        "test_file_checks": test_checks,
    }
    if violations:
        raise GateError("instruction_audit", "; ".join(violations))
    return result
