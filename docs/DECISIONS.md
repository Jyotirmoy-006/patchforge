# Decisions Log

Tracks verified environment, tooling, and task-design decisions with evidence across hackathon steps.

- Pipeline `.venv` uses Python `3.12.10` by explicit path (`C:\Users\Asus\AppData\Local\Programs\Python\Python312\python.exe`).
- LF line endings enforced for tracked text files via `.gitattributes` (`* text=auto eol=lf`).
- `pallets/click` base tag: `8.5.1` (annotated tag, full commit hash `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`).
- `pallets/click` baseline measured on native Windows (`2356 passed, 102 skipped, 31000 deselected, 1 xfailed`), provisional until reproduced inside Linux/Docker.
- `pallets/click` Linux baseline measured offline (`--network none`) in `click-baseline:8.5.1` (`python:3.12-slim`, `Python 3.12.16`, Debian 13 trixie): `24 failed, 2410 passed, 24 skipped, 31000 deselected, 1 xfailed` (exit `1`).
- `pallets/click` Linux baseline with `less` installed (`click-baseline:8.5.1-less`, `less 668`) passes offline (`--network none`) across 3 consecutive fresh-container runs: `2434 passed, 24 skipped, 31000 deselected, 1 xfailed` (exit `0`). Future `pallets/click` task Dockerfiles on `python:3.12-slim` must install `less`.
- **T01 Spike Layout & Mode**: `verifier.environment_mode = "separate"` with `verifier.network_mode = "no-network"`, `artifacts = ["/work/src"]`, and `tests/Dockerfile` building `/work` at `base_commit` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, editable `pip install -e . pytest==9.2.0`). Harbor's `ArtifactHandler` transfers the agent's modified `/work/src` into the separate verifier container, avoiding `shared-verifier` lint errors (`harbor lint` exits `0`).
- **T01 Metadata & Scoring**: `base_commit`, `repository`, and `license` (`BSD-3-Clause`) placed under `[metadata]` in `task.toml`. `tests/score.py` (stdlib-only) parses `PASSED <node_id>` from `pytest -q -rA` output against `pass_to_pass.json` (`2434` ids) and `fail_to_pass.json` (`5` ids), returning `0.0` on any regression, `1.0` if all feature tests pass, else `passed_f2p / total_f2p`.
