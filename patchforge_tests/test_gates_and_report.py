"""Unit tests for patchforge.audit, gate, upstream, and report."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from patchforge.audit import run_instruction_audit
from patchforge.gate import GateError, check_patch_paths
from patchforge.report import evaluate_status
from patchforge.spec import MutantSpec, RepoSpec, TaskSpec
from patchforge.upstream import derive_search_terms


def _make_spec(tmp: Path, inst_text: str, test_text: str, equiv: dict[str, str] | None = None) -> TaskSpec:
    inst = tmp / "instruction.md"
    inst.write_text(inst_text, encoding="utf-8")
    patch = tmp / "solution.patch"
    patch.write_text("diff --git a/src/click/types.py b/src/click/types.py\n", encoding="utf-8")
    tp = tmp / "test_feat.py"
    tp.write_text(test_text, encoding="utf-8")
    return TaskSpec(
        id="demo",
        name="patchforge/demo",
        title="Demo",
        category="feature",
        keywords=["click"],
        repo=RepoSpec("https://github.com/pallets/click", "a" * 40, "8.5.1", "BSD-3-Clause", "LICENSE.txt"),
        python_digest="sha256:123",
        pytest_version="9.2.0",
        instruction_path=inst,
        solution_patch_path=patch,
        test_paths=[tp],
        public_names=["DURATION"],
        new_symbols=["DurationParamType", "DURATION"],
        mutants=[MutantSpec("m1", "src/click/types.py", "a", "b")],
        equivalent_mutants=equiv or {},
        spec_path=tmp / "spec.json",
        spec_sha256="0" * 64,
    )


def _base_eval_kwargs(spec: TaskSpec, mutants: dict[str, object]) -> dict[str, object]:
    return {
        "spec": spec,
        "lint_exit": 0,
        "harbor_runs": [
            {"run": "nop-1", "agent": "nop", "exit_code": 0, "reward": 0.0},
            {"run": "oracle-1", "agent": "oracle", "exit_code": 0, "reward": 1.0},
        ],
        "replay_nop_1": {"mode": "nop", "exit_code": 0, "reward": 0.0},
        "replay_nop_2": {"mode": "nop", "exit_code": 0, "reward": 0.0},
        "replay_oracle_1": {"mode": "oracle", "exit_code": 0, "reward": 1.0},
        "replay_oracle_2": {"mode": "oracle", "exit_code": 0, "reward": 1.0},
        "network_control": {"behaved": True},
        "mutants": mutants,
    }


class TestAuditAndGate(unittest.TestCase):
    def test_audit_passes_when_all_public_names_present(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            spec = _make_spec(Path(td), "Expose DURATION in click.", "import click\nassert click.DURATION\n")
            res = run_instruction_audit(spec, "diff --git a/src/click/types.py b/src/click/types.py\n")
            self.assertTrue(res["passed"])

    def test_audit_missing_name_rejects(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            spec = _make_spec(Path(td), "Expose something else.", "assert click.DURATION\n")
            with self.assertRaises(GateError):
                run_instruction_audit(spec, "diff --git a/src/click/types.py b/src/click/types.py\n")

    def test_audit_tests_path_mention_rejects(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            spec = _make_spec(Path(td), "Expose DURATION and see tests/test_x.py.", "assert DURATION\n")
            with self.assertRaises(GateError):
                run_instruction_audit(spec, "diff --git a/src/click/types.py b/src/click/types.py\n")

    def test_audit_hidden_test_mention_rejects(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            spec = _make_spec(Path(td), "Expose DURATION; avoid hidden test issues.", "assert DURATION\n")
            with self.assertRaises(GateError):
                run_instruction_audit(spec, "diff --git a/src/click/types.py b/src/click/types.py\n")

    def test_audit_test_file_missing_ref_rejects(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            spec = _make_spec(Path(td), "Expose DURATION.", "def test_x():\n    assert 1 == 1\n")
            with self.assertRaises(GateError):
                run_instruction_audit(spec, "diff --git a/src/click/types.py b/src/click/types.py\n")

    def test_gate_patch_paths_outside_src_rejects(self) -> None:
        with self.assertRaises(GateError):
            check_patch_paths("diff --git a/tests/test_a.py b/tests/test_a.py\n")

    def test_gate_patch_paths_src_only_passes(self) -> None:
        self.assertEqual(
            check_patch_paths("diff --git a/src/click/types.py b/src/click/types.py\n"),
            ["src/click/types.py"],
        )

    def test_upstream_derive_search_terms(self) -> None:
        terms = derive_search_terms(["DurationParamType", "DURATION", "IntParamType"])
        self.assertEqual(terms, ["duration"])


class TestEvaluateStatus(unittest.TestCase):
    def _muts(self, auto_statuses: list[tuple[str, bool, bool]]) -> dict[str, object]:
        auto = [
            {"id": mid, "operator": "str_const", "in_error_msg": True, "applied": app, "killed": kil, "killed_by": "assertion" if kil else "none"}
            for mid, app, kil in auto_statuses
        ]
        return {
            "auto": auto,
            "targeted": [],
            "auto_counts": {"valid": len(auto)},
        }

    def test_accept(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            spec = _make_spec(Path(td), "DURATION", "DURATION")
            st, reasons, used, cap, warns = evaluate_status(**_base_eval_kwargs(spec, self._muts([("a1", True, True)])))
            self.assertEqual((st, reasons, used, cap, warns), ("ACCEPTED", [], 0, 0, []))

    def test_survivor_rejects(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            spec = _make_spec(Path(td), "DURATION", "DURATION")
            st, reasons, *_ = evaluate_status(**_base_eval_kwargs(spec, self._muts([("a1", True, False)])))
            self.assertEqual(st, "REJECTED")
            self.assertTrue(any("surviving mutants" in r for r in reasons))

    def test_not_applied_rejects(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            spec = _make_spec(Path(td), "DURATION", "DURATION")
            st, reasons, *_ = evaluate_status(**_base_eval_kwargs(spec, self._muts([("a1", False, False)])))
            self.assertEqual(st, "REJECTED")
            self.assertTrue(any("NOT APPLIED" in r for r in reasons))

    def test_no_mutants_rejects(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            spec = _make_spec(Path(td), "DURATION", "DURATION")
            st, reasons, *_ = evaluate_status(**_base_eval_kwargs(spec, self._muts([])))
            self.assertEqual(st, "REJECTED")
            self.assertIn("no mutants defined", reasons)

    def test_equivalents_within_cap_accept(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            spec = _make_spec(
                Path(td),
                "DURATION",
                "DURATION",
                equiv={"a1": "Valid equivalent justification exceeding thirty characters."},
            )
            muts = self._muts([("a1", True, False)] + [(f"a{i}", True, True) for i in range(2, 11)])
            st, reasons, used, cap, warns = evaluate_status(**_base_eval_kwargs(spec, muts))
            self.assertEqual((st, reasons, used, cap, warns), ("ACCEPTED", [], 1, 1, []))

    def test_equivalents_over_cap_reject(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            spec = _make_spec(
                Path(td),
                "DURATION",
                "DURATION",
                equiv={
                    "a1": "Valid equivalent justification exceeding thirty characters.",
                    "a2": "Second equivalent justification exceeding thirty characters.",
                },
            )
            muts = self._muts([("a1", True, False), ("a2", True, False)] + [(f"a{i}", True, True) for i in range(3, 11)])
            st, reasons, used, cap, _ = evaluate_status(**_base_eval_kwargs(spec, muts))
            self.assertEqual(st, "REJECTED")
            self.assertEqual((used, cap), (2, 1))
            self.assertTrue(any("exceed cap" in r for r in reasons))

    def test_unused_or_killed_equivalent_gives_warning_only(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            spec = _make_spec(
                Path(td),
                "DURATION",
                "DURATION",
                equiv={
                    "a1": "Killed equivalent justification exceeding thirty characters.",
                    "missing": "Missing equivalent justification exceeding thirty characters.",
                },
            )
            st, reasons, _, _, warns = evaluate_status(**_base_eval_kwargs(spec, self._muts([("a1", True, True)])))
            self.assertEqual(st, "ACCEPTED")
            self.assertEqual(reasons, [])
            self.assertEqual(len(warns), 2)

    def test_wrong_harbor_reward_rejects(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            spec = _make_spec(Path(td), "DURATION", "DURATION")
            kw = _base_eval_kwargs(spec, self._muts([("a1", True, True)]))
            kw["harbor_runs"] = [{"run": "nop-1", "agent": "nop", "exit_code": 0, "reward": 1.0}]
            st, *_ = evaluate_status(**kw)
            self.assertEqual(st, "REJECTED")

    def test_failed_network_control_rejects(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            spec = _make_spec(Path(td), "DURATION", "DURATION")
            kw = _base_eval_kwargs(spec, self._muts([("a1", True, True)]))
            kw["network_control"] = {"behaved": False}
            st, *_ = evaluate_status(**kw)
            self.assertEqual(st, "REJECTED")

    def test_lint_nonzero_rejects(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            spec = _make_spec(Path(td), "DURATION", "DURATION")
            kw = _base_eval_kwargs(spec, self._muts([("a1", True, True)]))
            kw["lint_exit"] = 1
            st, *_ = evaluate_status(**kw)
            self.assertEqual(st, "REJECTED")


if __name__ == "__main__":
    unittest.main()
