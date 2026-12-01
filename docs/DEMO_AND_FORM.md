# PatchForge Demo Script & Submission Form Drafts

## 1. Short Demo Recording Script (2–3 Minutes)
1. **Intro (0:00–0:20)**: Show `README.md`, `docs/manifest.json`, and `docs/SUBMISSION.md`. Explain PatchForge's goal: deterministically author, package, and validate Harbor-ready feature tasks on `pallets/click` (`8.5.1`) with zero manual edits to generated artifacts.
2. **Offline Unit Suite (0:20–0:45)**: Run `.\.venv\Scripts\python.exe -m unittest discover -s patchforge_tests -v` (95 tests passing offline, covering gates, mutation operators, LLM fallback/budget, checkpoint rollback, truncated-output recovery, and `judge-verify`).
3. **Inspect One Accepted Package (0:45–1:15)**: Show `specs/gen-t04g-live-1/` (`instruction.md`, `solution.patch`, `test_regex_param_type.py`) and `evidence/gen-t04g-live-1/validation.md` (`Status: ACCEPTED`, Harbor `nop=0.0`/`oracle=1.0`, `--network none` replay, `5/5` mutants killed).
4. **End-to-End Authoring Rehearsal (1:15–1:55, Keyless Transcript Replay + Sped-Up Docker)**:
   - Run `python -m patchforge author --n 1 --repo out/click-pinned --run-id demo-rehearsal --replay transcripts/t07-json-live --resume-spec specs/gen-t05-live-1 --repair-goal "..." --require-clean` (explicitly labeled in video as **keyless transcript replay** of live run `t07-json-live`, with Docker validation steps sped up).
   - Show `VALIDATION STATUS: ACCEPTED`, `AUTO MUTANT TABLE (6 / 6 killed)`, and `AUTHOR LEDGER: total_requests=0` (replay).
5. **Judge Verification & Wrap-up (1:55–2:30)**: Run `.\.venv\Scripts\python.exe -m patchforge judge-verify --manifest docs/manifest.json --out-dir out/judge-verify` (showing all 5 packages passing `nop=0.0` / `oracle=1.0` with `2434/2434` baseline regression tests and `agent_clean=True`). Show `docs/models-used.json`.

## 2. Submission Form: Prototype Brief (<= 1,024 chars)
PatchForge is a deterministic pipeline that authors, packages, and validates Harbor-ready coding benchmark tasks for pallets/click (8.5.1). Given a pinned base commit, an LLM proposes distinct features and generates an instruction, a src/-only patch, and pytest tests. Every candidate passes strict pre-packaging gates (no upstream/base name leaks, AST syntax check, instruction audit, and fail-to-pass derivation) before Docker packaging and five-stage validation: Harbor lint, Harbor nop (0.0) and oracle (1.0) runs, independent --network none Docker replay with a network-isolation probe, and AST-based mutation testing with 0 survivors. To handle real-world LLM failures, PatchForge includes adaptive model fallback, bounded compact retries on MAX_TOKENS/malformed JSON, --exclude-spec deduplication, --resume-spec with verified checkpoint rollback, and a one-command judge-verify runner. The submission delivers five ACCEPTED Click tasks (RegexParamType, JSONParamType, use_pager, MutuallyExclusiveOption, CommandAlias) with full provenance.

## 3. Submission Form: Technology Stack (<= 1,024 chars)
Python 3.12 (stdlib-only core: ast, hashlib, json, subprocess, tempfile, urllib.request, unittest), Harbor CLI 0.25.0, Docker 29.9.3 (BuildKit, --network none offline verification), pytest 9.2.0, Git (worktrees, diff generation, upstream history gating), and Google Gemini REST API v1beta (models/gemini-3.1-flash-lite and models/gemini-3.5-flash-lite with usage ledger, transcript recording, and keyless ReplayProvider). Target repository: pallets/click 8.5.1 (cf19179e8e2fd54c601378cec9e0d21bb12b6fb1).

## 4. Pending Final Submission Items (For Owner)
- Record and upload the 2–3 minute demo video using the script above (label replay/sped-up segments clearly).
- Publish or share the clean Git repository (verify `.env`, `.venv/`, `out/`, and `cache/` remain excluded).
- Paste the Prototype Brief and Technology Stack drafts into the hackathon submission form and attach/link the five accepted `tasks/<id>/` packages if required by the portal.
