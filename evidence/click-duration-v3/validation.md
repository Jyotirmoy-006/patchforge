# Validation Report: click-duration-v3

- **Status**: `ACCEPTED`
- **Reasons**: none (equivalent exceptions: 2 / cap 4)
- **Public Names**: `['DURATION']`
- **New Symbols**: `['DurationParamType', 'DURATION']`
- **Spec SHA-256**: `678ec6afc945d46f27f41bac29afe06dfee65410b0785e35b06ba6790a25c4be`
- **Base Commit**: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Harbor Version**: `0.25.0`
- **Docker Version**: `Docker version 29.9.3, build 5457199`
- **Pipeline Commit**: `7c57e272ca3128fcd98644e3c6adc8766268fa09` (dirty=`True`, python=`3.12.10`)
- **Hashed Files**: patchforge=`13`, templates=`6`, task_tree=`11` (full SHA-256 lists in `validation.json`)
- **Agent Image**: `patchforge-click-duration-v3-agent` (`sha256:bee3aad8a7241673ab49b483df0ec046a338bd1562d0e301aea7ed1f83d4d102`)
- **Verifier Image**: `patchforge-click-duration-v3-tests` (`sha256:0c226e03210de938c93fdd2b06309e17b51639160a6c6ed72aab2dc3c81ff3c3`)
- **Timestamp (UTC)**: `2026-11-28T18:03:00.738550+00:00`
- **MANUAL INTERVENTIONS**: none

## Stage Timings (seconds)
| Stage | Duration (s) |
|---|---|
| gates_sec | 6.5 |
| baseline_sec | 16.86 |
| package_sec | 23.391 |
| lint_sec | 2.125 |
| harbor_runs_sec.nop-1 | 51.469 |
| harbor_runs_sec.nop-2 | 46.109 |
| harbor_runs_sec.oracle-1 | 46.61 |
| harbor_runs_sec.oracle-2 | 47.078 |
| offline_replays_sec.nop_1 | 12.563 |
| offline_replays_sec.nop_2 | 11.687 |
| offline_replays_sec.oracle_1 | 12.156 |
| offline_replays_sec.oracle_2 | 11.813 |
| mutation_sec.auto_sec | 30.672 |
| mutation_sec.targeted_sec | 11.312 |
| validate_sec | 286.609 |
| total_sec | 310.0 |

## Upstream Gate
- **Skipped**: `False`
- **Upstream HEAD**: `08b803cf32ceb2ae6a772c62d5da42757a897d44` (2026-11-16 09:03:40 -0800)
- **Newest Tag**: `8.5.1`
- **Checked Refs**: `['main', '8.5.1']`
- **Derived Terms**: `['duration']`

## Instruction Audit
- **Passed**: `True`
- **Found**: `['DURATION']`
- **Missing**: `[]`

## Harbor Runs
| Run | Agent | Exit | Reward | Duration (s) |
|---|---|---|---|---|
| nop-1 | nop | 0 | 0.0 | 51.469 |
| nop-2 | nop | 0 | 0.0 | 46.109 |
| oracle-1 | oracle | 0 | 1.0 | 46.61 |
| oracle-2 | oracle | 0 | 1.0 | 47.078 |

## Offline Replay (`--network none`)
- `nop #1`: exit=0, reward=0.0, duration=12.563s
- `nop #2`: exit=0, reward=0.0, duration=11.687s
- `oracle #1`: exit=0, reward=1.0, duration=12.156s
- `oracle #2`: exit=0, reward=1.0, duration=11.813s
- Network control behaved: `True`

## Mutation Results
AUTO MUTANTS: generated=29, invalid=0, valid=29, cap=60, k=1, selected=29, applied=29, killed=27, survived=2
PER-OPERATOR RATES:
| Operator | Generated | Invalid | Applied | Killed | Survived | Kill Rate |
|---|---|---|---|---|---|---|
| and_or | 2 | 0 | 2 | 2 | 0 | 100.0% |
| cmp_flip | 4 | 0 | 4 | 4 | 0 | 100.0% |
| cond_negate | 6 | 0 | 6 | 6 | 0 | 100.0% |
| not_remove | 3 | 0 | 3 | 3 | 0 | 100.0% |
| num_dec | 3 | 0 | 3 | 3 | 0 | 100.0% |
| num_inc | 3 | 0 | 3 | 3 | 0 | 100.0% |
| regex_flag_drop | 1 | 0 | 1 | 1 | 0 | 100.0% |
| ret_none | 3 | 0 | 3 | 3 | 0 | 100.0% |
| str_const | 4 | 0 | 4 | 2 | 2 | 50.0% |

