"""PatchForge LLM client configuration and provider factory."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from patchforge.env import load_env
from patchforge.llm.gemini import GeminiProvider
from patchforge.llm.ledger import UsageLedger
from patchforge.llm.replay import ReplayProvider
from patchforge.llm.transcript import TranscriptRecorder

DEFAULT_MODELS = [
    "models/gemini-3.5-flash-lite",
    "models/gemini-3.1-flash-lite",
    "models/gemini-3.5-flash",
    "models/gemini-3.6-flash",
    "models/gemini-3.7-flash",
    "models/gemini-3.8-flash",
    "models/gemini-4-hydrogen",
    "models/gemini-4-neon",
    "models/gemini-4-argon",
    "models/gemini-4-carbon",
]


DEFAULT_AUTHOR_MODELS = [
    "models/gemini-3.1-flash-lite",
    "models/gemini-3.5-flash-lite",
    "models/gemini-3.5-flash",
    "models/gemini-3.6-flash",
    "models/gemini-4-hydrogen",
]


def load_llm_config(config_path: Path | None = None) -> dict[str, Any]:
    """Load config/llm.json or return defaults when missing."""
    path = config_path if config_path is not None else Path("config/llm.json")
    defaults: dict[str, Any] = {
        "models": list(DEFAULT_MODELS),
        "author_models": list(DEFAULT_AUTHOR_MODELS),
        "max_requests_per_run": 150,
        "timeout_sec": 120,
    }
    if not path.is_file():
        return defaults
    data = json.loads(path.read_text(encoding="utf-8"))
    for k, v in defaults.items():
        data.setdefault(k, v)
    return data


def resolve_api_key(env_path: Path | None = None) -> str:
    """Return PATCHFORGE_LLM_API_KEY, preferring process env over .env."""
    env_val = os.environ.get("PATCHFORGE_LLM_API_KEY")
    if env_val:
        return env_val
    file_env = load_env(env_path if env_path is not None else Path(".env"))
    return file_env.get("PATCHFORGE_LLM_API_KEY", "")


def load_provider(
    mode: str,
    run_id: str,
    *,
    replay_dir: Path | None = None,
    max_requests: int | None = None,
    root_dir: Path | None = None,
    max_transient_attempts: int = 5,
    models: list[str] | None = None,
    purpose_group: str = "default",
) -> tuple[GeminiProvider | ReplayProvider, UsageLedger]:
    """Build a GeminiProvider ('live') or ReplayProvider ('replay') with its UsageLedger."""
    base = root_dir if root_dir is not None else Path.cwd()
    cfg = load_llm_config(base / "config" / "llm.json")
    cap = max_requests if max_requests is not None else int(cfg["max_requests_per_run"])
    run_dir = base / "transcripts" / run_id

    if mode == "replay":
        if replay_dir is None:
            raise ValueError("replay_dir is required for replay mode")
        ledger = UsageLedger(run_id, run_dir / "ledger.json", max_requests=cap, resume=False)
        ledger.flush()
        return ReplayProvider(replay_dir), ledger

    if mode != "live":
        raise ValueError(f"Unsupported provider mode: {mode}")

    ledger = UsageLedger(run_id, run_dir / "ledger.json", max_requests=cap, resume=True)
    api_key = resolve_api_key(base / ".env")
    if not api_key:
        raise ValueError("PATCHFORGE_LLM_API_KEY is not set in environment or .env")
    recorder = TranscriptRecorder(run_dir)
    if models is not None:
        model_list = list(models)
    elif purpose_group == "author":
        model_list = list(cfg.get("author_models") or cfg["models"])
    else:
        model_list = list(cfg["models"])
    provider = GeminiProvider(
        model_list,
        api_key,
        ledger,
        recorder,
        timeout=int(cfg["timeout_sec"]),
        max_transient_attempts=max_transient_attempts,
    )
    return provider, ledger
