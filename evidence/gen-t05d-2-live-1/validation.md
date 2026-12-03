# Validation Report: gen-t05d-2-live-1

- **Status**: `ACCEPTED`
- **Reasons**: none (equivalent exceptions: 0 / cap 1)
- **Public Names**: `['CommandAlias']`
- **New Symbols**: `['CommandAlias']`
- **Spec SHA-256**: `edb2e80959d631c748007412aae940d8ec7e957e7c5501a919ce44bfce7607f5`
- **Base Commit**: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Harbor Version**: `0.25.0`
- **Docker Version**: `Docker version 29.9.3, build 5457199`
- **Pipeline Commit**: `90bdd311459ca08a3c92e968194a2c4e2dfaa593` (dirty=`True`, python=`3.12.10`)
- **Hashed Files**: patchforge=`23`, templates=`6`, task_tree=`11` (full SHA-256 lists in `validation.json`)
- **Agent Image**: `patchforge-gen-t05d-2-live-1-agent` (`sha256:d18b0f45c158067bc7938c2752430b17c8e90f89ff5938f67602a19416b34642`)
- **Verifier Image**: `patchforge-gen-t05d-2-live-1-tests` (`sha256:23c7c3ef2ec97acf5b9e89537e9e040bf455bd2fb5627f10c36faadd586253d5`)
- **Timestamp (UTC)**: `2026-12-03T14:56:41.049654+00:00`
- **MANUAL INTERVENTIONS**: none

## Stage Timings (seconds)
| Stage | Duration (s) |
|---|---|
| gates_sec | 5.563 |
| baseline_sec | 19.031 |
| package_sec | 24.625 |
| lint_sec | 1.938 |
| harbor_runs_sec.nop-1 | 58.109 |
| harbor_runs_sec.nop-2 | 54.188 |
| harbor_runs_sec.oracle-1 | 58.203 |
| harbor_runs_sec.oracle-2 | 63.359 |
| offline_replays_sec.nop_1 | 18.562 |
| offline_replays_sec.nop_2 | 15.469 |
| offline_replays_sec.oracle_1 | 13.406 |
| offline_replays_sec.oracle_2 | 13.953 |
| mutation_sec.auto_sec | 17.14 |
| mutation_sec.targeted_sec | 0.0 |
| validate_sec | 317.828 |
| total_sec | 342.453 |

## Upstream Gate
- **Skipped**: `False`
- **Upstream HEAD**: `08b803cf32ceb2ae6a772c62d5da42757a897d44` (2026-11-16 09:03:40 -0800)
- **Newest Tag**: `8.5.1`
- **Checked Refs**: `['main', '8.5.1']`
- **Derived Terms**: `['alias']`

## Instruction Audit
- **Passed**: `True`
- **Found**: `['CommandAlias']`
- **Missing**: `[]`

## Harbor Runs
| Run | Agent | Exit | Reward | Duration (s) |
|---|---|---|---|---|
| nop-1 | nop | 0 | 0.0 | 58.109 |
| nop-2 | nop | 0 | 0.0 | 54.188 |
| oracle-1 | oracle | 0 | 1.0 | 58.203 |
| oracle-2 | oracle | 0 | 1.0 | 63.359 |

## Offline Replay (`--network none`)
- `nop #1`: exit=0, reward=0.0, duration=18.562s
- `nop #2`: exit=0, reward=0.0, duration=15.469s
- `oracle #1`: exit=0, reward=1.0, duration=13.406s
- `oracle #2`: exit=0, reward=1.0, duration=13.953s
- Network control behaved: `True`

## Mutation Results
AUTO MUTANTS: generated=12, invalid=0, valid=12, cap=60, k=1, selected=12, applied=12, killed=12, survived=0
PER-OPERATOR RATES:
| Operator | Generated | Invalid | Applied | Killed | Survived | Kill Rate |
|---|---|---|---|---|---|---|
| cmp_flip | 2 | 0 | 2 | 2 | 0 | 100.0% |
| cond_negate | 2 | 0 | 2 | 2 | 0 | 100.0% |
| ret_none | 4 | 0 | 4 | 4 | 0 | 100.0% |
| str_const | 4 | 0 | 4 | 4 | 0 | 100.0% |

