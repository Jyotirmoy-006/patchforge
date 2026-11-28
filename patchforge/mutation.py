"""Offline mutation testing (V4) for PatchForge."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Callable

from patchforge.spec import MutantSpec, TaskSpec

_RUNNER_SCRIPT = """import json, subprocess, sys
from pathlib import Path

payload = json.loads(sys.stdin.read())
subprocess.run(["git", "-C", "/work", "apply", "-"], input=payload["patch"], text=True, check=True)

for name, text in payload["tests"].items():
    Path(f"/work/tests/{name}").write_text(text, encoding="utf-8")

target = Path("/work") / payload["file"]
content = target.read_text(encoding="utf-8")
occ = content.count(payload["old"])
if occ != 1:
    print(json.dumps({"applied": False, "occurrences": occ, "killed": False, "failing_ids": []}))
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
print(json.dumps({"applied": True, "occurrences": 1, "killed": res.returncode != 0, "failing_ids": failing}))
"""


def run_mutant(
    spec: TaskSpec,
    agent_image: str,
    mutant: MutantSpec,
    patch_text: str,
    tests_map: dict[str, str],
    log_cmd: Callable[[list[str]], None],
) -> dict[str, object]:
    """Run one mutant inside an offline container and return its outcome."""
    payload = json.dumps(
        {
            "patch": patch_text,
            "tests": tests_map,
            "file": mutant.file,
            "old": mutant.old,
            "new": mutant.new,
        }
    )
    cmd = ["docker", "run", "--rm", "-i", "--network", "none", agent_image, "python3", "-c", _RUNNER_SCRIPT]
    log_cmd(cmd)
    res = subprocess.run(cmd, input=payload.encode("utf-8"), capture_output=True)
    if res.returncode != 0:
        err = res.stderr.decode("utf-8", errors="replace").strip()
        return {
            "id": mutant.id,
            "applied": False,
            "killed": False,
            "failing_ids": [],
            "error": err,
        }
    out = res.stdout.decode("utf-8", errors="replace").strip().splitlines()[-1]
    data = json.loads(out)
    return {
        "id": mutant.id,
        "applied": bool(data["applied"]),
        "killed": bool(data["killed"]),
        "failing_ids": list(data["failing_ids"]),
    }


def run_all_mutants(
    spec: TaskSpec,
    agent_image: str,
    log_cmd: Callable[[list[str]], None],
) -> list[dict[str, object]]:
    """V4: Run every mutant in spec.mutants in isolated offline containers."""
    patch_text = spec.solution_patch_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    tests_map = {
        tp.name: tp.read_text(encoding="utf-8").replace("\r\n", "\n")
        for tp in spec.test_paths
    }
    return [run_mutant(spec, agent_image, m, patch_text, tests_map, log_cmd) for m in spec.mutants]
