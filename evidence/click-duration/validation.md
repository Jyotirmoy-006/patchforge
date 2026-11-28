# Validation Report: click-duration

- **Status**: `REJECTED`
- **Reasons**: surviving mutants: m5_allow_spaces, m7_accept_bool
- **Spec SHA-256**: `b15046a46b76378398e515114fd89553ea036a7f1b0f4c72060d737ca9425df2`
- **Base Commit**: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Harbor Version**: `0.25.0`
- **Docker Version**: `Docker version 29.9.3, build 5457199`
- **Agent Image**: `patchforge-click-duration-agent` (`sha256:c3979c3d0453318180abaaf5e1f4c12d2ea3e83f7232e1ea8434927cc7deb58b`)
- **Verifier Image**: `patchforge-click-duration-tests` (`sha256:684b70caf0d8a84195592cbf696ba4ca6985b40283a6f19585c98127e872b48c`)
- **Timestamp (UTC)**: `2026-11-28T15:01:10.291394+00:00`
- **MANUAL INTERVENTIONS**: none

## Harbor Runs
| Run | Agent | Exit | Reward |
|---|---|---|---|
| nop-1 | nop | 0 | 0.0 |
| nop-2 | nop | 0 | 0.0 |
| oracle-1 | oracle | 0 | 1.0 |
| oracle-2 | oracle | 0 | 1.0 |

## Offline Replay (`--network none`)
- `nop #1`: exit=0, reward=0.0
- `nop #2`: exit=0, reward=0.0
- `oracle #1`: exit=0, reward=1.0
- `oracle #2`: exit=0, reward=1.0
- Network control behaved: `True`

## Mutation Results (10 / 12 killed)
| Mutant | Applied | Killed | Failing IDs |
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
