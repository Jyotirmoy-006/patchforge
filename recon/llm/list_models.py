"""List available Gemini models using the REST API (T03b)."""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from patchforge.env import load_env

ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models"


def main() -> int:
    env = load_env(Path(".env"))
    api_key = env.get("PATCHFORGE_LLM_API_KEY", "")
    if not api_key:
        print("ERROR: PATCHFORGE_LLM_API_KEY missing in .env", file=sys.stderr)
        return 1

    req = urllib.request.Request(
        ENDPOINT,
        headers={"x-goog-api-key": api_key},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            status = resp.status
            headers = dict(resp.headers.items())
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace").replace(api_key, "[REDACTED]")
        print(f"HTTP {exc.code}: {err_body}", file=sys.stderr)
        return 1

    models = body.get("models", [])
    summary = []
    for m in models:
        summary.append(
            {
                "name": m.get("name"),
                "displayName": m.get("displayName"),
                "supportedGenerationMethods": m.get("supportedGenerationMethods", []),
                "inputTokenLimit": m.get("inputTokenLimit"),
                "outputTokenLimit": m.get("outputTokenLimit"),
                "description": m.get("description", ""),
            }
        )

    print(f"HTTP_STATUS: {status}")
    print("RESPONSE_HEADERS:", json.dumps({k: v for k, v in headers.items() if "limit" in k.lower() or "quota" in k.lower() or "retry" in k.lower() or k.lower() == "date"}))
    print(f"TOTAL_MODELS: {len(models)}")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
