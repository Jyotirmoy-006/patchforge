"""Keyless offline replay provider backed by recorded transcripts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from patchforge.llm.transcript import prompt_sha256
from patchforge.llm.types import LLMResult, TranscriptMiss


class ReplayProvider:
    """Returns recorded LLMResult by (purpose, prompt_sha256) without network access."""

    def __init__(
        self,
        transcript_dir: Path,
        *,
        urlopen: Callable[..., Any] | None = None,
    ) -> None:
        self.transcript_dir = transcript_dir
        self._urlopen = urlopen  # Stored only to verify tests never call it
        self._index: dict[tuple[str, str], dict[str, Any]] = {}
        if transcript_dir.is_dir():
            for p in sorted(transcript_dir.glob("*.json")):
                if p.name == "ledger.json":
                    continue
                data = json.loads(p.read_text(encoding="utf-8"))
                key = (str(data.get("purpose", "")), str(data.get("prompt_sha256", "")))
                self._index[key] = data

    def generate(
        self,
        purpose: str,
        prompt: str,
        *,
        json_schema: dict[str, Any] | None = None,
        temperature: float = 0.2,
        max_output_tokens: int | None = None,
    ) -> LLMResult:
        _ = (json_schema, temperature, max_output_tokens, self._urlopen)
        sha = prompt_sha256(prompt)
        entry = self._index.get((purpose, sha))
        if entry is None:
            raise TranscriptMiss(f"No recorded transcript for purpose={purpose!r}, prompt_sha256={sha}")
        return LLMResult(
            text=str(entry.get("text") or ""),
            model=str(entry.get("model") or ""),
            model_version=entry.get("model_version"),
            usage=dict(entry.get("usage") or {}),
            latency_sec=0.0,
            finish_reason=entry.get("finish_reason"),
            attempts=list(entry.get("attempts") or []),
        )
