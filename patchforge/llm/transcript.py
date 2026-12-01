"""Transcript recording for PatchForge LLM calls (never stores secrets or headers)."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any


def prompt_sha256(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()


class TranscriptRecorder:
    """Writes sequential NNN-<purpose>.json files under transcripts/<run_id>/."""

    def __init__(self, run_dir: Path) -> None:
        self.run_dir = run_dir
        existing = [
            int(p.name.split("-", 1)[0])
            for p in (run_dir.glob("*.json") if run_dir.is_dir() else [])
            if p.name != "ledger.json" and p.name[:3].isdigit()
        ]
        self._counter = max(existing, default=0)

    def record(
        self,
        *,
        purpose: str,
        prompt: str,
        generation_config: dict[str, Any],
        model_chain: list[str],
        attempts: list[dict[str, Any]],
        text: str | None,
        model: str | None,
        model_version: str | None,
        usage: dict[str, Any] | None,
        finish_reason: str | None,
    ) -> Path:
        self._counter += 1
        safe_purpose = re.sub(r"[^a-zA-Z0-9_.-]", "-", purpose)[:40] or "call"
        path = self.run_dir / f"{self._counter:03d}-{safe_purpose}.json"
        payload = {
            "purpose": purpose,
            "prompt": prompt,
            "prompt_sha256": prompt_sha256(prompt),
            "generation_config": generation_config,
            "model_chain": model_chain,
            "attempts": attempts,
            "model": model,
            "model_version": model_version,
            "text": text,
            "usage": usage or {},
            "finish_reason": finish_reason,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((json.dumps(payload, indent=2) + "\n").encode("utf-8"))
        return path
