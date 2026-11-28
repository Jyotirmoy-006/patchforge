# Failures Log

Tracks command failures, environment blockers, root causes, and resolutions across hackathon steps.

- **Docker and WSL not installed on the development machine** (evidence: `reports/T00.md`): `docker --version` and `docker info` failed because `docker` is not installed, no Docker Windows service or Desktop binary exists, and `wsl --list --verbose` reported WSL is not installed.
- **`harbor 0.25.*` requires Python `>=3.12` while the first `.venv` was Python `3.11.9`** (evidence: `reports/T00b.md`): `pip install "harbor==0.25.*"` failed twice in the Python 3.11.9 `.venv` because all `harbor==0.25.*` releases declare `Requires-Python >=3.12`. Resolved in T00c by rebuilding `.venv` with Python `3.12.10`.
