# Harbor 0.25.0 Notes (Observed Output Only)

All facts below are taken verbatim from `pip show harbor`, `harbor --version`, `harbor --help`, subcommand `--help` outputs, `.venv\Lib\site-packages\harbor` template files, and `harbor init` output.

## Version & Package Metadata
- `harbor --version`: `0.25.0`
- `pip show harbor`:
  - `Name: harbor`
  - `Version: 0.25.0` (wheel: `harbor-0.25.0-py3-none-any.whl`, stable release)
  - `Summary: A framework for evaluating and optimizing agents and models using sandboxed environments.`
  - `License-Expression: Apache-2.0`
  - `Requires: certifi, dirhash, fastapi, filelock, httpx, jinja2, jsonschema, litellm, packaging, pathspec, platformdirs, pydantic, pyjwt, python-dotenv, pyyaml, requests, rich, semver, shortuuid, supabase, tenacity, toml, typer, uvicorn`

## CLI Subcommands (`harbor --help`)
- `check`: Check task quality against a rubric.
- `lint`: Statically check task files.
- `analyze`: Analyze trial trajectories.
- `init`: Initialize a new task or dataset.
- `run`: Start a job. Alias for `harbor job start`.
- `exec`: Compile paths into tasks and run a job.
- `publish`: Publish tasks and datasets to the Harbor registry.
- `upload`: Upload job results to the Harbor platform.
- `download`: Download a task or dataset.
- `sync`: Update task digests in a dataset manifest.
- `view`: Start web server to browse trajectory files.
- `adapter`: Manage adapters (`init`, `review`).
- `agent`: Inspect built-in agents (`schema`, `list`, `auth`).
- `task`: Manage tasks (`access`, `share`, `unshare`, `schema`, `init`, `download`, `start-env`, `update`, `annotate`, `visibility`, `migrate`).
- `dataset`: Manage datasets (`access`, `share`, `unshare`, `add`, `remove`, `list`, `init`, `download`, `visibility`).
- `job`: Manage jobs (`resume`, `summarize`, `share`, `download`, `regrade`, `start`, `schema`, `init`).
- `hub`: View Harbor Hub jobs, tasks, and trials (`job`, `trial`, `secrets`, `leaderboard`).
- `trial`: Manage trials (`schema`, `start`, `summarize`, `download`, `handoff`, `regrade`, `init`).
- `cache`: Manage Harbor cache (`clean`).
- `plugins`: Manage job plugins (`list`).
- `auth`: Manage authentication (`login`, `logout`, `status`, `key`, `org`).
- `version`: Manage package versions (`list`, `show`, `tag`).

## `harbor run --help` Flags Checked
- `--path`, `-p <path>`: Path to a local task or dataset directory.
- `--agent`, `-a [...]`: Agent to run, or a custom agent import path (`module.path:ClassName`). Also accepts an ACP registry shorthand (e.g. `acp:opencode@1.3.9`).
- `--n-attempts`, `-k <int>`: Number of attempts per trial (default: `1`).
- `--jobs-dir`, `-o <path>`: Directory to store job results (default: `jobs`).
- `--delete` / `--no-delete <bool>`: Whether to delete the environment after completion (default: `--delete`).
- `--yes`, `-y <bool>`: Auto-confirm prompts, including diff execution, host environment access, and sharing with organizations you are not a member of.
- Additional observed options: `--env`, `-e` (default: `docker`), `--model`, `-m`, `--config`, `-c`, `--n-concurrent`, `-n` (default: `4`), `--max-retries`, `-r` (default: `0`), `--dry-run`, `--quiet`/`--silent`, `-q`.

## Built-in Agent Names (`harbor run --help` `-a` Choices)
`aider`, `antigravity-cli`, `antigravity-sdk`, `claude-code`, `cline-cli`, `code-puppy`, `codex`, `computer-1`, `copilot-cli`, `cortex-code`, `cursor-cli`, `deerflow`, `devin`, `dspy-rlm`, `eve`, `fabric`, `fx`, `fx-dev`, `gemini-cli`, `goose`, `grok-build`, `hermes`, `junie`, `kimi-cli`, `kimi-code`, `langgraph`, `mcode`, `mimo`, `mini-swe-agent`, `muse-code`, `nemo-agent`, `nop`, `openclaw`, `opencode`, `openhands`, `openhands-sdk`, `oracle`, `pi`, `qwen-coder`, `rovodev-cli`, `strands`, `swe-agent`, `terminus`, `terminus-1`, `terminus-2`, `trae-agent`, `vibe`, `acp:<agent>`

