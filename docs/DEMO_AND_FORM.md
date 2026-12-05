# PatchForge Demo Script & Submission Form Drafts

## 1. Short Demo Recording Script (2–3 Minutes)
1. **Lead with the Regex Mutation Catch (0:00–0:35)**:
   - Show [evidence/gen-t04e-live-1/validation.json](../evidence/gen-t04e-live-1/validation.json): `RegexParamType` (`gen-t04e-live-1`) passed Harbor (`nop=0.0`, `oracle=1.0`) and `--network none` replay, yet was **`REJECTED`** because two `str_const` mutations escaped detection (`"regex"` -> `"x" + "regex"` at `src/click/types.py:351` and `"{value!r} does not match the pattern {pattern!r}."` at `src/click/types.py:364`).
   - Show `test_regex_param_type_name` (`assert regex.name == "regex"`) in [specs/gen-t04g-live-1/test_regex_param_type.py](../specs/gen-t04g-live-1/test_regex_param_type.py) catching the mutated type name after resumed repair (`gen-t04g-live-1`: `5/5` mutants killed, `ACCEPTED`).
2. **Clean-Clone Replay Demo (0:35–1:15, Keyless Transcript Replay + Sped-Up Docker)**:
   - Run the exact replay command from a clean clone (with pinned Click at `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` in `out/click-pinned`, zero Gemini key required):
     ```bash
     python -m patchforge author --n 1 --repo out/click-pinned --run-id demo-json --replay transcripts/t07-json-live --resume-spec specs/gen-t05-live-1 --repair-goal "Clarify in instruction.md and test_json_param_type.py that click.JSON (JSONParamType) parses valid JSON strings including objects, arrays, and JSON scalar values (numbers, strings, booleans, null) via json.loads, and raises BadParameter on invalid JSON." --require-clean
     ```
   - Label in video as **keyless transcript replay** of live run `t07-json-live` (with Docker steps sped up). Point out `AUTO MUTANT TABLE (6 / 6 killed)`, `VALIDATION STATUS: ACCEPTED`, and `AUTHOR LEDGER: total_requests=0`.
3. **Meaningful Variation Across Click & Unit Suite (1:15–1:50)**:
   - Show [docs/manifest.json](manifest.json) and [docs/SUBMISSION.md](SUBMISSION.md) covering five distinct Click subsystems:
     1. `gen-t04g-live-1` (`RegexParamType` — custom `ParamType` regex validation & `BadParameter`)
     2. `gen-t07-json-live-1` (`click.JSON` / `JSONParamType` — JSON object/array/scalar parsing)
     3. `gen-t07-pager-live6-1` (`@click.use_pager` — command decorator piping string/iterator output to `echo_via_pager`)
     4. `gen-t05d-12-live-1` (`MutuallyExclusiveOption` — `Option` subclass raising `UsageError` on conflicting flags)
     5. `gen-t05d-2-live-1` (`CommandAlias` — `Command` subclass delegating dispatch, params, and help in a `Group`)
   - Run `python -m unittest discover -s patchforge_tests -v` (`97` tests passing offline).
4. **One-Command Judge Verification (1:50–2:30)**:
   - Run `python -m patchforge judge-verify --manifest docs/manifest.json --out-dir out/judge-verify`.
   - Show `5/5` packages passing: `0/33` feature tests on base (`nop=0.0`), `33/33` with reference patches (`oracle=1.0`), `2,434/2,434` baseline regression tests passing in both modes per package, `39/39` total mutations killed (`5/5`, `7/7`, `4/4`, `11/11`, `12/12`), and `agent_clean=True`.

## 2. Official Criteria Mapping (Judge Quick-Reference)
- **Implementation & Repeatability**: Clean-clone `judge-verify`, deterministic `author --replay`, pinned `click` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and `python:3.12-slim` digest, `97` offline unit tests.
- **Validity & Validation**: 5-stage pipeline (`harbor lint`, `nop=0.0`, `oracle=1.0`, `--network none` offline replay, AST mutation testing with `39/39` killed and `0` survivors), plus `/work` leak check in `judge-verify`.
- **Meaningful Variation**: 5 non-overlapping Click features across `types.py`, `decorators.py`, and `core.py` (parameter validation, JSON parsing, pager decorator, option conflict detection, command-group aliasing).
- **Originality & Engineering**: AST mutation gate catching weak tests (`t04e` -> `t04g`), verified checkpoint rollback, `--exclude-spec` deduplication, bounded `MAX_TOKENS`/JSON recovery, and seed provenance hashing.
- **Practical Impact & Communication**: One-command `judge-verify` ([docs/judge-summary.json](judge-summary.json)), machine-readable [docs/manifest.json](manifest.json), usage examples in [README.md](../README.md), supplemental IP run ([docs/fresh-run/README.md](fresh-run/README.md)), manual strict-JSON disclosure ([docs/TOOL_DISCLOSURE.md](TOOL_DISCLOSURE.md)), single `Terminus-2`/`Gemini 3.1 Flash-Lite` blind trial (`reward=0.0`, `2,434/2,434` baseline), and reconciled [reports/T07.md](../reports/T07.md).

## 3. Submission Form: Prototype Brief (709 chars, <= 1,024 chars)
PatchForge turns a pinned version of pallets/click into coding tasks for evaluating AI coding assistants. It uses Gemini to propose features and generate instructions, a reference patch, and pytest tests. Harbor verifies in Docker that feature tests fail on the original code and pass with the patch, while existing tests pass in both runs. PatchForge also deliberately breaks reference implementations to check whether the new tests catch mistakes. The release includes five distinct tasks, a keyless replay, and a one-command judge verifier. Clean-clone verification passed all five packages and all 33 feature tests with the reference patches. Separate authoring validation caught all 39 applied mutations.

## 4. Submission Form: Technology Stack (<= 1,024 chars)
Python 3.12 (stdlib-only core: ast, hashlib, json, subprocess, tempfile, urllib.request, unittest), Harbor CLI 0.25.0, Docker 29.9.3 (BuildKit, --network none offline verification), pytest 9.2.0, Git (worktrees, diff generation, upstream history gating), and Google Gemini REST API v1beta (models/gemini-3.1-flash-lite and models/gemini-3.5-flash-lite with usage ledger, transcript recording, and keyless ReplayProvider). Target repository: pallets/click 8.5.1 (cf19179e8e2fd54c601378cec9e0d21bb12b6fb1).

## 5. Pending Final Submission Items (For Owner)
- Record and upload the 2–3 minute demo video using Section 1 (label replay/sped-up segments clearly).
- Push/publish the clean Git repository to `https://github.com/Jyotirmoy-006/patchforge` (verify `.env`, `.venv/`, `out/`, and `cache/` remain excluded).
- Paste the Prototype Brief and Technology Stack drafts into the hackathon submission form.
