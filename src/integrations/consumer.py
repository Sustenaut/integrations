"""A consuming repository's integrations.json: which plugins it uses and where.

The reusable workflow runs from a plain checkout with no packages installed,
so this checks the file's shape by hand. tests/ holds it to
schemas/consumer.schema.json, which is what editors and people read.

The file has a version. Version 2 says so (`"version": 2`); one that names none is
version 1. Every reader takes a file through `upgrade`, whose TRANSFORMS are one step a
version, chained, so a released scan reads a file written for any earlier one, and
`integrations migrate` writes the file at VERSION, which a repository's nightly runs.
"""

from __future__ import annotations

import datetime
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Collection, Mapping

FILE = "integrations.json"
RUNS = {"laptop", "actions"}
MODES = {"required", "advisory"}
ROUTES = {"shim"}
VERSION = 2
KEYS = {1: {"$schema", "uses", "terraform", "own_hosts", "other_hosts", "other_secrets", "exclude"}}
KEYS[2] = KEYS[1] | {"version", "outside_caller"}
USE_KEYS = {1: {"plugin", "paths", "mode", "operations"}, 2: {"plugin", "paths", "mode", "operations", "route"}}
# The last day a repository's exception from the Caller.run rule may hold: by then every
# consumer has moved its programs onto it.
LAST_DAY = datetime.date(2027, 3, 31)
# The last day before this one. Too many runs had not moved by then, so `migrate` gives an
# exception that ends on it the new last day; one that ends on another day keeps it.
RENEWED_FROM = "2026-12-31"
# What github.repo-ops' one operation, `call`, became in version 2.
REPO_OPS = ["settings-read", "settings-write", "secret-set", "release-read", "repo-read"]


class BadConsumer(Exception):
    """integrations.json is missing or not what it should be."""


