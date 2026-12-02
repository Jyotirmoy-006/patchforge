"""Unit tests for judge-verify manifest verification and --repair-goal."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from patchforge.__main__ import main as cli_main
from patchforge.author import build_mutation_repair_prompt
from patchforge.judge import verify_manifest
from patchforge.report import _hash_tree


def _write_minimal_pkg(root: Path, pkg_id: str, test_file: str = "tests/test_feat.py") -> dict:
    spec_dir = root / "specs" / pkg_id
    spec_dir.mkdir(parents=True, exist_ok=True)
    (spec_dir / "instruction.md").write_text("Add feature.", encoding="utf-8")
    (spec_dir / "solution.patch").write_text("--- a/src/x.py\n+++ b/src/x.py\n", encoding="utf-8")
    test_path = spec_dir / "test_feat.py"
    test_path.write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    spec_obj = {
        "id": pkg_id,
        "name": f"patchforge/{pkg_id}",
        "title": "Feat",
        "category": "feature",
        "keywords": ["click"],
        "repo": {
            "url": "https://github.com/pallets/click",
            "base_commit": "a" * 40,
            "tag": "8.5.1",
            "license": "BSD-3-Clause",
            "license_file": "LICENSE.txt",
        },
        "image": {
            "python_digest": "sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016",
        },
        "versions": {"pytest": "9.2.0"},
        "instruction": "instruction.md",
        "solution_patch": "solution.patch",
        "tests": ["test_feat.py"],
        "public_names": ["Feat"],
        "new_symbols": ["Feat"],
        "mutants": [],
        "equivalent_mutants": {},
    }
    spec_json = spec_dir / "spec.json"
    spec_json.write_text(json.dumps(spec_obj, indent=2), encoding="utf-8")

    task_dir = root / "tasks" / pkg_id
    (task_dir / "environment").mkdir(parents=True, exist_ok=True)
    (task_dir / "environment" / "Dockerfile").write_text("FROM scratch\n", encoding="utf-8")
    (task_dir / "tests").mkdir(parents=True, exist_ok=True)
    (task_dir / "tests" / "test.sh").write_text("exit 0\n", encoding="utf-8")

    return {
        "id": pkg_id,
        "test_file": test_file,
        "spec_sha256": hashlib.sha256(spec_json.read_bytes()).hexdigest(),
        "task_tree_sha256": _hash_tree(task_dir),
    }


class TestJudgeVerify(unittest.TestCase):
    def test_missing_package_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            manifest = root / "manifest.json"
            manifest.write_text(
                json.dumps({"base_commit": "a" * 40, "packages": [{"id": "missing-pkg"}]}),
                encoding="utf-8",
            )
            rc, summary = verify_manifest(manifest, root, root / "out", skip_agent_check=True)
            self.assertEqual(rc, 1)
            self.assertFalse(summary["all_passed"])
            self.assertIn("missing spec.json", summary["packages"][0]["error"])

    def test_hash_mismatch_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pkg = _write_minimal_pkg(root, "pkg-1")
            pkg["spec_sha256"] = "0" * 64
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"base_commit": "a" * 40, "packages": [pkg]}), encoding="utf-8")
            rc, summary = verify_manifest(manifest, root, root / "out", skip_agent_check=True)
            self.assertEqual(rc, 1)
            self.assertIn("spec_sha256 mismatch", summary["packages"][0]["error"])

    def test_baseline_regression_and_crash_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pkg = _write_minimal_pkg(root, "pkg-1")
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"base_commit": "a" * 40, "packages": [pkg]}), encoding="utf-8")

            def fake_trial(task_dir, agent, run_label, jobs_root, evidence_harbor_dir, log_cmd):
                dst = evidence_harbor_dir / run_label
                dst.mkdir(parents=True, exist_ok=True)
                if run_label == "nop":
                    (dst / "score_breakdown.json").write_text(
                        json.dumps({"reward": 0.0, "f2p_passed": 0, "f2p_total": 1, "p2p_passed": 9, "p2p_total": 10, "p2p_failed": ["t1"]}),
                        encoding="utf-8",
                    )
                    return {"reward": 0.0}
                return {"reward": 1.0}

            with patch("patchforge.judge.run_harbor_lint", return_value=(0, "ok")), patch(
                "patchforge.judge.run_harbor_trial", side_effect=fake_trial
            ):
                rc, summary = verify_manifest(manifest, root, root / "out", skip_agent_check=True)
                self.assertEqual(rc, 1)
                self.assertIn("baseline regression failed", summary["packages"][0]["error"])

            def fake_crash(task_dir, agent, run_label, jobs_root, evidence_harbor_dir, log_cmd):
                dst = evidence_harbor_dir / run_label
                dst.mkdir(parents=True, exist_ok=True)
                (dst / "score_breakdown.json").write_text(
                    json.dumps({"crash": True, "reason": "pytest-output.txt is missing"}),
                    encoding="utf-8",
                )
                return {"reward": None}

            with patch("patchforge.judge.run_harbor_lint", return_value=(0, "ok")), patch(
                "patchforge.judge.run_harbor_trial", side_effect=fake_crash
            ):
                rc, summary = verify_manifest(manifest, root, root / "out2", skip_agent_check=True)
                self.assertEqual(rc, 1)
                self.assertIn("verifier crashed", summary["packages"][0]["error"])

    def test_happy_path_cli(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pkg = _write_minimal_pkg(root, "pkg-1")
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"base_commit": "a" * 40, "packages": [pkg]}), encoding="utf-8")

            def fake_trial(task_dir, agent, run_label, jobs_root, evidence_harbor_dir, log_cmd):
                dst = evidence_harbor_dir / run_label
                dst.mkdir(parents=True, exist_ok=True)
                if run_label == "nop":
                    (dst / "score_breakdown.json").write_text(
                        json.dumps({"reward": 0.0, "f2p_passed": 0, "f2p_total": 2, "p2p_passed": 10, "p2p_total": 10, "p2p_failed": []}),
                        encoding="utf-8",
                    )
                    return {"reward": 0.0}
                (dst / "score_breakdown.json").write_text(
                    json.dumps({"reward": 1.0, "f2p_passed": 2, "f2p_total": 2, "p2p_passed": 10, "p2p_total": 10, "p2p_failed": []}),
                    encoding="utf-8",
                )
                return {"reward": 1.0}

            with patch("patchforge.judge.check_agent_environment", return_value=(True, "CLEAN")), patch(
                "patchforge.judge.run_harbor_lint", return_value=(0, "ok")
            ), patch("patchforge.judge.run_harbor_trial", side_effect=fake_trial):
                rc, summary = verify_manifest(manifest, root, root / "out")
                self.assertEqual(rc, 0)
                self.assertTrue(summary["all_passed"])
                self.assertEqual(summary["passed_count"], 1)
                self.assertTrue((root / "out" / "summary.json").is_file())

    def test_repair_goal_in_prompt_and_cli_parse(self) -> None:
        prompt = build_mutation_repair_prompt(
            prop={"title": "Feat", "description": "Desc", "target_files": ["src/x.py"], "new_public_names": ["Feat"]},
            instruction_md="instr",
            test_file_text="def test_x(): pass",
            reasons=["CUSTOM_GOAL_MARKER"],
            survivors=[],
            available_anchors="",
        )
        self.assertIn("CUSTOM_GOAL_MARKER", prompt)
        with patch("patchforge.__main__.run_author", return_value=0) as mock_auth:
            rc = cli_main(
                [
                    "author",
                    "--n",
                    "1",
                    "--repo",
                    "cache/click",
                    "--run-id",
                    "r1",
                    "--repair-goal",
                    "FIX_IT",
                ]
            )
            self.assertEqual(rc, 0)
            self.assertEqual(mock_auth.call_args.kwargs["repair_goal"], "FIX_IT")

    def test_t07_resume_rejects_altered_test_with_unchanged_spec_json(self) -> None:
        from patchforge.author import _load_resume_seed
        from patchforge.gate import GateError

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pkg = _write_minimal_pkg(root, "gen-seed-1")
            spec_dir = root / "specs" / "gen-seed-1"
            ev_dir = root / "evidence" / "gen-seed-1"
            ev_dir.mkdir(parents=True, exist_ok=True)
            val_json = {
                "task_id": "gen-seed-1",
                "base_commit": "a" * 40,
                "spec_sha256": pkg["spec_sha256"],
                "task_tree_sha256": {
                    "instruction.md": hashlib.sha256((spec_dir / "instruction.md").read_bytes()).hexdigest(),
                    "solution/solution.patch": hashlib.sha256((spec_dir / "solution.patch").read_bytes()).hexdigest(),
                    "tests/test_feat.py": hashlib.sha256((spec_dir / "test_feat.py").read_bytes()).hexdigest(),
                },
            }
            (ev_dir / "validation.json").write_text(json.dumps(val_json), encoding="utf-8")

            # Baseline succeeds when all seed artifacts match
            seed = _load_resume_seed(spec_dir, root, root, "a" * 40)
            self.assertEqual(seed["spec"].id, "gen-seed-1")

            # Mutate the referenced test file while keeping spec.json unchanged
            (spec_dir / "test_feat.py").write_text("def test_ok():\n    assert 1 == 2\n", encoding="utf-8")
            with self.assertRaises(GateError) as ctx:
                _load_resume_seed(spec_dir, root, root, "a" * 40)
            self.assertIn("resume_provenance_mismatch", str(ctx.exception))
            self.assertIn("tests/test_feat.py", str(ctx.exception))

    def test_lint_nop_f2p_oracle_f2p_and_agent_leak_failures(self) -> None:
        from patchforge.judge import check_agent_environment

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pkg = _write_minimal_pkg(root, "pkg-1")
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"base_commit": "a" * 40, "packages": [pkg]}), encoding="utf-8")

            with patch("patchforge.judge.run_harbor_lint", return_value=(1, "bad task.toml")):
                rc, summary = verify_manifest(manifest, root, root / "out-lint", skip_agent_check=True)
                self.assertEqual(rc, 1)
                self.assertIn("harbor lint failed", summary["packages"][0]["error"])

            def fake_nop_leak(task_dir, agent, run_label, jobs_root, evidence_harbor_dir, log_cmd):
                dst = evidence_harbor_dir / run_label
                dst.mkdir(parents=True, exist_ok=True)
                (dst / "score_breakdown.json").write_text(
                    json.dumps({"reward": 0.0, "f2p_passed": 1, "f2p_total": 2, "p2p_passed": 10, "p2p_total": 10, "p2p_failed": []}),
                    encoding="utf-8",
                )
                return {"reward": 0.0}

            with patch("patchforge.judge.run_harbor_lint", return_value=(0, "ok")), patch(
                "patchforge.judge.run_harbor_trial", side_effect=fake_nop_leak
            ):
                rc, summary = verify_manifest(manifest, root, root / "out-nop", skip_agent_check=True)
                self.assertEqual(rc, 1)
                self.assertIn("expected 0 feature tests passing before patch", summary["packages"][0]["error"])

            def fake_oracle_fail(task_dir, agent, run_label, jobs_root, evidence_harbor_dir, log_cmd):
                dst = evidence_harbor_dir / run_label
                dst.mkdir(parents=True, exist_ok=True)
                if run_label == "nop":
                    (dst / "score_breakdown.json").write_text(
                        json.dumps({"reward": 0.0, "f2p_passed": 0, "f2p_total": 2, "p2p_passed": 10, "p2p_total": 10, "p2p_failed": []}),
                        encoding="utf-8",
                    )
                    return {"reward": 0.0}
                (dst / "score_breakdown.json").write_text(
                    json.dumps({"reward": 0.5, "f2p_passed": 1, "f2p_total": 2, "p2p_passed": 10, "p2p_total": 10, "p2p_failed": []}),
                    encoding="utf-8",
                )
                return {"reward": 0.5}

            with patch("patchforge.judge.run_harbor_lint", return_value=(0, "ok")), patch(
                "patchforge.judge.run_harbor_trial", side_effect=fake_oracle_fail
            ):
                rc, summary = verify_manifest(manifest, root, root / "out-ora", skip_agent_check=True)
                self.assertEqual(rc, 1)
                self.assertIn("expected reward=1.0", summary["packages"][0]["error"])

            with patch("patchforge.judge.build_image", return_value="img"), patch(
                "patchforge.judge.subprocess.run"
            ) as mock_run:
                mock_run.return_value.returncode = 1
                mock_run.return_value.stdout = "LEAK:/work/solution.patch"
                mock_run.return_value.stderr = ""
                ok, msg = check_agent_environment(root / "tasks" / "pkg-1", "pkg-1", "tests/test_feat.py", lambda c: None)
                self.assertFalse(ok)
                self.assertIn("LEAK:/work/solution.patch", msg)


if __name__ == "__main__":
    unittest.main()
