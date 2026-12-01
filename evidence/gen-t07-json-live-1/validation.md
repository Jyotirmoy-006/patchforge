# Validation Report: gen-t07-json-live-1

- **Status**: `ACCEPTED`
- **Reasons**: none (equivalent exceptions: 0 / cap 0)
- **Public Names**: `['JSON']`
- **New Symbols**: `['JSON']`
- **Spec SHA-256**: `4855cb92df3c23de6e0e4ed9ccc6b53669dc87ea75a5cbbc8c7334e61f13e89a`
- **Base Commit**: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Harbor Version**: `0.25.0`
- **Docker Version**: `Docker version 29.9.3, build 5457199`
- **Pipeline Commit**: `9721d1903429c21f2cf1e80a47a0ff67d6003b86` (dirty=`True`, python=`3.12.10`)
- **Hashed Files**: patchforge=`22`, templates=`6`, task_tree=`11` (full SHA-256 lists in `validation.json`)
- **Agent Image**: `patchforge-gen-t07-json-live-1-agent` (`sha256:aa58e82419314df447ac1198db767183a6cc95477708b4e88304370079d09aed`)
- **Verifier Image**: `patchforge-gen-t07-json-live-1-tests` (`sha256:9da5c0464c1d5b0d78faec6439fd2bf7621f25ad6ddac015f85ede662cdc8dc6`)
- **Timestamp (UTC)**: `2026-12-01T19:34:11.881082+00:00`
- **MANUAL INTERVENTIONS**: none

## Stage Timings (seconds)
| Stage | Duration (s) |
|---|---|
| gates_sec | 8.938 |
| baseline_sec | 16.765 |
| package_sec | 25.735 |
| lint_sec | 2.734 |
| harbor_runs_sec.nop-1 | 66.312 |
| harbor_runs_sec.nop-2 | 68.813 |
| harbor_runs_sec.oracle-1 | 63.844 |
| harbor_runs_sec.oracle-2 | 62.703 |
| offline_replays_sec.nop_1 | 20.125 |
| offline_replays_sec.nop_2 | 16.281 |
| offline_replays_sec.oracle_1 | 17.094 |
| offline_replays_sec.oracle_2 | 16.093 |
| mutation_sec.auto_sec | 8.39 |
| mutation_sec.targeted_sec | 0.0 |
| validate_sec | 346.64 |
| total_sec | 372.375 |

## Upstream Gate
- **Skipped**: `False`
- **Upstream HEAD**: `08b803cf32ceb2ae6a772c62d5da42757a897d44` (2026-11-16 09:03:40 -0800)
- **Newest Tag**: `8.5.1`
- **Checked Refs**: `['main', '8.5.1']`
- **Derived Terms**: `[]`

## Instruction Audit
- **Passed**: `True`
- **Found**: `['JSON']`
- **Missing**: `[]`

## Harbor Runs
| Run | Agent | Exit | Reward | Duration (s) |
|---|---|---|---|---|
| nop-1 | nop | 0 | 0.0 | 66.312 |
| nop-2 | nop | 0 | 0.0 | 68.813 |
| oracle-1 | oracle | 0 | 1.0 | 63.844 |
| oracle-2 | oracle | 0 | 1.0 | 62.703 |

## Offline Replay (`--network none`)
- `nop #1`: exit=0, reward=0.0, duration=20.125s
- `nop #2`: exit=0, reward=0.0, duration=16.281s
- `oracle #1`: exit=0, reward=1.0, duration=17.094s
- `oracle #2`: exit=0, reward=1.0, duration=16.093s
- Network control behaved: `True`

## Mutation Results
AUTO MUTANTS: generated=6, invalid=0, valid=6, cap=60, k=1, selected=6, applied=6, killed=6, survived=0
PER-OPERATOR RATES:
| Operator | Generated | Invalid | Applied | Killed | Survived | Kill Rate |
|---|---|---|---|---|---|---|
| cond_negate | 1 | 0 | 1 | 1 | 0 | 100.0% |
| ret_none | 3 | 0 | 3 | 3 | 0 | 100.0% |
| str_const | 2 | 0 | 2 | 2 | 0 | 100.0% |

AUTO MUTANT TABLE (6 / 6 killed):
| ID | Operator | Site | Old | New | Applied | Killed | Killed By | Failing IDs |
|---|---|---|---|---|---|---|---|---|
| auto_001_str_const_types_L1060_C11 | str_const | src/click/types.py:1060:11 | `"json"` | `"x" + "json"` | yes | yes | assertion | tests/test_json_param_type.py::test_json_type_name |
| auto_002_ret_none_types_L1063_C15 | ret_none | src/click/types.py:1063:15 | `"JSON"` | `None` | yes | yes | assertion | tests/test_json_param_type.py::test_json_type_repr |
| auto_003_str_const_types_L1063_C15 | str_const | src/click/types.py:1063:15 | `"JSON"` | `"x" + "JSON"` | yes | yes | assertion | tests/test_json_param_type.py::test_json_type_repr |
| auto_004_cond_negate_types_L1066_C11 | cond_negate | src/click/types.py:1066:11 | `isinstance(value, (dict, list))` | `not (isinstance(value, (dict, list)))` | yes | yes | assertion | tests/test_json_param_type.py::test_json_type_parsing, tests/test_json_param_type.py::test_json_type_invalid, tests/test_json_param_type.py::test_json_type_already_parsed, tests/test_json_param_type.py::test_json_type_integration |
| auto_005_ret_none_types_L1067_C19 | ret_none | src/click/types.py:1067:19 | `value` | `None` | yes | yes | assertion | tests/test_json_param_type.py::test_json_type_already_parsed |
| auto_006_ret_none_types_L1070_C19 | ret_none | src/click/types.py:1070:19 | `json.loads(value)` | `None` | yes | yes | assertion | tests/test_json_param_type.py::test_json_type_parsing, tests/test_json_param_type.py::test_json_type_invalid, tests/test_json_param_type.py::test_json_type_integration |

TARGETED MUTANT TABLE (0 / 0 killed):
| ID | Applied | Killed | Killed By | Failing IDs |
|---|---|---|---|---|

## EQUIVALENT MUTANT EXCEPTIONS
- **Used / Cap**: `0 / 0`
- none
