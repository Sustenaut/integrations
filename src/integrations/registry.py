"""The registry: one JSON file per plugin, the classes their operations
belong to, and the hosts that are not providers.

A file whose name starts with `_` is not a plugin: it holds record rules that
plugins share through `"record": {"extends": "_name"}` (`record()`)."""

from __future__ import annotations

import functools
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

HERE = Path(__file__).resolve().parent
PLUGINS = HERE / "plugins"
SCHEMAS = HERE / "schemas"


@dataclass(frozen=True)
class Plugin:
    id: str
    provider: str
    use: str
    operations: tuple[dict[str, str], ...]
    setup: tuple[str, ...]
    detect: dict[str, list[str]]
    programs: tuple[dict[str, Any], ...] = ()

    @property
    def manual(self) -> bool:
        """A plugin with no signatures: nothing in code shows it is used."""
        return not any(self.detect.values())


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def plugins() -> dict[str, Plugin]:
    found = {}
    for path in plugin_files():
        data = load(path)
        found[data["id"]] = Plugin(data["id"], data["provider"], data["use"],
                                   tuple(data["operations"]), tuple(data["setup"]),
                                   data["detect"], _programs_of(data))
    return found


def _programs_of(data: dict) -> tuple[dict[str, Any], ...]:
    """A plugin file's `program`: one, or a list of them, or none."""
    given = data.get("program", [])
    return tuple(given) if isinstance(given, list) else (given,)


def plugin_files() -> list[Path]:
    """The plugins' files, without the shared ones (`_name.json`)."""
    return [p for p in sorted(PLUGINS.glob("*.json")) if not p.name.startswith("_")]


# What a plugin with no record block records: nothing but the default secrets.
SECRET_HEADERS = ("Authorization", "Proxy-Authorization", "Cookie", "Set-Cookie")
MATCH = {"url": "scheme+host+path+sorted-query", "body": "json", "graphql": None}


def _merge(base: dict, extra: dict) -> dict:
    """`extra` over `base`, shallow per field: lists are joined, objects merged,
    anything else replaced."""
    merged = dict(base)
    for key, value in extra.items():
        if key == "extends":
            continue
        old = merged.get(key)
        if isinstance(old, list) and isinstance(value, list):
            merged[key] = old + [v for v in value if v not in old]
        elif isinstance(old, dict) and isinstance(value, dict):
            merged[key] = _merge(old, value)
        else:
            merged[key] = value
    return merged


def _record_block(name: str, seen: tuple[str, ...] = ()) -> dict:
    if name in seen:
        raise ValueError(f"record rules extend themselves: {' -> '.join((*seen, name))}")
    path = PLUGINS / f"{name}.json"
    if not path.exists():
        raise ValueError(f"no plugin or shared record rules {name}")
    block = load(path).get("record") or {}
    if "extends" in block:
        return _merge(_record_block(block["extends"], (*seen, name)), block)
    return block


def record(plugin_id: str | None) -> dict:
    """The record rules of `plugin_id`, its `extends` merged, every field there:
    `keep_headers`, `volatile` (`headers`, `json`, `values`), `secret`
    (`headers`, `json`, `query`, `form`, `env`), `match` (`url`, `body`, `graphql`),
    `narrow` (`repositories`, `names`), `customers` and `env`, the variables a program call is matched by. A plugin with no record block, or no plugin, gets the defaults:
    nothing kept, nothing volatile, the usual credential headers secret."""
    rules = {"keep_headers": [], "volatile": {"headers": [], "json": [], "values": {}},
             "secret": {"headers": list(SECRET_HEADERS), "json": [], "query": [], "form": [], "env": []},
             "match": dict(MATCH), "narrow": {}, "customers": None, "env": []}
    if plugin_id and not plugin_id.startswith("_") and (PLUGINS / f"{plugin_id}.json").exists():
        rules = _merge(rules, _record_block(plugin_id))
    return rules


@functools.lru_cache(maxsize=4)
def _secret_env(directory: Path) -> tuple[str, ...]:
    names = [n for path in sorted(directory.glob("*.json"))
             for n in (load(path).get("record") or {}).get("secret", {}).get("env", [])]
    return tuple(sorted(set(names)))


def secret_env() -> tuple[str, ...]:
    """Every variable some plugin's `record.secret.env` names: one plugin's secret is no
    argument of another's program."""
    return _secret_env(PLUGINS)


# --- programs -----------------------------------------------------------------

_TOKEN = re.compile(r"\([^()]*\)|\*|[^()*]+|[()]")


