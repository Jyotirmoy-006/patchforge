import json
from pathlib import Path

TESTS_DIR = Path("/tests")
LOG_DIR = Path("/logs/verifier")
PYTEST_OUTPUT = LOG_DIR / "pytest-output.txt"


def parse_passed_node_ids(text: str) -> set[str]:
    """Extract PASSED node ids from `pytest -q -rA` output.

    In pytest `-rA` short test summary, passing tests appear as `PASSED <node_id>`
    with no trailing ` - <reason>` suffix, unlike `FAILED`/`ERROR`/`SKIPPED`.
    Limit: assumes node ids do not contain newlines or trailing whitespace.
    """
    passed: set[str] = set()
    for line in text.splitlines():
        if line.startswith("PASSED "):
            passed.add(line[len("PASSED ") :].rstrip())
    return passed


def main() -> None:
    f2p_ids: list[str] = json.loads((TESTS_DIR / "fail_to_pass.json").read_text())
    p2p_ids: list[str] = json.loads((TESTS_DIR / "pass_to_pass.json").read_text())

    if PYTEST_OUTPUT.exists():
        passed_ids = parse_passed_node_ids(PYTEST_OUTPUT.read_text(errors="replace"))
    else:
        passed_ids = set()

    p2p_failed = [nid for nid in p2p_ids if nid not in passed_ids]
    f2p_passed = [nid for nid in f2p_ids if nid in passed_ids]
    f2p_failed = [nid for nid in f2p_ids if nid not in passed_ids]

    if p2p_failed:
        reward = 0.0
    elif len(f2p_ids) > 0 and len(f2p_passed) == len(f2p_ids):
        reward = 1.0
    elif len(f2p_ids) > 0:
        reward = len(f2p_passed) / len(f2p_ids)
    else:
        reward = 0.0

    breakdown = {
        "reward": reward,
        "f2p_total": len(f2p_ids),
        "f2p_passed": len(f2p_passed),
        "f2p_failed": f2p_failed,
        "p2p_total": len(p2p_ids),
        "p2p_passed": len(p2p_ids) - len(p2p_failed),
        "p2p_failed": p2p_failed,
    }

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    (LOG_DIR / "reward.txt").write_text(f"{reward}\n")
    (LOG_DIR / "score_breakdown.json").write_text(json.dumps(breakdown, indent=2) + "\n")


if __name__ == "__main__":
    main()
