# Mutation Testing Results (T01b)

| Mutant | Applied | Killed | Failing Test IDs |
|---|---|---|---|
| m1_minutes_x30 | yes | yes | tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| m2_hours_x360 | yes | yes | tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| m3_seconds_plus1 | yes | yes | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_combined |
| m4_ignorecase | yes | yes | tests/test_duration_type.py::test_duration_invalid_rejected |
| m5_allow_spaces | yes | no | - |
| m6_allow_empty | yes | yes | tests/test_duration_type.py::test_duration_invalid_rejected |
| m7_accept_bool | yes | no | - |
| m8_return_float | yes | yes | tests/test_duration_type.py::test_duration_cli_option |
| m9_allow_any_order | yes | yes | tests/test_duration_type.py::test_duration_invalid_rejected |
| m10_allow_repeats | yes | yes | tests/test_duration_type.py::test_duration_invalid_rejected, tests/test_duration_type.py::test_duration_cli_option |
| m11_wrong_name | yes | yes | tests/test_duration_type.py::test_duration_seconds |
| m12_no_export | yes | yes | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_invalid_rejected, tests/test_duration_type.py::test_duration_cli_option |

**Mutation score**: `10 / 12` (83.3%)
