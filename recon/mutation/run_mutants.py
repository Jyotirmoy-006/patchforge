import difflib
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPIKE_DIR = ROOT / "spikes" / "click-duration"
PATCH_TEXT = (SPIKE_DIR / "solution" / "solution.patch").read_text(encoding="utf-8")
TEST_FILE_TEXT = (SPIKE_DIR / "tests" / "test_duration_type.py").read_text(encoding="utf-8")
OUT_MD = ROOT / "evidence" / "spike" / "mutation-results.md"

MUTANTS: list[tuple[str, str, str, str]] = [
    ("m1_minutes_x30", "src/click/types.py", "            total += int(minutes) * 60", "            total += int(minutes) * 30"),
    ("m2_hours_x360", "src/click/types.py", "            total += int(hours) * 3600", "            total += int(hours) * 360"),
    ("m3_seconds_plus1", "src/click/types.py", "            total += int(seconds)", "            total += int(seconds) + 1"),
    (
        "m4_ignorecase",
        "src/click/types.py",
        '    _PATTERN = re.compile(r"^(?:(\\d+)h)?(?:(\\d+)m)?(?:(\\d+)s)?$", re.ASCII)',
        '    _PATTERN = re.compile(r"^(?:(\\d+)h)?(?:(\\d+)m)?(?:(\\d+)s)?$", re.ASCII | re.IGNORECASE)',
    ),
    (
        "m5_allow_spaces",
        "src/click/types.py",
        '    _PATTERN = re.compile(r"^(?:(\\d+)h)?(?:(\\d+)m)?(?:(\\d+)s)?$", re.ASCII)',
        '    _PATTERN = re.compile(r"^\\s*(?:(\\d+)h)?\\s*(?:(\\d+)m)?\\s*(?:(\\d+)s)?\\s*$", re.ASCII)',
    ),
    (
        "m6_allow_empty",
        "src/click/types.py",
        '        if not isinstance(value, str) or not value:',
        '        if not isinstance(value, str):',
    ),
    (
        "m7_accept_bool",
        "src/click/types.py",
        '        if isinstance(value, int) and not isinstance(value, bool):',
        '        if isinstance(value, int):',
    ),
    (
        "m8_return_float",
        "src/click/types.py",
        '        return total',
        '        return float(total)',
    ),
    (
        "m9_allow_any_order",
        "src/click/types.py",
        """        match = self._PATTERN.fullmatch(value)
        if match is None:
            self.fail(
                _("{value!r} is not a valid duration.").format(value=value),
                param,
                ctx,
            )

        hours, minutes, seconds = match.groups()
        total = 0
        if hours is not None:
            total += int(hours) * 3600
        if minutes is not None:
            total += int(minutes) * 60
        if seconds is not None:
            total += int(seconds)
        return total""",
        """        tokens = re.findall(r"(\\d+)([hms])", value, re.ASCII)
        if not tokens or "".join(f"{n}{u}" for n, u in tokens) != value:
            self.fail(
                _("{value!r} is not a valid duration.").format(value=value),
                param,
                ctx,
            )

        mult = {"h": 3600, "m": 60, "s": 1}
        seen: set[str] = set()
        total = 0
        for num, unit in tokens:
            if unit in seen:
                self.fail(
                    _("{value!r} is not a valid duration.").format(value=value),
                    param,
                    ctx,
                )
            seen.add(unit)
            total += int(num) * mult[unit]
        return total""",
    ),
    (
        "m10_allow_repeats",
        "src/click/types.py",
        '    _PATTERN = re.compile(r"^(?:(\\d+)h)?(?:(\\d+)m)?(?:(\\d+)s)?$", re.ASCII)',
        '    _PATTERN = re.compile(r"^(?:(\\d+)h)*(?:(\\d+)m)*(?:(\\d+)s)*$", re.ASCII)',
    ),
    (
        "m11_wrong_name",
        "src/click/types.py",
        '    name = "duration"',
        '    name = "time"',
    ),
    (
        "m12_no_export",
        "src/click/__init__.py",
        "from .types import DURATION as DURATION\n",
        "",
    ),
]


