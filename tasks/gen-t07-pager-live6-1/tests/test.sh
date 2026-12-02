#!/bin/bash

mkdir -p /logs/verifier
cp /tests/test_auto_pager_decorator.py /work/tests/test_auto_pager_decorator.py

pytest -q -rA > /logs/verifier/pytest-output.txt 2>&1 || true

python3 /tests/score.py
