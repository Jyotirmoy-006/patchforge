# PatchForge Demo Script & Submission Form Drafts

## 1. Short Demo Recording Script (2–3 Minutes)
1. **Intro (0:00–0:20)**: Show `README.md` and `docs/SUBMISSION.md`. Explain PatchForge's goal: deterministically author, package, and validate Harbor-ready feature tasks on `pallets/click` (`8.5.1`) with zero manual edits to generated artifacts.
2. **Offline Unit Suite (0:20–0:45)**: Run `.\.venv\Scripts\python.exe -m unittest discover -s patchforge_tests -v` (90 tests passing offline, covering gates, mutation operators, LLM fallback/budget, checkpoint rollback, and truncated-output recovery).
3. **Inspect One Accepted Package (0:45–1:25)**: Show `specs/gen-t04g-live-1/` (`instruction.md`, `solution.patch`, `test_regex_param_type.py`) and `evidence/gen-t04g-live-1/validation.md` (`Status: ACCEPTED`, Harbor `nop=0.0`/`oracle=1.0`, `--network none` replay, `5/5` mutants killed).
4. **Live Harbor Verification (1:25–2:15)**: Run `harbor tasks check tasks\gen-t05-live-1` and `harbor run -p tasks\gen-t05-live-1 -a oracle -k 1 -o out\demo\oracle -y`, showing `reward = 1.0`.
5. **Wrap-up (2:15–2:30)**: Show `docs/models-used.json` and the 5 accepted packages in `docs/SUBMISSION.md`.

## 2. Submission Form: Prototype Brief (<= 1,024 chars)
PatchForge is a deterministic pipeline that authors, packages, and validates Harbor-ready coding benchmark tasks for pallets/click (8.5.1). Given a pinned base commit, an LLM proposes distinct features and generates an instruction, a src/-only patch, and pytest tests. Every candidate passes strict pre-packaging gates (no upstream/base name leaks, AST syntax check, instruction audit, and fail-to-pass derivation) before Docker packaging and five-stage validation: Harbor lint, Harbor nop (0.0) and oracle (1.0) runs, independent --network none Docker replay with a network-isolation probe, and AST-based mutation testing requiring 0 survivors. To handle real-world LLM failures, PatchForge includes adaptive model fallback, bounded compact retries on MAX_TOKENS/malformed JSON, --exclude-spec deduplication, and --resume-spec with verified checkpoint rollback. The submission delivers five distinct ACCEPTED Click tasks (RegexParamType, JSONParamType, use_pager, MutuallyExclusiveOption, CommandAlias) with full provenance.

## 3. Submission Form: Technology Stack (<= 1,024 chars)
Python 3.12 (stdlib-only core: ast, hashlib, json, subprocess, tempfile, urllib.request, unittest), Harbor CLI 0.25.0, Docker 29.9.3 (BuildKit, --network none offline verification), pytest 9.2.0, Git (worktrees, diff generation, upstream history gating), and Google Gemini REST API v1beta (models/gemini-3.1-flash-lite and models/gemini-3.5-flash-lite with usage ledger, transcript recording, and keyless ReplayProvider). Target repository: pallets/click 8.5.1 (cf19179e8e2fd54c601378cec9e0d21bb12b6fb1).

## 4. Pending Final Submission Items (For Owner)
- Record and upload the 2–3 minute demo video using the script above.
- Publish or share the clean Git repository (verify `.env`, `.venv/`, `out/`, and `cache/` remain excluded).
- Paste the Prototype Brief and Technology Stack drafts into the hackathon submission form and attach/link the five accepted `tasks/<id>/` packages if required by the portal.
