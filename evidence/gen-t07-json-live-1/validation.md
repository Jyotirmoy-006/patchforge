# Validation Report: gen-t07-json-live-1

- **Status**: `ACCEPTED`
- **Reasons**: none (equivalent exceptions: 0 / cap 1)
- **Public Names**: `['JSON']`
- **New Symbols**: `['JSON']`
- **Spec SHA-256**: `4855cb92df3c23de6e0e4ed9ccc6b53669dc87ea75a5cbbc8c7334e61f13e89a`
- **Base Commit**: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Harbor Version**: `0.25.0`
- **Docker Version**: `Docker version 29.9.3, build 5457199`
- **Pipeline Commit**: `b09ddd1ba001639a809d5a2d3f3922087dbae8f7` (dirty=`True`, python=`3.12.10`)
- **Hashed Files**: patchforge=`23`, templates=`6`, task_tree=`11` (full SHA-256 lists in `validation.json`)
- **Agent Image**: `patchforge-gen-t07-json-live-1-agent` (`sha256:d7c829b942b430d60e9809fb3f9deffa027636e1a4f7f526daa399d00298468b`)
- **Verifier Image**: `patchforge-gen-t07-json-live-1-tests` (`sha256:4f15a90faf306b35762fd6393c24a5c129469e6c92f8a75fd10aedd675fd895b`)
- **Timestamp (UTC)**: `2026-12-03T10:10:42.882449+00:00`
- **MANUAL INTERVENTIONS**: none

## Stage Timings (seconds)
| Stage | Duration (s) |
|---|---|
| gates_sec | 16.39 |
| baseline_sec | 34.797 |
| package_sec | 51.25 |
| lint_sec | 3.984 |
| harbor_runs_sec.nop-1 | 79.485 |
| harbor_runs_sec.nop-2 | 79.046 |
| harbor_runs_sec.oracle-1 | 68.454 |
| harbor_runs_sec.oracle-2 | 72.0 |
| offline_replays_sec.nop_1 | 23.594 |
| offline_replays_sec.nop_2 | 17.891 |
| offline_replays_sec.oracle_1 | 17.625 |
| offline_replays_sec.oracle_2 | 19.531 |
| mutation_sec.auto_sec | 9.829 |
| mutation_sec.targeted_sec | 0.0 |
| validate_sec | 395.094 |
| total_sec | 446.344 |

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
| nop-1 | nop | 0 | 0.0 | 79.485 |
| nop-2 | nop | 0 | 0.0 | 79.046 |
| oracle-1 | oracle | 0 | 1.0 | 68.454 |
| oracle-2 | oracle | 0 | 1.0 | 72.0 |

## Offline Replay (`--network none`)
- `nop #1`: exit=0, reward=0.0, duration=23.594s
- `nop #2`: exit=0, reward=0.0, duration=17.891s
- `oracle #1`: exit=0, reward=1.0, duration=17.625s
- `oracle #2`: exit=0, reward=1.0, duration=19.531s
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
