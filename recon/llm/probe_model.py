"""Probe a Gemini model with generateContent (T03b)."""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from patchforge.env import load_env


def call_generate_content(
    model: str,
    prompt: str,
    api_key: str,
    *,
    generation_config: dict[str, object] | None = None,
) -> dict[str, object]:
    model_path = model if model.startswith("models/") else f"models/{model}"
    url = f"https://generativelanguage.googleapis.com/v1beta/{model_path}:generateContent"
    payload: dict[str, object] = {
        "contents": [{"parts": [{"text": prompt}]}],
    }
    if generation_config is not None:
        payload["generationConfig"] = generation_config

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
        },
        method="POST",
    )
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            latency = round(time.monotonic() - t0, 3)
            headers = {
                k: v
                for k, v in resp.headers.items()
                if any(tok in k.lower() for tok in ("limit", "quota", "retry", "ratelimit"))
            }
            body = json.loads(resp.read().decode("utf-8"))
            candidates = body.get("candidates", [])
            text = ""
            finish_reason = None
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                text = "".join(p.get("text", "") for p in parts)
                finish_reason = candidates[0].get("finishReason")
            return {
                "http_status": resp.status,
                "latency_sec": latency,
                "model_version": body.get("modelVersion"),
                "finish_reason": finish_reason,
                "usage_metadata": body.get("usageMetadata"),
                "limit_headers": headers,
                "text": text,
            }
    except urllib.error.HTTPError as exc:
        latency = round(time.monotonic() - t0, 3)
        err_body = exc.read().decode("utf-8", errors="replace").replace(api_key, "[REDACTED]")
        return {
            "http_status": exc.code,
            "latency_sec": latency,
            "error": err_body,
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Probe a Gemini model via generateContent")
    parser.add_argument("model", help="Model name (e.g. models/gemini-2.5-pro)")
    parser.add_argument("--prompt", default="Reply with the single word: ready")
    parser.add_argument("--json-mode", action="store_true")
    args = parser.parse_args(argv)

    env = load_env(Path(".env"))
    api_key = env.get("PATCHFORGE_LLM_API_KEY", "")
    if not api_key:
        print("ERROR: PATCHFORGE_LLM_API_KEY missing in .env", file=sys.stderr)
        return 1

    gen_cfg: dict[str, object] | None = None
    if args.json_mode:
        gen_cfg = {
            "responseMimeType": "application/json",
            "responseSchema": {
                "type": "OBJECT",
                "properties": {
                    "title": {"type": "STRING"},
                    "category": {"type": "STRING"},
                },
                "required": ["title", "category"],
            },
        }

    res = call_generate_content(args.model, args.prompt, api_key, generation_config=gen_cfg)
    print(json.dumps(res, indent=2))
    return 0 if res.get("http_status") == 200 else 1


if __name__ == "__main__":
    raise SystemExit(main())
