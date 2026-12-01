"""Where a file runs a program: the calls of subprocess (and os, asyncio) in Python, of
child_process in JavaScript, and Rust's Command::new, with the program each names.

Python is read as a tree: a program is the first word of the call's list or text, or of
the list a name in the call was given. JavaScript and Rust are read as text. A call whose
program is not written there (an argv handed in) is not found: the scan sees what the code
says, and the rule is for what it says.
"""

from __future__ import annotations

import ast
import re
from pathlib import PurePosixPath
from typing import Iterator

SUBPROCESS = {"run", "Popen", "call", "check_call", "check_output", "getoutput", "getstatusoutput"}
OS = {"system", "popen", "execv", "execve", "execvp", "execvpe", "execl", "execlp", "spawnv", "spawnvp", "posix_spawn"}
ASYNCIO = {"create_subprocess_exec", "create_subprocess_shell"}
MODULES = {"subprocess": SUBPROCESS, "os": OS, "asyncio": ASYNCIO}
JS_SUFFIXES = {".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".mts", ".cts"}
JS_RUN = re.compile(r"""(?:(?<![\w$.])|\b(?:child_process|childProcess|cp)\.)(?:spawn|spawnSync|exec|execSync|execFile|execFileSync)\s*\(\s*["'`]([^"'`\s]+)""")
RUST_RUN = re.compile(r'\bCommand::new\(\s*"([^"\s]+)"')
RUST_TESTS = re.compile(r"^\s*#\[cfg\(test\)\]", re.M)
COMMENT = re.compile(r"\s*(?://|/\*|\*)")
TEST_PARTS = {"tests", "test", "__tests__", "spec"}


def is_test(relative: str) -> bool:
    """A suite's own file: it runs programs to set its scenarios up."""
    path = PurePosixPath(relative)
    return (bool(TEST_PARTS & set(path.parts[:-1])) or path.name in ("conftest.py", "build.rs")
            or bool(re.search(r"(?:^test_.*\.py$)|(?:\.(?:test|spec|steps)\.\w+$)", path.name)))


def runs(relative: str, text: str) -> Iterator[tuple[int, str]]:
    """Each program `text` runs, as its line and its name."""
    suffix = PurePosixPath(relative).suffix
    if suffix == ".py":
        yield from _python(text)
    elif suffix in JS_SUFFIXES and "child_process" in text:
        yield from _matches(JS_RUN, text)
    elif suffix == ".rs":
        tests = RUST_TESTS.search(text)
        yield from _matches(RUST_RUN, text[:tests.start()] if tests else text)


def _matches(pattern: re.Pattern[str], text: str) -> Iterator[tuple[int, str]]:
    for m in pattern.finditer(text):
        start = text.rfind("\n", 0, m.start()) + 1
        if not COMMENT.match(text[start:m.start() + 1]):
            yield text.count("\n", 0, m.start()) + 1, PurePosixPath(m.group(1)).name


def _python(text: str) -> Iterator[tuple[int, str]]:
    if not any(module in text for module in MODULES):
        return
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return
    found = _Runs(tree)
    found.visit(tree)
    yield from found.found


class _Runs(ast.NodeVisitor):
    def __init__(self, tree: ast.Module):
        self.found: list[tuple[int, str]] = []
        self.imported = {alias.asname or alias.name for node in ast.walk(tree)
                         if isinstance(node, ast.ImportFrom) and node.module in MODULES
                         for alias in node.names if alias.name in MODULES[node.module]}
        self.scopes: list[dict[str, list[ast.expr]]] = [_assigned(tree)]

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:  # noqa: N802 - ast's name
        self.scopes.append(_assigned(node))
        self.generic_visit(node)
        self.scopes.pop()

    visit_AsyncFunctionDef = visit_FunctionDef  # type: ignore[assignment]  # noqa: N815

    def visit_Call(self, node: ast.Call) -> None:  # noqa: N802
        if self._runs(node.func):
            given = node.args[0] if node.args else next((k.value for k in node.keywords if k.arg == "args"), None)
            name = self._program(given) if given is not None else None
            if name:
                self.found.append((node.lineno, PurePosixPath(name).name))
        self.generic_visit(node)

    def _runs(self, func: ast.expr) -> bool:
        if isinstance(func, ast.Name):
            return func.id in self.imported
        return (isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name)
                and func.attr in MODULES.get(func.value.id, ()))

    def _program(self, value: ast.expr, depth: int = 0) -> str | None:
        """The program a call's first argument names, None when it is not written there."""
        if depth > 4:
            return None
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            return (value.value.split() or [None])[0]
        if isinstance(value, ast.JoinedStr) and value.values:
            first = value.values[0]
            text = first.value if isinstance(first, ast.Constant) else ""
            return text.split()[0] if len(text.split()) > 1 or text.endswith(" ") and text.strip() else None
        if isinstance(value, (ast.List, ast.Tuple)) and value.elts:
            return self._program(value.elts[0], depth + 1)
        if isinstance(value, ast.BinOp) and isinstance(value.op, ast.Add):
            return self._program(value.left, depth + 1)
        if isinstance(value, ast.BoolOp):
            return next((p for v in value.values if (p := self._program(v, depth + 1))), None)
        if isinstance(value, ast.Call):
            if isinstance(value.func, ast.Attribute) and value.func.attr == "which" and value.args:
                return self._program(value.args[0], depth + 1)
            return None
        if isinstance(value, ast.Name):
            for scope in reversed(self.scopes):
                for given in scope.get(value.id, ()):
                    if found := self._program(given, depth + 1):
                        return found
        return None


def _assigned(scope: ast.AST) -> dict[str, list[ast.expr]]:
    """What each name in a scope is given, those of the functions inside it aside."""
    out: dict[str, list[ast.expr]] = {}
    left = list(ast.iter_child_nodes(scope))
    while left:
        node = left.pop(0)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    out.setdefault(target.id, []).append(node.value)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
            out.setdefault(node.target.id, []).append(node.value)
        left += ast.iter_child_nodes(node)
    return out
