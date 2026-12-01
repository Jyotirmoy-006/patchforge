"""Offline unit tests for patchforge.author, B6 excuse rule, and rescore ordering."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from patchforge.author import (
    CATEGORIES,
    apply_edits_to_texts,
    build_repair_feedback,
    build_repo_map,
    extract_symbol_source,
    generate_patch_from_git_repo,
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


if __name__ == "__main__":
    unittest.main()
