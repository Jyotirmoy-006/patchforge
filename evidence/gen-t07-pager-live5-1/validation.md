# Validation Report: gen-t07-pager-live5-1

- **Status**: `ACCEPTED`
- **Reasons**: none (equivalent exceptions: 0 / cap 0)
- **Public Names**: `['use_pager']`
- **New Symbols**: `['use_pager']`
- **Spec SHA-256**: `418f6b684c4742248f22508f30c548a1f14da98757e51fb2852ac7efd0a1ea9e`
- **Base Commit**: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Harbor Version**: `0.25.0`
- **Docker Version**: `Docker version 29.9.3, build 5457199`
- **Pipeline Commit**: `acdc86bf2d2db82771a0a815fcf33fba77be8955` (dirty=`True`, python=`3.12.10`)
- **Hashed Files**: patchforge=`23`, templates=`6`, task_tree=`11` (full SHA-256 lists in `validation.json`)
- **Agent Image**: `patchforge-gen-t07-pager-live5-1-agent` (`sha256:36bd59c6b9701840ee2dbe6838d375a9566502a8b1b73db2b9a4260dda93bda3`)
- **Verifier Image**: `patchforge-gen-t07-pager-live5-1-tests` (`sha256:7826cfd1b55128d01024eb8ee0b3c2d540629d9b7b2ef9c813081469c9fefc4a`)
- **Timestamp (UTC)**: `2026-12-01T19:55:20.325931+00:00`
- **MANUAL INTERVENTIONS**: none

## Stage Timings (seconds)
| Stage | Duration (s) |
|---|---|
| gates_sec | 4.234 |
| baseline_sec | 14.828 |
| package_sec | 19.078 |
| lint_sec | 2.219 |
| harbor_runs_sec.nop-1 | 53.062 |
| harbor_runs_sec.nop-2 | 51.282 |
| harbor_runs_sec.oracle-1 | 51.421 |
| harbor_runs_sec.oracle-2 | 51.422 |
| offline_replays_sec.nop_1 | 15.547 |
| offline_replays_sec.nop_2 | 13.031 |
| offline_replays_sec.oracle_1 | 12.781 |
| offline_replays_sec.oracle_2 | 12.797 |
| mutation_sec.auto_sec | 5.109 |
| mutation_sec.targeted_sec | 0.0 |
| validate_sec | 272.234 |
| total_sec | 291.312 |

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
| nop-1 | nop | 0 | 0.0 | 53.062 |
| nop-2 | nop | 0 | 0.0 | 51.282 |
| oracle-1 | oracle | 0 | 1.0 | 51.421 |
| oracle-2 | oracle | 0 | 1.0 | 51.422 |

## Offline Replay (`--network none`)
- `nop #1`: exit=0, reward=0.0, duration=15.547s
- `nop #2`: exit=0, reward=0.0, duration=13.031s
- `oracle #1`: exit=0, reward=1.0, duration=12.781s
- `oracle #2`: exit=0, reward=1.0, duration=12.797s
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
| auto_001_cond_negate_decorators_L608_C11 | cond_negate | src/click/decorators.py:608:11 | `result is not None` | `not (result is not None)` | yes | yes | assertion | tests/test_auto_pager_decorator.py::test_use_pager_decorator_string, tests/test_auto_pager_decorator.py::test_use_pager_decorator_iterator, tests/test_auto_pager_decorator.py::test_use_pager_none_return, tests/test_auto_pager_decorator.py::test_auto_pager_decorator_cli |
| auto_002_cmp_flip_decorators_L608_C18 | cmp_flip | src/click/decorators.py:608:18 | `is not` | `is` | yes | yes | assertion | tests/test_auto_pager_decorator.py::test_use_pager_decorator_string, tests/test_auto_pager_decorator.py::test_use_pager_decorator_iterator, tests/test_auto_pager_decorator.py::test_use_pager_none_return, tests/test_auto_pager_decorator.py::test_auto_pager_decorator_cli |
| auto_003_ret_none_decorators_L610_C15 | ret_none | src/click/decorators.py:610:15 | `result` | `None` | yes | yes | assertion | tests/test_auto_pager_decorator.py::test_use_pager_decorator_string |
| auto_004_ret_none_decorators_L611_C11 | ret_none | src/click/decorators.py:611:11 | `t.cast(FC, wrapper)` | `None` | yes | yes | assertion | tests/test_auto_pager_decorator.py::test_use_pager_decorator_string, tests/test_auto_pager_decorator.py::test_use_pager_decorator_iterator, tests/test_auto_pager_decorator.py::test_use_pager_none_return, tests/test_auto_pager_decorator.py::test_auto_pager_decorator_cli |

TARGETED MUTANT TABLE (0 / 0 killed):
| ID | Applied | Killed | Killed By | Failing IDs |
|---|---|---|---|---|

## EQUIVALENT MUTANT EXCEPTIONS
- **Used / Cap**: `0 / 0`
- none
