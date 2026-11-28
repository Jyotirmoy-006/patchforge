# Validation Report: click-duration-v2

- **Status**: `REJECTED`
- **Reasons**: surviving mutants: auto_002_regex_flag_drop_types_L914_C66, auto_011_str_const_types_L924_C18, auto_014_str_const_types_L932_C18, auto_028_ret_none_types_L948_C15, auto_029_str_const_types_L948_C15 (equivalent exceptions: 0)
- **Spec SHA-256**: `f50dd30b92c023d3cd84fa77ed54734efe099f3e3f3acee822f1235244b41b75`
- **Base Commit**: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Harbor Version**: `0.25.0`
- **Docker Version**: `Docker version 29.9.3, build 5457199`
- **Agent Image**: `patchforge-click-duration-v2-agent` (`sha256:233bbe6057b477bf4eff6ddcccc8185cbf82d569a3bb7345ca848d4b6b2f5446`)
- **Verifier Image**: `patchforge-click-duration-v2-tests` (`sha256:dec73a21fbc3e476b8cdfb4c2cefd53fd47da743eee25e38a334e1030b287c97`)
- **Timestamp (UTC)**: `2026-11-28T17:36:46.380134+00:00`
- **MANUAL INTERVENTIONS**: none

## Stage Timings (seconds)
| Stage | Duration (s) |
|---|---|
| lint_sec | 2.0 |
| harbor_runs_sec.nop-1 | 45.735 |
| harbor_runs_sec.nop-2 | 46.953 |
| harbor_runs_sec.oracle-1 | 46.203 |
| harbor_runs_sec.oracle-2 | 76.766 |
| offline_replays_sec.nop_1 | 15.188 |
| offline_replays_sec.nop_2 | 18.937 |
| offline_replays_sec.oracle_1 | 19.828 |
| offline_replays_sec.oracle_2 | 16.032 |
| mutation_sec.auto_sec | 44.046 |
| mutation_sec.targeted_sec | 17.61 |
| validate_sec | 355.641 |
| total_sec | 355.641 |

## Upstream Gate
- **Skipped**: `False`
- **Upstream HEAD**: `08b803cf32ceb2ae6a772c62d5da42757a897d44` (2026-11-16 09:03:40 -0800)
- **Newest Tag**: `8.5.1`
- **Checked Refs**: `['main', '8.5.1']`

## Harbor Runs
| Run | Agent | Exit | Reward | Duration (s) |
|---|---|---|---|---|
| nop-1 | nop | 0 | 0.0 | 45.735 |
| nop-2 | nop | 0 | 0.0 | 46.953 |
| oracle-1 | oracle | 0 | 1.0 | 46.203 |
| oracle-2 | oracle | 0 | 1.0 | 76.766 |

## Offline Replay (`--network none`)
- `nop #1`: exit=0, reward=0.0, duration=15.188s
- `nop #2`: exit=0, reward=0.0, duration=18.937s
- `oracle #1`: exit=0, reward=1.0, duration=19.828s
- `oracle #2`: exit=0, reward=1.0, duration=16.032s
- Network control behaved: `True`

## Mutation Results
AUTO MUTANTS: generated=29, invalid=0, valid=29, cap=60, k=1, selected=29, applied=29, killed=24, survived=5
PER-OPERATOR RATES:
| Operator | Generated | Invalid | Applied | Killed | Survived | Kill Rate |
|---|---|---|---|---|---|---|
| and_or | 2 | 0 | 2 | 2 | 0 | 100.0% |
| cmp_flip | 4 | 0 | 4 | 4 | 0 | 100.0% |
| cond_negate | 6 | 0 | 6 | 6 | 0 | 100.0% |
| not_remove | 3 | 0 | 3 | 3 | 0 | 100.0% |
| num_dec | 3 | 0 | 3 | 3 | 0 | 100.0% |
| num_inc | 3 | 0 | 3 | 3 | 0 | 100.0% |
| regex_flag_drop | 1 | 0 | 1 | 0 | 1 | 0.0% |
| ret_none | 3 | 0 | 3 | 2 | 1 | 66.7% |
| str_const | 4 | 0 | 4 | 1 | 3 | 25.0% |

