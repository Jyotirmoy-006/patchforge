"""Automatic AST-based mutant generator on solution patch added lines."""

from __future__ import annotations

import ast
import io
import json
import math
import re
import subprocess
import tokenize
from dataclasses import dataclass
from typing import Callable

_FETCH_SCRIPT = """import json, subprocess, sys
from pathlib import Path

payload = json.loads(sys.stdin.read())
subprocess.run(["git", "-C", "/work", "apply", "-"], input=payload["patch"], text=True, check=True)
out = {}
for rel in payload["files"]:
    p = Path("/work") / rel
    out[rel] = p.read_text(encoding="utf-8") if p.is_file() else ""
print(json.dumps(out))
"""

_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")

_CMP_MAP: dict[type[ast.cmpop], tuple[str, str]] = {
    ast.Eq: ("==", "!="),
    ast.NotEq: ("!=", "=="),
    ast.Lt: ("<", "<="),
    ast.LtE: ("<=", "<"),
    ast.Gt: (">", ">="),
    ast.GtE: (">=", ">"),
    ast.In: ("in", "not in"),
    ast.NotIn: ("not in", "in"),
    ast.Is: ("is", "is not"),
    ast.IsNot: ("is not", "is"),
}


@dataclass(frozen=True)
class AutoMutant:
    id: str
    operator: str
    file: str
    line: int
    col: int
    old_text: str
    new_text: str
    mutated_source: str
    valid: bool


def parse_added_lines(patch_text: str) -> dict[str, set[int]]:
    """Return {file_path: set_of_1based_added_line_numbers} from unified diff hunks."""
    added: dict[str, set[int]] = {}
    current_file: str | None = None
    new_line: int | None = None

    for raw in patch_text.splitlines():
        m_diff = re.match(r"^diff --git a/(.+?) b/(.+)$", raw)
        if m_diff:
            current_file = m_diff.group(2)
            added.setdefault(current_file, set())
            new_line = None
            continue
        m_hunk = _HUNK_RE.match(raw)
        if m_hunk and current_file is not None:
            new_line = int(m_hunk.group(1))
            continue
        if new_line is not None and current_file is not None:
            if raw.startswith("+") and not raw.startswith("+++"):
                added[current_file].add(new_line)
                new_line += 1
            elif raw.startswith(" "):
                new_line += 1
            elif raw.startswith("-") and not raw.startswith("---"):
                continue
            elif raw.startswith("\\"):
                continue
    return added


def fetch_post_patch_files(
    agent_image: str,
    patch_text: str,
    files: list[str],
    log_cmd: Callable[[list[str]], None],
) -> dict[str, str]:
    """Apply patch inside an offline container and return {rel_path: post_patch_text}."""
    payload = json.dumps({"patch": patch_text, "files": files})
    cmd = ["docker", "run", "--rm", "-i", "--network", "none", agent_image, "python3", "-c", _FETCH_SCRIPT]
    log_cmd(cmd)
    res = subprocess.run(cmd, input=payload.encode("utf-8"), capture_output=True)
    if res.returncode != 0:
        err = res.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"fetch_post_patch_files failed: {err}")
    return json.loads(res.stdout.decode("utf-8", errors="replace").strip().splitlines()[-1])


class _SpanIndex:
    """Convert AST (1-based line, 0-based UTF-8 byte col) to string character indices."""

    def __init__(self, source: str) -> None:
        self.source = source
        self.lines = source.splitlines(keepends=True)
        self.line_starts: list[int] = []
        pos = 0
        for ln in self.lines:
            self.line_starts.append(pos)
            pos += len(ln)

    def char_pos(self, lineno: int, col_byte: int) -> int:
        line_str = self.lines[lineno - 1]
        prefix = line_str.encode("utf-8")[:col_byte].decode("utf-8")
        return self.line_starts[lineno - 1] + len(prefix)

    def char_pos_from_tok(self, lineno: int, col_char: int) -> int:
        return self.line_starts[lineno - 1] + col_char

    def span(self, lineno: int, col_offset: int, end_lineno: int, end_col_offset: int) -> tuple[int, int]:
        return self.char_pos(lineno, col_offset), self.char_pos(end_lineno, end_col_offset)


