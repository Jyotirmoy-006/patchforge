# LLM Provider Recon (`T03b`)

Verified facts from real API and local CLI responses on `2026-11-30`.

## Gemini REST API Request Shape
- Official docs:
  - `https://ai.google.dev/api/models` (`GET /v1beta/models`)
  - `https://ai.google.dev/api/generate-content` (`POST /v1beta/models/{model}:generateContent`)
- Auth header: `x-goog-api-key: <key>` (no key in URL).
- JSON output mechanism: `generationConfig.responseMimeType = "application/json"` with `generationConfig.responseSchema`.

## Model Listing & Probe Results
- `GET /v1beta/models` returned `HTTP 200` with `50` models (`49` supporting `generateContent`; `models/gemini-embedding-001` does not).
- Probed models:
  - `models/gemini-2.5-pro`: `HTTP 404` (`NOT_FOUND`, no longer available to new users; recommends `models/gemini-3.1-pro-preview`).
  - `models/gemini-2.5-flash`: `HTTP 404` (`NOT_FOUND`, no longer available to new users; recommends `models/gemini-3.8-flash`).
  - `models/gemini-2.5-flash-lite`: `HTTP 404` (`NOT_FOUND`, no longer available to new users; recommends `models/gemini-3.5-flash-lite`).
  - `models/gemini-3.1-pro-preview`: `HTTP 429` (`RESOURCE_EXHAUSTED`, Free Tier `limit: 0` for `gemini-3.1-pro`).
  - `models/gemini-3.8-flash`: `HTTP 503` (`UNAVAILABLE`, high demand).
  - `models/gemini-flash-latest`: `HTTP 503` (`UNAVAILABLE`, high demand, `58.344s`).
  - `models/gemini-3.5-flash-lite` (`inputTokenLimit: 1048576`, `outputTokenLimit: 65536`):
    - Probe 1 (`"Reply with the single word: ready"`): `HTTP 200`, `1.563s`, `modelVersion="gemini-3.5-flash-lite"`, `finishReason="STOP"`, `promptTokenCount=7`, `candidatesTokenCount=1`, `totalTokenCount=8`.
    - Code-writing probe: initial `HTTP 503` (`2.031s`), retry `HTTP 200` (`1.406s`, `33` prompt / `255` candidate / `288` total tokens, `finishReason="STOP"`).
    - JSON schema probe: `HTTP 200`, `1.625s`, `14` prompt / `23` candidate / `37` total tokens, parsed cleanly by `json.loads`.
    - Burst probe: `HTTP 200`, `0.938s`, `7` prompt / `1` candidate / `8` total tokens.

## Rate-Limit & Quota Observations
- No `x-ratelimit-*` or quota headers were returned on `HTTP 200` responses (`limit_headers: {}`).
- `models/gemini-3.1-pro-preview` returned `HTTP 429` (`RESOURCE_EXHAUSTED`) with `FreeTier` `limit: 0` (`GenerateContentInputTokensPerModelPerDay-FreeTier`, `GenerateRequestsPerDayPerProjectPerModel-FreeTier`, `GenerateRequestsPerMinutePerProjectPerModel-FreeTier`, `GenerateContentInputTokensPerModelPerMinute-FreeTier`, `retryDelay: 56933s`).
- Transient `HTTP 503` (`UNAVAILABLE`) occurred on `gemini-3.8-flash`, `gemini-flash-latest`, and once on `gemini-3.5-flash-lite`.

## Ollama & GPU Inventory
- `ollama --version`: client version `0.32.6` (`Warning: could not connect to a running Ollama instance`, exit `0`).
- `ollama list`: exited `1` (`Error: timed out waiting for server to start` / `Failed to start: Unable to init instance: Unspecified error`).
- `nvidia-smi`: `NVIDIA GeForce RTX 3050 Laptop GPU, 4096 MiB, 1672 MiB` (exit `0`).
