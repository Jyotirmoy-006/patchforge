# Validation Report: gen-t07-json-live-1

- **Status**: `ACCEPTED`
- **Reasons**: none (equivalent exceptions: 0 / cap 1)
- **Public Names**: `['JSON']`
- **New Symbols**: `['JSON']`
- **Spec SHA-256**: `4855cb92df3c23de6e0e4ed9ccc6b53669dc87ea75a5cbbc8c7334e61f13e89a`
- **Base Commit**: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Harbor Version**: `0.25.0`
- **Docker Version**: `Docker version 29.9.3, build 5457199`
- **Pipeline Commit**: `90bdd311459ca08a3c92e968194a2c4e2dfaa593` (dirty=`True`, python=`3.12.10`)
- **Hashed Files**: patchforge=`23`, templates=`6`, task_tree=`11` (full SHA-256 lists in `validation.json`)
- **Agent Image**: `patchforge-gen-t07-json-live-1-agent` (`sha256:4a92d0d67a6123aa7703ae251e22cdf77b9480808734b740cd3f66ec921860ba`)
- **Verifier Image**: `patchforge-gen-t07-json-live-1-tests` (`sha256:736028396bfca65ca476c3e7b8336523e13d253e18a812487170267893008f29`)
- **Timestamp (UTC)**: `2026-12-03T14:39:09.516459+00:00`
- **MANUAL INTERVENTIONS**: none

## Stage Timings (seconds)
| Stage | Duration (s) |
|---|---|
| gates_sec | 5.406 |
| baseline_sec | 23.125 |
| package_sec | 28.578 |
| lint_sec | 2.531 |
| harbor_runs_sec.nop-1 | 72.953 |
| harbor_runs_sec.nop-2 | 69.969 |
| harbor_runs_sec.oracle-1 | 67.531 |
| harbor_runs_sec.oracle-2 | 67.375 |
| offline_replays_sec.nop_1 | 19.781 |
| offline_replays_sec.nop_2 | 16.719 |
| offline_replays_sec.oracle_1 | 19.672 |
| offline_replays_sec.oracle_2 | 16.937 |
| mutation_sec.auto_sec | 10.484 |
| mutation_sec.targeted_sec | 0.0 |
| validate_sec | 367.812 |
| total_sec | 396.39 |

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
| nop-1 | nop | 0 | 0.0 | 72.953 |
| nop-2 | nop | 0 | 0.0 | 69.969 |
| oracle-1 | oracle | 0 | 1.0 | 67.531 |
| oracle-2 | oracle | 0 | 1.0 | 67.375 |

## Offline Replay (`--network none`)
- `nop #1`: exit=0, reward=0.0, duration=19.781s
- `nop #2`: exit=0, reward=0.0, duration=16.719s
- `oracle #1`: exit=0, reward=1.0, duration=19.672s
- `oracle #2`: exit=0, reward=1.0, duration=16.937s
- Network control behaved: `True`

## Mutation Results
AUTO MUTANTS: generated=7, invalid=0, valid=7, cap=60, k=1, selected=7, applied=7, killed=7, survived=0
PER-OPERATOR RATES:
| Operator | Generated | Invalid | Applied | Killed | Survived | Kill Rate |
|---|---|---|---|---|---|---|
| cond_negate | 1 | 0 | 1 | 1 | 0 | 100.0% |
| raise_remove | 1 | 0 | 1 | 1 | 0 | 100.0% |
| ret_none | 3 | 0 | 3 | 3 | 0 | 100.0% |
| str_const | 2 | 0 | 2 | 2 | 0 | 100.0% |

AUTO MUTANT TABLE (7 / 7 killed):
| ID | Operator | Site | Old | New | Applied | Killed | Killed By | Failing IDs |
|---|---|---|---|---|---|---|---|---|
| auto_001_str_const_types_L1060_C11 | str_const | src/click/types.py:1060:11 | `"json"` | `"x" + "json"` | yes | yes | assertion | tests/test_json_param_type.py::test_json_type_name |
| auto_002_ret_none_types_L1063_C15 | ret_none | src/click/types.py:1063:15 | `"JSON"` | `None` | yes | yes | assertion | tests/test_json_param_type.py::test_json_type_repr |
| auto_003_str_const_types_L1063_C15 | str_const | src/click/types.py:1063:15 | `"JSON"` | `"x" + "JSON"` | yes | yes | assertion | tests/test_json_param_type.py::test_json_type_repr |
| auto_004_cond_negate_types_L1066_C11 | cond_negate | src/click/types.py:1066:11 | `isinstance(value, (dict, list))` | `not (isinstance(value, (dict, list)))` | yes | yes | assertion | tests/test_json_param_type.py::test_json_type_parsing, tests/test_json_param_type.py::test_json_type_invalid, tests/test_json_param_type.py::test_json_type_already_parsed, tests/test_json_param_type.py::test_json_type_integration, tests/test_json_param_type.py::test_json_type_rejects_nonstandard_constants[NaN], tests/test_json_param_type.py::test_json_type_rejects_nonstandard_constants[Infinity], tests/test_json_param_type.py::test_json_type_rejects_nonstandard_constants[-Infinity], tests/test_json_param_type.py::test_json_type_rejects_nonstandard_constants[{"a": NaN}] |
| auto_005_ret_none_types_L1067_C19 | ret_none | src/click/types.py:1067:19 | `value` | `None` | yes | yes | assertion | tests/test_json_param_type.py::test_json_type_already_parsed |
| auto_006_raise_remove_types_L1072_C16 | raise_remove | src/click/types.py:1072:16 | `raise ValueError(f"Invalid JSON constant: {constant}")` | `pass` | yes | yes | assertion | tests/test_json_param_type.py::test_json_type_rejects_nonstandard_constants[NaN], tests/test_json_param_type.py::test_json_type_rejects_nonstandard_constants[Infinity], tests/test_json_param_type.py::test_json_type_rejects_nonstandard_constants[-Infinity], tests/test_json_param_type.py::test_json_type_rejects_nonstandard_constants[{"a": NaN}] |
| auto_007_ret_none_types_L1074_C19 | ret_none | src/click/types.py:1074:19 | `json.loads(value, parse_constant=_reject_constant)` | `None` | yes | yes | assertion | tests/test_json_param_type.py::test_json_type_parsing, tests/test_json_param_type.py::test_json_type_invalid, tests/test_json_param_type.py::test_json_type_integration, tests/test_json_param_type.py::test_json_type_rejects_nonstandard_constants[NaN], tests/test_json_param_type.py::test_json_type_rejects_nonstandard_constants[Infinity], tests/test_json_param_type.py::test_json_type_rejects_nonstandard_constants[-Infinity], tests/test_json_param_type.py::test_json_type_rejects_nonstandard_constants[{"a": NaN}] |

TARGETED MUTANT TABLE (0 / 0 killed):
| ID | Applied | Killed | Killed By | Failing IDs |
|---|---|---|---|---|

## EQUIVALENT MUTANT EXCEPTIONS
- **Used / Cap**: `0 / 1`
- none