def _is_re_compile(node: ast.AST) -> bool:
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    return isinstance(func, ast.Attribute) and func.attr == "compile" and isinstance(func.value, ast.Name) and func.value.id == "re"


def _collect_docstring_ids(tree: ast.AST) -> set[int]:
    ids: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.body and isinstance(node.body[0], ast.Expr):
                val = node.body[0].value
                if isinstance(val, ast.Constant) and isinstance(val.value, str):
                    ids.add(id(val))
    return ids


def _collect_fstring_const_ids(tree: ast.AST) -> set[int]:
    ids: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            for sub in ast.walk(node):
                if isinstance(sub, ast.Constant):
                    ids.add(id(sub))
    return ids


def _collect_re_compile_str_ids(tree: ast.AST) -> set[int]:
    ids: set[int] = set()
    for node in ast.walk(tree):
        if _is_re_compile(node):
            assert isinstance(node, ast.Call)
            for arg in node.args:
                for sub in ast.walk(arg):
                    if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                        ids.add(id(sub))
            for kw in node.keywords:
                for sub in ast.walk(kw.value):
                    if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                        ids.add(id(sub))
    return ids


def _all_lines_added(lineno: int, end_lineno: int, added_lines: set[int]) -> bool:
    return all(ln in added_lines for ln in range(lineno, end_lineno + 1))


def _find_op_token_span(
    tokens: list[tuple[int, str, int, int, int, int]],
    idx: _SpanIndex,
    start_char: int,
    end_char: int,
    target_op: str,
) -> tuple[int, int, int, int] | None:
    """Find exact (start_char, end_char, lineno, col_char) of an operator between two AST nodes."""
    parts = target_op.split()
    in_range = [t for t in tokens if t[2] >= start_char and t[3] <= end_char and t[0] in (tokenize.OP, tokenize.NAME)]
    if len(parts) == 1:
        for _, tok_str, s, e, ln, col in in_range:
            if tok_str == parts[0]:
                return s, e, ln, col
    elif len(parts) == 2:
        for i in range(len(in_range) - 1):
            if in_range[i][1] == parts[0] and in_range[i + 1][1] == parts[1]:
                return in_range[i][2], in_range[i + 1][3], in_range[i][4], in_range[i][5]
    return None