def glob_regex(pattern: str) -> re.Pattern[str]:
    """A path pattern as a regex: `**` crosses directories, `*` and `?` do
    not, and a pattern ending in `/` means everything under that directory."""
    if pattern.endswith("/"):
        pattern += "**"
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif pattern[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return re.compile(out + r"\Z")


def _v1_to_v2(data: dict) -> dict:
    """Version 1 to 2: the version, and a github.repo-ops use that names the operation
    `call` names what it became."""
    uses = data.get("uses")
    if isinstance(uses, list):
        uses = [_repo_ops_to_v2(u) if isinstance(u, dict) and u.get("plugin") == "github.repo-ops" else u for u in uses]
    return {**{k: v for k, v in data.items() if k == "$schema"}, "version": 2,
            **{k: v for k, v in data.items() if k not in ("$schema", "version")},
            **({"uses": uses} if uses is not None else {})}


def _repo_ops_to_v2(use: dict) -> dict:
    named = use.get("operations")
    if not isinstance(named, list) or "call" not in named:
        return use
    moved = [op for name in named for op in (REPO_OPS if name == "call" else [name])]
    return {**use, "operations": list(dict.fromkeys(moved))}


# Each version's step to the next; a file chains them up to VERSION.
TRANSFORMS: dict[int, Callable[[dict], dict]] = {1: _v1_to_v2}


def version_of(data: dict) -> Any:
    """A file's version: 1 when it names none."""
    return data.get("version", 1)


def upgrade(data: dict) -> dict:
    """The file at VERSION, through each version's transformer in turn. One of a version
    there is no step from comes back as it is, for `parse` to say."""
    while type(version_of(data)) is int and version_of(data) in TRANSFORMS:
        data = TRANSFORMS[version_of(data)](data)
    return data


@dataclass
class OutsideCaller:
    """A repository's exception: `program`, in the file `path`, may be run outside
    `Caller.run` until the day `until`, for the reason it gives."""

    path: str
    program: str
    until: datetime.date

    def covers(self, path: str, program: str) -> bool:
        return (self.path, self.program) == (path, program)


@dataclass
class Use:
    plugin: str
    paths: list[str]
    advisory: bool = False
    shim: bool = False
    operations: list[str] = field(default_factory=list)
    regexes: list[re.Pattern[str]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.regexes = [glob_regex(p) for p in self.paths]

    def covers(self, path: str) -> bool:
        return any(r.match(path) for r in self.regexes)


@dataclass
class Consumer:
    uses: list[Use]
    own_hosts: list[str]
    other_hosts: list[str]
    other_secrets: list[str]
    exclude: list[re.Pattern[str]]
    outside_caller: list[OutsideCaller] = field(default_factory=list)

    def excluded(self, path: str) -> bool:
        return any(r.match(path) for r in self.exclude)


def _strings(value: object, where: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(v, str) and v for v in value):
        raise BadConsumer(f"{where} must be a list of non-empty strings")
    return value


def _reasoned(data: dict, key: str, name: str) -> list[dict]:
    """A list of {name: ..., "reason": ...}: nothing is left out unexplained."""
    entries = data.get(key, [])
    if not isinstance(entries, list):
        raise BadConsumer(f"{key} must be a list")
    for i, entry in enumerate(entries):
        if (not isinstance(entry, dict) or set(entry) != {name, "reason"}
                or not all(isinstance(v, str) and v for v in entry.values())):
            raise BadConsumer(f'{key}[{i}] must be {{"{name}": ..., "reason": ...}}')
    return entries


def _advisory(entry: dict, where: str) -> bool:
    mode = entry.get("mode", "required")
    if mode not in MODES:
        raise BadConsumer(f"{where}.mode must be required or advisory")
    return mode == "advisory"


def renew(data: dict) -> dict:
    """The file with each exception that ends on RENEWED_FROM ending on LAST_DAY. Anything
    that isn't such an exception is left for `parse` to judge."""
    entries = data.get("outside_caller")
    if not isinstance(entries, list):
        return data
    return {**data, "outside_caller": [
        {**e, "until": LAST_DAY.isoformat()} if isinstance(e, dict) and e.get("until") == RENEWED_FROM else e
        for e in entries]}


def _outside_caller(data: dict) -> list[OutsideCaller]:
    entries = data.get("outside_caller", [])
    if not isinstance(entries, list):
        raise BadConsumer("outside_caller must be a list")
    out = []
    for i, entry in enumerate(entries):
        if (not isinstance(entry, dict) or set(entry) != {"path", "program", "until", "reason"}
                or not all(isinstance(v, str) and v for v in entry.values())):
            raise BadConsumer(f'outside_caller[{i}] must be {{"path": ..., "program": ..., "until": ..., "reason": ...}}')
        try:
            until = datetime.date.fromisoformat(entry["until"])
        except ValueError:
            until = None
        if until is None or len(entry["until"]) != 10:
            raise BadConsumer(f"outside_caller[{i}].until must be a day, YYYY-MM-DD")
        if until > LAST_DAY:
            raise BadConsumer(f"outside_caller[{i}].until may be no later than {LAST_DAY}")
        out.append(OutsideCaller(entry["path"], entry["program"], until))
    return out


def _use(use: object, i: int, version: int, known: Collection[str]) -> Use:
    keys = USE_KEYS[version]
    if not isinstance(use, dict) or not {"plugin", "paths"} <= set(use) <= keys:
        optional = ", ".join(sorted(keys - {"plugin", "paths"}))
        raise BadConsumer(f'uses[{i}] must be {{"plugin": ..., "paths": [...]}}, with optional {optional}')
    if use.get("route", "shim") not in ROUTES:
        raise BadConsumer(f"uses[{i}].route may be only shim")
    made = Use(use["plugin"], _strings(use["paths"], f"uses[{i}].paths"), _advisory(use, f"uses[{i}]"),
               "route" in use, _strings(use.get("operations", []), f"uses[{i}].operations"))
    plugin = known.get(made.plugin) if isinstance(known, Mapping) else None
    if plugin is not None:
        registered = {o["name"] for o in plugin.operations}
        if unknown := [o for o in made.operations if o not in registered]:
            raise BadConsumer(f"uses[{i}]: {made.plugin} has no operation {', '.join(unknown)}")
        if made.shim and not plugin.programs:
            raise BadConsumer(f"uses[{i}]: {made.plugin} has no program for a shim to stand in for")
    return made


def parse(data: object, known: Collection[str]) -> Consumer:
    """`known` is the registered plugins' ids, or the plugins by id, whose operations the
    uses are then held to."""
    if not isinstance(data, dict):
        raise BadConsumer("it must be a JSON object")
    version = version_of(data)
    if type(version) is not int or version not in KEYS or ("version" in data and version != VERSION):
        raise BadConsumer(f"version must be {VERSION}")
    if unknown := set(data) - KEYS[version]:
        raise BadConsumer(f"unknown keys: {', '.join(sorted(unknown))}"
                          + (f" (version {VERSION}'s: run `integrations migrate`)"
                             if unknown <= KEYS[VERSION] else ""))
    raw_uses = data.get("uses", [])
    if not isinstance(raw_uses, list):
        raise BadConsumer("uses must be a list")
    for i, use in enumerate(raw_uses):
        _use(use, i, version, set())
    data = upgrade(data)
    uses = [_use(use, i, VERSION, known) for i, use in enumerate(data.get("uses", []))]
    raw_stacks = data.get("terraform", [])
    if not isinstance(raw_stacks, list):
        raise BadConsumer("terraform must be a list")
    for i, stack in enumerate(raw_stacks):
        if not isinstance(stack, dict) or not {"dir", "plugins", "runs"} <= set(stack) <= {"dir", "plugins", "runs", "mode"}:
            raise BadConsumer(f'terraform[{i}] must be {{"dir": ..., "plugins": [...], "runs": [...]}}, with an optional "mode"')
        if not set(_strings(stack["runs"], f"terraform[{i}].runs")) <= RUNS:
            raise BadConsumer(f"terraform[{i}].runs may name only {', '.join(sorted(RUNS))}")
        where = stack["dir"].rstrip("/")
        pattern = "**" if where in ("", ".") else f"{where}/**"
        advisory = _advisory(stack, f"terraform[{i}]")
        uses += [Use(p, [pattern], advisory) for p in _strings(stack["plugins"], f"terraform[{i}].plugins")]
    for use in uses:
        if use.plugin not in known:
            raise BadConsumer(f"{use.plugin} is not a registered plugin")
    return Consumer(
        uses=uses,
        own_hosts=_strings(data.get("own_hosts", []), "own_hosts"),
        other_hosts=[e["host"] for e in _reasoned(data, "other_hosts", "host")],
        other_secrets=[e["name"] for e in _reasoned(data, "other_secrets", "name")],
        exclude=[glob_regex(e["path"]) for e in _reasoned(data, "exclude", "path")],
        outside_caller=_outside_caller(data),
    )


def read(root: Path, known: Collection[str]) -> Consumer:
    path = root / FILE
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise BadConsumer(f"{FILE} is missing: `integrations scan --suggest` drafts one") from None
    except ValueError as e:
        raise BadConsumer(f"it is not JSON: {e}") from None
    return parse(data, known)