def docker_exec(cid: str, cmd: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["docker", "exec", cid, "sh", "-c", cmd],
        capture_output=True,
        text=True,
    )


def run_pytest(cid: str) -> tuple[int, list[str], str]:
    res = docker_exec(cid, "pytest -q -rA tests/test_duration_type.py -p no:cacheprovider")
    failed = []
    for line in res.stdout.splitlines():
        if line.startswith(("FAILED ", "ERROR ")):
            node = line.split(" ", 1)[1].split(" - ", 1)[0].strip()
            failed.append(node)
    return res.returncode, failed, res.stdout


def main() -> None:
    start = subprocess.run(
        ["docker", "run", "-d", "--rm", "--network", "none", "click-duration-agent", "sleep", "300"],
        capture_output=True,
        text=True,
        check=True,
    )
    cid = start.stdout.strip()
    try:
        subprocess.run(
            ["docker", "exec", "-i", cid, "sh", "-c", "cat > /work/tests/test_duration_type.py"],
            input=TEST_FILE_TEXT.encode("utf-8"),
            check=True,
        )
        subprocess.run(
            ["docker", "exec", "-i", cid, "sh", "-c", "git apply -"],
            input=PATCH_TEXT.encode("utf-8"),
            check=True,
        )

        rc, failed, out = run_pytest(cid)
        print(f"CONTROL: rc={rc}, failed={failed}")
        for line in out.splitlines()[-3:]:
            print(f"  {line}")

        rows = []
        diffs = []
        applied_count = 0
        killed_count = 0

        for name, rel_path, old, new in MUTANTS:
            # Restore clean patched state
            docker_exec(cid, "git checkout -- src/click/types.py src/click/__init__.py")
            subprocess.run(
                ["docker", "exec", "-i", cid, "sh", "-c", "git apply -"],
                input=PATCH_TEXT.encode("utf-8"),
                check=True,
            )

            content = docker_exec(cid, f"cat /work/{rel_path}").stdout
            occ = content.count(old)
            if occ != 1:
                rows.append((name, "no", "n/a", f"NOT APPLIED (occurrences={occ})"))
                continue

            mutated = content.replace(old, new, 1)
            diff_text = "".join(
                difflib.unified_diff(
                    content.splitlines(keepends=True),
                    mutated.splitlines(keepends=True),
                    fromfile=f"a/{rel_path}",
                    tofile=f"b/{rel_path}",
                    n=2,
                )
            )
            diffs.append((name, diff_text))

            subprocess.run(
                ["docker", "exec", "-i", cid, "sh", "-c", f"cat > /work/{rel_path}"],
                input=mutated.encode("utf-8"),
                check=True,
            )

            applied_count += 1
            rc, failed, _ = run_pytest(cid)
            killed = rc != 0
            if killed:
                killed_count += 1
            rows.append((name, "yes", "yes" if killed else "no", ", ".join(failed) if failed else "-"))

        print("\n=== MUTATION DIFFS ===")
        for name, d in diffs:
            print(f"--- {name} ---")
            print(d.rstrip())

        md_lines = [
            "# Mutation Testing Results (T01b)",
            "",
            "| Mutant | Applied | Killed | Failing Test IDs |",
            "|---|---|---|---|",
        ]
        for name, app, kil, fids in rows:
            md_lines.append(f"| {name} | {app} | {kil} | {fids} |")
        md_lines.append("")
        md_lines.append(f"**Mutation score**: `{killed_count} / {applied_count}` ({killed_count / applied_count:.1%})")
        md_text = "\n".join(md_lines) + "\n"
        OUT_MD.write_text(md_text, encoding="utf-8")
        print("\n" + md_text)
    finally:
        subprocess.run(["docker", "kill", cid], capture_output=True)


if __name__ == "__main__":
    main()
