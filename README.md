# PatchForge

Deterministic feature-task authoring, packaging, and Harbor validation pipeline targeting `pallets/click` (`8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`).

## Reproduce (Quick Judge Box)
- **Repository**: `https://github.com/Jyotirmoy-006/patchforge`
- **Pinned Click SHA**: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (`pallets/click` `8.5.1`)
- **Verified Tool Versions**: Python `3.12+`, Harbor `0.25.0`, Docker `29.9.3`, pytest `9.2.0`
- **Setup**: See [Harbor & Environment Setup](#harbor--environment-setup) below (no Gemini key required for `judge-verify` or `demo-json` replay)
- **Judge Command**:
  ```bash
  python -m patchforge judge-verify --manifest docs/manifest.json --out-dir out/judge-verify
  ```

## Prerequisites
- Python `3.12+` with virtual environment (`.venv`)
- Docker Engine / Docker Desktop running (`docker info` and `docker compose version`)
- Harbor CLI `0.25.0` (`harbor --version`)
- Git

## Pinned Click Checkout (Only Required for Authoring / `package`)
The five release tasks under `tasks/<id>/` are self-contained and build their own Docker environments directly from GitHub at commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` — no local Click checkout or Gemini API key is required for `judge-verify`.

If you want to author new tasks, run `patchforge package`, or run the clean-clone demo replay (cloned into `out/click-pinned` so `--require-clean` stays happy):
```bash
git clone https://github.com/pallets/click out/click-pinned
git -C out/click-pinned checkout cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
```

## Harbor & Environment Setup

### Windows (PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\pip install harbor==0.25.0
docker info --format "{{.ServerVersion}}"
.\.venv\Scripts\harbor.exe --version
```

### Linux (Bash)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install harbor==0.25.0
docker info --format "{{.ServerVersion}}"
harbor --version
```

## Model Configuration (Only Required for Live Authoring)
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

### 1. Judge Verification (Recommended — No Gemini Key Required)
Verifies all five manifest packages in [docs/manifest.json](docs/manifest.json): checks SHA-256 hashes, verifies `/work` in the agent image contains neither `solution.patch` nor feature tests, runs `harbor lint`, `harbor nop` (`reward == 0.0`, `0/32` feature tests and `2,434/2,434` baseline regression tests passing per package), and `harbor oracle` (`reward == 1.0`, `32/32` feature tests and `2,434/2,434` baseline tests passing per package), and saves raw evidence to `out/judge-verify/` (latest saved clean-clone summary: [docs/judge-summary.json](docs/judge-summary.json)). Note: `judge-verify` runs Harbor verification only and does not rerun AST mutation testing; separate authoring validation (`patchforge author` / `validate`) caught `39/39` AST mutations across the five packages (`5/5`, `7/7`, `4/4`, `11/11`, `12/12`).

Windows:
```powershell
.\.venv\Scripts\python.exe -m patchforge judge-verify --manifest docs/manifest.json --out-dir out/judge-verify
```

Linux:
```bash
python -m patchforge judge-verify --manifest docs/manifest.json --out-dir out/judge-verify
```

### 2. Offline Unit Tests & Clean-Clone Demo Replay (No Gemini Key Required)
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s patchforge_tests -v
```
(`97` unit tests passing; on Linux: `python -m unittest discover -s patchforge_tests -v`, where 4 tests inspecting un-committed historical experiment logs skip automatically.)

Replay the recorded `JSONParamType` repair demo from a clean clone (requires a pinned Click checkout at `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, e.g. `out/click-pinned`, no Gemini key required):
```bash
python -m patchforge author --n 1 --repo out/click-pinned --run-id demo-json --replay transcripts/t07-json-live --resume-spec specs/gen-t05-live-1 --repair-goal "Clarify in instruction.md and test_json_param_type.py that click.JSON (JSONParamType) parses valid JSON strings including objects, arrays, and JSON scalar values (numbers, strings, booleans, null) via json.loads, and raises BadParameter on invalid JSON." --require-clean
```

### 3. Author a New Batch or Resume Repair (Requires Gemini API Key)
```powershell
.\.venv\Scripts\python.exe -m patchforge author --n 3 --repo ./click-pinned --run-id my-batch --require-clean --max-requests 60 `
  --exclude-spec specs\gen-t04g-live-1 `
  --exclude-spec specs\gen-t07-json-live-1
```
Resume repair on an existing spec with an optional `--repair-goal`:
```powershell
.\.venv\Scripts\python.exe -m patchforge author --n 1 --repo ./click-pinned --run-id my-resume --require-clean --max-requests 25 `
  --resume-spec specs\gen-t07-pager-live6-1
```
Aggregate model usage into `docs/models-used.json` (No Gemini key required):
```powershell
.\.venv\Scripts\python.exe -m patchforge models-used
```

## Accepted Tasks & Usage Examples

1. **`gen-t04g-live-1` (`click.RegexParamType`)**: Validates CLI parameter strings against a regex pattern and raises `BadParameter` on mismatch.
   ```python
   import click

   @click.command()
   @click.option("--code", type=click.RegexParamType(r"^\d{4}$"))
   def main(code: str) -> None:
       click.echo(f"Code: {code}")
   ```

2. **`gen-t07-json-live-1` (`click.JSON` / `JSONParamType`)**: Parses valid JSON strings (objects, arrays, and JSON scalars: strings, numbers, booleans, `null`) via `json.loads` and raises `BadParameter` on invalid JSON.
   ```python
   import click

   @click.command()
   @click.option("--data", type=click.JSON)
   def main(data: object) -> None:
       click.echo(repr(data))
   ```

3. **`gen-t07-pager-live6-1` (`click.use_pager`)**: Decorator that passes any non-`None` return value (string or iterator) through a single `click.termui.echo_via_pager(result)` call and returns `result`.
   ```python
   import click

   @click.command()
   @click.use_pager
   def show_logs() -> str:
       return "line 1\nline 2\nline 3"
   ```

4. **`gen-t05d-12-live-1` (`click.MutuallyExclusiveOption`)**: `Option` subclass rejecting conflicting option pairs with `UsageError`.
   ```python
   import click

   @click.command()
   @click.option("--json", "fmt_json", is_flag=True, cls=click.MutuallyExclusiveOption, mutually_exclusive=["fmt_yaml"])
   @click.option("--yaml", "fmt_yaml", is_flag=True, cls=click.MutuallyExclusiveOption, mutually_exclusive=["fmt_json"])
   def export(fmt_json: bool, fmt_yaml: bool) -> None:
       click.echo("ok")
   ```

5. **`gen-t05d-2-live-1` (`click.core.CommandAlias`)**: `Command` subclass that delegates invocation, parameters, parser, and help metadata to a target command in a `Group`.
   ```python
   import click

   @click.group()
   def cli() -> None:
       pass

   @cli.command("list")
   def list_cmd() -> None:
       click.echo("listing")

   cli.add_command(click.core.CommandAlias("ls", list_cmd))
   ```

## Documentation
- Machine-readable manifest: [docs/manifest.json](docs/manifest.json)
- Submission manifest & architecture: [docs/SUBMISSION.md](docs/SUBMISSION.md)
- Demo script, criteria mapping & form drafts: [docs/DEMO_AND_FORM.md](docs/DEMO_AND_FORM.md)
- Model usage ledger: [docs/models-used.json](docs/models-used.json)
- Final hardening & verification report: [reports/T07.md](reports/T07.md)

## Submission Evidence
- [Technical explanation & fairness audit](docs/SUBMISSION.md)
- [Saved clean-clone judge results](docs/judge-summary.json)
- [Tool and manual-intervention disclosure](docs/TOOL_DISCLOSURE.md)
- [Supplemental accepted live IP-address task and evidence](docs/fresh-run/README.md)
