"""Minimal stdlib-only .env loader and secret masking helper for PatchForge."""

from __future__ import annotations

from pathlib import Path


def mask(value: str, visible: int = 4) -> str:
    """Return value with all characters after the first `visible` masked as '*'."""
    if not value:
        return ""
    if len(value) <= visible:
        return "*" * len(value)
    return value[:visible] + "*" * (len(value) - visible)


def load_env(path: Path | None = None) -> dict[str, str]:
    """Load key=value pairs from a .env file (supports comments, blank lines, quotes)."""
    env_path = path if path is not None else Path(".env")
    if not env_path.is_file():
        return {}
    result: dict[str, str] = {}
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        if key.startswith("export "):
            key = key[len("export ") :].strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
            val = val[1:-1]
        if key:
            result[key] = val
    return result