AUTO MUTANT TABLE (24 / 29 killed):
| ID | Operator | Site | Old | New | Applied | Killed | Failing IDs |
|---|---|---|---|---|---|---|---|
| auto_001_str_const_types_L913_C11 | str_const | src/click/types.py:913:11 | `"duration"` | `"x" + "duration"` | yes | yes | tests/test_duration_type.py::test_duration_seconds |
| auto_002_regex_flag_drop_types_L914_C66 | regex_flag_drop | src/click/types.py:914:66 | `, re.ASCII` | `` | yes | no | - |
| auto_003_cond_negate_types_L919_C11 | cond_negate | src/click/types.py:919:11 | `isinstance(value, int) and not isinstance(value, bool)` | `not (isinstance(value, int) and not isinstance(value, bool))` | yes | yes | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_invalid_rejected, tests/test_duration_type.py::test_duration_cli_option |
| auto_004_and_or_types_L919_C34 | and_or | src/click/types.py:919:34 | `and` | `or` | yes | yes | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_invalid_rejected, tests/test_duration_type.py::test_duration_cli_option |
| auto_005_not_remove_types_L919_C38 | not_remove | src/click/types.py:919:38 | `not ` | `` | yes | yes | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_invalid_rejected |
| auto_006_ret_none_types_L920_C19 | ret_none | src/click/types.py:920:19 | `value` | `None` | yes | yes | tests/test_duration_type.py::test_duration_seconds |
| auto_007_cond_negate_types_L922_C11 | cond_negate | src/click/types.py:922:11 | `not isinstance(value, str) or not value` | `not (not isinstance(value, str) or not value)` | yes | yes | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_invalid_rejected, tests/test_duration_type.py::test_duration_cli_option |
| auto_008_not_remove_types_L922_C11 | not_remove | src/click/types.py:922:11 | `not ` | `` | yes | yes | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_invalid_rejected, tests/test_duration_type.py::test_duration_cli_option |
| auto_009_and_or_types_L922_C38 | and_or | src/click/types.py:922:38 | `or` | `and` | yes | yes | tests/test_duration_type.py::test_duration_invalid_rejected |
| auto_010_not_remove_types_L922_C41 | not_remove | src/click/types.py:922:41 | `not ` | `` | yes | yes | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_invalid_rejected, tests/test_duration_type.py::test_duration_cli_option |
| auto_011_str_const_types_L924_C18 | str_const | src/click/types.py:924:18 | `"{value!r} is not a valid duration."` | `"x" + "{value!r} is not a valid duration."` | yes | no | - |
| auto_012_cond_negate_types_L930_C11 | cond_negate | src/click/types.py:930:11 | `match is None` | `not (match is None)` | yes | yes | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_invalid_rejected, tests/test_duration_type.py::test_duration_cli_option |
| auto_013_cmp_flip_types_L930_C17 | cmp_flip | src/click/types.py:930:17 | `is` | `is not` | yes | yes | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_invalid_rejected, tests/test_duration_type.py::test_duration_cli_option |
| auto_014_str_const_types_L932_C18 | str_const | src/click/types.py:932:18 | `"{value!r} is not a valid duration."` | `"x" + "{value!r} is not a valid duration."` | yes | no | - |
| auto_015_num_dec_types_L938_C16 | num_dec | src/click/types.py:938:16 | `0` | `-1` | yes | yes | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_016_num_inc_types_L938_C16 | num_inc | src/click/types.py:938:16 | `0` | `1` | yes | yes | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_017_cond_negate_types_L939_C11 | cond_negate | src/click/types.py:939:11 | `hours is not None` | `not (hours is not None)` | yes | yes | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_018_cmp_flip_types_L939_C17 | cmp_flip | src/click/types.py:939:17 | `is not` | `is` | yes | yes | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_019_num_dec_types_L940_C34 | num_dec | src/click/types.py:940:34 | `3600` | `3599` | yes | yes | tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_020_num_inc_types_L940_C34 | num_inc | src/click/types.py:940:34 | `3600` | `3601` | yes | yes | tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_021_cond_negate_types_L941_C11 | cond_negate | src/click/types.py:941:11 | `minutes is not None` | `not (minutes is not None)` | yes | yes | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_022_cmp_flip_types_L941_C19 | cmp_flip | src/click/types.py:941:19 | `is not` | `is` | yes | yes | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_023_num_dec_types_L942_C36 | num_dec | src/click/types.py:942:36 | `60` | `59` | yes | yes | tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_024_num_inc_types_L942_C36 | num_inc | src/click/types.py:942:36 | `60` | `61` | yes | yes | tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_025_cond_negate_types_L943_C11 | cond_negate | src/click/types.py:943:11 | `seconds is not None` | `not (seconds is not None)` | yes | yes | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_026_cmp_flip_types_L943_C19 | cmp_flip | src/click/types.py:943:19 | `is not` | `is` | yes | yes | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_027_ret_none_types_L945_C15 | ret_none | src/click/types.py:945:15 | `total` | `None` | yes | yes | tests/test_duration_type.py::test_duration_seconds, tests/test_duration_type.py::test_duration_minutes, tests/test_duration_type.py::test_duration_combined, tests/test_duration_type.py::test_duration_cli_option |
| auto_028_ret_none_types_L948_C15 | ret_none | src/click/types.py:948:15 | `"DURATION"` | `None` | yes | no | - |
| auto_029_str_const_types_L948_C15 | str_const | src/click/types.py:948:15 | `"DURATION"` | `"x" + "DURATION"` | yes | no | - |

TARGETED MUTANT TABLE (12 / 12 killed):
| ID | Applied | Killed | Failing IDs |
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

## EQUIVALENT MUTANT EXCEPTIONS
- none
