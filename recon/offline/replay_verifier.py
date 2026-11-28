import argparse
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    parser = argparse.ArgumentParser(description="Independent offline Docker verifier replay")
    parser.add_argument("task_dir", type=Path)
    parser.add_argument("mode", choices=["nop", "oracle"])
    parser.add_argument("--image", default="click-duration-tests")
    args = parser.parse_args()

    task_dir = args.task_dir.resolve()
    out_dir = (ROOT / "evidence" / "spike" / "offline-replay" / args.mode).resolve()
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
    if args.mode == "oracle":
        sol_dir = (task_dir / "solution").resolve()
        cmd.extend(["-v", f"{sol_dir}:/solution:ro", args.image, "sh", "-c", "cd /work && git apply /solution/solution.patch && bash /tests/test.sh"])
    else:
        cmd.extend([args.image, "bash", "/tests/test.sh"])

    print("CMD:", " ".join(cmd))
    res = subprocess.run(cmd, capture_output=True, text=True)
    print(f"EXIT:{res.returncode}")
    if res.stdout:
        print("STDOUT:", res.stdout.strip())
    if res.stderr:
        print("STDERR:", res.stderr.strip())

    reward_path = out_dir / "reward.txt"
    breakdown_path = out_dir / "score_breakdown.json"
    print("--- reward.txt ---")
    print(reward_path.read_text(encoding="utf-8").strip() if reward_path.exists() else "MISSING")
    print("--- score_breakdown.json ---")
    print(breakdown_path.read_text(encoding="utf-8").strip() if breakdown_path.exists() else "MISSING")


if __name__ == "__main__":
    main()
