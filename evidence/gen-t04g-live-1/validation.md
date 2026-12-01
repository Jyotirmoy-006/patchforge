# Validation Report: gen-t04g-live-1

- **Status**: `ACCEPTED`
- **Reasons**: none (equivalent exceptions: 0 / cap 0)
- **Public Names**: `['RegexParamType']`
- **New Symbols**: `['RegexParamType']`
- **Spec SHA-256**: `82a95cbd37cc2095473f68d5b8388375849c65f2a69162cb6c55dc7c8c4f480a`
- **Base Commit**: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Harbor Version**: `0.25.0`
- **Docker Version**: `Docker version 29.9.3, build 5457199`
- **Pipeline Commit**: `1e126e3d96f36a045708dbae14084388106da7cb` (dirty=`True`, python=`3.12.10`)
- **Hashed Files**: patchforge=`22`, templates=`6`, task_tree=`11` (full SHA-256 lists in `validation.json`)
- **Agent Image**: `patchforge-gen-t04g-live-1-agent` (`sha256:4c39c4fc7037964b9e25b2762bf7c18849a5042f9fc473f7c7003883acc63cef`)
- **Verifier Image**: `patchforge-gen-t04g-live-1-tests` (`sha256:02b3e6a4e6737bbce259d8825ef9ba19a17ba772f8cc0f48309055245219923b`)
- **Timestamp (UTC)**: `2026-12-01T12:50:25.340339+00:00`
- **MANUAL INTERVENTIONS**: none

## Stage Timings (seconds)
| Stage | Duration (s) |
|---|---|
| gates_sec | 4.406 |
| baseline_sec | 14.438 |
| package_sec | 18.875 |
| lint_sec | 1.937 |
| harbor_runs_sec.nop-1 | 51.5 |
| harbor_runs_sec.nop-2 | 51.157 |
| harbor_runs_sec.oracle-1 | 55.078 |
| harbor_runs_sec.oracle-2 | 58.344 |
| offline_replays_sec.nop_1 | 14.906 |
| offline_replays_sec.nop_2 | 14.422 |
| offline_replays_sec.oracle_1 | 15.0 |
| offline_replays_sec.oracle_2 | 15.031 |
| mutation_sec.auto_sec | 5.718 |
| mutation_sec.targeted_sec | 0.0 |
| validate_sec | 286.562 |
| total_sec | 305.437 |

## Upstream Gate
- **Skipped**: `False`
- **Upstream HEAD**: `08b803cf32ceb2ae6a772c62d5da42757a897d44` (2026-11-16 09:03:40 -0800)
- **Newest Tag**: `8.5.1`
- **Checked Refs**: `['main', '8.5.1']`
- **Derived Terms**: `['regex']`

## Instruction Audit
- **Passed**: `True`
- **Found**: `['RegexParamType']`
- **Missing**: `[]`

## Harbor Runs
| Run | Agent | Exit | Reward | Duration (s) |
|---|---|---|---|---|
| nop-1 | nop | 0 | 0.0 | 51.5 |
| nop-2 | nop | 0 | 0.0 | 51.157 |
| oracle-1 | oracle | 0 | 1.0 | 55.078 |
| oracle-2 | oracle | 0 | 1.0 | 58.344 |

## Offline Replay (`--network none`)
- `nop #1`: exit=0, reward=0.0, duration=14.906s
- `nop #2`: exit=0, reward=0.0, duration=14.422s
- `oracle #1`: exit=0, reward=1.0, duration=15.0s
- `oracle #2`: exit=0, reward=1.0, duration=15.031s
- Network control behaved: `True`

## Mutation Results
AUTO MUTANTS: generated=5, invalid=0, valid=5, cap=60, k=1, selected=5, applied=5, killed=5, survived=0
PER-OPERATOR RATES:
| Operator | Generated | Invalid | Applied | Killed | Survived | Kill Rate |
|---|---|---|---|---|---|---|
| cond_negate | 2 | 0 | 2 | 2 | 0 | 100.0% |
| ret_none | 2 | 0 | 2 | 2 | 0 | 100.0% |
| str_const | 1 | 0 | 1 | 1 | 0 | 100.0% |

AUTO MUTANT TABLE (5 / 5 killed):
| ID | Operator | Site | Old | New | Applied | Killed | Killed By | Failing IDs |
|---|---|---|---|---|---|---|---|---|
| auto_001_str_const_types_L1061_C11 | str_const | src/click/types.py:1061:11 | `"regex"` | `"x" + "regex"` | yes | yes | assertion | tests/test_regex_param_type.py::test_regex_param_type_name |
| auto_002_cond_negate_types_L1069_C11 | cond_negate | src/click/types.py:1069:11 | `self.regex.search(value)` | `not (self.regex.search(value))` | yes | yes | assertion | tests/test_regex_param_type.py::test_regex_param_type_success, tests/test_regex_param_type.py::test_regex_param_type_failure, tests/test_regex_param_type.py::test_regex_param_type_custom_message, tests/test_regex_param_type.py::test_regex_param_type_integration, tests/test_regex_param_type.py::test_regex_param_type_integration_fail |
| auto_003_ret_none_types_L1070_C19 | ret_none | src/click/types.py:1070:19 | `value` | `None` | yes | yes | assertion | tests/test_regex_param_type.py::test_regex_param_type_success, tests/test_regex_param_type.py::test_regex_param_type_integration |
| auto_004_cond_negate_types_L1071_C11 | cond_negate | src/click/types.py:1071:11 | `self.message` | `not (self.message)` | yes | yes | assertion | tests/test_regex_param_type.py::test_regex_param_type_failure, tests/test_regex_param_type.py::test_regex_param_type_custom_message, tests/test_regex_param_type.py::test_regex_param_type_integration_fail |
| auto_005_ret_none_types_L1076_C15 | ret_none | src/click/types.py:1076:15 | `f"Regex({self.pattern!r})"` | `None` | yes | yes | assertion | tests/test_regex_param_type.py::test_regex_param_type_repr |

TARGETED MUTANT TABLE (0 / 0 killed):
| ID | Applied | Killed | Killed By | Failing IDs |
|---|---|---|---|---|

## EQUIVALENT MUTANT EXCEPTIONS
- **Used / Cap**: `0 / 0`
- none
