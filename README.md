# PatchForge

Deterministic feature-task authoring, packaging, and Harbor validation pipeline targeting `pallets/click` (`8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`).

## Prerequisites
- Python `3.12+` with virtual environment (`.venv`)
- Docker Desktop running (`docker info`)
- Harbor CLI `0.25.0` (`harbor --version`)
- Git

## Pinned Click Checkout
Clone `pallets/click` at the pinned base commit (read-only reference for PatchForge):
```powershell
git clone https://github.com/pallets/click C:\projects\click
git -C C:\projects\click checkout cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
```

## Harbor & Environment Setup
```powershell
python -m venv .venv
.\.venv\Scripts\pip install harbor==0.25.0
docker info --format "{{.ServerVersion}}"
harbor --version
```

## Model Configuration
- Model chains and caps live in [config/llm.json](config/llm.json):
  - `author_models`: `["models/gemini-3.1-flash-lite", "models/gemini-3.5-flash-lite", "models/gemini-3.5-flash", "models/gemini-3.6-flash", "models/gemini-4-hydrogen"]`
  - `models`: saved benchmark ranking from `llm-check`.
- Copy `.env.example` to `.env` and set your Gemini API key (only required for live LLM commands):
  ```env
  PATCHFORGE_LLM_PROVIDER=gemini
  PATCHFORGE_LLM_API_KEY=<your-gemini-api-key>
  ```
  Process environment variables override `.env`. Never commit `.env` or keys.

## Commands

### 1. Offline Unit Tests (No Gemini Key Required)
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s patchforge_tests -v
```

### 2. Validate the Five Accepted Packages with Harbor (No Gemini Key Required)
Each accepted package lives under `tasks/<id>/` (with its spec in `specs/<id>/` and recorded acceptance evidence in `evidence/<id>/`). Write fresh validation outputs to `out/` so original acceptance records stay untouched:
```powershell
$ids = @("gen-t04g-live-1", "gen-t05-live-1", "gen-t05c-live-3", "gen-t05d-12-live-1", "gen-t05d-2-live-1")
foreach ($id in $ids) {
  .\.venv\Scripts\harbor.exe tasks check "tasks\$id"
  .\.venv\Scripts\harbor.exe run -p "tasks\$id" -a nop -k 1 -o "out\verify\$id\nop" -y
  .\.venv\Scripts\harbor.exe run -p "tasks\$id" -a oracle -k 1 -o "out\verify\$id\oracle" -y
}
```
Full pipeline re-validation (Harbor + `--network none` offline replay + mutation testing, no Gemini key required):
```powershell
.\.venv\Scripts\python.exe -m patchforge validate specs\gen-t04g-live-1\spec.json
```

### 3. Author a New Batch (Requires Gemini API Key)
```powershell
.\.venv\Scripts\python.exe -m patchforge author --n 3 --repo C:\projects\click --run-id my-batch --require-clean --max-requests 60 `
  --exclude-spec specs\gen-t04g-live-1 `
  --exclude-spec specs\gen-t05-live-1
```
Resume repair on an existing validated candidate (Requires Gemini API Key):
```powershell
.\.venv\Scripts\python.exe -m patchforge author --n 1 --repo C:\projects\click --run-id my-resume --require-clean --max-requests 25 `
  --resume-spec specs\gen-t05c-live-3
```
Aggregate model usage into `docs/models-used.json` (No Gemini key required):
```powershell
.\.venv\Scripts\python.exe -m patchforge models-used
```

## Documentation
- Submission manifest & architecture: [docs/SUBMISSION.md](docs/SUBMISSION.md)
- Demo script & form drafts: [docs/DEMO_AND_FORM.md](docs/DEMO_AND_FORM.md)
- Model usage ledger: [docs/models-used.json](docs/models-used.json)
