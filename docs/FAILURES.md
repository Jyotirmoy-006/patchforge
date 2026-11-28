# Failures Log

Tracks command failures, environment blockers, root causes, and resolutions across hackathon steps.

- **Docker and WSL not installed on the development machine** (evidence: `reports/T00.md`): `docker --version` and `docker info` failed because `docker` is not installed, no Docker Windows service or Desktop binary exists, and `wsl --list --verbose` reported WSL is not installed.
- **`harbor 0.25.*` requires Python `>=3.12` while the first `.venv` was Python `3.11.9`** (evidence: `reports/T00b.md`): `pip install "harbor==0.25.*"` failed twice in the Python 3.11.9 `.venv` because all `harbor==0.25.*` releases declare `Requires-Python >=3.12`. Resolved in T00c by rebuilding `.venv` with Python `3.12.10`.
- **24 `test_echo_via_pager` tests fail in `click-baseline:8.5.1` (`python:3.12-slim`)** (evidence: `reports/T00e.md`): `docker run --rm --network none click-baseline:8.5.1 pytest -q` exited `1` with `24 failed, 2410 passed, 24 skipped, 31000 deselected, 1 xfailed`. All 24 failures are `tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[test{0,1,2,3,4,7,8,9}-{less, less, less }]` failing with `AssertionError: Unexpected pager output ... (assert '' == ...)`.
