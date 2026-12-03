#!/bin/bash

mkdir -p /logs/verifier
cp /tests/test_ip_address_param_type.py /work/tests/test_ip_address_param_type.py

pytest -q -rA > /logs/verifier/pytest-output.txt 2>&1 || true

python3 /tests/score.py
