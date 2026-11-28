FROM python:3.12-slim@{{PYTHON_DIGEST}}

RUN apt-get update && apt-get install -y --no-install-recommends git less && rm -rf /var/lib/apt/lists/*

WORKDIR /work

RUN git clone {{REPO_URL}}.git . && git checkout {{BASE_COMMIT}}

RUN pip install --no-cache-dir -e . pytest=={{PYTEST_VERSION}}

COPY . /tests/
