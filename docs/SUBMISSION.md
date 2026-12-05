# PatchForge Submission Manifest

> **Provenance Note**: The five accepted Click task packages below were collected across multiple live runs, including resumed repairs (`--resume-spec`), against pinned `pallets/click` base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (tag `8.5.1`).

## Accepted Packages (5)

| Package ID | Public Behavior | Originating Run | Base Commit | Evidence & Package Paths |
|---|---|---|---|---|
| `gen-t04g-live-1` | Adds `RegexParamType` (`name = "regex"`) to validate CLI values against a regex pattern and raise `BadParameter` on mismatch. | `t04g-live` (resumed from `t04e-live`) | `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` | `specs/gen-t04g-live-1/`, `tasks/gen-t04g-live-1/`, `evidence/gen-t04g-live-1/validation.md`, `transcripts/t04g-live/` |
| `gen-t07-json-live-1` | Adds `JSONParamType` / `click.JSON` (`name = "json"`) to parse JSON strings (objects, arrays, scalars) via `json.loads` and raise `BadParameter` on invalid JSON or non-standard `NaN`/`Infinity`/`-Infinity` constants. | `t07-json-live` + manual `parse_constant` hardening | `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` | `specs/gen-t07-json-live-1/`, `tasks/gen-t07-json-live-1/`, `evidence/gen-t07-json-live-1/validation.md`, `transcripts/t07-json-live/` |
| `gen-t07-pager-live6-1` | Adds `@click.use_pager` decorator passing any non-`None` return value (string or iterator) through a single `echo_via_pager` call and returning `result`. | `t07-pager-live6` (resumed from `t07-pager-live5`) | `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` | `specs/gen-t07-pager-live6-1/`, `tasks/gen-t07-pager-live6-1/`, `evidence/gen-t07-pager-live6-1/validation.md`, `transcripts/t07-pager-live6/` |
| `gen-t05d-12-live-1` | Adds `MutuallyExclusiveOption` (`Option` subclass) rejecting conflicting option pairs with `UsageError`. | `t05d-12-live` (resumed from `t05c-live-12`) | `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` | `specs/gen-t05d-12-live-1/`, `tasks/gen-t05d-12-live-1/`, `evidence/gen-t05d-12-live-1/validation.md`, `transcripts/t05d-12-live/` |
| `gen-t05d-2-live-1` | Adds `CommandAlias` (`Command` subclass) delegating invocation, args, params, and help metadata to a target command in a `Group`. | `t05d-2-live` (resumed from `t05c-live-2`) | `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` | `specs/gen-t05d-2-live-1/`, `tasks/gen-t05d-2-live-1/`, `evidence/gen-t05d-2-live-1/validation.md`, `transcripts/t05d-2-live/` |

> **Judge Verification**: Run `python -m patchforge judge-verify --manifest docs/manifest.json --out-dir out/judge-verify` from a clean clone (no Gemini key or local Click checkout needed). Original pre-T07 seeds (`gen-t05-live-1`, `gen-t05c-live-3`) remain preserved locally outside the release manifest.

## Compact Task Matrix & Extension-Point Spread

| Package ID | User-Visible Behavior | Click Extension Point | Representative Tested Edge Case |
|---|---|---|---|
| `gen-t04g-live-1` | `click.RegexParamType` validates CLI strings against regex; custom `message=` or default `BadParameter` | `ParamType` subclass (`src/click/types.py`) | `test_regex_param_type_name` (`name == "regex"`), `CliRunner` rejection (`--code 123`) |
| `gen-t07-json-live-1` | `click.JSON` parses JSON objects, arrays, and scalars; rejects `NaN`/`Infinity`/`-Infinity` | `ParamType` subclass (`src/click/types.py`) | `test_json_type_rejects_nonstandard_constants` (`NaN`, `Infinity`, `-Infinity`, `{"a": NaN}`) |
| `gen-t07-pager-live6-1` | `@click.use_pager` pipes non-`None` string/iterator output to one `echo_via_pager` call and returns `result` | Command decorator (`src/click/decorators.py`) | `test_auto_pager_decorator_iterator_cli` (`CliRunner` generator -> 1 pager call in order) |
| `gen-t05d-12-live-1` | `click.MutuallyExclusiveOption` raises `UsageError` when conflicting options are supplied | `Option` subclass (`src/click/core.py`) | `test_mutually_exclusive_option_failure` (`--foo val1 --bar val2`) & `no_conflict_if_none` |
| `gen-t05d-2-live-1` | `click.core.CommandAlias` delegates invocation, options, and help metadata in a `Group` | `Command` subclass (`src/click/core.py`) | `test_command_alias_custom_help_and_params` (group `--help` vs `alias-cmd --help` override) |