def _word(token: str) -> str:
    """One word of an argv pattern as a regex for one argument: `*` is any text in
    it, `(a|b)` either, each of them a pattern too; anything else is itself."""
    out = ""
    for part in _TOKEN.findall(token):
        if part == "*":
            out += r"[^\0]*"
        elif part.startswith("(") and part.endswith(")") and len(part) > 1:
            out += "(?:" + "|".join(_word(p) for p in part[1:-1].split("|")) + ")"
        else:
            out += re.escape(part)
    return out


@functools.lru_cache(maxsize=None)
def argv_regex(pattern: str, whole: bool = True) -> re.Pattern[str]:
    """An argv pattern, such as `api -X (PUT|POST) *`, as a regex for the arguments
    each followed by a NUL. `**` is any arguments, and so is a last `*`. Not `whole`:
    a pattern the arguments start with, whose last `*` is one argument."""
    tokens, out = pattern.split(), ""
    for i, token in enumerate(tokens):
        if token == "**" or (whole and token == "*" and i == len(tokens) - 1):
            out += r"(?:[^\0]*\0)*"
        else:
            out += _word(token) + r"\0"
    return re.compile(out + (r"\Z" if whole else ""))


def argv_matches(pattern: str, words: Sequence[str]) -> bool:
    return bool(argv_regex(pattern).match("".join(w + "\0" for w in words)))


@functools.lru_cache(maxsize=4)
def _programs(directory: Path) -> dict[str, tuple[str, dict[str, Any]]]:
    found: dict[str, tuple[str, dict[str, Any]]] = {}
    for path in sorted(directory.glob("*.json")):
        if path.name.startswith("_"):
            continue
        data = load(path)
        operations = {o["name"]: o for o in data.get("operations", [])}
        for program in _programs_of(data):
            if program["name"] in found:
                raise ValueError(f"{program['name']} is {found[program['name']][0]}'s and {data['id']}'s program")
            found[program["name"]] = (data["id"], {**program, "registered": operations})
    return found


def programs() -> dict[str, tuple[str, dict[str, Any]]]:
    """Each program a plugin declares, by name: the plugin's id and the program. A
    program is one plugin's."""
    return _programs(PLUGINS)


def program_name(argv0: str) -> str:
    """A program's name, from argv[0] however it was written."""
    return os.path.basename(argv0)


def program_call(argv: Sequence[str], operation: str | None = None) -> tuple[str, dict[str, Any]] | None:
    """The plugin an argv is a call of, and the first row of its program's
    operations that matches: `operation`, and `timeout`, `secret_input`, `repeatable`
    and `local` (the last two are the operation's). `operation` is what the caller says
    it is, taken where the row names it in `also`. None when no row matches: it is
    undeclared."""
    owner = programs().get(program_name(argv[0])) if argv else None
    if owner is None:
        return None
    plugin, program = owner
    text = "".join(w + "\0" for w in argv[1:])
    options, left = program.get("options", []), True
    while left:
        left = False
        for pattern in options:
            m = argv_regex(pattern, whole=False).match(text)
            if m and m.end():
                text, left = text[m.end():], True
    for row in program["operations"]:
        patterns = row["argv"] if isinstance(row["argv"], list) else [row["argv"]]
        if any(argv_regex(p).match(text) for p in patterns):
            said = operation if operation in row.get("also", ()) else row["operation"]
            registered = program["registered"][said]
            return plugin, {"timeout": registered.get("timeout"), "secret_input": False, "input": (), **row, "operation": said,
                            "words": text,
                            "repeatable": registered.get("repeatable", False), "local": registered.get("local", False)}
    return None


# An argument that names standard input.
NAMES_INPUT = re.compile(r"(^|[=@])-$|(^|[=@/])dev/stdin$")


def reads_input(argv: Sequence[str]) -> bool:
    """Whether a run of `argv` reads its standard input, as the real program would: its
    row says so (`secret_input`, `input`) or an argument names it. One no row matches reads none."""
    called = program_call(argv)
    if called is None:
        return False
    row = called[1]
    if row["secret_input"] or row["input"] is True or any(NAMES_INPUT.search(w) for w in argv[1:]):
        return True
    return any(argv_regex(p).match(row["words"]) for p in row["input"])


def classes() -> dict[str, dict[str, str]]:
    return load(HERE / "classes.json")


def not_providers() -> dict[str, list[str]]:
    """What the scan never counts as an unregistered provider."""
    return load(HERE / "not-providers.json")


def program_exceptions() -> list[dict[str, Any]]:
    """The files that run a declared program outside `Caller.run` by design: each
    exception's name, the package (a pyproject.toml's name) it is in, and its paths."""
    return load(HERE / "program-exceptions.json")
