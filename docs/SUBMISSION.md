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

See the [tool and manual-intervention disclosure](TOOL_DISCLOSURE.md).
- Live authoring used `models/gemini-3.1-flash-lite` (`modelVersion: gemini-3.1-flash-lite`) and `models/gemini-3.5-flash-lite` (`modelVersion: gemini-3.5-flash-lite`) via Gemini REST API, with within-run preference for the last successful model and deferral on repeated transient/quota errors.
- Full aggregated usage across all runs is recorded in [docs/models-used.json](models-used.json).

## Representative Failure & Repair (`gen-t04g-live-1`)
- **Initial Failure (`t04e-live`)**: `RegexParamType` passed Harbor (`nop=0.0`, `oracle=1.0`) and `--network none` replay, but was `REJECTED` at the mutation gate due to two surviving `str_const` mutants (`"regex"` on `.name` and `"{value!r} does not match the pattern {pattern!r}."`).
- **Resumed Repair (`t04g-live`)**: Resumed via `--resume-spec specs/gen-t04e-live-1`. Round 1 hit `oracle_feature_test_failed` (raw regex representation mismatch in test), Round 2 hit `NameError: name 're' is not defined` in `full_repair`, Round 3 passed Harbor + replay with 1 survivor (`"regex"`), and Round 4 added `test_regex_param_type_name` to kill `5 / 5` auto mutants and achieve `ACCEPTED`.

## Supplemental evidence

See the [accepted live IP-address run](fresh-run/README.md).

## Supplemental evidence

See the [accepted live IP-address run](fresh-run/README.md).

## Public Release Scope
- **Included (tracked in Git)**: `README.md`, `patchforge/`, `patchforge_tests/`, `templates/`, `config/llm.json`, `docs/`, `specs/`, `tasks/`, `evidence/`, `reports/`, `transcripts/`, the tracked baseline snapshot, `.env.example`, `.gitignore`.
- **Excluded (untracked / gitignored)**: `.env`, `.venv/`, `out/`, transient caches, `*.key`, and local `evidence/` / `tasks/` runtime artifacts unless explicitly packaged for submission.