> **Variation Assessment**: Both `RegexParamType` and `JSONParamType` extend `ParamType` (`src/click/types.py`). The supplemental accepted `IPAddressParamType` task ([docs/fresh-run/README.md](fresh-run/README.md)) also extends `ParamType` (`src/click/types.py`), so swapping it in would not broaden the extension-point spread; we retain the verified five-package manifest.

## Pipeline Architecture
1. **Authoring & Pre-Gates (`patchforge/author.py`)**:
   - Proposes diverse Click features, filters out base-commit collisions, upstream-history duplicates, API-name collisions, and `--exclude-spec` concept-family duplicates.
   - Generates `instruction.md`, `src/`-only edits, and pytest tests; enforces Python syntax (`ast.parse`) and `MAX_TOKENS`/JSON payload validation before Docker.
2. **Packaging (`P1–P5`, `patchforge/__main__.py`, `gate.py`, `audit.py`, `baseline.py`)**:
   - Verifies `src/`-only diffs, test absence at base, unused public names at base and upstream (`main`, `8.5.1`), instruction audit (all public names mentioned, no hidden-test leaks), clean patch apply, cached deterministic `pass_to_pass`, and `fail_to_pass` derivation (distinguishing collection errors from individual base failures).
3. **Validation (`V1–V5`, `harbor_runner.py`, `offline.py`, `automut.py`, `report.py`)**:
   - `V1`: `harbor lint` (lint).
   - `V2`: Harbor `nop` x2 (`reward == 0.0`) and `oracle` x2 (`reward == 1.0`).
   - `V3`: Independent `--network none` Docker verifier replay (`nop` x2, `oracle` x2) + network isolation probe (`network_control == True`).
   - `V4`: AST-based automatic mutation testing on added lines (`0` survivors required; equivalent-mutant cap enforced).
   - `V5`: Writes `validation.json` and `validation.md` with SHA-256 provenance of `spec.json` and `tasks/<id>/`.

## Recovery & Replay Modes
- **Resumed Repair (`--resume-spec`)**: Verifies source `spec_sha256` and `base_commit` against `validation.json`, preserves source artifacts untouched, and supports `test_only`, `instruction_and_test` (preserving a validated `solution.patch`), and `full_repair`.
- **Verified Checkpoint Rollback**: Retains the last revision that passed Harbor + offline replay; if a later edit fails syntax, `edit_apply`, or regresses `test_shell_completion.py`/existing tests, restores the checkpoint and includes exact regression details in the next prompt.
- **Bounded Output Recovery**: `_generate_validated_json` catches `MAX_TOKENS`, empty responses, malformed JSON, and schema mismatches, retrying once with a compact prompt within the HTTP cap.
- **Keyless Replay**: `ReplayProvider` replays recorded `transcripts/<run-id>/` responses without an API key; offline Docker verifier replay runs with `--network none`.

## Models Used

See the [tool and manual-intervention disclosure](TOOL_DISCLOSURE.md).
- Live authoring used `models/gemini-3.1-flash-lite` (`modelVersion: gemini-3.1-flash-lite`) and `models/gemini-3.5-flash-lite` (`modelVersion: gemini-3.5-flash-lite`) via Gemini REST API, with within-run preference for the last successful model and deferral on repeated transient/quota errors.
- Full aggregated usage across all runs is recorded in [docs/models-used.json](models-used.json).

