# Validation Report: gen-t05d-12-live-1

- **Status**: `ACCEPTED`
- **Reasons**: none (equivalent exceptions: 0 / cap 1)
- **Public Names**: `['MutuallyExclusiveOption']`
- **New Symbols**: `['MutuallyExclusiveOption']`
- **Spec SHA-256**: `d3b9f0edbccf251a91f2646e956eb8c08f615e0cb09fb9d7a074e47580567619`
- **Base Commit**: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Harbor Version**: `0.25.0`
- **Docker Version**: `Docker version 29.9.3, build 5457199`
- **Pipeline Commit**: `90bdd311459ca08a3c92e968194a2c4e2dfaa593` (dirty=`True`, python=`3.12.10`)
- **Hashed Files**: patchforge=`23`, templates=`6`, task_tree=`11` (full SHA-256 lists in `validation.json`)
- **Agent Image**: `patchforge-gen-t05d-12-live-1-agent` (`sha256:8881dae8ac186fb162c489f1dc893f0c766ee2c948e64d779c93862d4ea546b5`)
- **Verifier Image**: `patchforge-gen-t05d-12-live-1-tests` (`sha256:90bfe79a8f40741297db07a5f2f1b07a9b6d1756c7bbe48b06ff377f1f5d6c2f`)
- **Timestamp (UTC)**: `2026-12-03T14:50:56.133587+00:00`
- **MANUAL INTERVENTIONS**: none

## Stage Timings (seconds)
| Stage | Duration (s) |
|---|---|
| gates_sec | 5.062 |
| baseline_sec | 23.469 |
| package_sec | 28.562 |
| lint_sec | 2.219 |
| harbor_runs_sec.nop-1 | 57.313 |
| harbor_runs_sec.nop-2 | 63.953 |
| harbor_runs_sec.oracle-1 | 63.031 |
| harbor_runs_sec.oracle-2 | 62.813 |
| offline_replays_sec.nop_1 | 26.047 |
| offline_replays_sec.nop_2 | 15.219 |
| offline_replays_sec.oracle_1 | 13.438 |
| offline_replays_sec.oracle_2 | 14.468 |
| mutation_sec.auto_sec | 14.563 |
| mutation_sec.targeted_sec | 0.0 |
| validate_sec | 337.032 |
| total_sec | 365.594 |

## Upstream Gate
- **Skipped**: `False`
- **Upstream HEAD**: `08b803cf32ceb2ae6a772c62d5da42757a897d44` (2026-11-16 09:03:40 -0800)
- **Newest Tag**: `8.5.1`
- **Checked Refs**: `['main', '8.5.1']`
- **Derived Terms**: `['exclusive', 'mutually']`

## Instruction Audit
- **Passed**: `True`
- **Found**: `['MutuallyExclusiveOption']`
- **Missing**: `[]`

## Harbor Runs
| Run | Agent | Exit | Reward | Duration (s) |
|---|---|---|---|---|
| nop-1 | nop | 0 | 0.0 | 57.313 |
| nop-2 | nop | 0 | 0.0 | 63.953 |
| oracle-1 | oracle | 0 | 1.0 | 63.031 |
| oracle-2 | oracle | 0 | 1.0 | 62.813 |

## Offline Replay (`--network none`)
- `nop #1`: exit=0, reward=0.0, duration=26.047s
- `nop #2`: exit=0, reward=0.0, duration=15.219s
- `oracle #1`: exit=0, reward=1.0, duration=13.438s
- `oracle #2`: exit=0, reward=1.0, duration=14.468s
- Network control behaved: `True`

## Mutation Results
AUTO MUTANTS: generated=11, invalid=0, valid=11, cap=60, k=1, selected=11, applied=11, killed=11, survived=0
PER-OPERATOR RATES:
| Operator | Generated | Invalid | Applied | Killed | Survived | Kill Rate |
|---|---|---|---|---|---|---|
| and_or | 2 | 0 | 2 | 2 | 0 | 100.0% |
| cmp_flip | 4 | 0 | 4 | 4 | 0 | 100.0% |
| cond_negate | 2 | 0 | 2 | 2 | 0 | 100.0% |
| raise_remove | 1 | 0 | 1 | 1 | 0 | 100.0% |
| ret_none | 1 | 0 | 1 | 1 | 0 | 100.0% |
| str_const | 1 | 0 | 1 | 1 | 0 | 100.0% |

