"""Where a file runs a program: the calls of subprocess (and os, asyncio) in Python, of
child_process in JavaScript, and Rust's Command::new, with the program each names.

Python is read as a tree: a program is the first word of the call's list or text, or of
the list a name in the call was given. JavaScript and Rust are read as text. A call whose
program is not written there (an argv handed in) is not found by `runs`: the scan sees what
the code says, and the rule is for what it says.

`starts` says more, for who asks which programs a file needs (pubdep's cublets record): what a
Caller runs, a program that an argument, a default or `python -m` names, and that a call starts
one which is named nowhere in the file.
"""

from __future__ import annotations

import ast
import re
import sys
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Iterator

SUBPROCESS = {"run", "Popen", "call", "check_call", "check_output", "getoutput", "getstatusoutput"}
OS = {"system", "popen", "execv", "execve", "execvp", "execvpe", "execl", "execlp", "spawnv", "spawnvp", "posix_spawn"}
ASYNCIO = {"create_subprocess_exec", "create_subprocess_shell"}
MODULES = {"subprocess": SUBPROCESS, "os": OS, "asyncio": ASYNCIO}
JS_SUFFIXES = {".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".mts", ".cts"}
JS_RUN = re.compile(r"""(?:(?<![\w$.])|\b(?:child_process|childProcess|cp)\.)(?:spawn|spawnSync|exec|execSync|execFile|execFileSync)\s*\(\s*["'`]([^"'`\s]+)""")
RUST_RUN = re.compile(r'\bCommand::new\(\s*(?:"([^"\s]+)")?')
RUST_TESTS = re.compile(r"^\s*#\[cfg\(test\)\]", re.M)
PLUGIN = re.compile(r"[a-z0-9-]+\.[a-z0-9-]+")
COMMENT = re.compile(r"\s*(?://|/\*|\*)")
TEST_PARTS = {"tests", "test", "__tests__", "spec"}


def is_test(relative: str) -> bool:
    """A suite's own file: it runs programs to set its scenarios up."""
    path = PurePosixPath(relative)
    return (bool(TEST_PARTS & set(path.parts[:-1])) or path.name in ("conftest.py", "build.rs")
            or bool(re.search(r"(?:^test_.*\.py$)|(?:\.(?:test|spec|steps)\.\w+$)", path.name)))


@dataclass(frozen=True)
class Start:
    """A call that starts a program."""

    line: int
    program: str | None  # None where the file doesn't name it
    written: bool = True  # the call itself says it, outside a Caller: the scan's rule is for these


def runs(relative: str, text: str) -> Iterator[tuple[int, str]]:
    """Each program `text` runs outside a Caller, as its line and its name."""
    for start in starts(relative, text):
        if start.written and start.program:
            yield start.line, start.program


def starts(relative: str, text: str) -> Iterator[Start]:
    """Each program `text` starts. In JavaScript, only those a call writes out."""
    suffix = PurePosixPath(relative).suffix
    if suffix == ".py":
        yield from _python(text)
    elif suffix in JS_SUFFIXES and "child_process" in text:
        yield from _matches(JS_RUN, text)
    elif suffix == ".rs":
        tests = RUST_TESTS.search(text)
        yield from _matches(RUST_RUN, text[:tests.start()] if tests else text)


def _matches(pattern: re.Pattern[str], text: str) -> Iterator[Start]:
    for m in pattern.finditer(text):
        start = text.rfind("\n", 0, m.start()) + 1
        if not COMMENT.match(text[start:m.start() + 1]):
            yield Start(text.count("\n", 0, m.start()) + 1, PurePosixPath(m[1]).name if m[1] else None)


def _python(text: str) -> Iterator[Start]:
    if not any(module in text for module in MODULES) and ".run(" not in text:
        return
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return
    yield from _Starts(tree).found()


Function = ast.FunctionDef | ast.AsyncFunctionDef
Scopes = tuple[ast.Module | Function, ...]
Said = tuple[str | None, bool]  # a program, and whether the call itself says it


class _Starts:
    """The calls of a module that start a program, each read where it stands."""

    def __init__(self, tree: ast.Module):
        self.imported = {alias.asname or alias.name for node in ast.walk(tree)
                         if isinstance(node, ast.ImportFrom) and node.module in MODULES
                         for alias in node.names if alias.name in MODULES[node.module]}
        self.assigned: dict[ast.AST, dict[str, list[ast.expr]]] = {}
        self.calls: list[tuple[ast.Call, Scopes]] = []
        self._place(tree, ())

    def _place(self, node: ast.AST, scopes: Scopes) -> None:
        if isinstance(node, (ast.Module, *Function.__args__)):
            scopes = (*scopes, node)
            self.assigned[node] = _assigned(node)
        if isinstance(node, ast.Call):
            self.calls.append((node, scopes))
        for child in ast.iter_child_nodes(node):
            self._place(child, scopes)

    def found(self) -> Iterator[Start]:
        for call, scopes in self.calls:
            through = self._through_caller(call, scopes)
            if through is None and not self._runs(call.func):
                continue
            given = through or (call.args[0] if call.args else _keyword(call, "args"))
            said = self._programs(given, scopes) if given is not None else [(None, False)]
            named = [(name, written and not through) for name, written in said if name]
            # What is run outside a Caller is one program, the first the call says.
            first = next((name for name, written in named if written), None)
            for name in dict.fromkeys(name for name, _ in named):
                yield Start(call.lineno, PurePosixPath(name).name, name == first)
            if not named or (None, True) in said:
                yield Start(call.lineno, None, False)

    def _through_caller(self, call: ast.Call, scopes: Scopes) -> ast.expr | None:
        """The argv of `caller.run(PLUGIN, OPERATION, ARGV)`, whose first argument says a plugin's id."""
        if not (isinstance(call.func, ast.Attribute) and call.func.attr == "run" and len(call.args) > 1):
            return None
        plugin = call.args[0]
        given = self.assigned[scopes[0]].get(plugin.id, []) if isinstance(plugin, ast.Name) else [plugin]
        if any(isinstance(one, ast.Constant) and PLUGIN.fullmatch(str(one.value)) for one in given):
            return call.args[2] if len(call.args) > 2 else _keyword(call, "argv")
        return None

    def _runs(self, func: ast.expr) -> bool:
        if isinstance(func, ast.Name):
            return func.id in self.imported
        return (isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name)
                and func.attr in MODULES.get(func.value.id, ()))

    def _programs(self, value: ast.expr, scopes: Scopes, depth: int = 0) -> list[Said]:
        """The programs an argv may name, (None, False) for one it doesn't, and (None, True)
        for one that is another module's to name."""
        nothing: list[Said] = [(None, False)]
        if depth > 6:
            return nothing
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            return [((value.value.split() or [None])[0], depth <= 4)]
        if isinstance(value, ast.JoinedStr) and value.values:
            first = value.values[0]
            text = str(first.value) if isinstance(first, ast.Constant) else ""
            return [(text.split()[0], depth <= 4)] if len(text.split()) > 1 or text.endswith(" ") and text.strip() else nothing
        if isinstance(value, (ast.List, ast.Tuple)) and value.elts:
            said = self._programs(value.elts[0], scopes, depth + 1)
            if len(value.elts) > 2 and isinstance(value.elts[1], ast.Constant) and value.elts[1].value == "-m":
                return [one for one in said if one[0]] + \
                    [(name and name.split(".")[0], written) for name, written in _later(self._programs(value.elts[2], scopes, depth + 1))]
            return said
        if isinstance(value, ast.Starred):
            return _later(self._programs(value.value, scopes, depth + 1))
        if isinstance(value, ast.BinOp) and isinstance(value.op, ast.Add):
            return self._programs(value.left, scopes, depth + 1)
        if isinstance(value, ast.BoolOp):
            said = [one for v in value.values for one in self._programs(v, scopes, depth + 1)]
            return [one for one in said if one[0]] or nothing
        if isinstance(value, ast.IfExp):
            return _later([one for v in (value.body, value.orelse) for one in self._programs(v, scopes, depth + 1)])
        if isinstance(value, ast.Call):
            name = value.func.attr if isinstance(value.func, ast.Attribute) else getattr(value.func, "id", "")
            if name == "which" and value.args and isinstance(value.func, ast.Attribute):
                return self._programs(value.args[0], scopes, depth + 1)
            if name in ("get", "getenv") and len(value.args) == 2:  # what the environment gives, or else this
                return _later(self._programs(value.args[1], scopes, depth + 1))
            return nothing
        if isinstance(value, ast.Name):
            return self._named(value.id, scopes, depth + 1)
        return nothing

    def _named(self, name: str, scopes: Scopes, depth: int) -> list[Said]:
        """What a name in an argv may say: what it is given in the nearest scope, or what a
        function's callers hand it."""
        for at in range(len(scopes) - 1, -1, -1):
            scope = scopes[at]
            if given := self.assigned[scope].get(name):
                said = [one for value in given for one in self._programs(value, scopes[:at + 1], depth)]
                if any(program for program, _ in said):
                    return said
            if isinstance(scope, Function) and (place := _parameter(scope, name)) is not None:
                return _later(self._handed(scope, name, place, depth))
        return [(None, False)]

    def _handed(self, function: Function, name: str, place: int, depth: int) -> list[Said]:
        """What the calls in this module give a parameter. A function with a public name may
        be called from another module too, which this can't see."""
        said: list[Said] = [] if function.name.startswith("_") else [(None, True)]
        for call, scopes in self.calls:
            attribute = isinstance(call.func, ast.Attribute)
            if (call.func.attr if isinstance(call.func, ast.Attribute) else getattr(call.func, "id", "")) != function.name:
                continue
            bound = attribute and function.args.args[:1] and function.args.args[0].arg in ("self", "cls")
            at = place - 1 if bound else place
            given = call.args[at] if at < len(call.args) else _keyword(call, name)
            said += self._programs(given, scopes, depth) if given is not None else [(None, False)]
        return said or [(None, False)]


def _later(said: list[Said]) -> list[Said]:
    """The same programs, as the call itself doesn't say them."""
    return [(name, not name and written) for name, written in said]


def _keyword(call: ast.Call, name: str) -> ast.expr | None:
    return next((keyword.value for keyword in call.keywords if keyword.arg == name), None)


def _parameter(function: Function, name: str) -> int | None:
    """Where a function takes `name`: its place, or one past every argument for a keyword."""
    names = [argument.arg for argument in (*function.args.posonlyargs, *function.args.args)]
    if name in names:
        return names.index(name)
    return sys.maxsize if name in [argument.arg for argument in function.args.kwonlyargs] else None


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
