"""Model benchmark (llm-check) and usage aggregation (models-used)."""

from __future__ import annotations

import itertools
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from patchforge.llm import DEFAULT_MODELS, load_llm_config, resolve_api_key
from patchforge.llm.gemini import GeminiProvider, redact_secret
from patchforge.llm.ledger import UsageLedger
from patchforge.llm.transcript import TranscriptRecorder
from patchforge.llm.types import AllModelsFailed, LLMError

_FALLBACK_IMAGE = "python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016"
_CHECK_COUNTER = itertools.count(1)

_DURATION_PROMPT = (
    "Write one Python function parse_duration(value) that returns int seconds, "
    "raising ValueError for anything invalid; follow these rules exactly:\n"
    "1. Return an int number of seconds: '90s'->90, '5m'->300, '2h'->7200, '1h30m'->5400, '1h2m3s'->3723.\n"
    "2. Accepted string format: one to three segments of <digits><unit> where units are h, m, s "
    "(lowercase only), in order h then m then s, each unit appearing at most once, with no spaces. "
    "<digits> means the ASCII characters 0 to 9 only.\n"
    "3. If value is already an int (and not a bool), return it unchanged.\n"
    "4. Any other input (such as 'abc', '', '5x', '-5m', '1.5h', '30s5m', '5m5m', '1 h', "
    "uppercase units, or non-ASCII digits) must raise ValueError.\n"
    "Reply with only the function in one python code block."
)

_EVAL_HARNESS = """
import json
_VALID = [("90s", 90), ("5m", 300), ("2h", 7200), ("1h30m", 5400), ("1h2m3s", 3723), ("0s", 0)]
_INVALID = ["abc", "", "5x", "-5m", "1.5h", "30s5m", "5m5m", "1 h", "5M", "1h 30m", "\\u0663s"]
passed = 0
failed = []
for inp, exp in _VALID:
    try:
        got = parse_duration(inp)
        if got == exp and type(got) is int:
            passed += 1
        else:
            failed.append(repr(inp))
    except Exception:
        failed.append(repr(inp))
for inp in _INVALID:
    try:
        parse_duration(inp)
        failed.append(repr(inp))
    except ValueError:
        passed += 1
    except Exception:
        failed.append(repr(inp))
print(json.dumps({"passed": passed, "total": len(_VALID) + len(_INVALID), "failed": failed}))
"""


def extract_python_code(text: str) -> str | None:
    """Extract the first python fenced code block (or generic fenced block) from text."""
    m = re.search(r"```python\s*\r?\n(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if m:
        return m.group(1).strip()
    m2 = re.search(r"```\s*\r?\n(.*?)```", text, re.DOTALL)
    if m2:
        return m2.group(1).strip()
    return None


def pick_benchmark_image() -> str:
    """Use patchforge-click-duration-v3-agent if present locally, else pinned python:3.12-slim."""
    res = subprocess.run(
        ["docker", "image", "inspect", "patchforge-click-duration-v3-agent"],
        capture_output=True,
        text=True,
    )
    return "patchforge-click-duration-v3-agent" if res.returncode == 0 else _FALLBACK_IMAGE


def score_duration_code(code: str, image: str) -> tuple[int, list[str]]:
    """Run extracted parse_duration code in an offline Docker container against 17 checks."""
    cname = f"pf-llmchk-{next(_CHECK_COUNTER)}"
    script = code + "\n" + _EVAL_HARNESS
    cmd = [
        "docker",
        "run",
        "--rm",
        "-i",
        "--network",
        "none",
        "--memory",
        "512m",
        "--pids-limit",
        "128",
        "--name",
        cname,
        image,
        "python3",
        "-",
    ]
    try:
        res = subprocess.run(cmd, input=script.encode("utf-8"), capture_output=True, timeout=20)
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "rm", "-f", cname], capture_output=True)
        return 0, ["<timeout>"]
    if res.returncode != 0:
        return 0, ["<runtime_error>"]
    lines = res.stdout.decode("utf-8", errors="replace").strip().splitlines()
    if not lines:
        return 0, ["<no_output>"]
    try:
        data = json.loads(lines[-1])
        return int(data["passed"]), list(data["failed"])
    except (json.JSONDecodeError, KeyError, ValueError):
        return 0, ["<bad_json>"]


