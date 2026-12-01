"""Stdlib-only Gemini REST client with retries, backoff, quota handling, and fallback."""

from __future__ import annotations

import json
import random
import re
import socket
import time
import urllib.error
import urllib.request
from typing import Any, Callable

from patchforge.llm.ledger import UsageLedger
from patchforge.llm.transcript import TranscriptRecorder
from patchforge.llm.types import (
    AllModelsFailed,
    LLMError,
    LLMResult,
    ModelUnavailable,
    QuotaExceeded,
    TransientError,
)

DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"


def redact_secret(text: str, api_key: str) -> str:
    """Remove api_key from any text string."""
    if api_key and api_key in text:
        return text.replace(api_key, "[REDACTED]")
    return text


def _extract_retry_delay_sec(err_body: str) -> float | None:
    try:
        data = json.loads(err_body)
    except json.JSONDecodeError:
        return None
    details = data.get("error", {}).get("details", [])
    if not isinstance(details, list):
        return None
    for d in details:
        if isinstance(d, dict) and str(d.get("@type", "")).endswith("RetryInfo"):
            raw = str(d.get("retryDelay", ""))
            m = re.match(r"^(\d+(?:\.\d+)?)s$", raw.strip())
            if m:
                return float(m.group(1))
    return None


class GeminiProvider:
    """Gemini REST generateContent provider with retry/backoff and model fallback chain."""

    def __init__(
        self,
        models: list[str],
        api_key: str,
        ledger: UsageLedger,
        transcripts: TranscriptRecorder | None = None,
        *,
        sleep: Callable[[float], None] = time.sleep,
        urlopen: Callable[..., Any] = urllib.request.urlopen,
        base_url: str = DEFAULT_BASE_URL,
        timeout: int = 120,
        rng_seed: int = 0,
        jitter_frac: float = 0.25,
        max_transient_attempts: int = 5,
    ) -> None:
        self.models = list(models)
        self.api_key = api_key
        self.ledger = ledger
        self.transcripts = transcripts
        self._sleep = sleep
        self._urlopen = urlopen
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._rng = random.Random(rng_seed)
        self._jitter_frac = jitter_frac
        self._max_transient_attempts = max_transient_attempts
        self._last_success_model: str | None = None
        self._model_failures: dict[str, int] = {}

    def _ordered_models(self) -> list[str]:
        """Prefer last successful model and defer models with repeated transient/quota failures."""
        healthy = [m for m in self.models if self._model_failures.get(m, 0) < 2]
        deferred = [m for m in self.models if self._model_failures.get(m, 0) >= 2]
        if self._last_success_model and self._last_success_model in healthy:
            healthy = [self._last_success_model] + [m for m in healthy if m != self._last_success_model]
        return healthy + deferred

    def _backoff(self, attempt_idx: int) -> None:
        base = float(2 ** attempt_idx)  # 2, 4, 8, 16 for attempt_idx 1..4
        jitter = base * self._rng.uniform(0.0, self._jitter_frac) if self._jitter_frac > 0 else 0.0
        self._sleep(base + jitter)

    def generate(
        self,
        purpose: str,
        prompt: str,
        *,
        json_schema: dict[str, Any] | None = None,
        temperature: float = 0.2,
        max_output_tokens: int | None = None,
    ) -> LLMResult:
        gen_cfg: dict[str, Any] = {"temperature": temperature}
        if max_output_tokens is not None:
            gen_cfg["maxOutputTokens"] = max_output_tokens
        if json_schema is not None:
            gen_cfg["responseMimeType"] = "application/json"
            gen_cfg["responseSchema"] = json_schema

        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": gen_cfg,
        }
        body_bytes = json.dumps(payload).encode("utf-8")

        all_attempts: list[dict[str, Any]] = []
        model_reasons: dict[str, str] = {}
        ordered_models = self._ordered_models()

        for model in ordered_models:
            model_path = model if model.startswith("models/") else f"models/{model}"
            url = f"{self.base_url}/{model_path}:generateContent"
            try:
                res = self._call_one_model(model, url, body_bytes, all_attempts)
                self._last_success_model = model
                self._model_failures[model] = 0
                if self.transcripts is not None:
                    self.transcripts.record(
                        purpose=purpose,
                        prompt=prompt,
                        generation_config=gen_cfg,
                        model_chain=ordered_models,
                        attempts=all_attempts,
                        text=res.text,
                        model=res.model,
                        model_version=res.model_version,
                        usage=res.usage,
                        finish_reason=res.finish_reason,
                    )
                return res
            except (ModelUnavailable, QuotaExceeded, TransientError) as exc:
                self._model_failures[model] = self._model_failures.get(model, 0) + 1
                if self._last_success_model == model:
                    self._last_success_model = None
                model_reasons[model] = redact_secret(str(exc), self.api_key)

        if self.transcripts is not None:
            self.transcripts.record(
                purpose=purpose,
                prompt=prompt,
                generation_config=gen_cfg,
                model_chain=ordered_models,
                attempts=all_attempts,
                text=None,
                model=None,
                model_version=None,
                usage={},
                finish_reason=None,
            )
        raise AllModelsFailed(model_reasons)

    def _call_one_model(
        self,
        model: str,
        url: str,
        body_bytes: bytes,
        all_attempts: list[dict[str, Any]],
    ) -> LLMResult:
        retried_429 = False
        attempt = 0
        while True:
            attempt += 1
            self.ledger.check_budget()
            req = urllib.request.Request(
                url,
                data=body_bytes,
                headers={
                    "x-goog-api-key": self.api_key,
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            t0 = time.monotonic()
            try:
                with self._urlopen(req, timeout=self.timeout) as resp:
                    latency = round(time.monotonic() - t0, 3)
                    raw = json.loads(resp.read().decode("utf-8"))
                usage = raw.get("usageMetadata") or {}
                candidates = raw.get("candidates") or []
                text = ""
                finish_reason = None
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    text = "".join(str(p.get("text", "")) for p in parts)
                    finish_reason = candidates[0].get("finishReason")
                self.ledger.record_attempt(model, success=True, usage=usage)
                all_attempts.append({"model": model, "status": 200, "latency_sec": latency})
                return LLMResult(
                    text=text,
                    model=model,
                    model_version=raw.get("modelVersion"),
                    usage=usage,
                    latency_sec=latency,
                    finish_reason=finish_reason,
                    attempts=list(all_attempts),
                )
            except urllib.error.HTTPError as exc:
                latency = round(time.monotonic() - t0, 3)
                raw_err = exc.read().decode("utf-8", errors="replace")
                safe_err = redact_secret(raw_err, self.api_key)
                self.ledger.record_attempt(model, success=False)
                all_attempts.append({"model": model, "status": exc.code, "latency_sec": latency, "error": safe_err})

                if exc.code in (500, 503):
                    if attempt < self._max_transient_attempts:
                        self._backoff(attempt)
                        continue
                    raise TransientError(f"HTTP {exc.code} after {attempt} attempts: {safe_err}") from exc

                if exc.code == 429:
                    delay = _extract_retry_delay_sec(safe_err)
                    if delay is not None and delay <= 90.0 and not retried_429:
                        retried_429 = True
                        self._sleep(delay)
                        continue
                    raise QuotaExceeded(f"HTTP 429 (retryDelay={delay}): {safe_err}") from exc

                if exc.code == 404 or (exc.code == 400 and "model" in safe_err.lower()):
                    raise ModelUnavailable(f"HTTP {exc.code}: {safe_err}") from exc

                if 400 <= exc.code < 500:
                    raise LLMError(f"HTTP {exc.code}: {safe_err}") from exc

                raise TransientError(f"HTTP {exc.code}: {safe_err}") from exc

            except (urllib.error.URLError, TimeoutError, socket.timeout) as exc:
                latency = round(time.monotonic() - t0, 3)
                safe_err = redact_secret(str(exc), self.api_key)
                self.ledger.record_attempt(model, success=False)
                all_attempts.append({"model": model, "status": "network_error", "latency_sec": latency, "error": safe_err})
                if attempt < self._max_transient_attempts:
                    self._backoff(attempt)
                    continue
                raise TransientError(f"Network/timeout after {attempt} attempts: {safe_err}") from exc