AUTO MUTANT TABLE (11 / 11 killed):
| ID | Operator | Site | Old | New | Applied | Killed | Killed By | Failing IDs |
|---|---|---|---|---|---|---|---|---|
| auto_001_str_const_core_L3700_C49 | str_const | src/click/core.py:3700:49 | `'mutually_exclusive'` | `"x" + 'mutually_exclusive'` | yes | yes | assertion | tests/test_exclusive_option_group.py::test_mutually_exclusive_option_success, tests/test_exclusive_option_group.py::test_mutually_exclusive_option_failure, tests/test_exclusive_option_group.py::test_mutually_exclusive_option_repr, tests/test_exclusive_option_group.py::test_mutually_exclusive_option_no_conflict_if_none |
| auto_002_cond_negate_core_L3704_C11 | cond_negate | src/click/core.py:3704:11 | `self.name in opts and opts[self.name] is not None` | `not (self.name in opts and opts[self.name] is not None)` | yes | yes | assertion | tests/test_exclusive_option_group.py::test_mutually_exclusive_option_success, tests/test_exclusive_option_group.py::test_mutually_exclusive_option_failure |
| auto_003_cmp_flip_core_L3704_C21 | cmp_flip | src/click/core.py:3704:21 | `in` | `not in` | yes | yes | assertion | tests/test_exclusive_option_group.py::test_mutually_exclusive_option_success, tests/test_exclusive_option_group.py::test_mutually_exclusive_option_failure, tests/test_exclusive_option_group.py::test_mutually_exclusive_option_no_conflict_if_none |
| auto_004_and_or_core_L3704_C29 | and_or | src/click/core.py:3704:29 | `and` | `or` | yes | yes | assertion | tests/test_exclusive_option_group.py::test_mutually_exclusive_option_success, tests/test_exclusive_option_group.py::test_mutually_exclusive_option_no_conflict_if_none |
| auto_005_cmp_flip_core_L3704_C49 | cmp_flip | src/click/core.py:3704:49 | `is not` | `is` | yes | yes | assertion | tests/test_exclusive_option_group.py::test_mutually_exclusive_option_failure |
| auto_006_cond_negate_core_L3706_C19 | cond_negate | src/click/core.py:3706:19 | `name in opts and opts[name] is not None` | `not (name in opts and opts[name] is not None)` | yes | yes | assertion | tests/test_exclusive_option_group.py::test_mutually_exclusive_option_success, tests/test_exclusive_option_group.py::test_mutually_exclusive_option_failure |
| auto_007_cmp_flip_core_L3706_C24 | cmp_flip | src/click/core.py:3706:24 | `in` | `not in` | yes | yes | assertion | tests/test_exclusive_option_group.py::test_mutually_exclusive_option_success, tests/test_exclusive_option_group.py::test_mutually_exclusive_option_failure |
| auto_008_and_or_core_L3706_C32 | and_or | src/click/core.py:3706:32 | `and` | `or` | yes | yes | assertion | tests/test_exclusive_option_group.py::test_mutually_exclusive_option_success |
| auto_009_cmp_flip_core_L3706_C47 | cmp_flip | src/click/core.py:3706:47 | `is not` | `is` | yes | yes | assertion | tests/test_exclusive_option_group.py::test_mutually_exclusive_option_failure |
| auto_010_raise_remove_core_L3707_C20 | raise_remove | src/click/core.py:3707:20 | `raise UsageError(f"Illegal usage: {self.name} is mutually exclusive with {name}.")` | `pass` | yes | yes | assertion | tests/test_exclusive_option_group.py::test_mutually_exclusive_option_failure |
| auto_011_ret_none_core_L3708_C15 | ret_none | src/click/core.py:3708:15 | `super().handle_parse_result(ctx, opts, args)` | `None` | yes | yes | assertion | tests/test_exclusive_option_group.py::test_mutually_exclusive_option_success, tests/test_exclusive_option_group.py::test_mutually_exclusive_option_no_conflict_if_none |

TARGETED MUTANT TABLE (0 / 0 killed):
| ID | Applied | Killed | Killed By | Failing IDs |
|---|---|---|---|---|

## EQUIVALENT MUTANT EXCEPTIONS
- **Used / Cap**: `0 / 1`
- none
