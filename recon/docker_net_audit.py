"""Audit commands.log per invocation for docker run --network none compliance (Part D2)."""

from __future__ import annotations

import sys
from pathlib import Path


def audit_commands_log(log_path: Path) -> int:
    lines = log_path.read_text(encoding="utf-8").splitlines()
    invocations: list[tuple[str, list[str], list[str]]] = []
    cur_header = "(no header)"
    cur_all: list[str] = []
    cur_no_none: list[str] = []

    for line in lines:
        if line.startswith("# invocation:"):
            if cur_all or cur_header != "(no header)":
                invocations.append((cur_header, cur_all, cur_no_none))
            cur_header = line
            cur_all = []
            cur_no_none = []
        elif line.startswith("docker run "):
            cur_all.append(line)
            if "--network none" not in line:
                cur_no_none.append(line)

    if cur_all or cur_header != "(no header)":
        invocations.append((cur_header, cur_all, cur_no_none))

    print(f"LOG: {log_path} (invocations={len(invocations)})")
    for idx, (hdr, all_runs, no_none) in enumerate(invocations, 1):
        print(f"  [{idx}] {hdr}")
        print(f"      docker_run_total={len(all_runs)}, without_--network_none={len(no_none)}")
        for bad in no_none:
            print(f"      NO_NONE: {bad}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if not args:
        print("Usage: python recon/docker_net_audit.py <commands.log>", file=sys.stderr)
        return 2
    return audit_commands_log(Path(args[0]))


if __name__ == "__main__":
    raise SystemExit(main())
