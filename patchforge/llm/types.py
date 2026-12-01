"""Shared data types and exceptions for PatchForge LLM providers."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class LLMResult:
    text: str
    model: str
    model_version: str | None
    usage: dict[str, Any]
    latency_sec: float
    finish_reason: str | None
    attempts: list[dict[str, Any]] = field(default_factory=list)


class LLMError(RuntimeError):
    """Base exception for PatchForge LLM errors."""


class ModelUnavailable(LLMError):
    """Raised when a model is not found or not available (404 / invalid model 400)."""


class QuotaExceeded(LLMError):
    """Raised when a model hits quota/rate limit with retryDelay > 90s or unrecoverable 429."""


class TransientError(LLMError):
    """Raised when a model fails repeatedly with 500/503 or network/timeout errors."""


class BudgetExceeded(LLMError):
    """Raised before sending a request when max_requests is reached."""


class TranscriptMiss(LLMError):
    """Raised when ReplayProvider cannot find a matching recorded transcript."""


class AllModelsFailed(LLMError):
    """Raised when every model in the fallback chain failed."""

    def __init__(self, reasons: dict[str, str]) -> None:
        self.reasons = reasons
        detail = "; ".join(f"{m}: {r}" for m, r in reasons.items())
        super().__init__(f"All models failed: {detail}")
