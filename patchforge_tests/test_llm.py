"""Offline unit tests for patchforge.llm using a local fake HTTP server."""

from __future__ import annotations

import http.server
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from typing import Any

from patchforge.llm import resolve_api_key
from patchforge.llm.check import extract_python_code, order_benchmark_models
from patchforge.llm.gemini import GeminiProvider
from patchforge.llm.ledger import UsageLedger
from patchforge.llm.replay import ReplayProvider
from patchforge.llm.transcript import TranscriptRecorder
from patchforge.llm.types import AllModelsFailed, BudgetExceeded, TranscriptMiss


class _FakeGeminiHandler(http.server.BaseHTTPRequestHandler):
    routes: list[tuple[int, dict[str, Any]]] = []
    recorded_requests: list[dict[str, Any]] = []

    def log_message(self, format: str, *args: object) -> None:
        return

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(length).decode("utf-8")
        self.recorded_requests.append(
            {
                "path": self.path,
                "headers": {k.lower(): v for k, v in self.headers.items()},
                "body": json.loads(raw_body),
            }
        )
        if self.routes:
            status, payload = self.routes.pop(0)
        else:
            status, payload = 200, {
                "modelVersion": "gemini-fake-1",
                "candidates": [{"content": {"parts": [{"text": "ok"}]}, "finishReason": "STOP"}],
                "usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 2, "totalTokenCount": 7},
            }
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class TestLLMClient(unittest.TestCase):
    def setUp(self) -> None:
        _FakeGeminiHandler.routes = []
        _FakeGeminiHandler.recorded_requests = []
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _FakeGeminiHandler)
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}/v1beta"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def _make_provider(
        self,
        tmp: Path,
        models: list[str] | None = None,
        max_requests: int = 20,
        sleeps: list[float] | None = None,
        api_key: str = "FAKE_SECRET_KEY_12345",
    ) -> tuple[GeminiProvider, UsageLedger, Path]:
        run_dir = tmp / "run1"
        ledger = UsageLedger("run1", run_dir / "ledger.json", max_requests=max_requests)
        rec = TranscriptRecorder(run_dir)
        sleep_list = sleeps if sleeps is not None else []
        prov = GeminiProvider(
            models or ["models/m1", "models/m2"],
            api_key,
            ledger,
            rec,
            sleep=sleep_list.append,
            base_url=self.base_url,
            jitter_frac=0.0,
        )
        return prov, ledger, run_dir

    def test_200_text_and_usage_parsed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            prov, ledger, _ = self._make_provider(Path(td))
            res = prov.generate("p1", "hello")
            self.assertEqual(res.text, "ok")
            self.assertEqual(res.model_version, "gemini-fake-1")
            self.assertEqual(res.usage["totalTokenCount"], 7)
            self.assertEqual(ledger.total_requests, 1)

    def test_json_mode_payload_has_mime_and_schema(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            prov, _, _ = self._make_provider(Path(td))
            schema = {"type": "OBJECT", "properties": {"a": {"type": "STRING"}}}
            prov.generate("p-json", "hi", json_schema=schema)
            cfg = _FakeGeminiHandler.recorded_requests[0]["body"]["generationConfig"]
            self.assertEqual(cfg["responseMimeType"], "application/json")
            self.assertEqual(cfg["responseSchema"], schema)

    def test_key_in_header_never_in_url(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            key = "SECRET_XYZ_987"
            prov, _, _ = self._make_provider(Path(td), api_key=key)
            prov.generate("p-hdr", "hi")
            req = _FakeGeminiHandler.recorded_requests[0]
            self.assertEqual(req["headers"].get("x-goog-api-key"), key)
            self.assertNotIn(key, req["path"])

    def test_503_then_503_then_200_sleeps_2_4(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            sleeps: list[float] = []
            _FakeGeminiHandler.routes = [
                (503, {"error": {"code": 503}}),
                (503, {"error": {"code": 503}}),
            ]
            prov, ledger, _ = self._make_provider(Path(td), sleeps=sleeps)
            res = prov.generate("p-retry", "hi")
            self.assertEqual(res.text, "ok")
            self.assertEqual(sleeps, [2.0, 4.0])
            self.assertEqual(ledger.total_requests, 3)

    def test_five_503s_fail_model_and_fallback_used(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            sleeps: list[float] = []
            _FakeGeminiHandler.routes = [(503, {"error": {"code": 503}})] * 5
            prov, _, _ = self._make_provider(Path(td), sleeps=sleeps)
            res = prov.generate("p-fb", "hi")
            self.assertEqual(res.model, "models/m2")
            self.assertEqual(sleeps, [2.0, 4.0, 8.0, 16.0])

    def test_429_short_delay_waits_and_retries(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            sleeps: list[float] = []
            _FakeGeminiHandler.routes = [
                (429, {"error": {"details": [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "5s"}]}})
            ]
            prov, _, _ = self._make_provider(Path(td), sleeps=sleeps)
            res = prov.generate("p-429-ok", "hi")
            self.assertEqual(res.model, "models/m1")
            self.assertEqual(sleeps, [5.0])

    def test_429_long_delay_raises_quota_and_moves_on(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            sleeps: list[float] = []
            _FakeGeminiHandler.routes = [
                (429, {"error": {"details": [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "3600s"}]}})
            ]
            prov, _, _ = self._make_provider(Path(td), sleeps=sleeps)
            res = prov.generate("p-429-long", "hi")
            self.assertEqual(res.model, "models/m2")
            self.assertEqual(sleeps, [])

    def test_404_moves_on(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            _FakeGeminiHandler.routes = [(404, {"error": {"code": 404, "message": "not found"}})]
            prov, _, _ = self._make_provider(Path(td))
            res = prov.generate("p-404", "hi")
            self.assertEqual(res.model, "models/m2")

    def test_all_models_failed_carries_each_reason(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            _FakeGeminiHandler.routes = [
                (404, {"error": {"code": 404}}),
                (429, {"error": {"details": [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "3600s"}]}}),
            ]
            prov, _, _ = self._make_provider(Path(td))
            with self.assertRaises(AllModelsFailed) as ctx:
                prov.generate("p-all-fail", "hi")
            self.assertIn("models/m1", ctx.exception.reasons)
            self.assertIn("models/m2", ctx.exception.reasons)

    def test_budget_cap_prevents_http_request(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            prov, _, _ = self._make_provider(Path(td), max_requests=0)
            with self.assertRaises(BudgetExceeded):
                prov.generate("p-budget", "hi")
            self.assertEqual(len(_FakeGeminiHandler.recorded_requests), 0)

    def test_budget_cap_includes_retries_and_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            _FakeGeminiHandler.routes = [(503, {"error": {"code": 503}})] * 5
            prov, ledger, _ = self._make_provider(Path(td), max_requests=2)
            with self.assertRaises(BudgetExceeded):
                prov.generate("p-cap-retry", "hi")
            self.assertEqual(ledger.total_requests, 2)
            self.assertEqual(len(_FakeGeminiHandler.recorded_requests), 2)

    def test_ledger_counts_retries(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            _FakeGeminiHandler.routes = [(503, {"error": {"code": 503}})]
            prov, ledger, _ = self._make_provider(Path(td))
            prov.generate("p-cnt", "hi")
            self.assertEqual(ledger.models["models/m1"]["requests"], 2)
            self.assertEqual(ledger.models["models/m1"]["failures"], 1)
            self.assertEqual(ledger.models["models/m1"]["successes"], 1)

    def test_key_redacted_from_exception_transcript_and_ledger(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            secret = "SUPER_SECRET_TOKEN_999"
            _FakeGeminiHandler.routes = [
                (404, {"error": {"message": f"bad key {secret}"}}),
                (404, {"error": {"message": f"still {secret}"}}),
            ]
            prov, _, run_dir = self._make_provider(Path(td), api_key=secret)
            with self.assertRaises(AllModelsFailed) as ctx:
                prov.generate("p-redact", "hi")
            self.assertNotIn(secret, str(ctx.exception))
            for f in run_dir.glob("*.json"):
                self.assertNotIn(secret, f.read_text(encoding="utf-8"))

    def test_transcript_has_prompt_sha256_and_no_key(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            secret = "SECRET_ABC_777"
            prov, _, run_dir = self._make_provider(Path(td), api_key=secret)
            prov.generate("p-tr", "hello world")
            tfile = run_dir / "001-p-tr.json"
            data = json.loads(tfile.read_text(encoding="utf-8"))
            self.assertIn("prompt_sha256", data)
            self.assertNotIn(secret, tfile.read_text(encoding="utf-8"))

    def test_replay_returns_recorded_and_misses_and_never_calls_urlopen(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            prov, _, run_dir = self._make_provider(Path(td))
            prov.generate("p-rep", "replay me")

            def _boom(*args: object, **kwargs: object) -> None:
                raise AssertionError("urlopen must not be called")

            rep = ReplayProvider(run_dir, urlopen=_boom)
            res = rep.generate("p-rep", "replay me")
            self.assertEqual(res.text, "ok")
            with self.assertRaises(TranscriptMiss):
                rep.generate("p-rep", "different prompt")

    def test_env_var_overrides_dotenv(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            env_path = Path(td) / ".env"
            env_path.write_text("PATCHFORGE_LLM_API_KEY=from_file\n", encoding="utf-8")
            old = os.environ.get("PATCHFORGE_LLM_API_KEY")
            try:
                os.environ["PATCHFORGE_LLM_API_KEY"] = "from_env"
                self.assertEqual(resolve_api_key(env_path), "from_env")
            finally:
                if old is None:
                    os.environ.pop("PATCHFORGE_LLM_API_KEY", None)
                else:
                    os.environ["PATCHFORGE_LLM_API_KEY"] = old

    def test_extract_python_code(self) -> None:
        text = "Here:\n```python\ndef f():\n    return 1\n```\nDone."
        self.assertEqual(extract_python_code(text), "def f():\n    return 1")
        self.assertIsNone(extract_python_code("no code block here"))

    def test_order_benchmark_models(self) -> None:
        results = [
            {"model": "m_fail", "status": "error", "checks_passed": 0, "latency_sec": None},
            {"model": "m_slow_good", "status": 200, "checks_passed": 17, "latency_sec": 3.0},
            {"model": "m_fast_good", "status": 200, "checks_passed": 17, "latency_sec": 1.0},
            {"model": "m_low", "status": 200, "checks_passed": 10, "latency_sec": 0.5},
        ]
        ordered, low_warn = order_benchmark_models(results)
        self.assertEqual(ordered, ["m_fast_good", "m_slow_good", "m_low"])
        self.assertFalse(low_warn)


if __name__ == "__main__":
    unittest.main()
