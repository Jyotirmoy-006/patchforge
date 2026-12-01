"""Offline unit tests for patchforge.author, B6 excuse rule, and rescore ordering."""

from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from patchforge.author import (
    CATEGORIES,
    TEST_ONLY_REPAIR_SCHEMA,
    apply_edits_to_texts,
    build_repair_feedback,
    build_repo_map,
    build_test_repair_prompt,
    extract_symbol_source,
    generate_patch_from_git_repo,
    parse_pytest_assertion_failures,
    run_author,
    select_proposals,
)
from patchforge.llm.check import order_benchmark_models
from patchforge.llm.replay import ReplayProvider
from patchforge.llm.transcript import TranscriptRecorder
from patchforge.report import evaluate_status, is_allowed_mutant_excuse
from patchforge.spec import MutantSpec, RepoSpec, TaskSpec


def _init_temp_repo(root: Path) -> tuple[Path, str]:
    root.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init"], cwd=root, capture_output=True, check=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=root, capture_output=True, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=root, capture_output=True, check=True)
    (root / "src" / "click").mkdir(parents=True)
    (root / "tests").mkdir(parents=True)
    (root / "src" / "click" / "types.py").write_text(
        "class ExistingType:\n    name = 'existing'\n\ndef helper():\n    return 1\n",
        encoding="utf-8",
    )
    (root / "tests" / "test_basic.py").write_text("def test_ok():\n    pass\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=root, capture_output=True, check=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=root, capture_output=True, check=True)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    return root, head


class TestAuthor(unittest.TestCase):
    def test_build_repo_map_and_cache(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo, head = _init_temp_repo(Path(td) / "repo")
            cache = Path(td) / "cache"
            rmap = build_repo_map(repo, head, cache)
            self.assertEqual(rmap["categories"], CATEGORIES)
            self.assertEqual(rmap["test_files"], ["tests/test_basic.py"])
            self.assertEqual(rmap["modules"][0]["public_names"], ["ExistingType", "helper"])
            self.assertTrue((cache / f"repomap-{head[:12]}.json").is_file())

    def test_extract_symbol_source(self) -> None:
        src = "def a():\n    return 1\n\nclass B:\n    x = 2\n"
        self.assertIn("class B:", extract_symbol_source(src, "B"))
        self.assertEqual(extract_symbol_source(src, "Missing"), "")

    def test_anchor_zero_matches_rejects(self) -> None:
        with self.assertRaises(ValueError):
            apply_edits_to_texts(
                {"src/a.py": "x = 1\n"},
                [{"file": "src/a.py", "anchor": "missing", "position": "after", "new_text": "y = 2"}],
            )

    def test_anchor_two_matches_rejects(self) -> None:
        with self.assertRaises(ValueError):
            apply_edits_to_texts(
                {"src/a.py": "dup\ndup\n"},
                [{"file": "src/a.py", "anchor": "dup", "position": "after", "new_text": "y = 2"}],
            )

    def test_apply_edits_and_generate_git_diff(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo, _ = _init_temp_repo(Path(td))
            orig = (repo / "src" / "click" / "types.py").read_text(encoding="utf-8")
            updated = apply_edits_to_texts(
                {"src/click/types.py": orig},
                [{"file": "src/click/types.py", "anchor": "def helper():", "position": "before", "new_text": "NEW_CONST = 42"}],
            )
            diff = generate_patch_from_git_repo(repo, updated)
            self.assertIn("+NEW_CONST = 42", diff)
            self.assertIn("diff --git a/src/click/types.py b/src/click/types.py", diff)

    def test_build_repair_feedback(self) -> None:
        long_out = "\n".join(f"line {i}" for i in range(60))
        fb = build_repair_feedback(
            "validate",
            "surviving mutants",
            long_out,
            [{"id": "a1", "operator": "num_inc", "file": "src/x.py", "line": 10, "col": 4, "old_text": "1", "new_text": "2"}],
        )
        self.assertIn("failed stage: validate", fb)
        self.assertIn("line 59", fb)
        self.assertNotIn("line 0\n", fb)
        self.assertIn("num_inc", fb)

    def test_select_proposals_drops_existing_and_picks_diverse(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo, head = _init_temp_repo(Path(td) / "repo")
            cache = Path(td) / "cache"
            props = [
                {"slug": "p0", "title": "t0", "category": "new parameter type", "target_file": "src/click/types.py", "public_names": ["ExistingType"], "new_symbols": ["ExistingType"]},
                {"slug": "p1", "title": "t1", "category": "new parameter type", "target_file": "src/click/types.py", "public_names": ["NewA"], "new_symbols": ["NewA"]},
                {"slug": "p2", "title": "t2", "category": "new parameter type", "target_file": "src/click/types.py", "public_names": ["NewB"], "new_symbols": ["NewB"]},
                {"slug": "p3", "title": "t3", "category": "testing utility", "target_file": "src/click/testing.py", "public_names": ["NewC"], "new_symbols": ["NewC"]},
            ]
            chosen = select_proposals(props, 2, repo, head, cache, lambda c: None, skip_upstream=True)
            self.assertEqual([c["slug"] for c in chosen], ["p1", "p3"])

    def test_excuse_rule_allowed_for_self_fail_and_raise_only(self) -> None:
        src = (
            "def f(self, x):\n"
            "    if x:\n"
            "        self.fail('bad input')\n"
            "    raise ValueError('bad val')\n"
            "def g():\n"
            "    return 'DURATION'\n"
        )
        m_fail = {"id": "a1", "operator": "str_const", "file": "src/x.py", "line": 3, "col": 18, "applied": True, "killed": False}
        m_raise = {"id": "a2", "operator": "str_const", "file": "src/x.py", "line": 4, "col": 21, "applied": True, "killed": False}
        m_ret = {"id": "a3", "operator": "str_const", "file": "src/x.py", "line": 6, "col": 11, "applied": True, "killed": False}
        m_num = {"id": "a4", "operator": "num_inc", "file": "src/x.py", "line": 3, "col": 18, "applied": True, "killed": False}
        sources = {"src/x.py": src}
        self.assertTrue(is_allowed_mutant_excuse(m_fail, sources))
        self.assertTrue(is_allowed_mutant_excuse(m_raise, sources))
        self.assertFalse(is_allowed_mutant_excuse(m_ret, sources))
        self.assertFalse(is_allowed_mutant_excuse(m_num, sources))

    def test_evaluate_status_rejects_disallowed_excuse(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            (p / "i.md").write_text("DURATION", encoding="utf-8")
            (p / "s.patch").write_text("diff --git a/src/x.py b/src/x.py\n", encoding="utf-8")
            (p / "t.py").write_text("DURATION", encoding="utf-8")
            spec = TaskSpec(
                "d", "p/d", "D", "feature", ["c"],
                RepoSpec("u", "a" * 40, "8.5.1", "BSD", "L"), "d", "9.2.0",
                p / "i.md", p / "s.patch", [p / "t.py"], ["DURATION"], ["DURATION"],
                [MutantSpec("m1", "src/x.py", "a", "b")],
                {"a3": "Justification longer than thirty characters for test."},
                p / "spec.json", "0" * 64,
            )
            muts = {
                "auto": [{"id": "a3", "operator": "str_const", "file": "src/x.py", "line": 2, "col": 11, "applied": True, "killed": False}]
                + [{"id": f"ok{i}", "operator": "num_inc", "applied": True, "killed": True} for i in range(9)],
                "targeted": [],
                "auto_counts": {"valid": 10},
            }
            st, reasons, *_ = evaluate_status(
                spec=spec, lint_exit=0,
                harbor_runs=[{"run": "nop-1", "agent": "nop", "exit_code": 0, "reward": 0.0}, {"run": "oracle-1", "agent": "oracle", "exit_code": 0, "reward": 1.0}],
                replay_nop_1={"exit_code": 0, "reward": 0.0}, replay_nop_2={"exit_code": 0, "reward": 0.0},
                replay_oracle_1={"exit_code": 0, "reward": 1.0}, replay_oracle_2={"exit_code": 0, "reward": 1.0},
                network_control={"behaved": True}, mutants=muts,
                post_patch_sources={"src/x.py": "def g():\n    return 'DURATION'\n"},
            )
            self.assertEqual(st, "REJECTED")
            self.assertTrue(any("disallowed equivalent excuses" in r for r in reasons))

    def test_replay_canned_transcript_for_author(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            rec = TranscriptRecorder(Path(td))
            canned = json.dumps({"proposals": [{"slug": "s1"}]})
            rec.record(
                purpose="author-propose", prompt="propose prompt", generation_config={},
                model_chain=["m1"], attempts=[], text=canned, model="m1",
                model_version="m1-v", usage={}, finish_reason="STOP",
            )
            rep = ReplayProvider(Path(td))
            res = rep.generate("author-propose", "propose prompt")
            self.assertEqual(json.loads(res.text)["proposals"][0]["slug"], "s1")

    def test_order_benchmark_models_tiebreaks_by_tokens_then_latency(self) -> None:
        results = [
            {"model": "m_more_tok", "status": 200, "checks_passed": 17, "usage": {"totalTokenCount": 3000}, "latency_sec": 1.0},
            {"model": "m_fewer_tok_slower", "status": 200, "checks_passed": 17, "usage": {"totalTokenCount": 500}, "latency_sec": 2.0},
            {"model": "m_fewer_tok_faster", "status": 200, "checks_passed": 17, "usage": {"totalTokenCount": 500}, "latency_sec": 1.0},
        ]
        ordered, _ = order_benchmark_models(results)
        self.assertEqual(ordered, ["m_fewer_tok_faster", "m_fewer_tok_slower", "m_more_tok"])

    def test_require_clean_exits_2_when_dirty(self) -> None:
        from unittest.mock import patch
        from patchforge.__main__ import main

        fake_dirty = subprocess.CompletedProcess(["git"], 0, stdout=" M dirty.py\n", stderr="")
        with patch("patchforge.__main__.subprocess.run", return_value=fake_dirty):
            rc = main(["author", "--n", "1", "--repo", "c:/projects/click", "--run-id", "t", "--require-clean"])
        self.assertEqual(rc, 2)

    def test_repair_feedback_includes_pytest_previous_attempt_and_anchors(self) -> None:
        from patchforge.author import IMPLEMENT_SCHEMA
        self.assertEqual(IMPLEMENT_SCHEMA["properties"]["edits"]["items"]["properties"]["position"]["enum"], ["before", "after"])
        pytest_tail = "\n".join(f"E   assert {i} == 0" for i in range(50))
        fb = build_repair_feedback(
            "oracle_feature_test_failed",
            "Feature test failed",
            test_output=pytest_tail,
            previous_attempt={"instruction_md": "old inst", "edits": [{"file": "src/click/types.py"}], "test_file_text": "def test_a(): pass"},
            available_anchors="L1: class ParamType:",
        )
        self.assertIn("E   assert 49 == 0", fb)
        self.assertNotIn("E   assert 0 == 0", fb)
        self.assertIn("old inst", fb)
        self.assertIn("L1: class ParamType:", fb)

    def test_author_max_requests_over_60_exits_2(self) -> None:
        from patchforge.__main__ import main
        rc = main(["author", "--n", "1", "--repo", "c:/projects/click", "--run-id", "t", "--max-requests", "61"])
        self.assertEqual(rc, 2)

    def test_resume_live_run_preserves_ledger_cap(self) -> None:
        from patchforge.llm import load_provider
        from patchforge.llm.ledger import UsageLedger
        from patchforge.llm.types import BudgetExceeded

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".env").write_text("PATCHFORGE_LLM_API_KEY=FAKE_KEY\n", encoding="utf-8")
            ledger_path = root / "transcripts" / "res-1" / "ledger.json"
            l1 = UsageLedger("res-1", ledger_path, max_requests=3)
            l1.record_attempt("m1", success=False)
            l1.record_attempt("m1", success=False)
            l1.record_attempt("m2", success=True)

            prov, l2 = load_provider("live", "res-1", max_requests=3, root_dir=root)
            self.assertEqual(l2.total_requests, 3)
            with self.assertRaises(BudgetExceeded):
                prov.generate("p", "hello")

    def test_t04d_parse_and_prompt_t04c_fixture(self) -> None:
        log_path = Path(__file__).resolve().parent.parent / "evidence" / "gen-t04c-live-1" / "repair.log"
        if not log_path.is_file():
            self.skipTest("optional historical local evidence not in release clone")
        raw = log_path.read_text(encoding="utf-8")
        r1_block = raw.split("=== round 2:")[0].split("=== round 1: oracle_feature_test_failed ===\n", 1)[1].strip()
        parsed = parse_pytest_assertion_failures(r1_block)
        self.assertTrue(parsed["is_assertion"])
        self.assertEqual(
            parsed["failing_ids"],
            [
                "tests/test_regex_parameter_type.py::test_regex_param_type_argument_and_metadata",
                "tests/test_regex_parameter_type.py::test_regex_param_type_invalid_default_error",
            ],
        )
        self.assertTrue(any("E       assert" in line for line in parsed["mismatch_lines"]))

        prompt = build_test_repair_prompt(
            prop={"slug": "regex-param", "title": "RegexParamType", "public_names": ["RegexParamType"], "behavior": "Validate strings against regex."},
            instruction_md="Add RegexParamType to click.",
            test_file_text="def test_x():\n    assert False\n",
            reason=r1_block,
            parsed=parsed,
            recurring_ids=parsed["failing_ids"],
            available_anchors="src/click/types.py: class ExistingType:",
        )
        for tid in parsed["failing_ids"]:
            self.assertIn(tid, prompt)
        self.assertIn("E       assert", prompt)
        self.assertIn("RECURRENCE WARNING", prompt)
        self.assertIn("repr()", prompt)

    def test_t04d_test_only_repair_preserves_instruction_and_patch(self) -> None:
        from patchforge.llm.types import LLMResult

        log_path = Path(__file__).resolve().parent.parent / "evidence" / "gen-t04c-live-1" / "repair.log"
        if not log_path.is_file():
            self.skipTest("optional historical local evidence not in release clone")
        r1_block = log_path.read_text(encoding="utf-8").split("=== round 2:")[0].split("=== round 1: oracle_feature_test_failed ===\n", 1)[1].strip()

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo, _ = _init_temp_repo(root / "repo")
            (repo / "src" / "click" / "__init__.py").write_text("from .types import ExistingType as ExistingType\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repo, capture_output=True, check=True)
            subprocess.run(["git", "commit", "-m", "add init"], cwd=repo, capture_output=True, check=True)

            prompts_seen: list[tuple[str, str, dict | None]] = []

            class _MockProv:
                def generate(self, purpose, prompt, json_schema=None, temperature=0.2, max_output_tokens=None):
                    prompts_seen.append((purpose, prompt, json_schema))
                    if purpose == "author-propose":
                        payload = {
                            "proposals": [
                                {
                                    "slug": "regex-param",
                                    "title": "RegexParamType",
                                    "category": "types",
                                    "target_file": "src/click/types.py",
                                    "model_after": "ExistingType",
                                    "public_names": ["RegexParamType"],
                                    "new_symbols": ["RegexParamType"],
                                    "behavior": "Validate strings against a regex pattern.",
                                }
                            ]
                        }
                    elif purpose.endswith("-r1"):
                        payload = {
                            "instruction_md": "Implement RegexParamType in click.",
                            "edits": [
                                {
                                    "file": "src/click/types.py",
                                    "position": "after",
                                    "anchor": "    return 1",
                                    "new_text": "class RegexParamType:\n    pass\n",
                                },
                                {
                                    "file": "src/click/__init__.py",
                                    "position": "after",
                                    "anchor": "from .types import ExistingType as ExistingType",
                                    "new_text": "from .types import RegexParamType as RegexParamType\n",
                                },
                            ],
                            "test_file_text": "def test_regex_param_type():\n    assert False\n",
                            "equivalent_mutants": [],
                        }
                    else:
                        payload = {
                            "mode": "test_only",
                            "contract_explanation": "Implementation matches contract; test escaped repr wrong.",
                            "test_file_text": "def test_regex_param_type():\n    assert True\n",
                            "instruction_md": "SHOULD NOT OVERWRITE",
                            "edits": [],
                            "equivalent_mutants": [],
                        }
                    return LLMResult(
                        text=json.dumps(payload),
                        model="mock-model",
                        model_version="mock-v1",
                        usage={},
                        latency_sec=0.01,
                        finish_reason="STOP",
                    )

            class _MockLedger:
                def save(self):
                    return None

                def summary(self):
                    return {"total_requests": 3}

            pkg_calls = 0
            val_calls = 0
            r1_hashes: dict[str, str] = {}

            def _fake_package(spec_obj, repo_dir: Path, root_dir: Path | None = None, skip_upstream: bool = False):
                from patchforge.gate import GateError

                nonlocal pkg_calls
                pkg_calls += 1
                spec_dir = root / "specs" / spec_obj.id
                if pkg_calls == 1:
                    r1_hashes["inst"] = hashlib.sha256((spec_dir / "instruction.md").read_bytes()).hexdigest()
                    r1_hashes["patch"] = hashlib.sha256((spec_dir / "solution.patch").read_bytes()).hexdigest()
                    raise GateError("oracle_feature_test_failed", r1_block)
                return root / "tasks" / spec_obj.id, "mock-img", "mock-id"

            def _fake_validate(spec_obj, root_dir: Path | None = None, agent_image: str | None = None, agent_image_id: str | None = None):
                nonlocal val_calls
                val_calls += 1
                return "ACCEPTED", []

            with (
                patch("patchforge.author.load_provider", return_value=(_MockProv(), _MockLedger())),
                patch("patchforge.__main__.run_package", side_effect=_fake_package),
                patch("patchforge.__main__.run_validate", side_effect=_fake_validate),
            ):
                rc = run_author(n=1, repo_dir=repo, run_id="t04d-test", root_dir=root, skip_upstream=True)

            self.assertEqual(rc, 0)
            self.assertEqual(pkg_calls, 2)
            self.assertEqual(val_calls, 1)

            r2_purpose, r2_prompt, r2_schema = prompts_seen[-1]
            self.assertEqual(r2_purpose, "author-impl-1-r2")
            self.assertEqual(r2_schema, TEST_ONLY_REPAIR_SCHEMA)
            self.assertIn("tests/test_regex_parameter_type.py::test_regex_param_type_argument_and_metadata", r2_prompt)
            self.assertIn("E       assert", r2_prompt)

            spec_dir = root / "specs" / "gen-t04d-test-1"
            self.assertEqual(hashlib.sha256((spec_dir / "instruction.md").read_bytes()).hexdigest(), r1_hashes["inst"])
            self.assertEqual(hashlib.sha256((spec_dir / "solution.patch").read_bytes()).hexdigest(), r1_hashes["patch"])
            self.assertIn("assert True", (spec_dir / "test_regex_param.py").read_text(encoding="utf-8"))

    def test_t04e_derive_fail_to_pass_distinguishes_collection_error_from_function_local_import(self) -> None:
        from patchforge.baseline import derive_fail_to_pass
        from patchforge.gate import GateError
        from patchforge.spec import load_spec

        t04d_collection_err = (
            "==================================== ERRORS ====================================\n"
            "_______________ ERROR collecting tests/test_regex_param_type.py ________________\n"
            "ImportError while importing test module '/work/tests/test_regex_param_type.py'.\n"
            "tests/test_regex_param_type.py:3: in <module>\n"
            "    from click.types import Regex\n"
            "E   ImportError: cannot import name 'Regex' from 'click.types' (/work/src/click/types.py)\n"
            "=========================== short test summary info ============================\n"
            "ERROR tests/test_regex_param_type.py\n"
            "!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!\n"
            "1 error in 0.10s\n"
        )

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            sdir = root / "specs" / "t04e-f2p"
            sdir.mkdir(parents=True)
            (sdir / "instruction.md").write_text("Add Regex.\n", encoding="utf-8")
            (sdir / "solution.patch").write_text("--- a/src/click/types.py\n+++ b/src/click/types.py\n", encoding="utf-8")
            (sdir / "test_regex_param_type.py").write_text(
                "from click.types import Regex\ndef test_regex_match():\n    assert Regex(r'a')\n",
                encoding="utf-8",
            )
            (sdir / "spec.json").write_text(
                json.dumps(
                    {
                        "id": "t04e-f2p",
                        "name": "patchforge/t04e-f2p",
                        "title": "Regex",
                        "category": "feature",
                        "keywords": ["click"],
                        "repo": {
                            "url": "https://github.com/pallets/click",
                            "base_commit": "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
                            "tag": "8.5.1",
                            "license": "BSD-3-Clause",
                            "license_file": "LICENSE.txt",
                        },
                        "image": {"python_digest": "sha256:" + "0" * 64},
                        "versions": {"pytest": "9.2.0"},
                        "instruction": "instruction.md",
                        "solution_patch": "solution.patch",
                        "tests": ["test_regex_param_type.py"],
                        "public_names": ["Regex"],
                        "new_symbols": ["Regex"],
                        "mutants": [],
                        "equivalent_mutants": {},
                    }
                ),
                encoding="utf-8",
            )
            spec = load_spec(sdir / "spec.json")
            tdir = root / "tasks" / "t04e-f2p"

            with patch(
                "patchforge.baseline._run_feature_tests_in_container",
                side_effect=[(2, set(), set(), {"tests/test_regex_param_type.py"}, t04d_collection_err)],
            ):
                with self.assertRaises(GateError) as cm:
                    derive_fail_to_pass(spec, "img", tdir, lambda c: None)
            self.assertEqual(cm.exception.gate_name, "baseline_collection_failed")
            self.assertIn("rc=2", cm.exception.reason)
            self.assertIn("ImportError: cannot import name 'Regex'", cm.exception.reason)
            self.assertFalse((tdir / "tests" / "fail_to_pass.json").exists())

            f2p_ids = {
                "tests/test_regex_param_type.py::test_regex_match",
                "tests/test_regex_param_type.py::test_regex_repr",
            }
            with patch(
                "patchforge.baseline._run_feature_tests_in_container",
                side_effect=[
                    (1, set(), f2p_ids, set(), "FAILED tests/test_regex_param_type.py::test_regex_match\n"),
                    (0, f2p_ids, set(), set(), "2 passed\n"),
                ],
            ):
                got = derive_fail_to_pass(spec, "img", tdir, lambda c: None)
            self.assertEqual(got, sorted(f2p_ids))
            self.assertEqual(json.loads((tdir / "tests" / "fail_to_pass.json").read_text(encoding="utf-8")), sorted(f2p_ids))

            with patch(
                "patchforge.baseline._run_feature_tests_in_container",
                side_effect=[
                    (1, set(), {"tests/test_regex_param_type.py::test_a"}, set(), "FAILED\n"),
                    (0, {"tests/test_regex_param_type.py::test_b"}, set(), set(), "1 passed\n"),
                ],
            ):
                with self.assertRaises(GateError) as cm2:
                    derive_fail_to_pass(spec, "img", tdir, lambda c: None)
            self.assertEqual(cm2.exception.gate_name, "empty_fail_to_pass")

    def test_t04e_collection_failure_routes_through_focused_test_only_repair(self) -> None:
        from patchforge.gate import GateError
        from patchforge.llm.types import LLMResult

        collection_reason = (
            "Feature test collection failed at base commit (rc=2).\n"
            "tests/test_regex_param_type.py:3: in <module>\n"
            "    from click.types import Regex\n"
            "E   ImportError: cannot import name 'Regex' from 'click.types' (/work/src/click/types.py)\n"
        )

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo, _ = _init_temp_repo(root / "repo")
            (repo / "src" / "click" / "__init__.py").write_text("from .types import ExistingType as ExistingType\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repo, capture_output=True, check=True)
            subprocess.run(["git", "commit", "-m", "add init"], cwd=repo, capture_output=True, check=True)

            prompts_seen: list[tuple[str, str, dict | None]] = []

            class _MockProv:
                def generate(self, purpose, prompt, json_schema=None, temperature=0.2, max_output_tokens=None):
                    prompts_seen.append((purpose, prompt, json_schema))
                    if purpose == "author-propose":
                        payload = {
                            "proposals": [
                                {
                                    "slug": "regex-param",
                                    "title": "Regex",
                                    "category": "types",
                                    "target_file": "src/click/types.py",
                                    "model_after": "ExistingType",
                                    "public_names": ["Regex"],
                                    "new_symbols": ["Regex"],
                                    "behavior": "Validate strings against a regex pattern.",
                                }
                            ]
                        }
                    elif purpose.endswith("-r1"):
                        payload = {
                            "instruction_md": "Implement Regex in click.",
                            "edits": [
                                {
                                    "file": "src/click/types.py",
                                    "position": "after",
                                    "anchor": "    return 1",
                                    "new_text": "class Regex:\n    pass\n",
                                },
                                {
                                    "file": "src/click/__init__.py",
                                    "position": "after",
                                    "anchor": "from .types import ExistingType as ExistingType",
                                    "new_text": "from .types import Regex as Regex\n",
                                },
                            ],
                            "test_file_text": "from click.types import Regex\ndef test_regex():\n    assert Regex\n",
                            "equivalent_mutants": [],
                        }
                    else:
                        payload = {
                            "mode": "test_only",
                            "contract_explanation": "Moved import inside test function.",
                            "test_file_text": "def test_regex():\n    from click.types import Regex\n    assert Regex\n",
                            "instruction_md": "SHOULD NOT OVERWRITE",
                            "edits": [],
                            "equivalent_mutants": [],
                        }
                    return LLMResult(
                        text=json.dumps(payload),
                        model="mock-model",
                        model_version="mock-v1",
                        usage={},
                        latency_sec=0.01,
                        finish_reason="STOP",
                    )

            class _MockLedger:
                def save(self):
                    return None

                def summary(self):
                    return {"total_requests": 3}

            pkg_calls = 0
            val_calls = 0
            r1_hashes: dict[str, str] = {}

            def _fake_package(spec_obj, repo_dir: Path, root_dir: Path | None = None, skip_upstream: bool = False):
                nonlocal pkg_calls
                pkg_calls += 1
                spec_dir = root / "specs" / spec_obj.id
                if pkg_calls == 1:
                    r1_hashes["inst"] = hashlib.sha256((spec_dir / "instruction.md").read_bytes()).hexdigest()
                    r1_hashes["patch"] = hashlib.sha256((spec_dir / "solution.patch").read_bytes()).hexdigest()
                    raise GateError("baseline_collection_failed", collection_reason)
                return root / "tasks" / spec_obj.id, "mock-img", "mock-id"

            def _fake_validate(spec_obj, root_dir: Path | None = None, agent_image: str | None = None, agent_image_id: str | None = None):
                nonlocal val_calls
                val_calls += 1
                return "ACCEPTED", []

            with (
                patch("patchforge.author.load_provider", return_value=(_MockProv(), _MockLedger())),
                patch("patchforge.__main__.run_package", side_effect=_fake_package),
                patch("patchforge.__main__.run_validate", side_effect=_fake_validate),
            ):
                rc = run_author(n=1, repo_dir=repo, run_id="t04e-test", root_dir=root, skip_upstream=True)

            self.assertEqual(rc, 0)
            self.assertEqual(pkg_calls, 2)
            self.assertEqual(val_calls, 1)
            r2_purpose, r2_prompt, r2_schema = prompts_seen[-1]
            self.assertEqual(r2_purpose, "author-impl-1-r2")
            self.assertEqual(r2_schema, TEST_ONLY_REPAIR_SCHEMA)
            self.assertIn("baseline_collection_failed", r2_prompt)
            self.assertIn("tests/test_regex_param_type.py:3", r2_prompt) if "test_regex_param_type" in r2_prompt else None
            self.assertIn("ImportError: cannot import name 'Regex'", r2_prompt)

            spec_dir = root / "specs" / "gen-t04e-test-1"
            self.assertEqual(hashlib.sha256((spec_dir / "instruction.md").read_bytes()).hexdigest(), r1_hashes["inst"])
            self.assertEqual(hashlib.sha256((spec_dir / "solution.patch").read_bytes()).hexdigest(), r1_hashes["patch"])
            self.assertIn("from click.types import Regex", (spec_dir / "test_regex_param.py").read_text(encoding="utf-8"))

    def test_t04f_mutation_repair_prompt_from_t04e_fixture(self) -> None:
        from patchforge.author import build_mutation_repair_prompt

        root = Path(__file__).resolve().parent.parent
        val_path = root / "evidence" / "gen-t04e-live-1" / "validation.json"
        if not val_path.is_file():
            self.skipTest("optional historical local evidence not in release clone")
        val_json = json.loads(val_path.read_text(encoding="utf-8"))
        inst_md = (root / "specs" / "gen-t04e-live-1" / "instruction.md").read_text(encoding="utf-8")
        test_txt = (root / "specs" / "gen-t04e-live-1" / "test_regex_param_type.py").read_text(encoding="utf-8")
        survs = [m for m in val_json["mutants"]["auto"] if m["applied"] and not m["killed"]]
        self.assertEqual([s["id"] for s in survs], ["auto_001_str_const_types_L351_C11", "auto_007_str_const_types_L364_C20"])

        prompt = build_mutation_repair_prompt(
            prop={"slug": "regex-param-type", "title": "RegexParamType", "public_names": ["RegexParamType"], "behavior": "Validate strings against regex."},
            instruction_md=inst_md,
            test_file_text=test_txt,
            reasons=val_json.get("rejection_reasons") or ["surviving mutants: auto_001_str_const_types_L351_C11, auto_007_str_const_types_L364_C20"],
            survivors=survs,
            available_anchors="src/click/types.py: class Choice:",
        )
        for s in survs:
            self.assertIn(s["id"], prompt)
            self.assertIn(f"{s['file']}:{s['line']}:{s['col']}", prompt)
            self.assertIn(repr(s["old_text"]), prompt)
            self.assertIn(repr(s["new_text"]), prompt)
        self.assertIn("RegexParamType", prompt)
        self.assertIn("test_regex_param_type_failure", prompt)
        self.assertIn("backed by `instruction_md`", prompt)
        self.assertIn("private implementation details", prompt)

    def test_t04f_run_author_routes_survivors_through_mutation_repair(self) -> None:
        from patchforge.llm.types import LLMResult

        root_repo = Path(__file__).resolve().parent.parent
        val_path = root_repo / "evidence" / "gen-t04e-live-1" / "validation.json"
        if not val_path.is_file():
            self.skipTest("optional historical local evidence not in release clone")
        val_fixture = json.loads(val_path.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo, _ = _init_temp_repo(root / "repo")
            (repo / "src" / "click" / "__init__.py").write_text("from .types import ExistingType as ExistingType\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repo, capture_output=True, check=True)
            subprocess.run(["git", "commit", "-m", "add init"], cwd=repo, capture_output=True, check=True)

            prompts_seen: list[tuple[str, str, dict | None]] = []

            class _MockProv:
                def generate(self, purpose, prompt, json_schema=None, temperature=0.2, max_output_tokens=None):
                    prompts_seen.append((purpose, prompt, json_schema))
                    if purpose == "author-propose":
                        payload = {
                            "proposals": [
                                {
                                    "slug": "regex-param",
                                    "title": "RegexParamType",
                                    "category": "types",
                                    "target_file": "src/click/types.py",
                                    "model_after": "ExistingType",
                                    "public_names": ["RegexParamType"],
                                    "new_symbols": ["RegexParamType"],
                                    "behavior": "Validate strings against a regex pattern.",
                                }
                            ]
                        }
                    elif purpose.endswith("-r1"):
                        payload = {
                            "instruction_md": "Implement RegexParamType in click.",
                            "edits": [
                                {
                                    "file": "src/click/types.py",
                                    "position": "after",
                                    "anchor": "    return 1",
                                    "new_text": "class RegexParamType:\n    name = 'regex'\n",
                                },
                                {
                                    "file": "src/click/__init__.py",
                                    "position": "after",
                                    "anchor": "from .types import ExistingType as ExistingType",
                                    "new_text": "from .types import RegexParamType as RegexParamType\n",
                                },
                            ],
                            "test_file_text": "def test_regex():\n    from click.types import RegexParamType\n    assert RegexParamType\n",
                            "equivalent_mutants": [],
                        }
                    else:
                        payload = {
                            "mode": "full_repair",
                            "contract_explanation": "Instruction omitted RegexParamType.name='regex' and default error content.",
                            "instruction_md": "Implement RegexParamType (name='regex') in click.",
                            "edits": [
                                {
                                    "file": "src/click/types.py",
                                    "position": "after",
                                    "anchor": "    return 1",
                                    "new_text": "class RegexParamType:\n    name = 'regex'\n",
                                },
                                {
                                    "file": "src/click/__init__.py",
                                    "position": "after",
                                    "anchor": "from .types import ExistingType as ExistingType",
                                    "new_text": "from .types import RegexParamType as RegexParamType\n",
                                },
                            ],
                            "test_file_text": "def test_regex():\n    from click.types import RegexParamType\n    assert RegexParamType.name == 'regex'\n",
                            "equivalent_mutants": [],
                        }
                    return LLMResult(
                        text=json.dumps(payload),
                        model="mock-model",
                        model_version="mock-v1",
                        usage={},
                        latency_sec=0.01,
                        finish_reason="STOP",
                    )

            class _MockLedger:
                def save(self):
                    return None

                def summary(self):
                    return {"total_requests": 3}

            val_calls = 0

            def _fake_package(spec_obj, repo_dir: Path, root_dir: Path | None = None, skip_upstream: bool = False):
                return root / "tasks" / spec_obj.id, "mock-img", "mock-id"

            def _fake_validate(spec_obj, root_dir: Path | None = None, agent_image: str | None = None, agent_image_id: str | None = None):
                nonlocal val_calls
                val_calls += 1
                ev_dir = root / "evidence" / spec_obj.id
                ev_dir.mkdir(parents=True, exist_ok=True)
                if val_calls == 1:
                    (ev_dir / "validation.json").write_text(json.dumps(val_fixture), encoding="utf-8")
                    return "REJECTED", ["surviving mutants: auto_001_str_const_types_L351_C11, auto_007_str_const_types_L364_C20"]
                return "ACCEPTED", []

            with (
                patch("patchforge.author.load_provider", return_value=(_MockProv(), _MockLedger())),
                patch("patchforge.__main__.run_package", side_effect=_fake_package),
                patch("patchforge.__main__.run_validate", side_effect=_fake_validate),
            ):
                rc = run_author(n=1, repo_dir=repo, run_id="t04f-test", root_dir=root, skip_upstream=True)

            self.assertEqual(rc, 0)
            self.assertEqual(val_calls, 2)
            r2_purpose, r2_prompt, r2_schema = prompts_seen[-1]
            self.assertEqual(r2_purpose, "author-impl-1-r2")
            self.assertEqual(r2_schema, TEST_ONLY_REPAIR_SCHEMA)
            self.assertIn("auto_001_str_const_types_L351_C11", r2_prompt)
            self.assertIn("auto_007_str_const_types_L364_C20", r2_prompt)
            self.assertIn("RegexParamType.name == 'regex'", (root / "specs" / "gen-t04f-test-1" / "test_regex_param.py").read_text(encoding="utf-8"))

    def test_t04g_resume_spec_provenance_and_retains_verified_checkpoint(self) -> None:
        from patchforge.author import _load_resume_seed
        from patchforge.gate import GateError
        from patchforge.llm.types import LLMResult

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo, head = _init_temp_repo(root / "repo")
            (repo / "src" / "click" / "__init__.py").write_text("from .types import ExistingType as ExistingType\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repo, capture_output=True, check=True)
            subprocess.run(["git", "commit", "-m", "add init"], cwd=repo, capture_output=True, check=True)
            head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()

            # Create a source generated spec + matching validation.json (like gen-t04e-live-1)
            src_spec_dir = root / "specs" / "gen-src-1"
            src_spec_dir.mkdir(parents=True)
            (src_spec_dir / "instruction.md").write_text("Add RegexParamType.\n", encoding="utf-8")
            src_patch = "--- a/src/click/types.py\n+++ b/src/click/types.py\n@@ -1 +1,2 @@\n+class RegexParamType:\n+    name = 'regex'\n"
            (src_spec_dir / "solution.patch").write_text(src_patch, encoding="utf-8")
            (src_spec_dir / "test_regex_param_type.py").write_text(
                "def test_ok():\n    from click.types import RegexParamType\n    assert RegexParamType\n",
                encoding="utf-8",
            )
            spec_bytes = json.dumps(
                {
                    "id": "gen-src-1",
                    "name": "patchforge/gen-src-1",
                    "title": "RegexParamType",
                    "category": "feature",
                    "keywords": ["click"],
                    "repo": {
                        "url": "https://github.com/pallets/click",
                        "base_commit": head,
                        "tag": "8.5.1",
                        "license": "BSD-3-Clause",
                        "license_file": "LICENSE.txt",
                    },
                    "image": {"python_digest": "sha256:" + "0" * 64},
                    "versions": {"pytest": "9.2.0"},
                    "instruction": "instruction.md",
                    "solution_patch": "solution.patch",
                    "tests": ["test_regex_param_type.py"],
                    "public_names": ["RegexParamType"],
                    "new_symbols": ["RegexParamType"],
                    "mutants": [],
                    "equivalent_mutants": {},
                }
            ).encode("utf-8")
            (src_spec_dir / "spec.json").write_bytes(spec_bytes)
            src_sha = hashlib.sha256(spec_bytes).hexdigest()

            src_ev = root / "evidence" / "gen-src-1"
            src_ev.mkdir(parents=True)
            passing_val = {
                "task_id": "gen-src-1",
                "base_commit": head,
                "spec_sha256": src_sha,
                "task_tree_sha256": {
                    "instruction.md": hashlib.sha256((src_spec_dir / "instruction.md").read_bytes()).hexdigest(),
                    "solution/solution.patch": hashlib.sha256((src_spec_dir / "solution.patch").read_bytes()).hexdigest(),
                    "tests/test_regex_param_type.py": hashlib.sha256(
                        (src_spec_dir / "test_regex_param_type.py").read_bytes()
                    ).hexdigest(),
                },
                "harbor_runs": [
                    {"run": "nop-1", "reward": 0.0},
                    {"run": "nop-2", "reward": 0.0},
                    {"run": "oracle-1", "reward": 1.0},
                    {"run": "oracle-2", "reward": 1.0},
                ],
                "offline_replay": {
                    "nop_1": {"reward": 0.0},
                    "nop_2": {"reward": 0.0},
                    "oracle_1": {"reward": 1.0},
                    "oracle_2": {"reward": 1.0},
                },
                "network_control": True,
                "mutants": {
                    "auto": [
                        {
                            "id": "auto_001_str_const_types_L1_C1",
                            "operator": "str_const",
                            "file": "src/click/types.py",
                            "line": 1,
                            "col": 1,
                            "old_text": '"regex"',
                            "new_text": '"x" + "regex"',
                            "applied": True,
                            "killed": False,
                        }
                    ]
                },
                "reasons": ["surviving mutants: auto_001_str_const_types_L1_C1"],
            }
            (src_ev / "validation.json").write_text(json.dumps(passing_val), encoding="utf-8")

            # Provenance mismatch check
            bad_val = dict(passing_val, spec_sha256="deadbeef")
            (src_ev / "validation.json").write_text(json.dumps(bad_val), encoding="utf-8")
            with self.assertRaises(GateError) as cm:
                _load_resume_seed(src_spec_dir, repo, root, head)
            self.assertEqual(cm.exception.gate_name, "resume_provenance_mismatch")
            (src_ev / "validation.json").write_text(json.dumps(passing_val), encoding="utf-8")

            prompts_seen: list[tuple[str, str, dict | None]] = []

            class _MockProv:
                def generate(self, purpose, prompt, json_schema=None, temperature=0.2, max_output_tokens=None):
                    prompts_seen.append((purpose, prompt, json_schema))
                    if purpose.endswith("-r1"):
                        # Round 1 tries a full_repair that regresses Choice shell completion
                        payload = {
                            "mode": "full_repair",
                            "contract_explanation": "Tried full_repair.",
                            "instruction_md": "Add RegexParamType (name='regex').",
                            "edits": [
                                {
                                    "file": "src/click/types.py",
                                    "position": "after",
                                    "anchor": "    return 1",
                                    "new_text": "class RegexParamType:\n    name = 'regex'\n",
                                },
                                {
                                    "file": "src/click/__init__.py",
                                    "position": "after",
                                    "anchor": "from .types import ExistingType as ExistingType",
                                    "new_text": "from .types import RegexParamType as RegexParamType\n",
                                },
                            ],
                            "test_file_text": "def test_ok():\n    from click.types import RegexParamType\n    assert RegexParamType.name == 'regex'\n",
                            "equivalent_mutants": [],
                        }
                    else:
                        # Round 2 sees regression + checkpoint survivor, uses instruction_and_test to keep checkpoint patch
                        payload = {
                            "mode": "instruction_and_test",
                            "contract_explanation": "Rolled back to verified checkpoint patch; aligned instruction and test.",
                            "instruction_md": "Add RegexParamType with name 'regex'.",
                            "test_file_text": "def test_ok():\n    from click.types import RegexParamType\n    assert RegexParamType.name == 'regex'\n",
                            "equivalent_mutants": [],
                        }
                    return LLMResult(
                        text=json.dumps(payload),
                        model="mock-model",
                        model_version="mock-v1",
                        usage={},
                        latency_sec=0.01,
                        finish_reason="STOP",
                    )

            class _MockLedger:
                def save(self):
                    return None

                def summary(self):
                    return {"total_requests": 2}

            val_calls = 0

            def _fake_package(spec_obj, repo_dir: Path, root_dir: Path | None = None, skip_upstream: bool = False):
                return root / "tasks" / spec_obj.id, "mock-img", "mock-id"

            def _fake_validate(spec_obj, root_dir: Path | None = None, agent_image: str | None = None, agent_image_id: str | None = None):
                nonlocal val_calls
                val_calls += 1
                ev_dir = root / "evidence" / spec_obj.id
                (ev_dir / "offline-replay" / "oracle").mkdir(parents=True, exist_ok=True)
                if val_calls == 1:
                    # Regresses Harbor + offline replay
                    reg_val = dict(passing_val)
                    reg_val["harbor_runs"] = [
                        {"run": "nop-1", "reward": 0.0},
                        {"run": "nop-2", "reward": 0.0},
                        {"run": "oracle-1", "reward": 0.0},
                        {"run": "oracle-2", "reward": 0.0},
                    ]
                    reg_val["offline_replay"] = {
                        "nop_1": {"reward": 0.0},
                        "nop_2": {"reward": 0.0},
                        "oracle_1": {"reward": 0.0},
                        "oracle_2": {"reward": 0.0},
                    }
                    (ev_dir / "validation.json").write_text(json.dumps(reg_val), encoding="utf-8")
                    (ev_dir / "offline-replay" / "oracle" / "pytest-output.txt").write_text(
                        "FAILED tests/test_shell_completion.py::test_argument_order - AssertionError\n"
                        "E       AssertionError: assert [] == ['a1', 'a2']\n",
                        encoding="utf-8",
                    )
                    return "REJECTED", ["harbor oracle-1 (oracle): exit=0, reward=0.0 (expected 1.0)"]
                return "ACCEPTED", []

            with (
                patch("patchforge.author.load_provider", return_value=(_MockProv(), _MockLedger())),
                patch("patchforge.__main__.run_package", side_effect=_fake_package),
                patch("patchforge.__main__.run_validate", side_effect=_fake_validate),
            ):
                rc = run_author(
                    n=1,
                    repo_dir=repo,
                    run_id="t04g-test",
                    root_dir=root,
                    skip_upstream=True,
                    max_requests=25,
                    resume_spec=src_spec_dir,
                )

            self.assertEqual(rc, 0)
            self.assertEqual(val_calls, 2)
            # No author-propose call; r1 + r2 only
            self.assertEqual([p[0] for p in prompts_seen], ["author-impl-1-r1", "author-impl-1-r2"])
            r2_prompt = prompts_seen[1][1]
            self.assertIn("FAILED tests/test_shell_completion.py::test_argument_order", r2_prompt)
            self.assertIn("E       AssertionError: assert [] == ['a1', 'a2']", r2_prompt)
            self.assertIn("auto_001_str_const_types_L1_C1", r2_prompt)
            # Resumed spec kept the verified checkpoint's solution.patch and left source untouched
            self.assertEqual((root / "specs" / "gen-t04g-test-1" / "solution.patch").read_text(encoding="utf-8"), src_patch)
            self.assertEqual((src_spec_dir / "instruction.md").read_text(encoding="utf-8"), "Add RegexParamType.\n")

    def test_t05_duplicate_and_api_collision_rejected_in_select_proposals(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo, head = _init_temp_repo(root / "repo")
            cache = root / "cache"
            proposals = [
                {
                    "slug": "alpha-type",
                    "title": "Alpha Type",
                    "category": "new parameter type",
                    "target_file": "src/click/types.py",
                    "model_after": "ExistingType",
                    "public_names": ["AlphaType"],
                    "new_symbols": ["AlphaType"],
                    "behavior": "Validate alpha strings matching pattern rules.",
                },
                {
                    "slug": "alpha-dup-name",
                    "title": "Alpha Collision",
                    "category": "option or argument validation",
                    "target_file": "src/click/core.py",
                    "model_after": "Option",
                    "public_names": ["AlphaType"],
                    "new_symbols": ["AlphaType"],
                    "behavior": "Completely different description but same public name.",
                },
                {
                    "slug": "alpha-renamed",
                    "title": "Renamed Alpha Type",
                    "category": "new parameter type",
                    "target_file": "src/click/types.py",
                    "model_after": "ExistingType",
                    "public_names": ["BetaType"],
                    "new_symbols": ["BetaType"],
                    "behavior": "Validate alpha strings matching pattern rules.",
                },
                {
                    "slug": "gamma-flag",
                    "title": "Gamma Flag",
                    "category": "option or argument validation",
                    "target_file": "src/click/core.py",
                    "model_after": "Option",
                    "public_names": ["GammaFlag"],
                    "new_symbols": ["GammaFlag"],
                    "behavior": "Mutually exclusive option group validator for CLI flags.",
                },
            ]
            chosen = select_proposals(proposals, 5, repo, head, cache, lambda c: None, skip_upstream=True)
            self.assertEqual([p["slug"] for p in chosen], ["alpha-type", "gamma-flag"])

    def test_t05_partial_success_returns_nonzero_and_replaces_rejected_candidate(self) -> None:
        from patchforge.llm.types import LLMResult

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo, _ = _init_temp_repo(root / "repo")
            (repo / "src" / "click" / "__init__.py").write_text("from .types import ExistingType as ExistingType\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repo, capture_output=True, check=True)
            subprocess.run(["git", "commit", "-m", "add init"], cwd=repo, capture_output=True, check=True)

            calls: list[str] = []

            def _make_prop(slug: str, name: str, cat: str, beh: str) -> dict:
                return {
                    "slug": slug,
                    "title": name,
                    "category": cat,
                    "target_file": "src/click/types.py",
                    "model_after": "ExistingType",
                    "public_names": [name],
                    "new_symbols": [name],
                    "behavior": beh,
                }

            class _MockProv:
                def generate(self, purpose, prompt, json_schema=None, temperature=0.2, max_output_tokens=None):
                    calls.append(purpose)
                    if purpose == "author-propose":
                        payload = {
                            "proposals": [
                                _make_prop("cand-one", "CandOne", "new parameter type", "First unique click behavior for strings."),
                                _make_prop("cand-two", "CandTwo", "option or argument validation", "Second unique click behavior for numbers."),
                                _make_prop("cand-three", "CandThree", "formatting or help output", "Third unique click behavior for help."),
                            ]
                        }
                    elif purpose.startswith("author-propose-extra"):
                        payload = {"proposals": []}
                    else:
                        idx_num = int(purpose.split("-")[2])
                        name = ["CandOne", "CandTwo", "CandThree"][idx_num - 1]
                        payload = {
                            "instruction_md": f"Implement {name} in click.",
                            "edits": [
                                {
                                    "file": "src/click/types.py",
                                    "position": "after",
                                    "anchor": "    return 1",
                                    "new_text": f"class {name}:\n    pass\n",
                                },
                                {
                                    "file": "src/click/__init__.py",
                                    "position": "after",
                                    "anchor": "from .types import ExistingType as ExistingType",
                                    "new_text": f"from .types import {name} as {name}\n",
                                },
                            ],
                            "test_file_text": f"def test_{name.lower()}():\n    assert True\n",
                            "equivalent_mutants": [],
                        }
                    return LLMResult(
                        text=json.dumps(payload),
                        model="mock-model",
                        model_version="mock-v1",
                        usage={},
                        latency_sec=0.01,
                        finish_reason="STOP",
                    )

            class _MockLedger:
                def save(self):
                    return None

                def summary(self):
                    return {"total_requests": len(calls)}

            def _fake_package(spec_obj, repo_dir: Path, root_dir: Path | None = None, skip_upstream: bool = False):
                return root / "tasks" / spec_obj.id, "mock-img", "mock-id"

            def _fake_validate(spec_obj, root_dir: Path | None = None, agent_image: str | None = None, agent_image_id: str | None = None):
                ev_dir = root / "evidence" / spec_obj.id
                ev_dir.mkdir(parents=True, exist_ok=True)
                if spec_obj.id.endswith("-2"):
                    (ev_dir / "validation.json").write_text(json.dumps({"status": "ACCEPTED"}), encoding="utf-8")
                    return "ACCEPTED", []
                (ev_dir / "validation.json").write_text(
                    json.dumps({"status": "REJECTED", "mutants": {"auto": []}}), encoding="utf-8"
                )
                return "REJECTED", ["forced_reject"]

            with (
                patch("patchforge.author.load_provider", return_value=(_MockProv(), _MockLedger())),
                patch("patchforge.__main__.run_package", side_effect=_fake_package),
                patch("patchforge.__main__.run_validate", side_effect=_fake_validate),
            ):
                rc = run_author(n=2, repo_dir=repo, run_id="t05-part", root_dir=root, skip_upstream=True, max_requests=60)

            self.assertEqual(rc, 1)
            state = json.loads((root / "cache" / "author-t05-part.json").read_text(encoding="utf-8"))
            statuses = {e["spec_id"]: e["status"] for e in state["queue"]}
            self.assertEqual(
                statuses,
                {"gen-t05-part-1": "rejected", "gen-t05-part-2": "accepted", "gen-t05-part-3": "rejected"},
            )

    def test_t05_completed_batch_resumes_without_extra_calls_and_excludes_stale_evidence(self) -> None:
        from patchforge.author import _verify_accepted_evidence

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo, head = _init_temp_repo(root / "repo")

            def _write_accepted_item(spec_id: str) -> None:
                sdir = root / "specs" / spec_id
                sdir.mkdir(parents=True, exist_ok=True)
                (sdir / "instruction.md").write_text("Add Foo.\n", encoding="utf-8")
                (sdir / "solution.patch").write_text("--- a/src/click/types.py\n+++ b/src/click/types.py\n", encoding="utf-8")
                (sdir / "test_foo.py").write_text("def test_foo():\n    assert True\n", encoding="utf-8")
                spec_bytes = json.dumps(
                    {
                        "id": spec_id,
                        "name": f"patchforge/{spec_id}",
                        "title": "Foo",
                        "category": "feature",
                        "keywords": ["click"],
                        "repo": {
                            "url": "https://github.com/pallets/click",
                            "base_commit": head,
                            "tag": "8.5.1",
                            "license": "BSD-3-Clause",
                            "license_file": "LICENSE.txt",
                        },
                        "image": {"python_digest": "sha256:" + "0" * 64},
                        "versions": {"pytest": "9.2.0"},
                        "instruction": "instruction.md",
                        "solution_patch": "solution.patch",
                        "tests": ["test_foo.py"],
                        "public_names": ["Foo"],
                        "new_symbols": ["Foo"],
                        "mutants": [],
                        "equivalent_mutants": {},
                    }
                ).encode("utf-8")
                (sdir / "spec.json").write_bytes(spec_bytes)
                tdir = root / "tasks" / spec_id
                tdir.mkdir(parents=True, exist_ok=True)
                (tdir / "instruction.md").write_text("Add Foo.\n", encoding="utf-8")
                ev_dir = root / "evidence" / spec_id
                ev_dir.mkdir(parents=True, exist_ok=True)
                (ev_dir / "validation.json").write_text(
                    json.dumps(
                        {
                            "task_id": spec_id,
                            "base_commit": head,
                            "spec_sha256": hashlib.sha256(spec_bytes).hexdigest(),
                            "task_tree_sha256": {
                                "instruction.md": hashlib.sha256((tdir / "instruction.md").read_bytes()).hexdigest()
                            },
                            "status": "ACCEPTED",
                        }
                    ),
                    encoding="utf-8",
                )

            _write_accepted_item("gen-t05-done-1")
            _write_accepted_item("gen-t05-done-2")
            (root / "cache").mkdir(parents=True, exist_ok=True)
            # Mix queue entry + legacy done entry
            (root / "cache" / "author-t05-done.json").write_text(
                json.dumps(
                    {
                        "base_commit": head,
                        "queue": [
                            {"idx": 1, "spec_id": "gen-t05-done-1", "status": "accepted", "reason": "ACCEPTED", "prop": {"public_names": ["Foo"], "new_symbols": ["Foo"]}},
                            {"idx": 2, "spec_id": "gen-t05-done-2", "status": "pending", "reason": "", "prop": {"public_names": ["Bar"], "new_symbols": ["Bar"]}},
                        ],
                        "done": ["gen-t05-done-1", "gen-t05-done-2"],
                    }
                ),
                encoding="utf-8",
            )

            class _FailIfCalledProv:
                def generate(self, *args, **kwargs):
                    raise AssertionError("Completed batch should not call provider.generate")

            class _MockLedger:
                def summary(self):
                    return {"total_requests": 0}

            with patch("patchforge.author.load_provider", return_value=(_FailIfCalledProv(), _MockLedger())):
                rc = run_author(n=2, repo_dir=repo, run_id="t05-done", root_dir=root, skip_upstream=True)
            self.assertEqual(rc, 0)

            # Mutate task file to make evidence stale -> excluded by _verify_accepted_evidence
            (root / "tasks" / "gen-t05-done-2" / "instruction.md").write_text("TAMPERED\n", encoding="utf-8")
            ok_stale, reason_stale = _verify_accepted_evidence("gen-t05-done-2", head, root)
            self.assertFalse(ok_stale)
            self.assertIn("hash mismatch", reason_stale)

            # Remove validation.json -> missing evidence excluded
            (root / "evidence" / "gen-t05-done-1" / "validation.json").unlink()
            ok_miss, reason_miss = _verify_accepted_evidence("gen-t05-done-1", head, root)
            self.assertFalse(ok_miss)
            self.assertIn("missing validation.json", reason_miss)

    def test_t05a_author_model_ordering_and_adaptive_fallback_ledger(self) -> None:
        import io
        import urllib.error
        from patchforge.llm import load_provider
        from patchforge.llm.gemini import GeminiProvider
        from patchforge.llm.ledger import UsageLedger

        real_root = Path(__file__).resolve().parent.parent
        with patch.dict("os.environ", {"PATCHFORGE_LLM_API_KEY": "FAKE_KEY"}, clear=False):
            with tempfile.TemporaryDirectory() as td:
                tmp_root = Path(td)
                (tmp_root / "config").mkdir(parents=True)
                (tmp_root / "config" / "llm.json").write_text(
                    (real_root / "config" / "llm.json").read_text(encoding="utf-8"),
                    encoding="utf-8",
                )
                prov_auth, _ = load_provider("live", "ord-a", root_dir=tmp_root, purpose_group="author")
                self.assertEqual(prov_auth.models[:2], ["models/gemini-3.1-flash-lite", "models/gemini-3.5-flash-lite"])
                prov_def, _ = load_provider("live", "ord-d", root_dir=tmp_root, purpose_group="default")
                self.assertEqual(prov_def.models[0], "models/gemini-4-hydrogen")

                ledger = UsageLedger("t05a-adapt", tmp_root / "transcripts" / "t05a-adapt" / "ledger.json", max_requests=10)
                seen_urls: list[str] = []

                def _fake_urlopen(req, timeout=30):
                    seen_urls.append(req.full_url)
                    # m1 always 503s; m2 succeeds on calls 1..2 then 503s; m3 succeeds on call 3
                    if "/models/m1:" in req.full_url:
                        raise urllib.error.HTTPError(req.full_url, 503, "Unavailable", {}, io.BytesIO(b"overloaded"))
                    if "/models/m2:" in req.full_url and len([u for u in seen_urls if "/models/m2:" in u]) <= 2:
                        body = json.dumps({"candidates": [{"content": {"parts": [{"text": "ok"}]}, "finishReason": "STOP"}], "usageMetadata": {"totalTokenCount": 5}, "modelVersion": "m2-v"}).encode("utf-8")
                        return io.BytesIO(body)
                    if "/models/m2:" in req.full_url:
                        raise urllib.error.HTTPError(req.full_url, 503, "Unavailable", {}, io.BytesIO(b"overloaded"))
                    body = json.dumps({"candidates": [{"content": {"parts": [{"text": "ok3"}]}, "finishReason": "STOP"}], "usageMetadata": {"totalTokenCount": 7}, "modelVersion": "m3-v"}).encode("utf-8")
                    return io.BytesIO(body)

                prov = GeminiProvider(
                    ["models/m1", "models/m2", "models/m3"],
                    "FAKE_KEY",
                    ledger,
                    None,
                    sleep=lambda s: None,
                    urlopen=_fake_urlopen,
                    max_transient_attempts=2,
                )
                r1 = prov.generate("p1", "hello")
                self.assertEqual(r1.model, "models/m2")
                self.assertEqual(ledger.total_requests, 3)  # 2 fails on m1 + 1 ok on m2
                # Next call prefers last successful model (m2) first
                self.assertEqual(prov._ordered_models()[0], "models/m2")
                r2 = prov.generate("p2", "hello")
                self.assertEqual(r2.model, "models/m2")
                self.assertEqual(ledger.total_requests, 4)  # 1 ok on m2
                # Now m2 fails twice, m1 fails a second time (now deferred), falls back to m3
                r3 = prov.generate("p3", "hello")
                self.assertEqual(r3.model, "models/m3")
                self.assertEqual(ledger.total_requests, 9)  # 4 + 2 fails on m2 + 2 fails on m1 + 1 ok on m3
                self.assertEqual(prov._ordered_models(), ["models/m3", "models/m2", "models/m1"])

    def test_t05a_rejects_dynamic_help_indentation_error_before_docker(self) -> None:
        from patchforge.llm.types import LLMResult

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo, _ = _init_temp_repo(root / "repo")
            (repo / "src" / "click" / "__init__.py").write_text("from .formatting import HelpFormatter as HelpFormatter\n", encoding="utf-8")
            (repo / "src" / "click" / "formatting.py").write_text(
                "class HelpFormatter:\n    \"\"\"Helps format help pages.\"\"\"\n    def write(self):\n        return ''\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "add", "."], cwd=repo, capture_output=True, check=True)
            subprocess.run(["git", "commit", "-m", "add formatting"], cwd=repo, capture_output=True, check=True)

            prompts_seen: list[tuple[str, str]] = []

            class _MockProv:
                def generate(self, purpose, prompt, json_schema=None, temperature=0.2, max_output_tokens=None):
                    prompts_seen.append((purpose, prompt))
                    if purpose == "author-propose":
                        payload = {
                            "proposals": [
                                {
                                    "slug": "dynamic-help",
                                    "title": "Dynamic Help Formatter",
                                    "category": "formatting or help output",
                                    "target_file": "src/click/formatting.py",
                                    "model_after": "HelpFormatter",
                                    "public_names": ["DynamicHelpFormatter"],
                                    "new_symbols": ["DynamicHelpFormatter"],
                                    "behavior": "Dynamic help formatter subclass.",
                                }
                            ]
                        }
                    elif purpose.endswith("-r1"):
                        # Exact T05 Dynamic Help indentation bug: inserted right after `class HelpFormatter:`
                        payload = {
                            "instruction_md": "Add DynamicHelpFormatter to click.",
                            "edits": [
                                {
                                    "file": "src/click/formatting.py",
                                    "position": "after",
                                    "anchor": "class HelpFormatter:",
                                    "new_text": "class DynamicHelpFormatter(HelpFormatter):\n    pass\n",
                                },
                                {
                                    "file": "src/click/__init__.py",
                                    "position": "after",
                                    "anchor": "from .formatting import HelpFormatter as HelpFormatter",
                                    "new_text": "from .formatting import DynamicHelpFormatter as DynamicHelpFormatter\n",
                                },
                            ],
                            "test_file_text": "def test_dyn():\n    assert True\n",
                            "equivalent_mutants": [],
                        }
                    else:
                        payload = {
                            "instruction_md": "Add DynamicHelpFormatter to click.",
                            "edits": [
                                {
                                    "file": "src/click/formatting.py",
                                    "position": "after",
                                    "anchor": "        return ''",
                                    "new_text": "\nclass DynamicHelpFormatter(HelpFormatter):\n    pass\n",
                                },
                                {
                                    "file": "src/click/__init__.py",
                                    "position": "after",
                                    "anchor": "from .formatting import HelpFormatter as HelpFormatter",
                                    "new_text": "from .formatting import DynamicHelpFormatter as DynamicHelpFormatter\n",
                                },
                            ],
                            "test_file_text": "def test_dyn():\n    assert True\n",
                            "equivalent_mutants": [],
                        }
                    return LLMResult(
                        text=json.dumps(payload),
                        model="mock-model",
                        model_version="mock-v1",
                        usage={},
                        latency_sec=0.01,
                        finish_reason="STOP",
                    )

            class _MockLedger:
                def save(self):
                    return None

                def summary(self):
                    return {"total_requests": 3}

            pkg_calls = 0

            def _fake_package(spec_obj, repo_dir: Path, root_dir: Path | None = None, skip_upstream: bool = False):
                nonlocal pkg_calls
                pkg_calls += 1
                return root / "tasks" / spec_obj.id, "mock-img", "mock-id"

            def _fake_validate(spec_obj, root_dir: Path | None = None, agent_image: str | None = None, agent_image_id: str | None = None):
                return "ACCEPTED", []

            with (
                patch("patchforge.author.load_provider", return_value=(_MockProv(), _MockLedger())),
                patch("patchforge.__main__.run_package", side_effect=_fake_package),
                patch("patchforge.__main__.run_validate", side_effect=_fake_validate),
            ):
                rc = run_author(n=1, repo_dir=repo, run_id="t05a-syn", root_dir=root, skip_upstream=True)

            self.assertEqual(rc, 0)
            self.assertEqual(pkg_calls, 1)  # Round 1 rejected before Docker!
            r2_prompt = prompts_seen[-1][1]
            self.assertIn("syntax_check", r2_prompt)
            self.assertIn("src/click/formatting.py", r2_prompt)
            self.assertIn("IndentationError", r2_prompt)
            self.assertIn("class HelpFormatter:", r2_prompt)

    def test_t05b_verifier_dockerfile_diagnostics_and_build_retry(self) -> None:
        from types import SimpleNamespace
        from patchforge.author import _PROMPT_REPR_RULES
        from patchforge.baseline import build_image
        from patchforge.offline import build_verifier_image

        self.assertIn("NEVER return hardcoded dummy/sample values", _PROMPT_REPR_RULES)
        self.assertIn("NEVER write no-op `__enter__`/`__exit__`", _PROMPT_REPR_RULES)

        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td) / "task1"
            (tdir / "tests").mkdir(parents=True)
            with self.assertRaises(FileNotFoundError) as cm:
                build_verifier_image(tdir, "task1", lambda c: None)
            self.assertIn("Verifier Dockerfile missing", str(cm.exception))

            df = tdir / "tests" / "Dockerfile"
            df.write_text("FROM scratch\n", encoding="utf-8")
            calls = [
                SimpleNamespace(returncode=1, stdout="", stderr="ERROR: open Dockerfile: no such file or directory"),
                SimpleNamespace(returncode=0, stdout="", stderr=""),
                SimpleNamespace(returncode=0, stdout="sha256:abc\n", stderr=""),
            ]
            with patch("patchforge.baseline.subprocess.run", side_effect=calls):
                img_id = build_image(tdir / "tests", df, "tag1", lambda c: None)
            self.assertEqual(img_id, "sha256:abc")

    def test_t05c_truncated_repair_output_retains_checkpoint_and_continues_batch(self) -> None:
        from patchforge.llm.types import LLMResult

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo, _ = _init_temp_repo(root / "repo")
            (repo / "src" / "click" / "__init__.py").write_text("from .types import ExistingType as ExistingType\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repo, capture_output=True, check=True)
            subprocess.run(["git", "commit", "-m", "add init"], cwd=repo, capture_output=True, check=True)

            calls: list[str] = []

            class _MockProv:
                def generate(self, purpose, prompt, json_schema=None, temperature=0.2, max_output_tokens=None):
                    calls.append(purpose)
                    if purpose == "author-propose":
                        payload = {
                            "proposals": [
                                {
                                    "slug": "cand-one",
                                    "title": "CandOne",
                                    "category": "new parameter type",
                                    "target_file": "src/click/types.py",
                                    "model_after": "ExistingType",
                                    "public_names": ["CandOne"],
                                    "new_symbols": ["CandOne"],
                                    "behavior": "First click parameter type for alpha tokens.",
                                },
                                {
                                    "slug": "cand-two",
                                    "title": "CandTwo",
                                    "category": "option or argument validation",
                                    "target_file": "src/click/types.py",
                                    "model_after": "ExistingType",
                                    "public_names": ["CandTwo"],
                                    "new_symbols": ["CandTwo"],
                                    "behavior": "Second click validator for numeric ranges.",
                                },
                            ]
                        }
                        return LLMResult(text=json.dumps(payload), model="m1", model_version="v1", usage={}, latency_sec=0.01, finish_reason="STOP")
                    if purpose.startswith("author-impl-1-r1"):
                        payload = {
                            "instruction_md": "Checkpoint instruction for CandOne.",
                            "edits": [
                                {"file": "src/click/types.py", "position": "after", "anchor": "    return 1", "new_text": "class CandOne:\n    pass\n"},
                                {"file": "src/click/__init__.py", "position": "after", "anchor": "from .types import ExistingType as ExistingType", "new_text": "from .types import CandOne as CandOne\n"},
                            ],
                            "test_file_text": "def test_cand_one():\n    assert True\n",
                            "equivalent_mutants": [],
                        }
                        return LLMResult(text=json.dumps(payload), model="m1", model_version="v1", usage={}, latency_sec=0.01, finish_reason="STOP")
                    if purpose.startswith("author-impl-1-r"):
                        # Simulate MAX_TOKENS / truncated JSON on cand-1 repair rounds
                        return LLMResult(text='{"mode": "test_only", "test_file_text": "TRUNC', model="m1", model_version="v1", usage={}, latency_sec=0.01, finish_reason="MAX_TOKENS")
                    # cand-2 succeeds
                    payload = {
                        "instruction_md": "Implement CandTwo in click.",
                        "edits": [
                            {"file": "src/click/types.py", "position": "after", "anchor": "    return 1", "new_text": "class CandTwo:\n    pass\n"},
                            {"file": "src/click/__init__.py", "position": "after", "anchor": "from .types import ExistingType as ExistingType", "new_text": "from .types import CandTwo as CandTwo\n"},
                        ],
                        "test_file_text": "def test_cand_two():\n    assert True\n",
                        "equivalent_mutants": [],
                    }
                    return LLMResult(text=json.dumps(payload), model="m1", model_version="v1", usage={}, latency_sec=0.01, finish_reason="STOP")

            class _MockLedger:
                def save(self):
                    return None

                def summary(self):
                    return {"total_requests": len(calls)}

            def _fake_package(spec_obj, repo_dir: Path, root_dir: Path | None = None, skip_upstream: bool = False):
                return root / "tasks" / spec_obj.id, "mock-img", "mock-id"

            def _fake_validate(spec_obj, root_dir: Path | None = None, agent_image: str | None = None, agent_image_id: str | None = None):
                ev_dir = root / "evidence" / spec_obj.id
                ev_dir.mkdir(parents=True, exist_ok=True)
                if spec_obj.id.endswith("-1"):
                    (ev_dir / "validation.json").write_text(
                        json.dumps(
                            {
                                "status": "REJECTED",
                                "harbor_runs": [
                                    {"run": "nop-1", "reward": 0.0},
                                    {"run": "nop-2", "reward": 0.0},
                                    {"run": "oracle-1", "reward": 1.0},
                                    {"run": "oracle-2", "reward": 1.0},
                                ],
                                "offline_replay": {
                                    "nop_1": {"reward": 0.0},
                                    "nop_2": {"reward": 0.0},
                                    "oracle_1": {"reward": 1.0},
                                    "oracle_2": {"reward": 1.0},
                                },
                                "network_control": True,
                                "mutants": {
                                    "auto": [
                                        {
                                            "id": "auto_001",
                                            "operator": "str_const",
                                            "file": "src/click/types.py",
                                            "line": 1,
                                            "col": 1,
                                            "old_text": '"a"',
                                            "new_text": '"xa"',
                                            "applied": True,
                                            "killed": False,
                                        }
                                    ]
                                },
                            }
                        ),
                        encoding="utf-8",
                    )
                    return "REJECTED", ["surviving mutants: auto_001"]
                (ev_dir / "validation.json").write_text(json.dumps({"status": "ACCEPTED"}), encoding="utf-8")
                return "ACCEPTED", []

            with (
                patch("patchforge.author.load_provider", return_value=(_MockProv(), _MockLedger())),
                patch("patchforge.__main__.run_package", side_effect=_fake_package),
                patch("patchforge.__main__.run_validate", side_effect=_fake_validate),
            ):
                rc = run_author(n=1, repo_dir=repo, run_id="t05c-trunc", root_dir=root, skip_upstream=True, max_requests=30)

            self.assertEqual(rc, 0)
            # cand-1 checkpoint files preserved (never overwritten by truncated repair)
            self.assertEqual((root / "specs" / "gen-t05c-trunc-1" / "instruction.md").read_text(encoding="utf-8"), "Checkpoint instruction for CandOne.")
            self.assertIn("def test_cand_one()", (root / "specs" / "gen-t05c-trunc-1" / "test_cand_one.py").read_text(encoding="utf-8"))
            self.assertIn("author-impl-1-r2-compact", calls)
            state = json.loads((root / "cache" / "author-t05c-trunc.json").read_text(encoding="utf-8"))
            self.assertEqual({e["spec_id"]: e["status"] for e in state["queue"]}, {"gen-t05c-trunc-1": "rejected", "gen-t05c-trunc-2": "accepted"})

    def test_t05c_exclude_specs_filters_initial_queue_and_refills(self) -> None:
        from patchforge.llm.types import LLMResult

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo, head = _init_temp_repo(root / "repo")
            (repo / "src" / "click" / "__init__.py").write_text("from .types import ExistingType as ExistingType\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repo, capture_output=True, check=True)
            subprocess.run(["git", "commit", "-m", "add init"], cwd=repo, capture_output=True, check=True)
            head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()

            def _make_accepted_spec(spec_id: str, title: str, name: str, inst: str) -> Path:
                sdir = root / "specs" / spec_id
                sdir.mkdir(parents=True, exist_ok=True)
                (sdir / "instruction.md").write_text(inst, encoding="utf-8")
                (sdir / "solution.patch").write_text("--- a/src/click/types.py\n+++ b/src/click/types.py\n", encoding="utf-8")
                (sdir / f"test_{spec_id}.py").write_text("def test_x():\n    assert True\n", encoding="utf-8")
                spec_bytes = json.dumps(
                    {
                        "id": spec_id,
                        "name": f"patchforge/{spec_id}",
                        "title": title,
                        "category": "feature",
                        "keywords": ["click"],
                        "repo": {
                            "url": "https://github.com/pallets/click",
                            "base_commit": head,
                            "tag": "8.5.1",
                            "license": "BSD-3-Clause",
                            "license_file": "LICENSE.txt",
                        },
                        "image": {"python_digest": "sha256:" + "0" * 64},
                        "versions": {"pytest": "9.2.0"},
                        "instruction": "instruction.md",
                        "solution_patch": "solution.patch",
                        "tests": [f"test_{spec_id}.py"],
                        "public_names": [name],
                        "new_symbols": [name],
                        "mutants": [],
                        "equivalent_mutants": {},
                    }
                ).encode("utf-8")
                (sdir / "spec.json").write_bytes(spec_bytes)
                tdir = root / "tasks" / spec_id
                tdir.mkdir(parents=True, exist_ok=True)
                (tdir / "instruction.md").write_text(inst, encoding="utf-8")
                ev = root / "evidence" / spec_id
                ev.mkdir(parents=True, exist_ok=True)
                (ev / "validation.json").write_text(
                    json.dumps(
                        {
                            "task_id": spec_id,
                            "base_commit": head,
                            "spec_sha256": hashlib.sha256(spec_bytes).hexdigest(),
                            "task_tree_sha256": {"instruction.md": hashlib.sha256((tdir / "instruction.md").read_bytes()).hexdigest()},
                            "status": "ACCEPTED",
                        }
                    ),
                    encoding="utf-8",
                )
                return sdir

            ex_regex = _make_accepted_spec("gen-t04g-live-1", "Regex Pattern Type", "RegexParamType", "Validate strings against a regular expression.")
            ex_json = _make_accepted_spec("gen-t05-live-1", "JSON Parameter Type", "JSONParamType", "Parse JSON strings into Python dicts or lists.")

            prompts: dict[str, str] = {}

            def _prop(slug: str, name: str, cat: str, beh: str) -> dict:
                return {
                    "slug": slug,
                    "title": name,
                    "category": cat,
                    "target_file": "src/click/types.py",
                    "model_after": "ExistingType",
                    "public_names": [name],
                    "new_symbols": [name],
                    "behavior": beh,
                }

            class _MockProv:
                def generate(self, purpose, prompt, json_schema=None, temperature=0.2, max_output_tokens=None):
                    prompts[purpose] = prompt
                    if purpose == "author-propose":
                        payload = {
                            "proposals": [
                                _prop("pattern-dec", "validate_pattern", "option or argument validation", "Decorator validating option values against a regular expression."),
                                _prop("json-opt", "JsonOptionType", "new parameter type", "Parameter type that parses JSON input strings."),
                                _prop("slug-type", "SlugParamType", "new parameter type", "Parameter type normalizing URL slugs."),
                            ]
                        }
                    elif purpose.startswith("author-propose-extra"):
                        payload = {
                            "proposals": [
                                _prop("cfg-json", "ConfigJsonReader", "option or argument validation", "Reads JSON config files into options."),
                                _prop("env-list", "EnvListParamType", "formatting or help output", "Splits comma-separated environment lists."),
                            ]
                        }
                    else:
                        is_slug = "SlugParamType" in prompt
                        nm = "SlugParamType" if is_slug else "EnvListParamType"
                        payload = {
                            "instruction_md": f"Implement {nm} in click.",
                            "edits": [
                                {"file": "src/click/types.py", "position": "after", "anchor": "    return 1", "new_text": f"class {nm}:\n    pass\n"},
                                {"file": "src/click/__init__.py", "position": "after", "anchor": "from .types import ExistingType as ExistingType", "new_text": f"from .types import {nm} as {nm}\n"},
                            ],
                            "test_file_text": f"def test_{nm.lower()}():\n    assert True\n",
                            "equivalent_mutants": [],
                        }
                    return LLMResult(text=json.dumps(payload), model="m1", model_version="v1", usage={}, latency_sec=0.01, finish_reason="STOP")

            class _MockLedger:
                def save(self):
                    return None

                def summary(self):
                    return {"total_requests": len(prompts)}

            def _fake_package(spec_obj, repo_dir: Path, root_dir: Path | None = None, skip_upstream: bool = False):
                return root / "tasks" / spec_obj.id, "mock-img", "mock-id"

            def _fake_validate(spec_obj, root_dir: Path | None = None, agent_image: str | None = None, agent_image_id: str | None = None):
                ev = root / "evidence" / spec_obj.id
                ev.mkdir(parents=True, exist_ok=True)
                if "SlugParamType" in spec_obj.public_names:
                    (ev / "validation.json").write_text(json.dumps({"status": "REJECTED", "mutants": {"auto": []}}), encoding="utf-8")
                    return "REJECTED", ["forced_reject"]
                (ev / "validation.json").write_text(json.dumps({"status": "ACCEPTED"}), encoding="utf-8")
                return "ACCEPTED", []

            with (
                patch("patchforge.author.load_provider", return_value=(_MockProv(), _MockLedger())),
                patch("patchforge.__main__.run_package", side_effect=_fake_package),
                patch("patchforge.__main__.run_validate", side_effect=_fake_validate),
            ):
                rc = run_author(n=1, repo_dir=repo, run_id="t05c-ex", root_dir=root, skip_upstream=True, exclude_specs=[ex_regex, ex_json])

            self.assertEqual(rc, 0)
            self.assertIn("RegexParamType", prompts["author-propose"])
            self.assertIn("JSONParamType", prompts["author-propose"])
            self.assertIn("RegexParamType", prompts["author-propose-extra-1"])
            state = json.loads((root / "cache" / "author-t05c-ex.json").read_text(encoding="utf-8"))
            queued_names = [e["prop"]["public_names"][0] for e in state["queue"]]
            self.assertEqual(queued_names, ["SlugParamType", "EnvListParamType"])


if __name__ == "__main__":
    unittest.main()
