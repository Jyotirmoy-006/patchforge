# Validation Report: click-duration-v2

- **Status**: `ACCEPTED`
- **Reasons**: none
- **Spec SHA-256**: `f50dd30b92c023d3cd84fa77ed54734efe099f3e3f3acee822f1235244b41b75`
- **Base Commit**: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Harbor Version**: `0.25.0`
- **Docker Version**: `Docker version 29.9.3, build 5457199`
- **Agent Image**: `patchforge-click-duration-v2-agent` (`sha256:8ffc56b926513bd03b76938fa8063b3737e043557a699edfcbe36f5f9d333170`)
- **Verifier Image**: `patchforge-click-duration-v2-tests` (`sha256:c6fff7456a5c0d3bc86ae76c8c71e6ed9040893cf176c635e23bb7913f8b9577`)
- **Timestamp (UTC)**: `2026-11-28T15:05:47.657736+00:00`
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

## Mutation Results (12 / 12 killed)
| Mutant | Applied | Killed | Failing IDs |
|---|---|---|---|
| m1_minutes_x30 | yes | yes | tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| m2_hours_x360 | yes | yes | tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| m3_seconds_plus1 | yes | yes | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_combined |
| m4_ignorecase | yes | yes | tests/test_duration_type.py::test_duration_invalid_rejected |
| m5_allow_spaces | yes | yes | tests/test_duration_type.py::test_duration_invalid_rejected |
| m6_allow_empty | yes | yes | tests/test_duration_type.py::test_duration_invalid_rejected |
| m7_accept_bool | yes | yes | tests/test_duration_type.py::test_duration_invalid_rejected |
| m8_return_float | yes | yes | tests/test_duration_type.py::test_duration_cli_option |
| m9_allow_any_order | yes | yes | tests/test_duration_type.py::test_duration_invalid_rejected |
| m10_allow_repeats | yes | yes | tests/test_duration_type.py::test_duration_invalid_rejected, tests/test_duration_type.py::test_duration_cli_option |
| m11_wrong_name | yes | yes | tests/test_duration_type.py::test_duration_seconds |
| m12_no_export | yes | yes | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_invalid_rejected, tests/test_duration_type.py::test_duration_cli_option |
