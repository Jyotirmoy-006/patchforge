#!/bin/bash

mkdir -p /logs/verifier
{{COPY_TESTS_CMDS}}

pytest -q -rA > /logs/verifier/pytest-output.txt 2>&1 || true

python3 /tests/score.py