AUTO MUTANT TABLE (27 / 29 killed):
| ID | Operator | Site | Old | New | Applied | Killed | Killed By | Failing IDs |
|---|---|---|---|---|---|---|---|---|
| auto_001_str_const_types_L913_C11 | str_const | src/click/types.py:913:11 | `"duration"` | `"x" + "duration"` | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds |
| auto_002_regex_flag_drop_types_L914_C66 | regex_flag_drop | src/click/types.py:914:66 | `, re.ASCII` | `` | yes | yes | assertion | tests/test_duration_type.py::test_duration_invalid_rejected |
| auto_003_cond_negate_types_L919_C11 | cond_negate | src/click/types.py:919:11 | `isinstance(value, int) and not isinstance(value, bool)` | `not (isinstance(value, int) and not isinstance(value, bool))` | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_invalid_rejected, tests/test_duration_type.py::test_duration_cli_option |
| auto_004_and_or_types_L919_C34 | and_or | src/click/types.py:919:34 | `and` | `or` | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_invalid_rejected, tests/test_duration_type.py::test_duration_cli_option |
| auto_005_not_remove_types_L919_C38 | not_remove | src/click/types.py:919:38 | `not ` | `` | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_invalid_rejected |
| auto_006_ret_none_types_L920_C19 | ret_none | src/click/types.py:920:19 | `value` | `None` | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds |
| auto_007_cond_negate_types_L922_C11 | cond_negate | src/click/types.py:922:11 | `not isinstance(value, str) or not value` | `not (not isinstance(value, str) or not value)` | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_invalid_rejected, tests/test_duration_type.py::test_duration_cli_option |
| auto_008_not_remove_types_L922_C11 | not_remove | src/click/types.py:922:11 | `not ` | `` | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_invalid_rejected, tests/test_duration_type.py::test_duration_cli_option |
| auto_009_and_or_types_L922_C38 | and_or | src/click/types.py:922:38 | `or` | `and` | yes | yes | assertion | tests/test_duration_type.py::test_duration_invalid_rejected |
| auto_010_not_remove_types_L922_C41 | not_remove | src/click/types.py:922:41 | `not ` | `` | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_invalid_rejected, tests/test_duration_type.py::test_duration_cli_option |
| auto_011_str_const_types_L924_C18 | str_const | src/click/types.py:924:18 | `"{value!r} is not a valid duration."` | `"x" + "{value!r} is not a valid duration."` | yes | no | none | - |
| auto_012_cond_negate_types_L930_C11 | cond_negate | src/click/types.py:930:11 | `match is None` | `not (match is None)` | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_invalid_rejected, tests/test_duration_type.py::test_duration_cli_option |
| auto_013_cmp_flip_types_L930_C17 | cmp_flip | src/click/types.py:930:17 | `is` | `is not` | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_invalid_rejected, tests/test_duration_type.py::test_duration_cli_option |
| auto_014_str_const_types_L932_C18 | str_const | src/click/types.py:932:18 | `"{value!r} is not a valid duration."` | `"x" + "{value!r} is not a valid duration."` | yes | no | none | - |
| auto_015_num_dec_types_L938_C16 | num_dec | src/click/types.py:938:16 | `0` | `-1` | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_016_num_inc_types_L938_C16 | num_inc | src/click/types.py:938:16 | `0` | `1` | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_017_cond_negate_types_L939_C11 | cond_negate | src/click/types.py:939:11 | `hours is not None` | `not (hours is not None)` | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_018_cmp_flip_types_L939_C17 | cmp_flip | src/click/types.py:939:17 | `is not` | `is` | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_019_num_dec_types_L940_C34 | num_dec | src/click/types.py:940:34 | `3600` | `3599` | yes | yes | assertion | tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_020_num_inc_types_L940_C34 | num_inc | src/click/types.py:940:34 | `3600` | `3601` | yes | yes | assertion | tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_021_cond_negate_types_L941_C11 | cond_negate | src/click/types.py:941:11 | `minutes is not None` | `not (minutes is not None)` | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_022_cmp_flip_types_L941_C19 | cmp_flip | src/click/types.py:941:19 | `is not` | `is` | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_023_num_dec_types_L942_C36 | num_dec | src/click/types.py:942:36 | `60` | `59` | yes | yes | assertion | tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_024_num_inc_types_L942_C36 | num_inc | src/click/types.py:942:36 | `60` | `61` | yes | yes | assertion | tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_025_cond_negate_types_L943_C11 | cond_negate | src/click/types.py:943:11 | `seconds is not None` | `not (seconds is not None)` | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_026_cmp_flip_types_L943_C19 | cmp_flip | src/click/types.py:943:19 | `is not` | `is` | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_027_ret_none_types_L945_C15 | ret_none | src/click/types.py:945:15 | `total` | `None` | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_028_ret_none_types_L948_C15 | ret_none | src/click/types.py:948:15 | `"DURATION"` | `None` | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds |
| auto_029_str_const_types_L948_C15 | str_const | src/click/types.py:948:15 | `"DURATION"` | `"x" + "DURATION"` | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds |

TARGETED MUTANT TABLE (12 / 12 killed):
| ID | Applied | Killed | Killed By | Failing IDs |
|---|---|---|---|---|
| m1_minutes_x30 | yes | yes | assertion | tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| m2_hours_x360 | yes | yes | assertion | tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| m3_seconds_plus1 | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_combined |
| m4_ignorecase | yes | yes | assertion | tests/test_duration_type.py::test_duration_invalid_rejected |
| m5_allow_spaces | yes | yes | assertion | tests/test_duration_type.py::test_duration_invalid_rejected |
| m6_allow_empty | yes | yes | assertion | tests/test_duration_type.py::test_duration_invalid_rejected |
| m7_accept_bool | yes | yes | assertion | tests/test_duration_type.py::test_duration_invalid_rejected |
| m8_return_float | yes | yes | assertion | tests/test_duration_type.py::test_duration_cli_option |
| m9_allow_any_order | yes | yes | assertion | tests/test_duration_type.py::test_duration_invalid_rejected |
| m10_allow_repeats | yes | yes | assertion | tests/test_duration_type.py::test_duration_invalid_rejected, tests/test_duration_type.py::test_duration_cli_option |
| m11_wrong_name | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds |
| m12_no_export | yes | yes | assertion | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_invalid_rejected, tests/test_duration_type.py::test_duration_cli_option |

## EQUIVALENT MUTANT EXCEPTIONS
- **Used / Cap**: `2 / 4`
- `auto_011_str_const_types_L924_C18`: The instruction does not specify the wording of the error message, so tests must not pin it; a correct solution may word it differently.
- `auto_014_str_const_types_L932_C18`: The instruction does not specify the wording of the error message, so tests must not pin it; a correct solution may word it differently.