## Separated Verification Results
- **Clean-Clone Judge Results** ([docs/judge-summary.json](judge-summary.json), `judge-verify`): `5/5` manifest packages passed (`nop=0.0` with `0/32` feature tests and `2,434/2,434` baseline tests per package; `oracle=1.0` with `32/32` feature tests and `2,434/2,434` baseline tests per package; `agent_clean=True` confirming `/work/solution.patch`, `/solution`, `/tests`, and feature test files are absent from the agent container).
- **Authoring Mutation Results** (`evidence/<id>/validation.json`): `39/39` AST mutations killed (`0` survivors) across the 5 release packages: `gen-t04g-live-1` (`5/5`), `gen-t07-json-live-1` (`7/7`), `gen-t07-pager-live6-1` (`4/4`), `gen-t05d-12-live-1` (`11/11`), `gen-t05d-2-live-1` (`12/12`).
- **Historical 6-Test JSON Replay vs Hardened 10-Test Release Package**:
  - *Historical Replay (`demo-json`)*: Replays `specs/gen-t05-live-1` + `transcripts/t07-json-live` (`6` feature tests, `6/6` mutants killed, `total_requests=0`).
  - *Hardened Release Package (`gen-t07-json-live-1`)*: Manually revised `JSONParamType.convert()` to keep lazy `import json` inside `convert()` (preserving `test_light_imports`) and pass `parse_constant=_reject_constant` so `NaN`, `Infinity`, `-Infinity`, and nested `NaN` raise `BadParameter` (`10` feature tests, `7/7` mutants killed, repackaged and revalidated).
- **Single Blind Trial**: One `Terminus-2` / `Gemini 3.1 Flash-Lite` trial (`max_episodes=8`, `n_episodes=6`, `cost_usd=$0.010`) on `gen-t04g-live-1` preserved `2,434/2,434` baseline tests and scored `0/7` feature tests (`reward=0.0`, `ImportError: cannot import name 'RegexParamType'`).

## Representative Failure & Repair (`gen-t04g-live-1`)
- **Initial Failure (`t04e-live`)**: `RegexParamType` passed Harbor (`nop=0.0`, `oracle=1.0`) and `--network none` replay, but was `REJECTED` at the mutation gate due to two surviving `str_const` mutants (`"regex"` on `.name` and `"{value!r} does not match the pattern {pattern!r}."`).
- **Resumed Repair (`t04g-live`)**: Round 4 added `test_regex_param_type_name` to kill `5 / 5` auto mutants (`ACCEPTED`). Side-by-side alignment after task-fairness audit:

| Instruction Excerpt (`specs/gen-t04g-live-1/instruction.md`) | Matching Test (`test_regex_param_type.py`) | Caught Mutant (`src/click/types.py`) |
|---|---|---|
| `Set name = "regex" and implement __repr__ to return f"Regex({self.pattern!r})".` | `def test_regex_param_type_name(): ... assert regex.name == "regex"` | `auto_001_str_const_types_L1061_C11`: `"regex"` -> `"x" + "regex"` (escaped in `t04e`, killed in `t04g`) |

## Supplemental Evidence
See the [accepted live IP-address run](fresh-run/README.md) (`7/7` AST mutations killed, `ACCEPTED`, kept outside the 5-package release manifest).

## Public Release Scope
- **Included (tracked in Git)**: `README.md`, `patchforge/`, `patchforge_tests/`, `templates/`, `config/llm.json`, `docs/`, `specs/`, `tasks/`, `evidence/`, `reports/`, `transcripts/`, the tracked baseline snapshot, `.env.example`, `.gitignore`.
- **Excluded (untracked / gitignored)**: `.env`, `.venv/`, `out/`, transient caches, `*.key`, and local `evidence/` / `tasks/` runtime artifacts unless explicitly packaged for submission.
