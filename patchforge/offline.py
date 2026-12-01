"""Independent offline Docker verifier replay and network control (V3)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Callable

from patchforge.baseline import build_image

_PROBE_SCRIPT = """import socket
lines = []
try:
    with socket.create_connection(("1.1.1.1", 443), timeout=5):
        lines.append("1.1.1.1:443 -> OK")
except Exception as e:
    lines.append(f"1.1.1.1:443 -> {type(e).__name__}: {e}")
try:
    res = socket.getaddrinfo("pypi.org", 443)
    lines.append(f"pypi.org:443 -> OK ({len(res)} addr)")
except Exception as e:
    lines.append(f"pypi.org:443 -> {type(e).__name__}: {e}")
print("\\n".join(lines))
"""


def build_verifier_image(
    task_dir: Path,
    task_id: str,
    log_cmd: Callable[[list[str]], None],
) -> tuple[str, str]:
    """Build patchforge-<id>-tests from tasks/<id>/tests/Dockerfile."""
    tests_dir = task_dir / "tests"
    df_path = tests_dir / "Dockerfile"
    if not df_path.is_file():
        existing = sorted(p.name for p in tests_dir.iterdir()) if tests_dir.is_dir() else []
        raise FileNotFoundError(f"Verifier Dockerfile missing at {df_path} (tests_dir entries: {existing})")
    tag = f"patchforge-{task_id}-tests"
    img_id = build_image(tests_dir, df_path, tag, log_cmd)
    return tag, img_id


def run_offline_replay(
    task_dir: Path,
    verifier_image: str,
    mode: str,
    evidence_replay_dir: Path,
    log_cmd: Callable[[list[str]], None],
) -> dict[str, object]:
    """Run nop or oracle verifier inside Docker with --network none."""
    out_dir = (evidence_replay_dir / mode).resolve()
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        "docker",
        "run",
        "--rm",
        "--network",
        "none",
        "-v",
        f"{out_dir}:/logs/verifier",
    ]
    if mode == "oracle":
        sol_dir = (task_dir / "solution").resolve()
        cmd.extend(
            [
                "-v",
                f"{sol_dir}:/solution:ro",
                verifier_image,
                "sh",
                "-c",
                "cd /work && git apply /solution/solution.patch && bash /tests/test.sh",
            ]
        )
    else:
        cmd.extend([verifier_image, "bash", "/tests/test.sh"])

    log_cmd(cmd)
    res = subprocess.run(cmd, capture_output=True, text=True)

    reward_path = out_dir / "reward.txt"
    reward_val: float | None = None
    if reward_path.is_file():
        try:
            reward_val = float(reward_path.read_text(encoding="utf-8").strip())
        except ValueError:
            reward_val = None

    return {
        "mode": mode,
        "exit_code": res.returncode,
        "reward": reward_val,
    }


def run_network_control(
    verifier_image: str,
    log_cmd: Callable[[list[str]], None],
) -> dict[str, object]:
    """Run network probe with --network none (must fail) and default network (must succeed)."""
    cmd_none = ["docker", "run", "--rm", "-i", "--network", "none", verifier_image, "python3", "-"]
    log_cmd(cmd_none)
    res_none = subprocess.run(cmd_none, input=_PROBE_SCRIPT, capture_output=True, text=True)

    cmd_pub = ["docker", "run", "--rm", "-i", verifier_image, "python3", "-"]
    log_cmd(cmd_pub)
    res_pub = subprocess.run(cmd_pub, input=_PROBE_SCRIPT, capture_output=True, text=True)

    none_out = res_none.stdout.strip()
    pub_out = res_pub.stdout.strip()
    none_blocked = ("-> OK" not in none_out) and ("->" in none_out)
    pub_ok = none_ok = pub_out.count("-> OK") == 2
    _ = none_ok

    return {
        "offline_blocked": none_blocked,
        "offline_output": none_out,
        "public_succeeded": pub_ok,
        "public_output": pub_out,
        "behaved": bool(none_blocked and pub_ok),
    }
