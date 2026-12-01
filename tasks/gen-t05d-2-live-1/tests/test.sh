#!/bin/bash

mkdir -p /logs/verifier
cp /tests/test_command_group_alias.py /work/tests/test_command_group_alias.py

pytest -q -rA > /logs/verifier/pytest-output.txt 2>&1 || true

python3 /tests/score.py
