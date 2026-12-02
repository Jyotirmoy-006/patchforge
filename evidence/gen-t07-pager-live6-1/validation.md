# Validation Report: gen-t07-pager-live6-1

- **Status**: `ACCEPTED`
- **Reasons**: none (equivalent exceptions: 0 / cap 0)
- **Public Names**: `['use_pager']`
- **New Symbols**: `['use_pager']`
- **Spec SHA-256**: `869bd906341b0c437fa7a652f867f838d28b440fd0daf16f70db8662ba97da9a`
- **Base Commit**: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Harbor Version**: `0.25.0`
- **Docker Version**: `Docker version 29.9.3, build 5457199`
- **Pipeline Commit**: `111b081a477515e6827470f3a830abbd929ba289` (dirty=`True`, python=`3.12.10`)
- **Hashed Files**: patchforge=`23`, templates=`6`, task_tree=`11` (full SHA-256 lists in `validation.json`)
- **Agent Image**: `patchforge-gen-t07-pager-live6-1-agent` (`sha256:e4389b5597436afc495fbad8c3577936c31ae1657383dbf88f5f05a64697822f`)
- **Verifier Image**: `patchforge-gen-t07-pager-live6-1-tests` (`sha256:cb54c97bc0cf2a02e2a18024c994c3ec63d822178960ded234a5f03b1b789adf`)
- **Timestamp (UTC)**: `2026-12-02T15:54:36.542312+00:00`
- **MANUAL INTERVENTIONS**: none

## Stage Timings (seconds)
| Stage | Duration (s) |
|---|---|
| gates_sec | 221.781 |
| baseline_sec | 18.313 |
| package_sec | 240.125 |
| lint_sec | 3.531 |
| harbor_runs_sec.nop-1 | 62.563 |
| harbor_runs_sec.nop-2 | 56.656 |
| harbor_runs_sec.oracle-1 | 57.578 |
| harbor_runs_sec.oracle-2 | 59.875 |
| offline_replays_sec.nop_1 | 18.0 |
| offline_replays_sec.nop_2 | 15.735 |
| offline_replays_sec.oracle_1 | 16.484 |
| offline_replays_sec.oracle_2 | 15.828 |
| mutation_sec.auto_sec | 5.75 |
| mutation_sec.targeted_sec | 0.0 |
| validate_sec | 316.094 |
| total_sec | 556.219 |

## Upstream Gate
- **Skipped**: `False`
- **Upstream HEAD**: `08b803cf32ceb2ae6a772c62d5da42757a897d44` (2026-11-16 09:03:40 -0800)
- **Newest Tag**: `8.5.1`
- **Checked Refs**: `['main', '8.5.1']`
- **Derived Terms**: `['pager']`

## Instruction Audit
- **Passed**: `True`
- **Found**: `['use_pager']`
- **Missing**: `[]`

## Harbor Runs
| Run | Agent | Exit | Reward | Duration (s) |
|---|---|---|---|---|
| nop-1 | nop | 0 | 0.0 | 62.563 |
| nop-2 | nop | 0 | 0.0 | 56.656 |
| oracle-1 | oracle | 0 | 1.0 | 57.578 |
| oracle-2 | oracle | 0 | 1.0 | 59.875 |

## Offline Replay (`--network none`)
- `nop #1`: exit=0, reward=0.0, duration=18.0s
- `nop #2`: exit=0, reward=0.0, duration=15.735s
- `oracle #1`: exit=0, reward=1.0, duration=16.484s
- `oracle #2`: exit=0, reward=1.0, duration=15.828s
- Network control behaved: `True`

## Mutation Results
AUTO MUTANTS: generated=4, invalid=0, valid=4, cap=60, k=1, selected=4, applied=4, killed=4, survived=0
PER-OPERATOR RATES:
| Operator | Generated | Invalid | Applied | Killed | Survived | Kill Rate |
|---|---|---|---|---|---|---|
| cmp_flip | 1 | 0 | 1 | 1 | 0 | 100.0% |
| cond_negate | 1 | 0 | 1 | 1 | 0 | 100.0% |
| ret_none | 2 | 0 | 2 | 2 | 0 | 100.0% |

AUTO MUTANT TABLE (4 / 4 killed):
| ID | Operator | Site | Old | New | Applied | Killed | Killed By | Failing IDs |
|---|---|---|---|---|---|---|---|---|
| auto_001_cond_negate_decorators_L608_C11 | cond_negate | src/click/decorators.py:608:11 | `result is not None` | `not (result is not None)` | yes | yes | assertion | tests/test_auto_pager_decorator.py::test_use_pager_decorator_string, tests/test_auto_pager_decorator.py::test_use_pager_decorator_iterator, tests/test_auto_pager_decorator.py::test_use_pager_none_return, tests/test_auto_pager_decorator.py::test_auto_pager_decorator_cli, tests/test_auto_pager_decorator.py::test_auto_pager_decorator_iterator_cli |
| auto_002_cmp_flip_decorators_L608_C18 | cmp_flip | src/click/decorators.py:608:18 | `is not` | `is` | yes | yes | assertion | tests/test_auto_pager_decorator.py::test_use_pager_decorator_string, tests/test_auto_pager_decorator.py::test_use_pager_decorator_iterator, tests/test_auto_pager_decorator.py::test_use_pager_none_return, tests/test_auto_pager_decorator.py::test_auto_pager_decorator_cli, tests/test_auto_pager_decorator.py::test_auto_pager_decorator_iterator_cli |
| auto_003_ret_none_decorators_L610_C15 | ret_none | src/click/decorators.py:610:15 | `result` | `None` | yes | yes | assertion | tests/test_auto_pager_decorator.py::test_use_pager_decorator_string |
| auto_004_ret_none_decorators_L611_C11 | ret_none | src/click/decorators.py:611:11 | `t.cast(FC, wrapper)` | `None` | yes | yes | assertion | tests/test_auto_pager_decorator.py::test_use_pager_decorator_string, tests/test_auto_pager_decorator.py::test_use_pager_decorator_iterator, tests/test_auto_pager_decorator.py::test_use_pager_none_return, tests/test_auto_pager_decorator.py::test_auto_pager_decorator_cli, tests/test_auto_pager_decorator.py::test_auto_pager_decorator_iterator_cli |

TARGETED MUTANT TABLE (0 / 0 killed):
| ID | Applied | Killed | Killed By | Failing IDs |
|---|---|---|---|---|

## EQUIVALENT MUTANT EXCEPTIONS
- **Used / Cap**: `0 / 0`
- none