AUTO MUTANT TABLE (12 / 12 killed):
| ID | Operator | Site | Old | New | Applied | Killed | Killed By | Failing IDs |
|---|---|---|---|---|---|---|---|---|
| auto_001_cond_negate_core_L1674_C11 | cond_negate | src/click/core.py:1674:11 | `"help" not in attrs` | `not ("help" not in attrs)` | yes | yes | assertion | tests/test_command_group_alias.py::test_command_alias_custom_help_and_params |
| auto_002_str_const_core_L1674_C11 | str_const | src/click/core.py:1674:11 | `"help"` | `"x" + "help"` | yes | yes | assertion | tests/test_command_group_alias.py::test_command_alias_custom_help_and_params |
| auto_003_cmp_flip_core_L1674_C18 | cmp_flip | src/click/core.py:1674:18 | `not in` | `in` | yes | yes | assertion | tests/test_command_group_alias.py::test_command_alias_custom_help_and_params |
| auto_004_str_const_core_L1675_C18 | str_const | src/click/core.py:1675:18 | `"help"` | `"x" + "help"` | yes | yes | assertion | tests/test_command_group_alias.py::test_command_alias_basic, tests/test_command_group_alias.py::test_command_alias_help, tests/test_command_group_alias.py::test_command_alias_repr |
| auto_005_cond_negate_core_L1676_C11 | cond_negate | src/click/core.py:1676:11 | `"short_help" not in attrs` | `not ("short_help" not in attrs)` | yes | yes | assertion | tests/test_command_group_alias.py::test_command_alias_custom_help_and_params |
| auto_006_str_const_core_L1676_C11 | str_const | src/click/core.py:1676:11 | `"short_help"` | `"x" + "short_help"` | yes | yes | assertion | tests/test_command_group_alias.py::test_command_alias_custom_help_and_params |
| auto_007_cmp_flip_core_L1676_C24 | cmp_flip | src/click/core.py:1676:24 | `not in` | `in` | yes | yes | assertion | tests/test_command_group_alias.py::test_command_alias_custom_help_and_params |
| auto_008_str_const_core_L1677_C18 | str_const | src/click/core.py:1677:18 | `"short_help"` | `"x" + "short_help"` | yes | yes | assertion | tests/test_command_group_alias.py::test_command_alias_basic, tests/test_command_group_alias.py::test_command_alias_help, tests/test_command_group_alias.py::test_command_alias_repr |
| auto_009_ret_none_core_L1681_C15 | ret_none | src/click/core.py:1681:15 | `f"<CommandAlias {self.name}>"` | `None` | yes | yes | assertion | tests/test_command_group_alias.py::test_command_alias_repr |
| auto_010_ret_none_core_L1684_C15 | ret_none | src/click/core.py:1684:15 | `self.command.invoke(ctx)` | `None` | yes | yes | assertion | tests/test_command_group_alias.py::test_command_alias_basic, tests/test_command_group_alias.py::test_command_alias_custom_help_and_params |
| auto_011_ret_none_core_L1687_C15 | ret_none | src/click/core.py:1687:15 | `self.command.get_params(ctx)` | `None` | yes | yes | assertion | tests/test_command_group_alias.py::test_command_alias_basic, tests/test_command_group_alias.py::test_command_alias_custom_help_and_params |
| auto_012_ret_none_core_L1690_C15 | ret_none | src/click/core.py:1690:15 | `self.command.make_parser(ctx)` | `None` | yes | yes | assertion | tests/test_command_group_alias.py::test_command_alias_basic, tests/test_command_group_alias.py::test_command_alias_custom_help_and_params |

TARGETED MUTANT TABLE (0 / 0 killed):
| ID | Applied | Killed | Killed By | Failing IDs |
|---|---|---|---|---|

## EQUIVALENT MUTANT EXCEPTIONS
- **Used / Cap**: `0 / 1`
- none
