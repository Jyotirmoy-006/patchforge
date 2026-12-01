#!/bin/bash

mkdir -p /logs/verifier
cp /tests/test_exclusive_option_group.py /work/tests/test_exclusive_option_group.py

pytest -q -rA > /logs/verifier/pytest-output.txt 2>&1 || true

python3 /tests/score.py