def generate_candidates_for_file(
    file_path: str,
    source: str,
    added_lines: set[int],
) -> list[tuple[str, int, int, str, str, str, str]]:
    """Return sorted [(file, line, col, operator, old_text, new_text, mutated_source)] before AST-validity filtering."""
    tree = ast.parse(source)
    idx = _SpanIndex(source)
    doc_ids = _collect_docstring_ids(tree)
    fstr_ids = _collect_fstring_const_ids(tree)
    re_str_ids = _collect_re_compile_str_ids(tree)

    raw_tokens: list[tuple[int, str, int, int, int, int]] = []
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type in (tokenize.OP, tokenize.NAME):
            s = idx.char_pos_from_tok(tok.start[0], tok.start[1])
            e = idx.char_pos_from_tok(tok.end[0], tok.end[1])
            raw_tokens.append((tok.type, tok.string, s, e, tok.start[0], tok.start[1]))

    candidates: list[tuple[str, int, int, str, str, str, str]] = []

    def _add(line: int, col: int, op: str, start: int, end: int, replacement: str) -> None:
        old_text = source[start:end]
        mutated = source[:start] + replacement + source[end:]
        candidates.append((file_path, line, col, op, old_text, replacement, mutated))

    for node in ast.walk(tree):
        if not hasattr(node, "lineno") or not hasattr(node, "end_lineno"):
            continue
        lineno = int(node.lineno)
        col_offset = int(node.col_offset)
        end_lineno = int(node.end_lineno)  # type: ignore[arg-type]
        end_col_offset = int(node.end_col_offset)  # type: ignore[arg-type]

        if isinstance(node, ast.Constant):
            if id(node) in doc_ids or id(node) in fstr_ids:
                continue
            if not _all_lines_added(lineno, end_lineno, added_lines):
                continue
            s, e = idx.span(lineno, col_offset, end_lineno, end_col_offset)
            if isinstance(node.value, bool):
                _add(lineno, col_offset, "bool_flip", s, e, "False" if node.value else "True")
            elif isinstance(node.value, int):
                _add(lineno, col_offset, "num_inc", s, e, str(node.value + 1))
                _add(lineno, col_offset, "num_dec", s, e, str(node.value - 1))
            elif isinstance(node.value, str) and node.value != "" and id(node) not in re_str_ids:
                orig = source[s:e]
                if "\\" not in orig and "\\" not in node.value:
                    _add(lineno, col_offset, "str_const", s, e, f'"x" + {orig}')

        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            if not _all_lines_added(lineno, lineno, added_lines):
                continue
            s, _ = idx.span(lineno, col_offset, end_lineno, end_col_offset)
            if source[s : s + 4] == "not ":
                _add(lineno, col_offset, "not_remove", s, s + 4, "")
            elif source[s : s + 3] == "not":
                _add(lineno, col_offset, "not_remove", s, s + 3, "")

        elif isinstance(node, ast.Compare):
            operands = [node.left, *node.comparators]
            for prev, op_node, nxt in zip(operands[:-1], node.ops, operands[1:]):
                pair = _CMP_MAP.get(type(op_node))
                if pair is None:
                    continue
                _, prev_e = idx.span(prev.lineno, prev.col_offset, prev.end_lineno, prev.end_col_offset)  # type: ignore[arg-type]
                nxt_s, _ = idx.span(nxt.lineno, nxt.col_offset, nxt.end_lineno, nxt.end_col_offset)  # type: ignore[arg-type]
                found = _find_op_token_span(raw_tokens, idx, prev_e, nxt_s, pair[0])
                if found is None:
                    continue
                os_, oe, oln, ocol = found
                if oln in added_lines:
                    _add(oln, ocol, "cmp_flip", os_, oe, pair[1])

        elif isinstance(node, ast.BoolOp):
            op_word = "and" if isinstance(node.op, ast.And) else "or"
            rep_word = "or" if op_word == "and" else "and"
            for v1, v2 in zip(node.values[:-1], node.values[1:]):
                _, v1_e = idx.span(v1.lineno, v1.col_offset, v1.end_lineno, v1.end_col_offset)  # type: ignore[arg-type]
                v2_s, _ = idx.span(v2.lineno, v2.col_offset, v2.end_lineno, v2.end_col_offset)  # type: ignore[arg-type]
                found = _find_op_token_span(raw_tokens, idx, v1_e, v2_s, op_word)
                if found is None:
                    continue
                os_, oe, oln, ocol = found
                if oln in added_lines:
                    _add(oln, ocol, "and_or", os_, oe, rep_word)

        elif isinstance(node, ast.Return) and node.value is not None:
            if isinstance(node.value, ast.Constant) and node.value.value is None:
                continue
            v = node.value
            if _all_lines_added(v.lineno, v.end_lineno, added_lines):  # type: ignore[arg-type]
                s, e = idx.span(v.lineno, v.col_offset, v.end_lineno, v.end_col_offset)  # type: ignore[arg-type]
                _add(v.lineno, v.col_offset, "ret_none", s, e, "None")

        elif isinstance(node, (ast.If, ast.While, ast.IfExp)):
            t = node.test
            if _all_lines_added(t.lineno, t.end_lineno, added_lines):  # type: ignore[arg-type]
                s, e = idx.span(t.lineno, t.col_offset, t.end_lineno, t.end_col_offset)  # type: ignore[arg-type]
                _add(t.lineno, t.col_offset, "cond_negate", s, e, f"not ({source[s:e]})")

        elif isinstance(node, ast.Raise):
            if _all_lines_added(lineno, end_lineno, added_lines):
                s, e = idx.span(lineno, col_offset, end_lineno, end_col_offset)
                _add(lineno, col_offset, "raise_remove", s, e, "pass")

        elif _is_re_compile(node):
            assert isinstance(node, ast.Call)
            if len(node.args) >= 2:
                prev = node.args[-2]
                last = node.args[-1]
                if _all_lines_added(last.lineno, last.end_lineno, added_lines):  # type: ignore[arg-type]
                    _, prev_e = idx.span(prev.lineno, prev.col_offset, prev.end_lineno, prev.end_col_offset)  # type: ignore[arg-type]
                    _, last_e = idx.span(last.lineno, last.col_offset, last.end_lineno, last.end_col_offset)  # type: ignore[arg-type]
                    _add(last.lineno, last.col_offset, "regex_flag_drop", prev_e, last_e, "")
            else:
                for kw_i, kw in enumerate(node.keywords):
                    if kw.arg == "flags" and _all_lines_added(kw.lineno, kw.end_lineno, added_lines):  # type: ignore[arg-type]
                        _, kw_e = idx.span(kw.lineno, kw.col_offset, kw.end_lineno, kw.end_col_offset)  # type: ignore[arg-type]
                        if kw_i > 0:
                            prev_kw = node.keywords[kw_i - 1]
                            _, p_e = idx.span(prev_kw.lineno, prev_kw.col_offset, prev_kw.end_lineno, prev_kw.end_col_offset)  # type: ignore[arg-type]
                            _add(kw.lineno, kw.col_offset, "regex_flag_drop", p_e, kw_e, "")
                        elif node.args:
                            prev_arg = node.args[-1]
                            _, p_e = idx.span(prev_arg.lineno, prev_arg.col_offset, prev_arg.end_lineno, prev_arg.end_col_offset)  # type: ignore[arg-type]
                            _add(kw.lineno, kw.col_offset, "regex_flag_drop", p_e, kw_e, "")

    candidates.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
    return candidates


