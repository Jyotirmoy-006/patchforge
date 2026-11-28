HONESTY RULES
- Report only what you actually ran or saw. Never write "should work" or "probably". Mark anything not run as NOT VERIFIED.
- Paste raw, unedited command output for every evidence command. Truncate long logs only with "[truncated, N lines]" and keep the first and last 20 lines plus every error.
- If you changed a test, a requirement or the plan, say so under DEVIATIONS. Never weaken, skip or delete a test to make it pass.
- If you did anything by hand that the pipeline should do automatically, list it under MANUAL FIXES.

1. TASK ID / TITLE / STATUS: DONE | PARTIAL | BLOCKED
2. ASKED VS DONE: each requirement from the prompt, with the result (met / not met / partly) and the proof reference
3. FILES: git status and git diff --stat output; new files with one-line purposes
4. COMMANDS RUN: for each, the exact command, exit code, and raw output
5. ACCEPTANCE CRITERIA TABLE: criterion | pass/fail | evidence (log section or file path)
6. KEY NUMBERS: tests passed/failed/skipped, rewards, versions, hashes
7. DEVIATIONS: anything that differs from the prompt, and why
8. ASSUMPTIONS MADE: things you decided without confirmation
9. FAILURES AND ERRORS: everything that failed, including what you tried and what fixed it
10. MANUAL FIXES: exact description
11. NOT VERIFIED / RISKS: what you could not confirm, and what could break
12. DECLARATION: models, tools and libraries used in this step (for the technical doc)
13. SUGGESTED NEXT STEP: one paragraph, labelled as a suggestion
