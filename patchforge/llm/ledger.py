"""Per-run usage ledger and hard request budget enforcement."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from patchforge.llm.types import BudgetExceeded


class UsageLedger:
    """Tracks requests, successes, failures, and tokens per model with a hard cap."""

    def __init__(
        self,
        run_id: str,
        ledger_path: Path,
        max_requests: int = 150,
        *,
        resume: bool = False,
    ) -> None:
        self.run_id = run_id
        self.ledger_path = ledger_path
        self.max_requests = max_requests
        self.total_requests = 0
        self.models: dict[str, dict[str, int]] = {}
        if resume and ledger_path.is_file():
            existing = json.loads(ledger_path.read_text(encoding="utf-8"))
            self.total_requests = int(existing.get("total_requests", 0))
            self.models = dict(existing.get("models", {}))

    def check_budget(self) -> None:
        """Raise BudgetExceeded before sending if total_requests >= max_requests."""
        if self.total_requests >= self.max_requests:
            raise BudgetExceeded(
                f"Request budget exceeded for run '{self.run_id}': {self.total_requests} >= {self.max_requests}"
            )

    def record_attempt(
        self,
        model: str,
        *,
        success: bool,
        usage: dict[str, Any] | None = None,
    ) -> None:
        """Record one HTTP attempt (retries included) and flush ledger.json."""
        self.total_requests += 1
        entry = self.models.setdefault(
            model,
            {
                "requests": 0,
                "successes": 0,
                "failures": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0,
            },
        )
        entry["requests"] += 1
        if success:
            entry["successes"] += 1
        else:
            entry["failures"] += 1
        if usage:
            entry["input_tokens"] += int(usage.get("promptTokenCount", 0) or 0)
            entry["output_tokens"] += int(usage.get("candidatesTokenCount", 0) or 0)
            entry["total_tokens"] += int(usage.get("totalTokenCount", 0) or 0)
        self.flush()

    def summary(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "max_requests": self.max_requests,
            "total_requests": self.total_requests,
            "models": self.models,
        }

    def flush(self) -> None:
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        self.ledger_path.write_bytes((json.dumps(self.summary(), indent=2) + "\n").encode("utf-8"))
