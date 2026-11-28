"""Timeout demonstration for mutant container execution (Part C3)."""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from patchforge.automut import fetch_post_patch_files
from patchforge.baseline import build_image
from patchforge.mutation import exec_mutant_container
from patchforge.spec import load_spec


def main() -> int:
    spec = load_spec(Path("specs/click-duration-v2/spec.json"))
    agent_image = "patchforge-click-duration-v2-agent"

    inspect = subprocess.run(["docker", "image", "inspect", agent_image], capture_output=True, text=True)
    if inspect.returncode != 0:
        build_image(
            Path("tasks/click-duration-v2/environment"),
            Path("tasks/click-duration-v2/environment/Dockerfile"),
            agent_image,
            lambda cmd: None,
        )

    patch_text = spec.solution_patch_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    post_files = fetch_post_patch_files(agent_image, patch_text, ["src/click/types.py"], lambda cmd: None)
    mutated_src = post_files["src/click/types.py"] + "\nwhile True: pass\n"
    tests_map = {
        tp.name: tp.read_text(encoding="utf-8").replace("\r\n", "\n")
        for tp in spec.test_paths
    }

    t0 = time.monotonic()
    res = exec_mutant_container(
        agent_image,
        {
            "patch": patch_text,
            "tests": tests_map,
            "file": "src/click/types.py",
            "mutated_source": mutated_src,
        },
        spec.id,
        "timeout_demo_infinite_loop",
        lambda cmd: print("CMD:", " ".join(cmd)),
        timeout=20,
    )
    elapsed = round(time.monotonic() - t0, 3)
    print(f"RESULT ({elapsed}s):", res)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