def cap_mutants(valid_mutants: list[AutoMutant], cap: int = 60) -> tuple[list[AutoMutant], int]:
    """Deterministically cap valid mutants by taking every k-th element where k = ceil(len / cap)."""
    total_valid = len(valid_mutants)
    if total_valid > cap:
        k = math.ceil(total_valid / cap)
        return valid_mutants[::k], k
    return list(valid_mutants), 1


def generate_auto_mutants(
    agent_image: str,
    patch_text: str,
    log_cmd: Callable[[list[str]], None],
    *,
    cap: int = 60,
) -> tuple[list[AutoMutant], dict[str, object]]:
    """Generate, AST-validate, and deterministically cap automatic mutants for added lines."""
    added_map = parse_added_lines(patch_text)
    py_files = sorted(f for f in added_map if f.endswith(".py") and added_map[f])
    if not py_files:
        return [], {"generated": 0, "invalid": 0, "valid": 0, "cap": cap, "k": 1, "selected": 0}

    post_files = fetch_post_patch_files(agent_image, patch_text, py_files, log_cmd)
    all_raw: list[tuple[str, int, int, str, str, str, str]] = []
    for f in py_files:
        src = post_files.get(f, "")
        if not src:
            continue
        all_raw.extend(generate_candidates_for_file(f, src, added_map[f]))

    all_raw.sort(key=lambda item: (item[0], item[1], item[2], item[3]))

    valid_mutants: list[AutoMutant] = []
    invalid_count = 0
    op_counts: dict[str, dict[str, int]] = {}
    for f, ln, col, op, old_t, new_t, mutated_src in all_raw:
        op_entry = op_counts.setdefault(op, {"generated": 0, "invalid": 0, "valid": 0})
        op_entry["generated"] += 1
        try:
            ast.parse(mutated_src)
            is_valid = True
        except SyntaxError:
            is_valid = False
            invalid_count += 1
            op_entry["invalid"] += 1
            continue
        op_entry["valid"] += 1
        stem = f.rsplit("/", 1)[-1].removesuffix(".py")
        mid = f"auto_{len(valid_mutants) + 1:03d}_{op}_{stem}_L{ln}_C{col}"
        valid_mutants.append(
            AutoMutant(
                id=mid,
                operator=op,
                file=f,
                line=ln,
                col=col,
                old_text=old_t,
                new_text=new_t,
                mutated_source=mutated_src,
                valid=is_valid,
            )
        )

    total_valid = len(valid_mutants)
    selected, k = cap_mutants(valid_mutants, cap=cap)

    stats: dict[str, object] = {
        "generated": len(all_raw),
        "invalid": invalid_count,
        "valid": total_valid,
        "cap": cap,
        "k": k,
        "selected": len(selected),
        "op_counts": op_counts,
    }
    return selected, stats