(Both `nop` and `oracle` appear.)

## `harbor lint --help` Rules
`invalid-task-config`, `unknown-config-field`, `invalid-task-files`, `root-agent`, `shared-verifier`, `overlapping-artifacts`, `artifact-log-overlap`, `compose-privileged`, `compose-additional-capabilities`, `compose-writable-bind-mount`, `compose-external-bind-mount`, `compose-symlink-bind-mount`, `unpinned-image`, `unpinned-python-dependency`, `verifier-runtime-install`, `verifier-network-download`, `agent-image-test-leak`.

## Bundled Templates & Scaffolded `task.toml` Fields
- Bundled task templates under `.venv\Lib\site-packages\harbor\`:
  - `cli\template-task\` (`task.toml`, `instruction.md`, `.gitignore`, `environment\Dockerfile`, `solution\solve.sh`, `tests\Dockerfile`, `tests\test.sh`, `pytest-tests\Dockerfile`, `pytest-tests\test.sh`, `pytest-tests\test_outputs.py`, `shared-pytest-tests\test.sh`)
  - `cli\template-adapter\task-template\` (`task.toml`, `instruction.md`, `environment\Dockerfile`, `solution\solve.sh`, `tests\test.sh`)
  - `analyze\analyze-task-template\`, `analyze\check-task-template\`, `cli\annotator\annotate-task-template\`, `compile\compiled-task-template\`
- `cli\template-task\task.toml` fields:
  - `schema_version = "1.4"`
  - `[metadata]`
  - `[verifier]`: `timeout_sec = 900.0`
  - `[agent]`: `timeout_sec = 900.0`
  - `[environment]`: `build_timeout_sec = 600.0`
- `harbor init demo/scaffold-demo --task -o out\scaffold-test` generated `task.toml` fields:
  - `schema_version = "1.4"`, `artifacts = []`
  - `[task]`: `name`, `version`, `description`, `authors`, `keywords`
  - `[metadata]`
  - `[verifier]`: `timeout_sec = 600.0`, `environment_mode = "separate"`, `collect = []`, `[verifier.env]`
  - `[agent]`: `timeout_sec = 600.0`
  - `[environment]`: `network_mode = "public"`, `build_timeout_sec = 600.0`, `os = "linux"`, `mcp_servers = []`, `[environment.env]`
  - `[solution.env]`
- `cli\template-adapter\task-template\task.toml` fields:
  - `schema_version = "1.0"`
  - `[task]`: `name`, `authors`, `keywords` (and commented `description`)
  - `[metadata]`: `difficulty`, `category`
  - `[verifier]`: `timeout_sec = 120.0`
  - `[agent]`: `timeout_sec = 120.0`
  - `[environment]`: `build_timeout_sec = 600.0`

## Test & Verifier Conventions (Observed in Templates)
- `cli\template-task\tests\test.sh`:
  - `It will be copied to /tests/test.sh and run from the working directory.`
  - `Make sure to output a reward to /logs/verifier/reward.txt.`
  - `Or optionally, multiple rewards to /logs/verifier/rewards.json (key-value pairs).`
- `cli\template-task\pytest-tests\test.sh`:
  - Runs `pytest --ctrf /logs/verifier/ctrf.json /tests/test_outputs.py -rA`
  - Writes `1` to `/logs/verifier/reward.txt` on exit 0, else `0` to `/logs/verifier/reward.txt`.
- `cli\template-task\pytest-tests\Dockerfile` (separate verifier mode):
  - `FROM python:3.12-slim`, installs `pytest==8.4.1 pytest-json-ctrf==0.3.5` via `uv`, `WORKDIR /app`, `COPY . /tests/`.
- `cli\template-task\tests\Dockerfile` (non-pytest default):
  - `FROM ubuntu:24.04`, `WORKDIR /app`, `COPY . /tests/`.
- `cli\template-task\shared-pytest-tests\test.sh`:
  - Installs `uv` via `curl` and runs `uvx --with pytest==8.4.1 --with pytest-json-ctrf==0.3.5 pytest --ctrf /logs/verifier/ctrf.json /tests/test_outputs.py -rA`, writing `1` or `0` to `/logs/verifier/reward.txt`.
- `cli\template-adapter\task-template\tests\test.sh`:
  - Checks `$? -eq 0` and writes `1` or `0` to `/logs/verifier/reward.txt`.
