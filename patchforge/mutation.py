"""Offline mutation testing (V4: automatic + targeted) for PatchForge."""

from __future__ import annotations

import itertools
import json
import re
import subprocess
import time
from pathlib import Path
from typing import Callable

from patchforge.automut import AutoMutant, generate_auto_mutants
from patchforge.spec import MutantSpec, TaskSpec

MUTANT_TIMEOUT_SEC = 120
_CONTAINER_COUNTER = itertools.count(1)

_RUNNER_SCRIPT = """import json, subprocess, sys
from pathlib import Path

payload = json.loads(sys.stdin.read())
subprocess.run(["git", "-C", "/work", "apply", "-"], input=payload["patch"], text=True, check=True)

for name, text in payload["tests"].items():
    Path(f"/work/tests/{name}").write_text(text, encoding="utf-8")

target = Path("/work") / payload["file"]
if "mutated_source" in payload:
    target.write_text(payload["mutated_source"], encoding="utf-8")
else:
    content = target.read_text(encoding="utf-8")
    occ = content.count(payload["old"])
    if occ != 1:
        print(json.dumps({"applied": False, "occurrences": occ, "killed": False, "failing_ids": [], "output": ""}))
        sys.exit(0)
    target.write_text(content.replace(payload["old"], payload["new"], 1), encoding="utf-8")

rel_tests = [f"tests/{n}" for n in payload["tests"]]
res = subprocess.run(
    ["pytest", "-q", "-rA", "-p", "no:cacheprovider", *rel_tests],
    cwd="/work",
    capture_output=True,
    text=True,
)
failing = []
for line in res.stdout.splitlines():
    if line.startswith(("FAILED ", "ERROR ")):
        failing.append(line.split(" ", 1)[1].split(" - ", 1)[0].strip())
combined = (res.stdout + "\\n" + res.stderr).strip()
print(json.dumps({"applied": True, "occurrences": 1, "killed": res.returncode != 0, "failing_ids": failing, "output": combined}))
"""


def _safe_container_name(spec_id: str, mutant_id: str) -> str:
    raw_id = re.sub(r"[^a-zA-Z0-9_.-]", "-", mutant_id)[:40]
    raw_spec = re.sub(r"[^a-zA-Z0-9_.-]", "-", spec_id)
    return f"pf-mut-{raw_spec}-{raw_id}-{next(_CONTAINER_COUNTER)}"


def _classify_killed_by(applied: bool, killed: bool, output: str) -> str:
    if not applied or not killed:
        return "none"
    if "ERROR collecting" in output or "ImportError" in output or "SyntaxError" in output:
        return "collection_error"
    return "assertion"


