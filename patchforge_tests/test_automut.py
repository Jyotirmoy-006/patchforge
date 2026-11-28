"""Unit tests for patchforge.automut."""

from __future__ import annotations

import math
import unittest

from patchforge.automut import AutoMutant, cap_mutants, generate_candidates_for_file, parse_added_lines


class TestParseAddedLines(unittest.TestCase):
    def test_single_hunk(self) -> None:
        patch = (
            "diff --git a/src/a.py b/src/a.py\n"
            "--- a/src/a.py\n"
            "+++ b/src/a.py\n"
            "@@ -10,2 +10,4 @@\n"
            " ctx1\n"
            "+add1\n"
            "+add2\n"
            " ctx2\n"
        )
        self.assertEqual(parse_added_lines(patch), {"src/a.py": {11, 12}})

    def test_two_hunks(self) -> None:
        patch = (
            "diff --git a/src/a.py b/src/a.py\n"
            "@@ -1,2 +1,3 @@\n"
            " a\n"
            "+b\n"
            "@@ -20,2 +21,3 @@\n"
            "-old\n"
            "+new1\n"
            "+new2\n"
        )
        self.assertEqual(parse_added_lines(patch), {"src/a.py": {2, 21, 22}})

    def test_new_file_and_no_newline_marker(self) -> None:
        patch = (
            "diff --git a/src/new.py b/src/new.py\n"
            "new file mode 100644\n"
            "--- /dev/null\n"
            "+++ b/src/new.py\n"
            "@@ -0,0 +1,2 @@\n"
            "+x = 1\n"
            "+y = 2\n"
            "\\ No newline at end of file\n"
        )
        self.assertEqual(parse_added_lines(patch), {"src/new.py": {1, 2}})


class TestGenerateCandidates(unittest.TestCase):
    def _ops(self, src: str, added: set[int]) -> list[tuple[str, str, str]]:
        return [(c[3], c[4], c[5]) for c in generate_candidates_for_file("src/x.py", src, added)]

    def test_num_inc_and_dec(self) -> None:
        cands = self._ops("x = 10\n", {1})
        self.assertIn(("num_inc", "10", "11"), cands)
        self.assertIn(("num_dec", "10", "9"), cands)

    def test_cmp_flip(self) -> None:
        cands = self._ops("a = (x == 1) and (y is not None)\n", {1})
        self.assertIn(("cmp_flip", "==", "!="), cands)
        self.assertIn(("cmp_flip", "is not", "is"), cands)

    def test_bool_flip(self) -> None:
        cands = self._ops("flag = True\nother = False\n", {1, 2})
        self.assertIn(("bool_flip", "True", "False"), cands)
        self.assertIn(("bool_flip", "False", "True"), cands)

    def test_not_remove(self) -> None:
        cands = self._ops("ok = not ready\n", {1})
        self.assertIn(("not_remove", "not ", ""), cands)

    def test_and_or(self) -> None:
        cands = self._ops("z = a and b or c\n", {1})
        self.assertIn(("and_or", "and", "or"), cands)
        self.assertIn(("and_or", "or", "and"), cands)

    def test_ret_none(self) -> None:
        cands = self._ops("def f(x):\n    return x + 1\n", {1, 2})
        self.assertIn(("ret_none", "x + 1", "None"), cands)

    def test_cond_negate(self) -> None:
        cands = self._ops("if x > 0:\n    pass\n", {1, 2})
        self.assertIn(("cond_negate", "x > 0", "not (x > 0)"), cands)

    def test_str_const(self) -> None:
        cands = self._ops('name = "duration"\n', {1})
        self.assertIn(("str_const", '"duration"', '"x" + "duration"'), cands)

    def test_raise_remove(self) -> None:
        cands = self._ops("def f():\n    raise ValueError('bad')\n", {1, 2})
        self.assertIn(("raise_remove", "raise ValueError('bad')", "pass"), cands)

    def test_regex_flag_drop(self) -> None:
        cands = self._ops('import re\np = re.compile(r"^\\d+$", re.ASCII)\n', {2})
        self.assertIn(("regex_flag_drop", ", re.ASCII", ""), cands)

    def test_skips_docstring_fstring_and_re_compile_strings(self) -> None:
        src = (
            'def f(x):\n'
            '    """docstring"""\n'
            '    p = re.compile("abc", re.ASCII)\n'
            '    return f"val={x}"\n'
        )
        cands = self._ops(src, {1, 2, 3, 4})
        str_muts = [c for c in cands if c[0] == "str_const"]
        self.assertEqual(str_muts, [])

    def test_nothing_outside_added_lines_mutated(self) -> None:
        src = "a = 1\nb = 2\n"
        cands = generate_candidates_for_file("src/x.py", src, {2})
        self.assertTrue(all(c[1] == 2 for c in cands))

    def test_deterministic_two_runs(self) -> None:
        src = "def f(x):\n    if x == 1:\n        return True\n    return False\n"
        r1 = generate_candidates_for_file("src/x.py", src, {1, 2, 3, 4})
        r2 = generate_candidates_for_file("src/x.py", src, {1, 2, 3, 4})
        self.assertEqual(r1, r2)

    def test_cap_mutants(self) -> None:
        fake = [
            AutoMutant(f"m{i}", "num_inc", "src/x.py", i, 0, "1", "2", "x=2", True)
            for i in range(125)
        ]
        selected, k = cap_mutants(fake, cap=60)
        self.assertEqual(k, math.ceil(125 / 60))
        self.assertEqual(k, 3)
        self.assertEqual([m.id for m in selected], [f"m{i}" for i in range(0, 125, 3)])


if __name__ == "__main__":
    unittest.main()