def order_benchmark_models(results: list[dict[str, Any]]) -> tuple[list[str], bool]:
    """Order HTTP-200 models by checks_passed desc, totalTokenCount asc, then latency_sec asc."""
    ok_models = [r for r in results if r.get("status") == 200]
    ok_models.sort(
        key=lambda r: (
            -int(r.get("checks_passed", 0)),
            int((r.get("usage") or {}).get("totalTokenCount", 999999)),
            float(r.get("latency_sec", 9999.0)),
        )
    )
    ordered = [str(r["model"]) for r in ok_models]
    low_warn = bool(ok_models) and all(int(r.get("checks_passed", 0)) < 9 for r in ok_models)
    return ordered, low_warn


def _finalize_benchmark(
    root_dir: Path,
    run_id: str,
    image: str,
    results: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    docs_path = root_dir / "docs" / "llm-models.json"
    docs_path.parent.mkdir(parents=True, exist_ok=True)
    docs_path.write_bytes(
        (json.dumps({"run_id": run_id, "image": image, "results": results}, indent=2) + "\n").encode("utf-8")
    )

    ordered, low_warn = order_benchmark_models(results)
    if low_warn:
        print("WARNING: No 200-status model passed at least 9 of 17 checks.")

    cfg_path = root_dir / "config" / "llm.json"
    cfg = load_llm_config(cfg_path)
    if ordered:
        cfg["models"] = ordered
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_bytes((json.dumps(cfg, indent=2) + "\n").encode("utf-8"))

    print("| Model | Status | Latency (s) | Tokens | Checks Passed |")
    print("|---|---|---|---|---|")
    for r in results:
        tok = r["usage"].get("totalTokenCount", "-") if isinstance(r.get("usage"), dict) else "-"
        lat = r["latency_sec"] if r["latency_sec"] is not None else "-"
        st = r["status"] if r["status"] == 200 else str(r["error"])[:48]
        print(f"| {r['model']} | {st} | {lat} | {tok} | {r['checks_passed']}/17 |")
    return results


def rescore_llm_check(transcript_dir: Path, *, root_dir: Path) -> list[dict[str, Any]]:
    """Re-run Docker scoring on saved llm-check transcripts without any API calls."""
    if not transcript_dir.is_dir():
        raise FileNotFoundError(f"Transcript directory not found: {transcript_dir}")
    image = pick_benchmark_image()
    results: list[dict[str, Any]] = []
    for p in sorted(transcript_dir.glob("*.json")):
        if p.name == "ledger.json":
            continue
        data = json.loads(p.read_text(encoding="utf-8"))
        chain = data.get("model_chain") or []
        model = str(data.get("model") or (chain[0] if chain else p.stem))
        text = data.get("text")
        attempts = data.get("attempts") or []
        last_att = attempts[-1] if attempts else {}
        if text is not None and last_att.get("status") == 200:
            code = extract_python_code(str(text))
            passed, failed = score_duration_code(code, image) if code else (0, ["<no_code_block>"])
            results.append(
                {
                    "model": model,
                    "status": 200,
                    "error": None,
                    "latency_sec": last_att.get("latency_sec"),
                    "usage": data.get("usage") or {},
                    "model_version": data.get("model_version"),
                    "finish_reason": data.get("finish_reason"),
                    "checks_passed": passed,
                    "checks_total": 17,
                    "failing_inputs": failed,
                }
            )
        else:
            results.append(
                {
                    "model": model,
                    "status": "error",
                    "error": str(last_att.get("error") or "request failed"),
                    "latency_sec": None,
                    "usage": {},
                    "model_version": None,
                    "finish_reason": None,
                    "checks_passed": 0,
                    "checks_total": 17,
                    "failing_inputs": ["<request_failed>"],
                }
            )
    return _finalize_benchmark(root_dir, transcript_dir.name, image, results)


def run_llm_check(
    *,
    root_dir: Path,
    models: list[str] | None = None,
    max_requests: int = 25,
) -> list[dict[str, Any]]:
    """Benchmark candidate models on parse_duration and write docs/llm-models.json and config/llm.json."""
    api_key = resolve_api_key(root_dir / ".env")
    if not api_key:
        raise ValueError("PATCHFORGE_LLM_API_KEY is not set in environment or .env")

    candidates = models if models else list(DEFAULT_MODELS)
    run_id = "llm-check-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = root_dir / "transcripts" / run_id
    ledger = UsageLedger(run_id, run_dir / "ledger.json", max_requests=max_requests)
    recorder = TranscriptRecorder(run_dir)
    image = pick_benchmark_image()

    results: list[dict[str, Any]] = []
    for model in candidates:
        provider = GeminiProvider(
            [model],
            api_key,
            ledger,
            recorder,
            max_transient_attempts=2,
        )
        try:
            res = provider.generate("llm-check", _DURATION_PROMPT, temperature=0.2)
            code = extract_python_code(res.text)
            if code:
                passed, failed = score_duration_code(code, image)
            else:
                passed, failed = 0, ["<no_code_block>"]
            results.append(
                {
                    "model": model,
                    "status": 200,
                    "error": None,
                    "latency_sec": res.latency_sec,
                    "usage": res.usage,
                    "model_version": res.model_version,
                    "finish_reason": res.finish_reason,
                    "checks_passed": passed,
                    "checks_total": 17,
                    "failing_inputs": failed,
                }
            )
        except AllModelsFailed as exc:
            reason = exc.reasons.get(model, str(exc))
            results.append(
                {
                    "model": model,
                    "status": "error",
                    "error": redact_secret(reason, api_key),
                    "latency_sec": None,
                    "usage": {},
                    "model_version": None,
                    "finish_reason": None,
                    "checks_passed": 0,
                    "checks_total": 17,
                    "failing_inputs": ["<request_failed>"],
                }
            )
        except LLMError as exc:
            results.append(
                {
                    "model": model,
                    "status": type(exc).__name__,
                    "error": redact_secret(str(exc), api_key),
                    "latency_sec": None,
                    "usage": {},
                    "model_version": None,
                    "finish_reason": None,
                    "checks_passed": 0,
                    "checks_total": 17,
                    "failing_inputs": ["<request_failed>"],
                }
            )

    return _finalize_benchmark(root_dir, run_id, image, results)


def aggregate_models_used(root_dir: Path) -> list[dict[str, Any]]:
    """Aggregate every transcripts/*/ledger.json into docs/models-used.json and print a table."""
    totals: dict[str, dict[str, int]] = {}
    t_dir = root_dir / "transcripts"
    if t_dir.is_dir():
        for lp in sorted(t_dir.glob("*/ledger.json")):
            data = json.loads(lp.read_text(encoding="utf-8"))
            for model, stats in data.get("models", {}).items():
                entry = totals.setdefault(
                    model,
                    {"requests": 0, "successes": 0, "failures": 0, "input_tokens": 0, "output_tokens": 0},
                )
                entry["requests"] += int(stats.get("requests", 0))
                entry["successes"] += int(stats.get("successes", 0))
                entry["failures"] += int(stats.get("failures", 0))
                entry["input_tokens"] += int(stats.get("input_tokens", 0))
                entry["output_tokens"] += int(stats.get("output_tokens", 0))

    rows = [{"model": m, **totals[m]} for m in sorted(totals)]
    out_path = root_dir / "docs" / "models-used.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes((json.dumps({"models": rows}, indent=2) + "\n").encode("utf-8"))

    print("| Model | Requests | Successes | Failures | Input Tokens | Output Tokens |")
    print("|---|---|---|---|---|---|")
    for r in rows:
        print(
            f"| {r['model']} | {r['requests']} | {r['successes']} | {r['failures']} | "
            f"{r['input_tokens']} | {r['output_tokens']} |"
        )
    return rows
