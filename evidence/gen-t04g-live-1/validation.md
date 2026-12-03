# Validation Report: gen-t04g-live-1

- **Status**: `ACCEPTED`
- **Reasons**: none (equivalent exceptions: 0 / cap 0)
- **Public Names**: `['RegexParamType']`
- **New Symbols**: `['RegexParamType']`
- **Spec SHA-256**: `82a95cbd37cc2095473f68d5b8388375849c65f2a69162cb6c55dc7c8c4f480a`
- **Base Commit**: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Harbor Version**: `0.25.0`
- **Docker Version**: `Docker version 29.9.3, build 5457199`
- **Pipeline Commit**: `90bdd311459ca08a3c92e968194a2c4e2dfaa593` (dirty=`True`, python=`3.12.10`)
- **Hashed Files**: patchforge=`23`, templates=`6`, task_tree=`11` (full SHA-256 lists in `validation.json`)
- **Agent Image**: `patchforge-gen-t04g-live-1-agent` (`sha256:60bee1eb52b777228a71d285c68c50885dcfe3e6ab21bfe3567849c600ae7090`)
- **Verifier Image**: `patchforge-gen-t04g-live-1-tests` (`sha256:aee0f2fb42235b230e776e458d19828a9d4621766c0c0e9398f75cbde34968a2`)
- **Timestamp (UTC)**: `2026-12-03T14:32:30.146254+00:00`
- **MANUAL INTERVENTIONS**: none

## Stage Timings (seconds)
| Stage | Duration (s) |
|---|---|
| gates_sec | 14.469 |
| baseline_sec | 38.36 |
| package_sec | 53.032 |
| lint_sec | 18.282 |
| harbor_runs_sec.nop-1 | 108.421 |
| harbor_runs_sec.nop-2 | 72.657 |
| harbor_runs_sec.oracle-1 | 116.312 |
| harbor_runs_sec.oracle-2 | 81.531 |
| offline_replays_sec.nop_1 | 30.141 |
| offline_replays_sec.nop_2 | 18.969 |
| offline_replays_sec.oracle_1 | 17.187 |
| offline_replays_sec.oracle_2 | 17.516 |
| mutation_sec.auto_sec | 7.453 |
| mutation_sec.targeted_sec | 0.0 |
| validate_sec | 492.766 |
| total_sec | 545.798 |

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
| nop-1 | nop | 0 | 0.0 | 108.421 |
| nop-2 | nop | 0 | 0.0 | 72.657 |
| oracle-1 | oracle | 0 | 1.0 | 116.312 |
| oracle-2 | oracle | 0 | 1.0 | 81.531 |

## Offline Replay (`--network none`)
- `nop #1`: exit=0, reward=0.0, duration=30.141s
- `nop #2`: exit=0, reward=0.0, duration=18.969s
- `oracle #1`: exit=0, reward=1.0, duration=17.187s
- `oracle #2`: exit=0, reward=1.0, duration=17.516s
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