def exec_mutant_container(
    agent_image: str,
    payload_dict: dict[str, object],
    spec_id: str,
    mutant_id: str,
    log_cmd: Callable[[list[str]], None],
    *,
    timeout: int = MUTANT_TIMEOUT_SEC,
) -> dict[str, object]:
    """Run one mutant payload in an isolated offline container with timeout and cleanup."""
    cname = _safe_container_name(spec_id, mutant_id)
    payload = json.dumps(payload_dict)
    cmd = [
        "docker",
        "run",
        "--rm",
        "-i",
        "--network",
        "none",
        "--memory",
        "1g",
        "--pids-limit",
        "256",
        "--name",
        cname,
        agent_image,
        "python3",
        "-c",
        _RUNNER_SCRIPT,
    ]
    log_cmd(cmd)
    try:
        res = subprocess.run(cmd, input=payload.encode("utf-8"), capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        rm_cmd = ["docker", "rm", "-f", cname]
        log_cmd(rm_cmd)
        subprocess.run(rm_cmd, capture_output=True)
        return {
            "id": mutant_id,
            "applied": True,
            "killed": True,
            "killed_by": "timeout",
            "failing_ids": [],
        }

    if res.returncode != 0:
        err = res.stderr.decode("utf-8", errors="replace").strip()
        return {
            "id": mutant_id,
            "applied": False,
            "killed": False,
            "killed_by": "none",
            "failing_ids": [],
            "error": err,
        }
    out = res.stdout.decode("utf-8", errors="replace").strip().splitlines()[-1]
    data = json.loads(out)
    applied = bool(data["applied"])
    killed = bool(data["killed"])
    combined = str(data.get("output", ""))
    return {
        "id": mutant_id,
        "applied": applied,
        "killed": killed,
        "killed_by": _classify_killed_by(applied, killed, combined),
        "failing_ids": list(data["failing_ids"]),
    }


def run_mutant(
    spec: TaskSpec,
    agent_image: str,
    mutant: MutantSpec,
    patch_text: str,
    tests_map: dict[str, str],
    log_cmd: Callable[[list[str]], None],
    *,
    timeout: int = MUTANT_TIMEOUT_SEC,
) -> dict[str, object]:
    """Run one targeted mutant inside an offline container and return its outcome."""
    res = exec_mutant_container(
        agent_image,
        {
            "patch": patch_text,
            "tests": tests_map,
            "file": mutant.file,
            "old": mutant.old,
            "new": mutant.new,
        },
        spec.id,
        mutant.id,
        log_cmd,
        timeout=timeout,
    )
    res["kind"] = "targeted"
    res["file"] = mutant.file
    res["equivalent"] = mutant.id in spec.equivalent_mutants
    return res


def run_auto_mutant(
    spec: TaskSpec,
    agent_image: str,
    mutant: AutoMutant,
    patch_text: str,
    tests_map: dict[str, str],
    log_cmd: Callable[[list[str]], None],
    *,
    timeout: int = MUTANT_TIMEOUT_SEC,
) -> dict[str, object]:
    """Run one automatic mutant inside an offline container and return its outcome."""
    res = exec_mutant_container(
        agent_image,
        {
            "patch": patch_text,
            "tests": tests_map,
            "file": mutant.file,
            "mutated_source": mutant.mutated_source,
        },
        spec.id,
        mutant.id,
        log_cmd,
        timeout=timeout,
    )
    res["kind"] = "auto"
    res["operator"] = mutant.operator
    res["file"] = mutant.file
    res["line"] = mutant.line
    res["col"] = mutant.col
    res["old_text"] = mutant.old_text
    res["new_text"] = mutant.new_text
    res["equivalent"] = mutant.id in spec.equivalent_mutants
    return res


def run_all_mutants(
    spec: TaskSpec,
    agent_image: str,
    log_cmd: Callable[[list[str]], None],
) -> dict[str, object]:
    """V4: Generate and run automatic mutants plus targeted mutants in offline containers."""
    patch_text = spec.solution_patch_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    tests_map = {
        tp.name: tp.read_text(encoding="utf-8").replace("\r\n", "\n")
        for tp in spec.test_paths
    }

    t_auto_start = time.monotonic()
    auto_mutants, auto_stats = generate_auto_mutants(agent_image, patch_text, log_cmd, cap=60)
    auto_results = [
        run_auto_mutant(spec, agent_image, m, patch_text, tests_map, log_cmd)
        for m in auto_mutants
    ]
    auto_sec = round(time.monotonic() - t_auto_start, 3)

    t_targ_start = time.monotonic()
    targeted_results = [
        run_mutant(spec, agent_image, m, patch_text, tests_map, log_cmd)
        for m in spec.mutants
    ]
    targeted_sec = round(time.monotonic() - t_targ_start, 3)

    op_counts: dict[str, dict[str, int]] = dict(auto_stats.get("op_counts", {}))  # type: ignore[arg-type]
    per_operator: dict[str, dict[str, object]] = {}
    for op, base_c in sorted(op_counts.items()):
        per_operator[op] = {
            "generated": base_c["generated"],
            "invalid": base_c["invalid"],
            "applied": 0,
            "killed": 0,
            "survived": 0,
        }
    for r in auto_results:
        op = str(r["operator"])
        entry = per_operator.setdefault(op, {"generated": 0, "invalid": 0, "applied": 0, "killed": 0, "survived": 0})
        if r["applied"]:
            entry["applied"] = int(entry["applied"]) + 1
            if r["killed"]:
                entry["killed"] = int(entry["killed"]) + 1
            else:
                entry["survived"] = int(entry["survived"]) + 1

    killed_by_counts: dict[str, int] = {"assertion": 0, "collection_error": 0, "timeout": 0, "none": 0}
    for r in auto_results + targeted_results:
        kb = str(r.get("killed_by", "none"))
        killed_by_counts[kb] = killed_by_counts.get(kb, 0) + 1

    auto_applied = sum(1 for r in auto_results if r["applied"])
    auto_killed = sum(1 for r in auto_results if r["applied"] and r["killed"])
    auto_survived = sum(1 for r in auto_results if r["applied"] and not r["killed"])
    auto_equiv = sum(1 for r in auto_results if r["applied"] and not r["killed"] and r["equivalent"])

    targ_applied = sum(1 for r in targeted_results if r["applied"])
    targ_killed = sum(1 for r in targeted_results if r["applied"] and r["killed"])
    targ_survived = sum(1 for r in targeted_results if r["applied"] and not r["killed"])
    targ_equiv = sum(1 for r in targeted_results if r["applied"] and not r["killed"] and r["equivalent"])

    return {
        "auto": auto_results,
        "targeted": targeted_results,
        "auto_counts": {
            "generated": auto_stats["generated"],
            "invalid": auto_stats["invalid"],
            "valid": auto_stats["valid"],
            "cap": auto_stats["cap"],
            "k": auto_stats["k"],
            "selected": auto_stats["selected"],
            "applied": auto_applied,
            "killed": auto_killed,
            "survived": auto_survived,
            "equivalent_survived": auto_equiv,
        },
        "targeted_counts": {
            "total": len(targeted_results),
            "applied": targ_applied,
            "killed": targ_killed,
            "survived": targ_survived,
            "equivalent_survived": targ_equiv,
        },
        "killed_by_counts": killed_by_counts,
        "per_operator": per_operator,
        "timings": {"auto_sec": auto_sec, "targeted_sec": targeted_sec},
    }
