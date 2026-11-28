"""Unit tests for patchforge.spec."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from patchforge.spec import SpecError, load_spec


def _write_minimal_spec(root: Path, overrides: dict[str, object] | None = None, remove_keys: list[str] | None = None) -> Path:
    (root / "instruction.md").write_text("Add FOO_BAR.\n", encoding="utf-8")
    (root / "solution.patch").write_text("diff --git a/src/click/x.py b/src/click/x.py\n", encoding="utf-8")
    (root / "test_x.py").write_text("def test_x():\n    pass\n", encoding="utf-8")
    data: dict[str, object] = {
        "id": "demo-task",
        "title": "Demo task",
        "category": "feature",
        "repo": {
            "url": "https://github.com/pallets/click",
            "base_commit": "a" * 40,
            "tag": "8.5.1",
            "license": "BSD-3-Clause",
            "license_file": "LICENSE.txt",
        },
        "image": {"python_digest": "sha256:1234"},
        "versions": {"pytest": "9.2.0"},
        "instruction": "instruction.md",
        "solution_patch": "solution.patch",
        "tests": ["test_x.py"],
        "public_names": ["FOO_BAR"],
        "mutants": [],
    }
    if overrides:
        data.update(overrides)
    if remove_keys:
        for k in remove_keys:
            data.pop(k, None)
    sp = root / "spec.json"
    sp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return sp


class TestSpec(unittest.TestCase):
    def test_valid_spec_loads_and_defaults_new_symbols(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sp = _write_minimal_spec(Path(tmp))
            spec = load_spec(sp)
            self.assertEqual(spec.id, "demo-task")
            self.assertEqual(spec.public_names, ["FOO_BAR"])
            self.assertEqual(spec.new_symbols, ["FOO_BAR"])
            self.assertEqual(spec.equivalent_mutants, {})

    def test_missing_required_field_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sp = _write_minimal_spec(Path(tmp), remove_keys=["title"])
            with self.assertRaises(SpecError):
                load_spec(sp)

    def test_unknown_field_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sp = _write_minimal_spec(Path(tmp), overrides={"extra_field": 123})
            with self.assertRaises(SpecError):
                load_spec(sp)

    def test_base_commit_not_40_chars_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sp = _write_minimal_spec(
                Path(tmp),
                overrides={
                    "repo": {
                        "url": "https://github.com/pallets/click",
                        "base_commit": "abc123",
                        "tag": "8.5.1",
                        "license": "BSD-3-Clause",
                        "license_file": "LICENSE.txt",
                    }
                },
            )
            with self.assertRaises(SpecError):
                load_spec(sp)

    def test_equivalent_mutants_empty_or_short_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sp1 = _write_minimal_spec(Path(tmp), overrides={"equivalent_mutants": {"m1": ""}})
            with self.assertRaises(SpecError):
                load_spec(sp1)
            sp2 = _write_minimal_spec(Path(tmp), overrides={"equivalent_mutants": {"m1": "too short justification"}})
            with self.assertRaises(SpecError):
                load_spec(sp2)

    def test_equivalent_mutants_long_justification_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sp = _write_minimal_spec(
                Path(tmp),
                overrides={"equivalent_mutants": {"m1": "This justification is clearly at least thirty characters long."}},
            )
            spec = load_spec(sp)
            self.assertIn("m1", spec.equivalent_mutants)

    def test_new_symbols_wrong_type_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sp = _write_minimal_spec(Path(tmp), overrides={"new_symbols": "FOO_BAR"})
            with self.assertRaises(SpecError):
                load_spec(sp)


if __name__ == "__main__":
    unittest.main()
