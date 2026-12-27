"""Record and replay: the transports a test runs its calls on, and the one a
process gets when it is given none.

- `Cassette(path)` answers from a recording, `integrations.cassette/1` (or the
  older `{"responses": ...}` format), and raises `NoSnapshot` for a
  call it has no recording of.
- `Recorder(inner, path)` sends through `inner`, keeps every call, and `save()`
  writes them as a cassette, normalised by each plugin's `record` rules
  (`registry.record`): only the headers worth keeping, volatile values as
  placeholders, secrets never.
- `Faulty(inner, rules)` makes calls fail on purpose: no answer, a status, a slow
  answer, a malformed body.
- `current_transport()` is the transport a `Caller` given none uses: the one a
  test harness installed with `use()`, else the one `INTEGRATIONS_MODE` names,
  under the faults `INTEGRATIONS_FAULTS` names; `cassette_reports()` says which
  recorded calls the cassettes it made answered, for a harness to check at exit.
- Each takes programs too (`run()` beside `send()`): a program call is one of the
  cassette's calls, in order with the others. A local operation (its plugin's
  `local`) is never recorded: a replay runs it for real, with the network shut.
- `use_clock()` is the clock, sleep and jitter a `Caller` given none of them uses.

The same in clients/js/src/transports.js, and the vectors in tests/vectors/cassettes/
run on both.

Where cassettes go. A cassette is written (`Recorder.save()`, `promote()`,
`write_cassette()`), and a cassette the environment names is read, only at a path
that resolves, symlinks followed, inside the cassettes directory; anything else
raises `CassettePathError` before a byte is read or written. The cassettes
directory is `INTEGRATIONS_CASSETTES` when it is set, else the directory holding
`INTEGRATIONS_CASSETTE` when that is set, else the directory of the path given
(to the `Recorder` when it is made, or to `promote()` and `write_cassette()`), each
resolved. So `../outside.json` under `INTEGRATIONS_CASSETTES`, or a cassette that is
a symlink out of its directory, is refused.

Programs. A program call's key is its plugin, operation, argv (its program by name),
input and the variables the plugin's `record.env` names; its names and record rules
apply to argv, input and output. A `record.secret.env` variable is written as present
or absent; an input that is a secret is written as the secret placeholder, matches
whatever is sent in its place, and is looked for in everything else written. Where it
ran is not recorded.

Several processes, one scenario. Each integrations-shim is a process of its own, so the
processes of a scenario share its cassette through the directory INTEGRATIONS_SHARED
names (a harness's own, made for one scenario and removed after it): which calls are
answered, which values are bound, how often a fault was met, and, when recording, the
calls and the placeholders so far. Without it each process keeps its own count.

Placeholders. A value that changes between two recordings of the same calls (a
sha, a date, an id, an ETag) is written `⟦integrations:KIND:N⟧`, the same
placeholder wherever the same value is, and a different one for a different
value. On replay each placeholder is answered as a stand-in of its kind, made
from its name (a 40-hex sha, an ISO date, a numeric id, a ghs_ token), and a
stand-in the code sends back is read as its placeholder again, so a sha one call
answers and the next sends matches. Real text holding `⟦integrations:` is written
`⟦integrations:escape⟧`, and read back as it was.

A placeholder first seen in a request is a value the code made itself: on replay
it matches the first value of its kind the code sends there, and from then on is
that value, in the answers and in what the code must send again, as a recorded
value is. A value already another placeholder's matches none.

Names. A recording made against a test org names its repositories for real
(`SustenautTest/rec-pubpr-…-1`) where a scenario says `o/r`: the Recorder's
`names`, and `INTEGRATIONS_NAMES` (a JSON object from each real name to the one
the scenario gives it), are written as the scenario's names wherever they appear
as a whole word, so the cassette, and a replay, only ever see `o/r`. A name may be
a label, `⟦integrations:commit:start⟧` for a commit's real sha: the names are
applied before the volatile patterns, so that sha is written as its label, not as
an ordinary `⟦integrations:sha:N⟧`, and is kept in the cassette's map (`volatile`,
its kind `commit`). A label is replayed as itself, so the code under test is handed
the label for the sha and sends it back, in a URL percent-encoded or not; it is
never loose, and is not escaped where the map knows it (real text holding any other
`⟦integrations:` is escaped as before). Labels are letters, digits, `_` and `-`,
starting with a letter, so one never reads as a numbered placeholder.
"""

from __future__ import annotations

import atexit
import base64
import hashlib
import json
import os
import re
import sys
import time
import warnings
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator
from urllib.parse import quote, unquote_plus

from . import __version__, registry
from .calls import MIN_SECRET, Network, Programs, ProgramRequest, ProgramResult, Request, Response, Transport, environment

FORMAT = "integrations.cassette/1"
# A request body over this many bytes is kept as its digest, and matched by it.
DIGEST_OVER = 64 * 1024
MODE = "INTEGRATIONS_MODE"
CASSETTE = "INTEGRATIONS_CASSETTE"
CASSETTES = "INTEGRATIONS_CASSETTES"
MARKER = "PUBTEST_RUN"
NAMES = "INTEGRATIONS_NAMES"
SEEDED = "INTEGRATIONS_SEEDED"
TEST_ORG, DEFAULT_TEST_ORG = "INTEGRATIONS_TEST_ORG", "SustenautTest"
FAULTS = "INTEGRATIONS_FAULTS"
REPORT = "INTEGRATIONS_CASSETTE_REPORT"
SHARED = "INTEGRATIONS_SHARED"
MODES = ("live", "replay", "record")

RUN = "run"  # a program call's method, in its key: no HTTP method is in lower case
PREFIX = "⟦integrations:"
ESCAPE = "⟦integrations:escape⟧"
SECRET = "⟦integrations:secret⟧"
# A placeholder's name is a number, `?` (any value of its kind), or a label a scenario gave
# a value (`⟦integrations:commit:start⟧`), which is replayed as itself.
LABEL = r"[A-Za-z][A-Za-z0-9_-]*"
PLACEHOLDER = re.compile(rf"⟦integrations:(?:escape|secret|([a-z][a-z0-9-]*):(\d+|\?|{LABEL}))⟧")
# A known value is replaced where it is a whole value or a path segment from this
# long, and inside other text from MIN_INSIDE, so a short one can't hit by chance.
MIN_WHOLE = 4
MIN_INSIDE = 8
# The port nothing listens on (discard's), where a local operation's proxies point.
DEAD = "http://127.0.0.1:9"
# What shuts the network for a local operation in replay: one that reaches out fails.
OFFLINE = {"CARGO_NET_OFFLINE": "true", "npm_config_offline": "true", "UV_OFFLINE": "1", "PIP_NO_INDEX": "1",
           **{name: DEAD for proxy in ("http_proxy", "https_proxy", "all_proxy") for name in (proxy, proxy.upper())},
           "NO_PROXY": "", "no_proxy": "", "GIT_ALLOW_PROTOCOL": "file", "GIT_SSH_COMMAND": "false",
           "GIT_TERMINAL_PROMPT": "0"}

URL = re.compile(r"^([A-Za-z][A-Za-z0-9+.-]*)://([^/?#]*)([^?#]*)(?:\?([^#]*))?(?:#.*)?$")
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?")
HTTP_DATE = re.compile(r"[A-Z][a-z]{2}, \d{2} [A-Z][a-z]{2} \d{4} \d{2}:\d{2}:\d{2} GMT")
SHA = re.compile(r"[0-9a-f]{40}")
TOKEN = re.compile(r"gh[opsur]_[A-Za-z0-9_]+")
DIGITS = re.compile(r"[0-9]+")
# A form body: name=value pairs joined by &, nothing else.
FORM = re.compile(r"[^=&\s{\[]+=[^&\s]*(?:&[^=&\s]+=[^&\s]*)*")
GRAPHQL_NAME = re.compile(r"^\s*(?:query|mutation|subscription)\s+([A-Za-z_][A-Za-z0-9_]*)")
STAND_IN_EPOCH = datetime(2000, 1, 1, tzinfo=timezone.utc)


class NoSnapshot(LookupError):
    """A call the cassette has no recording of. Its message says which, the
    nearest recorded call and how they differ, and how to record it."""


class UnusedCalls(NoSnapshot):
    """Recorded calls the code never made: the code changed, or the cassette is stale."""


class SecretInRecording(ValueError):
    """A secret the recorder saw would be written: the recording is not saved."""


class CassettePathError(ValueError):
    """A cassette path that resolves outside the cassettes directory: nothing is
    read or written there."""


class ModeError(RuntimeError):
    """INTEGRATIONS_MODE asks for something this process may not do."""


# --- values and placeholders --------------------------------------------------

def kind_of(value: Any, default: str = "text") -> str | None:
    """The kind of a volatile value, from its shape; None for one never replaced."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int) or (isinstance(value, float) and value.is_integer()):
        return "id"
    if isinstance(value, float):
        return "number"
    if not isinstance(value, str) or not value:
        return None
    for kind, shape in (("date", ISO_DATE), ("http-date", HTTP_DATE), ("sha", SHA), ("token", TOKEN),
                        ("digits", DIGITS)):
        if shape.fullmatch(value):
            return kind
    return default


def stand_in(kind: str, n: int | str) -> Any:
    """The value a placeholder is replayed as: made from its name alone, of its kind's
    shape, and different for every name. A labelled one is itself."""
    if not isinstance(n, int):
        return _placeholder(kind, n)
    seed = hashlib.sha256(f"integrations:{kind}:{n}".encode()).hexdigest()
    number = 7_000_000_000 + n * 1000 + int(seed[:6], 16) % 1000
    at = STAND_IN_EPOCH + timedelta(days=n, seconds=int(seed[:8], 16) % 86400)
    if kind == "sha":
        return seed[:40]
    if kind in ("token", "secret"):
        return f"ghs_{seed[:36]}"
    if kind == "date":
        return at.strftime("%Y-%m-%dT%H:%M:%SZ")
    if kind == "http-date":
        return format_datetime(at, usegmt=True)
    if kind == "id":
        return number
    if kind == "number":
        return number + 0.5
    if kind == "digits":
        return str(number)
    return f"{kind}-{seed[:12]}"


def text_of(value: Any) -> str:
    """A value as it reads inside text: a URL, a header, a string."""
    return value if isinstance(value, str) else json.dumps(value)


def _placeholder(kind: str, n: int | str) -> str:
    return f"⟦integrations:{kind}:{n}⟧"


def _pieces(text: str) -> list[tuple[bool, str]]:
    """The text split into placeholders (True) and what lies between them."""
    out, at = [], 0
    for m in PLACEHOLDER.finditer(text):
        if m.start() > at:
            out.append((False, text[at:m.start()]))
        out.append((True, m.group(0)))
        at = m.end()
    if at < len(text):
        out.append((False, text[at:]))
    return out


def _sub_outside(text: str, pattern: re.Pattern, fn: Callable[[str], str]) -> str:
    """`pattern` replaced by `fn(match)`, but never inside a placeholder."""
    return "".join(p if held else pattern.sub(lambda m: fn(m.group(0)), p) for held, p in _pieces(text))


def is_label(name: str) -> bool:
    """Whether `name` is a labelled placeholder, `⟦integrations:KIND:LABEL⟧`."""
    m = PLACEHOLDER.fullmatch(name)
    return bool(m and m.group(2) and m.group(2) != "?" and not m.group(2).isdigit())


def label(kind: str, name: str) -> str:
    """The placeholder a scenario's label for a value is: `⟦integrations:commit:start⟧`.
    Raises ValueError for a label that is not a letter, then letters, digits, _ and -."""
    if not re.fullmatch(LABEL, name or "") or not re.fullmatch(r"[a-z][a-z0-9-]*", kind):
        raise ValueError(f'"{name}" is no label: a letter, then letters, digits, _ and -')
    return _placeholder(kind, name)


def _escape(text: str, labels: frozenset[str] | set[str] = frozenset()) -> str:
    """Real text holding the prefix, escaped; a label the map knows is kept as it is."""
    if PREFIX not in text:
        return text
    if not labels:
        return text.replace(PREFIX, ESCAPE)
    keep = re.compile("|".join(re.escape(t) for t in sorted(labels, key=len, reverse=True)))
    out, at = [], 0
    for m in keep.finditer(text):
        out += [text[at:m.start()].replace(PREFIX, ESCAPE), m.group(0)]
        at = m.end()
    out.append(text[at:].replace(PREFIX, ESCAPE))
    return "".join(out)


def names_from(env: dict[str, str] | None = None) -> dict[str, str]:
    """INTEGRATIONS_NAMES: a JSON object from each real name a recording meets to the
    name the scenario gives it; {} when it is not set. Raises ValueError when it is
    not such an object."""
    env = os.environ if env is None else env
    raw = env.get(NAMES)
    if not raw:
        return {}
    try:
        names = json.loads(raw)
    except ValueError:
        names = None
    if not isinstance(names, dict) or not all(isinstance(k, str) and k and isinstance(v, str)
                                              for k, v in names.items()):
        raise ValueError(f"{NAMES} is a JSON object from each real name to the scenario's, not {raw!r}")
    return names


def _underscored(names: dict[str, str]) -> dict[str, str]:
    """`names`, and each real repository name's form with `_` for `-` as the scenario's
    name's, as code makes an identifier of a name (a variable's, a JSON key): never a
    label's, an org's or a slug's, nor one another name already says."""
    more = {}
    for real, said in names.items():
        if "-" in real and "/" not in real and not is_label(said) and _is_repository(real, names):
            more.setdefault(real.replace("-", "_"), said.replace("-", "_"))
    return {**more, **names}


def _is_repository(real: str, names: dict[str, str]) -> bool:
    return any("/" in k and k.split("/", 1)[1] == real for k in names)


def _renamer(names: dict[str, str]) -> Callable[[str], str] | None:
    """Each real name in `names`, where it is a whole word (not inside a longer name),
    as the scenario's, and a repository's with `_` for `-` as the scenario's so written;
    the longest first."""
    names = {k: v for k, v in _underscored(names).items() if k != v}
    if not names:
        return None
    pattern = re.compile(r"(?<![A-Za-z0-9_.-])(?:" + "|".join(
        re.escape(k) for k in sorted(names, key=lambda k: (-len(k), k))) + r")(?![A-Za-z0-9_-])")
    return lambda text: _sub_outside(text, pattern, lambda v: names[v])


class _Map:
    """Values to placeholders, for one cassette. The writer's assigns them to real
    values as it meets them; the reader's knows each placeholder's stand-in and reads
    a stand-in back as it, and any other volatile value as `⟦integrations:KIND:?⟧`."""

    rename: Callable[[str], str] | None = None

    def __init__(self) -> None:
        self.known: dict[str, str] = {}  # a value's text -> its placeholder
        self.labels: set[str] = set()  # the labelled placeholders, which text keeps as they are
        self._inside: re.Pattern | None = None

    def known_text(self, text: str) -> str | None:
        return self.known.get(text) if len(text) >= MIN_WHOLE else None

    def inside(self) -> re.Pattern | None:
        if self._inside is None:
            long = sorted((k for k in self.known if len(k) >= MIN_INSIDE), key=lambda k: (-len(k), k))
            self._inside = re.compile("|".join(re.escape(k) for k in long)) if long else re.compile(r"(?!)")
        return self._inside

    def _learnt(self) -> None:
        self._inside = None


class _Writer(_Map):
    def __init__(self, names: dict[str, str] | None = None) -> None:
        super().__init__()
        self.rename = _renamer(names or {})
        self.labels = {v for v in (names or {}).values() if is_label(v)}
        self.by_value: dict[str, str] = {}
        self.entries: dict[str, dict[str, str]] = {}
        self.counts: dict[str, int] = {}
        self.secrets: dict[str, str] = {}  # a secret value -> where it was seen
        self.salt = os.urandom(16).hex()
        self.hidden: dict[str, str] = {}  # another process's secret, salted and hashed -> its placeholder
        self.seen: list[dict] = []  # the secrets other processes saw: length, digest, where

    def _hash(self, text: str) -> str:
        return hashlib.sha256((self.salt + text).encode()).hexdigest()

    def state(self) -> dict:
        """What the next process of the scenario needs to go on with this map. It is kept
        in the harness's own directory, never in a cassette; a secret is in it only as
        its length and a salted hash."""
        values = [[json.loads(k), name] for k, name in self.by_value.items() if self.entries[name]["kind"] != "secret"]
        hidden = {self._hash(canonical(json.loads(k))): name for k, name in self.by_value.items() if self.entries[name]["kind"] == "secret"}
        seen = [{"length": len(v), "digest": self._hash(v), "where": where} for v, where in self.secrets.items()]
        return {"salt": self.salt, "entries": self.entries, "counts": self.counts, "values": values,
                "hidden": {**self.hidden, **hidden}, "seen": self.seen + [e for e in seen if e not in self.seen]}

    def restore(self, state: dict) -> None:
        self.salt, self.entries, self.counts = state["salt"], dict(state["entries"]), dict(state["counts"])
        self.hidden, self.seen = dict(state["hidden"]), list(state["seen"])
        for value, name in state["values"]:
            self.by_value[json.dumps(value)] = name
            self.known.setdefault(text_of(value), name)
        self._learnt()

    def told(self, value: str) -> bool:
        """Whether `value` is a secret, one seen here or in another process."""
        return value in self.secrets or self._hash(value) in {e["digest"] for e in self.seen}

    def leaked(self, text: str) -> str | None:
        """Where a secret another process saw was seen, if it is in `text`."""
        for length in sorted({e["length"] for e in self.seen}):
            found = {e["digest"]: e["where"] for e in self.seen if e["length"] == length}
            for at in range(len(text) - length + 1):
                where = found.get(self._hash(text[at:at + length]))
                if where:
                    return where
        return None

    def labelled(self, text: str, where: str) -> None:
        """Each label in `text` is in the cassette's map, first seen at `where`."""
        for m in PLACEHOLDER.finditer(text):
            if m.group(0) in self.labels and m.group(0) not in self.entries:
                self.entries[m.group(0)] = {"kind": m.group(1), "first": where}

    def volatile(self, value: Any, kind: str, where: str) -> str:
        key = json.dumps(value)
        if key not in self.by_value and kind == "secret" and self.hidden:
            told = self.hidden.get(self._hash(canonical(value)))
            if told:
                self.by_value[key] = told
        if key not in self.by_value:
            self.counts[kind] = self.counts.get(kind, 0) + 1
            name = _placeholder(kind, self.counts[kind])
            self.by_value[key] = name
            self.entries[name] = {"kind": kind, "first": where}
            if kind != "secret" and text_of(value) not in self.known:
                self.known[text_of(value)] = name
            self._learnt()
        return self.by_value[key]

    def secret(self, value: Any, side: str, where: str) -> str:
        self.saw_secret(value, where)
        if side == "request" or value is None:
            return SECRET
        return self.volatile(["secret", value], "secret", where)

    def saw_secret(self, value: Any, where: str) -> None:
        if isinstance(value, (dict, list)):
            for v in value.values() if isinstance(value, dict) else value:
                self.saw_secret(v, where)
            return
        if value is None or isinstance(value, bool):
            return
        text = text_of(value)
        if len(text) >= MIN_SECRET:
            self.secrets.setdefault(text, where)


class _Reader(_Map):
    def __init__(self, volatile: dict[str, dict]) -> None:
        super().__init__()
        self.values: dict[str, Any] = {}  # a placeholder -> its stand-in, or the value it was bound to
        self.raw = False  # True: a volatile value no placeholder stands for is left as it is
        for name, entry in volatile.items():
            m = PLACEHOLDER.fullmatch(name)
            if not m or not m.group(1) or m.group(2) == "?":
                continue
            if is_label(name):
                self.labels.add(name)
            value = stand_in(m.group(1), int(m.group(2)) if m.group(2).isdigit() else m.group(2))
            self.values[name] = value
            self.known[text_of(value)] = name

    def volatile(self, value: Any, kind: str, where: str) -> Any:
        known = self.known.get(text_of(value))
        if known:
            return known
        return value if self.raw else _placeholder(kind, "?")

    def raw_copy(self) -> _Reader:
        """The same map, leaving a volatile value it does not know as it is."""
        other = _Reader({})
        other.values, other.known, other.labels, other.raw = self.values, self.known, self.labels, True
        return other

    def bind(self, name: str, value: Any) -> None:
        """`name` is `value` from now on: its stand-in no longer stands for it."""
        old = self.values.get(name)
        if old is not None and self.known.get(text_of(old)) == name:
            del self.known[text_of(old)]
        self.values[name] = value
        self.known[text_of(value)] = name
        self._learnt()

    def secret(self, value: Any, side: str, where: str) -> str:
        return SECRET

    def fill_text(self, text: str) -> str:
        """Placeholders in recorded text as their stand-ins, the escape as it was."""
        def one(m: re.Match) -> str:
            if m.group(0) == ESCAPE:
                return PREFIX
            return text_of(self.stand_in(m.group(0)))
        return PLACEHOLDER.sub(one, text)

    def stand_in(self, name: str) -> Any:
        if name in self.values:
            return self.values[name]
        m = PLACEHOLDER.fullmatch(name)
        kind = m.group(1) if m and m.group(1) else "secret"
        n: int | str = 0
        if m and m.group(2) and m.group(2) != "?":
            n = int(m.group(2)) if m.group(2).isdigit() else m.group(2)
        return stand_in(kind, n)

    def fill(self, value: Any) -> Any:
        if isinstance(value, dict):
            return {k: self.fill(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.fill(v) for v in value]
        if isinstance(value, str):
            if PLACEHOLDER.fullmatch(value) and value != ESCAPE:
                return self.stand_in(value)
            return self.fill_text(value)
        return value


# --- JSONPath-lite --------------------------------------------------------------

def parse_path(text: str) -> list[tuple[str, str]]:
    """`$.a.b`, `$..key`, `$.a[*].b`, `$.a.*` as steps: ("child", name),
    ("any", name) for a name at any depth, ("index", "*")."""
    steps, rest = [], text[1:] if text.startswith("$") else text
    for m in re.finditer(r"\.\.([A-Za-z0-9_*-]+)|\.([A-Za-z0-9_*-]+)|\[\*\]", rest):
        if m.group(1):
            steps.append(("any", m.group(1)))
        elif m.group(2):
            steps.append(("child", m.group(2)))
        else:
            steps.append(("index", "*"))
    return steps


def path_matches(steps: list[tuple[str, str]], path: list) -> bool:
    if not steps:
        return not path
    how, name = steps[0]
    if how == "index":
        return bool(path) and isinstance(path[0], int) and path_matches(steps[1:], path[1:])
    if how == "child":
        return bool(path) and (name == "*" or path[0] == name) and path_matches(steps[1:], path[1:])
    return any((name == "*" or path[i] == name) and path_matches(steps[1:], path[i + 1:]) for i in range(len(path)))


def _dotted(path: list) -> str:
    return ".".join(str(p) for p in path)


# --- normalising ----------------------------------------------------------------

class _Normaliser:
    """One plugin's rules, applied with a map: to a recorded call (the writer's
    map) or to a request made on replay (the reader's)."""

    def __init__(self, rules: dict, values: _Map):
        self.rules, self.map = rules, values
        self.volatile_paths = [parse_path(p) for p in rules["volatile"]["json"]]
        self.secret_paths = [parse_path(p) for p in rules["secret"]["json"]]
        self.patterns = [(kind, re.compile(rx)) for kind, rx in rules["volatile"]["values"].items()]
        self.keep = {h.lower(): h for h in rules["keep_headers"]}
        self.volatile_headers = {h.lower() for h in rules["volatile"]["headers"]}
        self.secret_headers = {h.lower() for h in rules["secret"]["headers"]}
        self.secret_query = set(rules["secret"]["query"])
        self.secret_pairs = [re.compile(rf"(?<=[?&]{re.escape(n)}=)[^&#]+") for n in rules["secret"]["query"]]
        self.secret_form = set(rules["secret"].get("form", []))

    def text(self, text: str, where: str) -> str:
        text = _escape(text, self.map.labels)
        if self.map.rename is not None:  # before the volatile patterns: a labelled sha is its label
            text = self.map.rename(text)
            if isinstance(self.map, _Writer) and self.map.labels:
                self.map.labelled(text, where)
        whole = self.map.known_text(text)
        if whole:
            return whole
        text = _sub_outside(text, self.map.inside(), lambda v: self.map.known[v])
        for kind, pattern in self.patterns:
            text = _sub_outside(text, pattern, lambda v, kind=kind: self.map.volatile(v, kind, where))
        return text

    def url(self, url: str, where: str) -> str:
        for token in self.map.labels:  # a label sent back in a URL, percent-encoded or not
            for encoded in (quote(token, safe=":"), quote(token, safe="")):
                url = url.replace(encoded, token)
        m = URL.match(url)
        if not m:
            return self.text(url, where)
        scheme, host, path, query = m.group(1).lower(), m.group(2).lower(), m.group(3) or "/", m.group(4)
        path = "/".join(self.text(segment, where) if segment else "" for segment in path.split("/"))
        pairs = []
        for pair in (query or "").split("&"):
            if not pair:
                continue
            name, eq, value = pair.partition("=")
            if name in self.secret_query:
                value = self.map.secret(value, where.split(".")[2] if where.count(".") >= 2 else "request", where)
            else:
                value = self.text(value, where)
            pairs.append((name, eq, value))
        pairs.sort(key=lambda p: (p[0], p[2]))
        return f"{scheme}://{host}{path}" + ("?" + "&".join(n + e + v for n, e, v in pairs) if pairs else "")

    def headers(self, headers: dict[str, str], side: str, where: str) -> dict[str, str]:
        lower = {name.lower(): value for name, value in headers.items()}
        for name in self.rules["secret"]["headers"]:  # by the rules' names, in their order, in both languages
            if name.lower() in lower:
                self.secret_header(lower[name.lower()], f"{where}.{name}")
        kept: dict[str, str] = {}
        for out in self.rules["keep_headers"]:
            low = out.lower()
            if low in self.secret_headers or low not in lower or out in kept:
                continue
            value = lower[low]
            if low in self.volatile_headers:
                kept[out] = self.map.volatile(value, kind_of(value, "header") or "header", f"{where}.{out}")
            else:
                kept[out] = self.text(value, f"{where}.{out}")
        return kept

    def secret_header(self, value: str, where: str) -> None:
        if isinstance(self.map, _Writer):
            self.map.saw_secret(value, where)
            parts = value.split(None, 1)
            if len(parts) == 2:
                self.map.saw_secret(parts[1], where)

    def _key(self, key: str) -> str:
        return self.map.rename(key) if self.map.rename is not None else key

    def json(self, value: Any, side: str, where: str, path: list) -> Any:
        if path and any(path_matches(s, path) for s in self.secret_paths) and value is not None:
            return self.map.secret(value, side, f"{where}.{_dotted(path)}")
        if isinstance(value, dict):
            # A key that is a real name (a test repository's, as code keys a map by it) is
            # the scenario's too; the rules' paths still name the keys as they are.
            return {self._key(k): self.json(v, side, where, [*path, k]) for k, v in value.items()}
        if isinstance(value, list):
            return [self.json(v, side, where, [*path, i]) for i, v in enumerate(value)]
        if path and any(path_matches(s, path) for s in self.volatile_paths):
            kind = kind_of(value)
            if kind:
                return self.map.volatile(value, kind, f"{where}.{_dotted(path)}")
        if isinstance(value, str):
            return self.text(value, f"{where}.{_dotted(path)}")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return self.map.known_text(json.dumps(value)) or value
        return value

    def body(self, raw: bytes | None, side: str, where: str, name: str = "body") -> dict | None:
        if not raw:
            return None
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            return {"base64": base64.b64encode(raw).decode("ascii")}
        if self.rules["match"].get("body", "json") == "json" and text.lstrip()[:1] in ("{", "["):
            try:
                return {"json": self.json(json.loads(text), side, f"{where}.{name}", [])}
            except ValueError:
                pass
        form = self.form(text, side, f"{where}.{name}")
        return {"text": form if form is not None else self.text(text, f"{where}.{name}")}

    def form(self, text: str, side: str, where: str) -> str | None:
        """A form body (name=value&...) holding a field `secret.form` names: those fields'
        values replaced, as secret query parameters are, in both their sent and their decoded
        form; the other fields as text. None for a body that is no such form."""
        if not self.secret_form or not FORM.fullmatch(text):
            return None
        pairs = [pair.partition("=") for pair in text.split("&")]
        if not any(unquote_plus(n) in self.secret_form for n, _, _ in pairs):
            return None
        out = []
        for name, eq, value in pairs:
            if unquote_plus(name) not in self.secret_form:
                out.append(name + eq + self.text(value, f"{where}.{name}"))
                continue
            if isinstance(self.map, _Writer):
                self.map.saw_secret(unquote_plus(value), f"{where}.{name}")
            out.append(name + eq + self.map.secret(value, side, f"{where}.{name}"))
        return "&".join(out)

    def argument(self, arg: str, where: str) -> str:
        """One of a program's arguments: JSON by its paths, else text, and each part of
        a path that is a known value as its placeholder, as in a URL."""
        if arg[:1] in ("{", "["):
            try:
                return canonical(self.json(json.loads(arg), "request", where, []))
            except ValueError:
                pass
        for pattern in self.secret_pairs:
            arg = pattern.sub(lambda m: self.map.secret(m.group(0), "request", where), arg)
        if SECRET in arg:  # replaced above: the rest is text
            return SECRET.join(self.argument(p, where) if p else "" for p in arg.split(SECRET))
        text = self.text(arg, where)
        if "/" not in text:
            return text
        return "/".join(self.map.known_text(p) or p for p in text.split("/"))

    def program_request(self, request: ProgramRequest, where: str) -> dict:
        """`request.env` is what the program saw of the plugin's variables (`_seen_by`)."""
        argv = [request.name, *(self.argument(a, f"{where}.argv.{i}") for i, a in enumerate(request.argv[1:], 1))]
        env = {}
        for name in self.rules["env"]:
            if name in request.env:
                env[name] = self.text(request.env[name], f"{where}.env.{name}")
        for name in self.rules["secret"]["env"]:
            env[name] = "present" if request.env.get(name) else "absent"
            if isinstance(self.map, _Writer) and request.env.get(name):
                self.map.saw_secret(request.env[name], f"{where}.env.{name}")
        sent = None
        if request.input and request.secret_input:
            sent = {"text": SECRET}
            if isinstance(self.map, _Writer):
                text = request.input.decode("utf-8", "replace")
                self.map.saw_secret(text, f"{where}.input")
                self.map.saw_secret(text.strip(), f"{where}.input")
        elif request.input:
            sent = self.body(request.input, "request", where, "input")
            if len(request.input) > DIGEST_OVER:
                sent = digest(sent)
        return {"argv": argv, "input": sent, "env": env}

    def program_result(self, result: ProgramResult, where: str) -> dict:
        if result.exit is None:
            return {"exit": None, "error": result.error or "no answer"}
        return {"exit": result.exit, **{name: self.body(raw, "response", where, name) or {"text": ""}
                                        for name, raw in (("stdout", result.stdout), ("stderr", result.stderr))}}

    def request(self, request: Request, where: str) -> dict:
        body = self.body(request.body, "request", where)
        if request.body and len(request.body) > DIGEST_OVER:
            body = digest(body)
        return {"method": request.method.upper(), "url": self.url(request.url, f"{where}.url"),
                "headers": self.headers(request.headers, "request", f"{where}.headers"), "body": body}

    def response(self, response: Response, where: str) -> dict:
        if response.status is None:
            return {"status": None, "headers": {}, "body": None, "error": response.error or "no answer"}
        headers = self.headers(_headers_of(response), "response", f"{where}.headers")
        return {"status": response.status, "headers": headers, "body": self.body(response.body, "response", where)}


def _headers_of(response: Response) -> dict[str, str]:
    headers = dict(response.headers)
    lower = {k.lower() for k in headers}
    if response.etag and "etag" not in lower:
        headers["ETag"] = response.etag
    if response.retry_after and "retry-after" not in lower:
        headers["Retry-After"] = response.retry_after
    return headers


def _seen_by(request: ProgramRequest, rules: dict) -> ProgramRequest:
    """The request, its variables those of the plugin's rules, as the program sees them:
    its own over this process's."""
    merged = environment(request)
    return replace(request, env={n: merged[n] for n in (*rules["env"], *rules["secret"]["env"]) if n in merged})


def canonical(value: Any) -> str:
    """JSON with sorted keys and no spaces: what a body's digest and its match read."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest(body: dict | None) -> dict | None:
    """A normalised request body as its SHA-256 and length."""
    if body is None or "sha256" in body:
        return body
    if "json" in body:
        data = canonical(body["json"]).encode("utf-8")
    elif "text" in body:
        data = body["text"].encode("utf-8")
    else:
        data = base64.b64decode(body["base64"])
    return {"sha256": hashlib.sha256(data).hexdigest(), "length": len(data)}


def _graphql(url: str, body: dict | None, rules: dict) -> dict | None:
    """A GraphQL body as its operation's name and variables, when the plugin matches so."""
    if rules["match"].get("graphql") != "query-name+variables" or not body or "json" not in body:
        return body
    query = body["json"].get("query") if isinstance(body["json"], dict) else None
    if not isinstance(query, str):
        return body
    name = body["json"].get("operationName")
    if not name:
        m = GRAPHQL_NAME.match(query)
        name = m.group(1) if m else " ".join(query.split())
    return {"graphql": {"operation": name, "variables": body["json"].get("variables")}}


# --- the cassette ---------------------------------------------------------------

@dataclass(eq=False)  # a call is itself: two recorded alike are still two answers
class _Call:
    plugin: str | None
    operation: str | None
    request: dict
    response: dict
    sticky: bool = False  # an old-format answer that answers again once the others are used
    used: int = 0
    kind: str = "http"
    taken: bool = False  # answered in another process of the scenario, or a child's report says so


def _old_answer(found: dict) -> dict:
    if "error" in found:
        return {"status": None, "headers": {}, "body": None, "error": found["error"]}
    body = {"text": found["text"]} if "text" in found else {"json": found.get("json")}
    return {"status": found["status"], "headers": dict(found.get("headers", {})), "body": body}


def _load(source: Path | str | dict) -> tuple[dict, str]:
    if isinstance(source, dict):
        return source, source.get("scenario") or source.get("description") or "a cassette"
    path = Path(source)
    data = json.loads(path.read_text(encoding="utf-8"))
    return data, data.get("scenario") or path.stem


class Shared:
    """What the processes of one scenario tell each other, in a harness's directory: a
    log of entries, each a JSON line, under one lock. `with shared:` holds the lock."""

    LOG, LOCK, STATE = "calls.jsonl", "lock", "recording.json"
    WAIT = 20.0

    def __init__(self, directory: Path | str):
        self.directory = Path(directory).resolve(strict=True)
        self.read_to, self.depth = 0, 0

    def __enter__(self) -> Shared:
        if self.depth == 0:
            until = time.monotonic() + self.WAIT
            while True:
                try:
                    (self.directory / self.LOCK).mkdir(mode=0o700)
                    break
                except FileExistsError:
                    if time.monotonic() > until:
                        raise ModeError(f"{SHARED}: another process has held {self.LOCK} for {self.WAIT:g} s") from None
                    time.sleep(0.01)
        self.depth += 1
        return self

    def __exit__(self, *_exc: object) -> None:
        self.depth -= 1
        if self.depth == 0:
            (self.directory / self.LOCK).rmdir()

    def news(self) -> list[dict]:
        """The entries since the last time, this process's own among them."""
        try:
            with (self.directory / self.LOG).open("rb") as log:
                log.seek(self.read_to)
                new = log.read()
        except FileNotFoundError:
            return []
        self.read_to += len(new)
        return [json.loads(line) for line in new.splitlines() if line.strip()]

    def tell(self, entry: dict) -> None:
        with (self.directory / self.LOG).open("a", encoding="utf-8") as log:
            log.write(json.dumps({"pid": os.getpid(), **entry}) + "\n")

    def recorded(self) -> dict | None:
        """The recording so far, as the last process to save left it."""
        try:
            return json.loads((self.directory / self.STATE).read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None

    def keep_state(self, state: dict) -> None:
        (self.directory / self.STATE).write_text(json.dumps(state), encoding="utf-8")


def shared_from(env: dict[str, str] | None = None) -> Shared | None:
    """The scenario's shared directory, INTEGRATIONS_SHARED; None when it is not set."""
    env = os.environ if env is None else env
    return Shared(env[SHARED]) if env.get(SHARED) else None


class Cassette:
    """A Transport that answers from a recording: `path` (or the data itself), in
    `integrations.cassette/1`, or the `{"responses": {"METHOD URL": answer}}` files
    format (the shared vectors among them).

    A request finds its recorded call by plugin, operation, method, URL (scheme, host,
    path, the query sorted) and body, each normalised as the plugin's record rules
    say, and is answered with the first such call not answered yet. Each is answered
    once; an old-format list answers in turn, its last one for good. With none left,
    it raises `NoSnapshot`. `mode` is the INTEGRATIONS_MODE it runs under: in
    record mode `close()` only warns.

    A program call finds its by plugin, operation, argv, input and variables, the same
    way; a local one is run by `programs`, the network shut, and never looked for.
    `shared` is what it shares with the scenario's other processes."""

    def __init__(self, path: Path | str | dict, plugins: Any = registry, *, mode: str | None = None,
                 programs: Any = None, shared: Shared | None = None):
        data, self.scenario = _load(path)
        self.plugins = plugins
        self.mode = mode if mode is not None else os.environ.get(MODE, "live")
        self.programs, self.shared = programs or Programs(), shared
        self.sent: list[Request | ProgramRequest] = []
        self.missing: str | None = None  # what every call is told, when there is no cassette
        if "responses" in data:
            self.calls = self._old(data["responses"])
            volatile: dict = {}
        elif data.get("format") == FORMAT:
            current = data.get("current") or {}
            volatile = current.get("volatile", {})
            self.calls = [_Call(c.get("plugin"), c.get("operation"), c["request"],
                                c["result" if c.get("kind") == "program" else "response"], kind=c.get("kind", "http"))
                          for c in current.get("calls", [])]
        else:
            raise ValueError(f"{self.scenario} is not a cassette: no format {FORMAT} and no responses")
        self.reader = _Reader(volatile)
        self.loose = {name for name, e in volatile.items()
                      if e.get("first", "").split(".")[2:3] == ["request"] and not is_label(name)}

    @staticmethod
    def _old(responses: dict) -> list[_Call]:
        calls = []
        for key, found in responses.items():
            method, _, url = key.partition(" ")
            answers = found if isinstance(found, list) else [found]
            for i, answer in enumerate(answers):
                calls.append(_Call(None, None, {"method": method, "url": url, "body": "*"}, _old_answer(answer),
                                   sticky=i == len(answers) - 1))
        return calls

    def _rules(self, plugin: str | None) -> dict:
        return self.plugins.record(plugin or None)

    def _recorded_key(self, call: _Call, rules: dict) -> tuple:
        request = call.request
        if call.kind == "program":
            return self._program_key(request, rules)
        if call.plugin is None:  # an old-format answer: its URL as a request's would read
            return request["method"].upper(), _Normaliser(rules, _Reader({})).url(request["url"], "url"), "*"
        return request["method"].upper(), self._loosen(request["url"]), self._body_key(request["url"],
                                                                                        request.get("body"), rules)

    def _program_key(self, request: dict, rules: dict) -> tuple:
        """A program call's argv, and its input and variables, as it is matched by."""
        argv, rest = self._program_texts(request, rules)
        sent = request.get("input")
        if sent is None or "sha256" not in sent:
            rest = self._loosen(rest)
        return RUN, self._loosen(argv), rest

    @staticmethod
    def _program_texts(request: dict, rules: dict) -> tuple[str, str]:
        env = {n: v for n, v in (request.get("env") or {}).items() if n in rules["env"]}
        return canonical(request["argv"]), canonical({"env": env, "input": request.get("input")})

    def _loosen(self, text: str) -> str:
        """A placeholder first seen in a request, and not yet bound, is a value the code
        made itself, which matches any value of its kind."""
        return PLACEHOLDER.sub(lambda m: _placeholder(m.group(1), "?") if m.group(0) in self.loose else m.group(0),
                               text)

    def _body_key(self, url: str, body: dict | None, rules: dict) -> str:
        if body is not None and "sha256" not in body and self.loose:
            body = json.loads(self._loosen(json.dumps(body, ensure_ascii=False)))
        return canonical(_graphql(url, body, rules))

    def _live_key(self, request: Request, rules: dict) -> tuple:
        normaliser = _Normaliser(rules, self.reader)
        asked = normaliser.request(request, "calls.?.request")
        asked["url"] = self._loosen(asked["url"])
        return asked["method"], asked["url"], self._body_key(asked["url"], asked["body"], rules)

    def send(self, request: Request, timeout: float) -> Response:
        self.sent.append(request)
        rules = self._rules(request.plugin)
        key = self._live_key(request, rules)
        return self._answer(self._find(request, key, rules).response)

    def run(self, request: ProgramRequest, timeout: float) -> ProgramResult:
        if request.local:
            return self.programs.run(replace(request, env={**request.env, **OFFLINE}), timeout)
        self.sent.append(request)
        rules = self._rules(request.plugin)
        request = _seen_by(request, rules)
        asked = _Normaliser(rules, self.reader).program_request(request, "calls.?.request")
        found = self._find(request, self._program_key(asked, rules), rules)
        return self._program_answer(found.response)

    def _find(self, request: Request | ProgramRequest, key: tuple, rules: dict) -> _Call:
        """The recorded call that answers `request`, counted as used."""
        if self.missing is not None:
            raise NoSnapshot(self.missing)
        with self.shared or nullcontext():
            self._hear()
            found, bound = self._match(request, key, rules)
            if found is None:
                raise NoSnapshot(self._no_snapshot(request, key, rules))
            for name, value in bound.items():
                self.reader.bind(name, value)
                self.loose.discard(name)
            found.used += 1
            if self.shared is not None:
                self.shared.tell({"cassette": self.scenario, "call": self.calls.index(found), "bound": bound})
        return found

    def _match(self, request: Request | ProgramRequest, key: tuple, rules: dict) -> tuple[_Call | None, dict]:
        found = None
        for call in self.calls:
            if call.plugin is not None and request.plugin and (call.plugin, call.operation) != (
                    request.plugin, request.operation):
                continue
            want = self._recorded_key(call, rules)
            if want[:2] != key[:2] or want[2] not in ("*", key[2]):
                continue
            if not call.used and not call.taken:
                bound = self._bindings(call, request, rules)
                if bound is None:
                    continue
                return call, bound
            if call.sticky and found is None:
                found = call
        return found, {}

    def _hear(self) -> None:
        """What the scenario's other processes answered and bound since the last call."""
        for entry in self.shared.news() if self.shared is not None else ():
            if entry.get("cassette") == self.scenario and entry["pid"] != os.getpid():
                self.calls[entry["call"]].taken = True
                for name, value in entry["bound"].items():
                    self.reader.bind(name, value)
                    self.loose.discard(name)

    def _bindings(self, call: _Call, request: Request | ProgramRequest, rules: dict) -> dict[str, Any] | None:
        """The values `request` sends where `call`'s recorded request holds a loose
        placeholder: each one binds it. {} when there is none; None when they do not
        fit the map: one placeholder sent as two values, or a value that is already
        another placeholder's."""
        if call.plugin is None or not self.loose:
            return {}
        recorded = call.request
        program = call.kind == "program"
        body = recorded.get("input" if program else "body")
        if body is not None and "sha256" in body:
            return {}
        texts = (list(self._program_texts(recorded, rules)) if program
                 else [recorded["url"], canonical(_graphql(recorded["url"], body, rules))])
        if not any(m.group(0) in self.loose for t in texts for m in PLACEHOLDER.finditer(t)):
            return {}
        normaliser = _Normaliser(rules, self.reader.raw_copy())
        if program:
            sent = list(self._program_texts(normaliser.program_request(request, "calls.?.request"), rules))
        else:
            raw = normaliser.request(request, "calls.?.request")
            sent = [raw["url"], canonical(_graphql(raw["url"], raw["body"], rules))]
        found: dict[str, Any] = {}
        for i, (text, live) in enumerate(zip(texts, sent)):
            pattern, groups = _binding_pattern(text, self.loose, json_text=program or i == 1)
            m = pattern.fullmatch(live)
            if m is None:
                return {}
            for group, (name, how) in groups.items():
                value = _bound_value(m.group(group), how)
                if isinstance(value, str) and PLACEHOLDER.fullmatch(value):
                    if value != name:
                        return None
                    continue
                if name in found and found[name] != value:
                    return None
                found[name] = value
        seen: set[str] = set()
        for name, value in found.items():
            known = self.reader.known.get(text_of(value))
            if (known is not None and known != name) or text_of(value) in seen:
                return None
            seen.add(text_of(value))
        return found

    def _answer(self, recorded: dict) -> Response:
        if recorded.get("status") is None:
            return Response(None, error=recorded.get("error") or "no answer")
        headers = {k: self.reader.fill_text(v) for k, v in (recorded.get("headers") or {}).items()}
        data = self._bytes(recorded.get("body"))
        lower = {k.lower(): v for k, v in headers.items()}
        return Response(recorded["status"], data, etag=lower.get("etag"), retry_after=lower.get("retry-after"),
                        headers=headers)

    def _bytes(self, body: dict | None) -> bytes:
        if body is None:
            return b""
        if "json" in body:
            return json.dumps(self.reader.fill(body["json"])).encode("utf-8")
        if "text" in body:
            return self.reader.fill_text(body["text"]).encode("utf-8")
        return base64.b64decode(body["base64"])

    def _program_answer(self, recorded: dict) -> ProgramResult:
        if recorded.get("exit") is None:
            return ProgramResult(None, error=recorded.get("error") or "no answer")
        return ProgramResult(recorded["exit"], self._bytes(recorded.get("stdout")), self._bytes(recorded.get("stderr")))

    def _describe(self, plugin: str | None, operation: str | None, key: tuple) -> str:
        what = " ".join(json.loads(key[1])) if key[0] == RUN else f"{key[0]} {key[1]}"
        return f"{plugin or '*'} {operation or '*'} {what}"

    def _no_snapshot(self, request: Request | ProgramRequest, key: tuple, rules: dict) -> str:
        lines = [f"no recorded call in {self.scenario} for "
                 f"{self._describe(request.plugin, request.operation, key)}"]
        best, best_score = None, -1
        for i, call in enumerate(self.calls):
            want = self._recorded_key(call, rules)
            score = (4 * (call.plugin in (None, request.plugin) and call.operation in (None, request.operation))
                     + 2 * (want[0] == key[0]) + 3 * (want[1] == key[1]) + (want[2] in ("*", key[2])))
            score = 2 * score + (not call.used and not call.taken)
            if score > best_score:
                best, best_score = (i, call, want), score
        if best is None:
            lines.append("nearest: none, the cassette has no calls")
        else:
            i, call, want = best
            used = f", already answered {call.used} time{'s' * (call.used != 1)}" if call.used else ""
            used = used or (", already answered in another process" if call.taken else "")
            lines.append(f"nearest: call {i}, {self._describe(call.plugin, call.operation, want)}{used}")
            lines += _differences(want, key)
        lines.append(f'record it: pubtest record "{self.scenario}"')
        return "\n".join(lines)

    def report(self) -> dict:
        """What was replayed: how many calls the cassette holds, which of them (by
        index) answered, how many requests were sent and how many were answered."""
        return {"calls": len(self.calls), "used": [i for i, c in enumerate(self.calls) if c.used],
                "sent": len(self.sent), "answered": sum(c.used for c in self.calls)}

    def describe(self, call: _Call) -> str:
        """A recorded call as "plugin operation METHOD url", or its argv."""
        if call.kind == "program":
            return self._describe(call.plugin, call.operation, (RUN, canonical(call.request["argv"])))
        return self._describe(call.plugin, call.operation, (call.request["method"].upper(), call.request["url"]))

    def unused(self) -> list[str]:
        """The recorded calls never made, here or in a process `merge()` heard of, each
        as `describe()` says it."""
        return [self.describe(c) for c in self.calls if not c.used and not c.taken]

    def merge(self, reports: Iterable[dict], cassette: str) -> int:
        """Takes in what the programs a scenario ran answered from this cassette, from
        their reports (`cassette_reports()`, `child_reports()`): a call one of them used
        is used. `cassette` is the INTEGRATIONS_CASSETTE they were given. Returns how many
        calls they made that no recording answered."""
        missed = 0
        for report in reports:
            missed += max(0, report.get("sent", 0) - report.get("answered", 0))
            if report.get("cassette") == cassette:
                for i in report.get("used", []):
                    if 0 <= i < len(self.calls):
                        self.calls[i].taken = True
        return missed

    def close(self, reports: Iterable[dict] = (), cassette: str | None = None) -> None:
        """Raises `UnusedCalls` when a recorded call was never made; in record mode it
        only warns, as the recording being made replaces this one. `reports`, the
        scenario's programs' for INTEGRATIONS_CASSETTE `cassette`, are merged first, and
        it raises `NoSnapshot` when one of them made a call with no recording."""
        missed = self.merge(reports, cassette or "")
        self._hear()
        if missed and self.mode != "record":
            raise NoSnapshot(f"{missed} call{'s' * (missed != 1)} a program made had no recording in {self.scenario}\n"
                             f'record it: pubtest record "{self.scenario}"')
        left = self.unused()
        if not left:
            return
        message = "\n".join([f"{len(left)} recorded call{'s' * (len(left) != 1)} in {self.scenario} never made:",
                             *(f"  {c}" for c in left), f'record it: pubtest record "{self.scenario}"'])
        if self.mode == "record":
            warnings.warn(message, stacklevel=2)
            return
        raise UnusedCalls(message)


def _binding_pattern(text: str, loose: set[str], *, json_text: bool) -> tuple[re.Pattern, dict[str, tuple]]:
    """`text` as a pattern a request's text matches, each loose placeholder in it a
    group: in JSON, a whole value (a string or a number) or a piece of a string."""
    out, groups, pieces = [], {}, _pieces(text)
    i = 0
    while i < len(pieces):
        held, piece = pieces[i]
        if not held or piece not in loose:
            out.append(re.escape(piece))
            i += 1
            continue
        group = f"g{len(groups)}"
        before = "".join(out)
        after = pieces[i + 1][1] if i + 1 < len(pieces) else ""
        if json_text and before.endswith('"') and after.startswith('"'):
            out[-1] = out[-1][:-1]  # the quote goes into the group: a string, or the number it stood for
            pieces[i + 1] = (pieces[i + 1][0], after[1:])
            out.append(rf'(?P<{group}>"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)')
            groups[group] = (piece, "json")
        elif json_text:
            out.append(rf'(?P<{group}>(?:[^"\\]|\\.)+?)')
            groups[group] = (piece, "inside")
        else:
            out.append(rf"(?P<{group}>.+?)")
            groups[group] = (piece, "text")
        i += 1
    return re.compile("".join(out), re.S), groups


def _bound_value(text: str, how: str) -> Any:
    if how == "json":
        return json.loads(text)
    if how == "inside":
        return json.loads(f'"{text}"')
    return text


def _short(text: str, limit: int = 60) -> str:
    return text if len(text) <= limit else text[:limit - 1] + "…"


def _json_differences(want: Any, got: Any, path: str, out: list[str]) -> None:
    if len(out) >= 3:
        return
    if isinstance(want, dict) and isinstance(got, dict):
        for key in sorted(set(want) | set(got)):
            if key not in got:
                out.append(f"{path}.{key}: recorded {_short(canonical(want[key]))}, not sent")
            elif key not in want:
                out.append(f"{path}.{key}: sent {_short(canonical(got[key]))}, not recorded")
            else:
                _json_differences(want[key], got[key], f"{path}.{key}", out)
            if len(out) >= 3:
                return
    elif isinstance(want, list) and isinstance(got, list) and len(want) == len(got):
        for i, (w, g) in enumerate(zip(want, got)):
            _json_differences(w, g, f"{path}[{i}]", out)
    elif canonical(want) != canonical(got):
        out.append(f"{path}: recorded {_short(canonical(want))}, sent {_short(canonical(got))}")


def _sized(body: Any) -> str:
    if isinstance(body, dict) and "sha256" in body:
        return f"{body['length']} bytes, sha256 {body['sha256'][:12]}"
    return _short(canonical(body))


def _program_differences(want: tuple, got: tuple) -> list[str]:
    out = []
    if want[1] != got[1]:
        out.append(f"argv: recorded {_short(want[1], 200)}, sent {_short(got[1], 200)}")
    w, g = json.loads(want[2]), json.loads(got[2])
    for part in ("env", "input"):
        if w[part] != g[part]:
            out.append(f"{part}: recorded {_sized(w[part])}, sent {_sized(g[part])}")
    return out


def _differences(want: tuple, got: tuple) -> list[str]:
    if want[0] == got[0] == RUN:
        return _program_differences(want, got)
    out = []
    if want[0] != got[0]:
        out.append(f"method: recorded {want[0]}, sent {got[0]}")
    if want[1] != got[1]:
        out.append(f"url: recorded {want[1]}, sent {got[1]}")
    if want[2] not in ("*", got[2]):
        w, g = json.loads(want[2]), json.loads(got[2])
        if RUN in (want[0], got[0]):
            return out
        if isinstance(w, dict) and "sha256" in w or isinstance(g, dict) and "sha256" in g:
            out.append(f"body: recorded {_sized(w)}, sent {_sized(g)}")
            return out
        if isinstance(w, dict) and isinstance(g, dict) and len(w) == 1 and w.keys() == g.keys():
            kind = next(iter(w))
            if kind in ("json", "graphql"):
                found: list[str] = []
                _json_differences(w[kind], g[kind], "$", found)
                out += [f"body {line}" for line in found]
                return out
            out.append(f"body: recorded {_short(canonical(w[kind]))}, sent {_short(canonical(g[kind]))}")
        else:
            out.append(f"body: recorded {_short(canonical(w))}, sent {_short(canonical(g))}")
    return out


# --- gh api, and the listings a recording narrows --------------------------------

# gh api's options that take a value, and those that shape what it prints.
_GH_VALUES = {"-X": "method", "--method": "method", "-H": "header", "--header": "header", "-f": "field",
              "--raw-field": "field", "-F": "field", "--field": "field", "--input": "input", "-q": "jq", "--jq": "jq",
              "-t": "template", "--template": "template", "--hostname": "hostname", "-p": "preview",
              "--preview": "preview", "--cache": "cache"}
_GH_FLAGS = {"-i": "include", "--include": "include", "--paginate": "paginate", "--slurp": "slurp",
             "--silent": "silent", "--verbose": "verbose"}
SHAPING = ("jq", "template", "paginate", "include", "slurp", "silent", "verbose")


def gh_api_call(argv: Any) -> tuple[str, str, list[str]] | None:
    """The method, the path (without its query) and the options that shape the output of
    a `gh api` run; None for another."""
    if len(argv) < 2 or registry.program_name(argv[0]) != "gh" or argv[1] != "api":
        return None
    method, path, body, shaped = None, None, False, []
    words = iter(argv[2:])
    for word in words:
        option, equals, value = word.partition("=") if word.startswith("--") else (word, "", "")
        if not word.startswith("--") and len(word) > 2 and word[:2] in _GH_VALUES:
            option, equals, value = word[:2], "=", word[2:]
        kind = _GH_VALUES.get(option) or _GH_FLAGS.get(option)
        if option in _GH_VALUES and not equals:
            value = next(words, "")
        if kind == "method":
            method = value
        elif kind in ("field", "input"):
            body = True
        elif kind in SHAPING:
            shaped.append(option)
        elif kind is None and path is None and not word.startswith("-"):
            path = word
    path = re.sub(r"^https?://[^/]+", "", path or "")
    if path.strip("/") == "graphql":
        body = True  # gh posts every GraphQL request, a query too
    return (method or ("POST" if body else "GET")).upper(), "/" + path.partition("?")[0].lstrip("/"), shaped


def program_http(argv: Any) -> tuple[str, str | None] | None:
    """The HTTP method a program run is, and its path where it has one: a `gh api` run's
    METHOD PATH, as a fault matches it; another's, the method its program row declares
    (`method`). None for a run no row declares a method for."""
    asked = gh_api_call(argv)
    if asked is not None:
        return asked[0], asked[1]
    called = registry.program_call(argv)
    method = called[1].get("method") if called else None
    return (method, None) if method else None


class CannotNarrow(ValueError):
    """A listing of the test org whose answer cannot be narrowed to the scenario's own,
    so it is not recorded."""


class OutsideTestOrg(ValueError):
    """A recording's git call that reaches a GitHub repository not of the test org: a
    name the scenario says (`o/r`) that nothing mapped, or another owner's. It is not
    made."""


# The git operations that reach a remote: a recording against a test org makes them of
# its repositories alone.
GIT_REMOTE = ("git-push", "git-fetch", "git-ls-remote")
GITHUB_REPO = re.compile(r"(?:^|[/@])github\.com[:/]([^/\s]+)/([^/\s]+?)(?:\.git)?/?$", re.IGNORECASE)
REMOTE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
# The options of git's fetch, pull, push, ls-remote and clone that take the next argument as their value.
GIT_VALUED = frozenset(("-b", "-c", "-j", "-o", "--branch", "--config", "--deepen", "--depth", "--exec", "--filter",
                        "--jobs", "--negotiation-tip", "--origin", "--push-option", "--receive-pack", "--reference",
                        "--reference-if-able", "--refmap", "--repo", "--separate-git-dir", "--server-option",
                        "--shallow-exclude", "--shallow-since", "--sort", "--template", "--upload-pack"))


def _test_owners(names: dict[str, str]) -> set[str]:
    """The owners of the real repositories a recording names: the test org."""
    return {k.split("/", 1)[0].lower() for k in names if "/" in k and not is_label(k)}


def _git_remote(request: ProgramRequest, run: Callable[[ProgramRequest], ProgramResult]) -> str | None:
    """The URL of the remote a git call reaches: its first argument that is no option,
    a URL, or a remote's name, whose URL `run` reads from git's configuration; `origin`'s
    when it names none. None where that can't be told."""
    called = registry.program_call(request.argv)
    words = called[1]["words"].split("\0")[:-1] if called else []
    if not words or words[0] in ("remote", "submodule"):
        return None
    leading = list(request.argv[1:len(request.argv) - len(words)])
    word, after = "origin", iter(words[1:])
    for each in after:
        if each == "--":
            word = next(after, word)
            break
        if each in GIT_VALUED:
            next(after, None)
        elif not each.startswith("-"):
            word = each
            break
    if "://" in word or GITHUB_REPO.search(word):
        return word
    if not REMOTE_NAME.match(word):
        return None
    said = run(ProgramRequest((request.argv[0], *leading, "config", "--get", f"remote.{word}.url"),
                              env=request.env, cwd=request.cwd, plugin=request.plugin, operation="git-local",
                              local=True))
    return said.text().strip() if said.ok else None


def _path_regex(pattern: str, org: str) -> re.Pattern:
    out = ""
    for part in re.findall(r"\{org\}|\*|[(|)]|[^{*(|)]+", pattern):
        out += {"{org}": re.escape(org), "*": "[^/]+", "(": "(?:", "|": "|", ")": ")"}.get(part) or re.escape(part)
    return re.compile(out, re.I)


def _asked(request: Request | ProgramRequest) -> tuple[str, str, list[str]] | None:
    """The method, the path and what shapes the answer of an API call, HTTP or gh's."""
    if isinstance(request, ProgramRequest):
        return gh_api_call(request.argv)
    m = URL.match(request.url)
    return request.method.upper(), (m.group(3) or "/") if m else "", []


def narrowing(request: Request | ProgramRequest, rules: dict) -> str | None:
    """Which of its plugin's narrowed listings a call is, "repositories" or "names"."""
    asked = _asked(request) if rules.get("narrow") else None
    if asked is None or asked[0] != "GET":
        return None
    org = os.environ.get(TEST_ORG) or DEFAULT_TEST_ORG
    return next((kind for kind, patterns in rules["narrow"].items()
                 if any(_path_regex(p, org).fullmatch(asked[1]) for p in patterns)), None)


_SETTING = re.compile(r"/(?:variables|secrets)(?:/([^/]+))?")


def _json_of(data: bytes | None) -> Any:
    try:
        return json.loads(data or b"null")
    except ValueError:
        return None


def names_set(method: str | None, path: str, body: Any, argv: Any = ()) -> set[str]:
    """The variable or secret a call sets, if any."""
    if len(argv) > 3 and argv[1] in ("secret", "variable") and argv[2] == "set":
        return {argv[3].upper()}
    m = _SETTING.search(path)
    if not m or method not in ("PUT", "POST", "PATCH"):
        return set()
    name = m.group(1) or (body.get("name") if isinstance(body, dict) else None)
    return {name.upper()} if isinstance(name, str) else set()


def _set_by_recorded(call: dict) -> set[str]:
    """What a call a recording holds sets."""
    request = call["request"]
    if call.get("kind") == "program":
        asked = gh_api_call(request["argv"]) or (None, "", [])
        return names_set(asked[0], asked[1], (request.get("input") or {}).get("json"), request["argv"])
    m = URL.match(request["url"])
    return names_set(request["method"], (m.group(3) or "") if m else "", (request.get("body") or {}).get("json"))


def _set_by(request: Request | ProgramRequest) -> set[str]:
    asked = _asked(request) or (None, "", [])
    if isinstance(request, ProgramRequest):
        return names_set(asked[0], asked[1], _json_of(request.input), request.argv)
    return names_set(asked[0], asked[1], _json_of(request.body))


def narrowed(kind: str, data: Any, kept: set[str]) -> tuple[Any, int]:
    """A listing with only the scenario's entries, and how many were left out; an entry
    is told by its full name (repositories) or its name."""
    if isinstance(data, list):
        if any(isinstance(e, list) for e in data):  # gh's --slurp
            pages = [narrowed(kind, e, kept) for e in data]
            return [p for p, _ in pages], sum(n for _, n in pages)
        key = "full_name" if kind == "repositories" else "name"
        fold = str.lower if kind == "repositories" else str.upper
        keep = {fold(k) for k in kept}
        left = [e for e in data if isinstance(e, dict) and fold(str(e.get(key, ""))) in keep]
        return left, len(data) - len(left)
    if isinstance(data, dict):
        for field in ("repositories", "variables", "secrets"):
            if isinstance(data.get(field), list):
                left, out = narrowed(kind, data[field], kept)
                data = {**data, field: left}
                if isinstance(data.get("total_count"), int):
                    data["total_count"] = max(0, data["total_count"] - out)
                return data, out
    raise CannotNarrow("its answer is no listing")


# --- the recorder ---------------------------------------------------------------

class Recorder:
    """A Transport that sends through `inner` and keeps every call, in order, with
    how long it took; `save()` writes them to `path` as a cassette.

    What is written follows each plugin's record rules: the headers it keeps (of
    requests and answers), text, JSON and binary bodies (base64), a request body
    over 64 KiB as its digest, volatile values as placeholders. A secret is never
    written: secret headers are dropped, secret JSON paths and query parameters
    replaced, and `save()` refuses (`SecretInRecording`) when a secret it saw would
    still be written anywhere.

    `names` (from each real name to the scenario's), over INTEGRATIONS_NAMES as it is
    when the recording is written, are written as the scenario's names.

    A listing of the test org its plugin's `narrow` names is narrowed, each page on its
    own, to what is the scenario's: the repositories in those names, or the variables and
    secrets its steps seeded (INTEGRATIONS_SEEDED) and its calls set. The caller is given
    the same narrowed answer the cassette holds, whose call says so (`narrowed`). One that
    cannot be narrowed raises `CannotNarrow`.

    `save()` writes only inside the cassettes directory (`cassettes_dir()`), which
    is settled when the recorder is made: `INTEGRATIONS_CASSETTES`, else the
    directory of `INTEGRATIONS_CASSETTE`, else that of `path`. A path that resolves
    outside it raises `CassettePathError`."""

    def __init__(self, inner: Transport, path: Path | str | None = None, plugins: Any = registry, *,
                 scenario: str | None = None, consumer: str | None = None,
                 clock: Callable[[], float] = time.monotonic, now: Callable[[], datetime] | None = None,
                 names: dict[str, str] | None = None, shared: Shared | None = None):
        self.inner, self.path, self.plugins = inner, Path(path) if path else None, plugins
        self.names, self.shared = dict(names or {}), shared
        self.root = cassettes_dir(self.path)
        self.scenario, self.consumer, self.clock = scenario, consumer, clock
        self.now = now or (lambda: datetime.now(timezone.utc))
        self.calls: list[tuple[Any, Any, int]] = []  # request, answer, milliseconds
        self.narrowed: dict[int, str] = {}  # a call's place in calls -> the listing it is

    def _scenarios(self, kind: str) -> set[str]:
        """What a listing of this kind may hold."""
        if kind == "repositories":
            return {name for name in {**names_from(), **self.names} if "/" in name}
        found = {str(n).upper() for n in json.loads(os.environ.get(SEEDED) or "[]")}
        for request, _, _ in self.calls:
            found |= _set_by(request)
        state = self.shared.recorded() if self.shared is not None else None
        if state is not None:
            for call in json.loads(Path(state["cassette"]).read_text(encoding="utf-8"))["current"]["calls"]:
                found |= _set_by_recorded(call)
        return found

    def _narrow(self, request: Request | ProgramRequest, data: bytes) -> bytes:
        """An answer's body, narrowed where the call is a listing that is."""
        kind = narrowing(request, self.plugins.record(request.plugin or None))
        if kind is None:
            return data
        asked = _asked(request)
        try:
            if any(o not in ("--paginate", "--slurp") for o in asked[2]):
                raise CannotNarrow(f"{', '.join(asked[2])} shapes its answer")
            left, out = narrowed(kind, json.loads(data), self._scenarios(kind))
        except ValueError as e:
            raise CannotNarrow(f"{asked[0]} {asked[1]} lists the test org's {kind}, and can't be narrowed to the "
                               f"scenario's: {e}") from None
        self.narrowed[len(self.calls)] = kind
        return json.dumps(left, ensure_ascii=False).encode("utf-8") if out else data

    def send(self, request: Request, timeout: float) -> Response:
        started = self.clock()
        response = self.inner.send(request, timeout)
        if response.ok:
            response = replace(response, body=self._narrow(request, response.body))
        self.calls.append((request, response, int(round((self.clock() - started) * 1000))))
        return response

    def run(self, request: ProgramRequest, timeout: float) -> ProgramResult:
        """Runs it through `inner` and keeps it, unless it is local. A git call that
        reaches a GitHub repository not of the test org raises `OutsideTestOrg`, and is
        not made."""
        if request.local:
            return self.inner.run(request, timeout)
        if request.operation in GIT_REMOTE:
            self._only_test_org(request, timeout)
        started = self.clock()
        result = self.inner.run(request, timeout)
        seen = _seen_by(request, self.plugins.record(request.plugin or None))
        if result.ok:
            result = replace(result, stdout=self._narrow(seen, result.stdout))
        self.calls.append((seen, result, int(round((self.clock() - started) * 1000))))
        return result

    def _only_test_org(self, request: ProgramRequest, timeout: float) -> None:
        """Refuses a git call to a GitHub repository whose owner is not the test org's,
        where the recording names the test org's repositories (INTEGRATIONS_NAMES, its
        own `names`): one the scenario says as `o/r`, with nothing to map it, reaches
        whoever owns o/r on GitHub. A push is refused so with no repository named too,
        against the test org (INTEGRATIONS_TEST_ORG, else SustenautTest)."""
        owners = _test_owners({**names_from(), **self.names})
        if not owners and request.operation == "git-push":  # no repository declared: a push goes to the test org alone
            owners = {(os.environ.get(TEST_ORG) or DEFAULT_TEST_ORG).lower()}
        if not owners:
            return
        url = _git_remote(request, lambda asked: self.inner.run(asked, timeout))
        m = GITHUB_REPO.search(url or "")
        if m and m.group(1).lower() not in owners:
            said = request.operation.replace("-", " ", 1)
            raise OutsideTestOrg(f"{said} reaches github.com/{m.group(1)}/{m.group(2)}, "
                                 f"which is not the test org's ({', '.join(sorted(owners))}): a recording reaches "
                                 "only its scenario's repositories, so give the remote from a name a step maps (o/r)")

    def is_secret(self, value: str) -> bool:
        """Whether `value` is a secret this recording has seen, in this process's calls or
        in those of the scenario's others."""
        values = _Writer()
        self._normalised(values, [])
        if values.told(value):
            return True
        state = self.shared.recorded() if self.shared is not None else None
        if state is None:
            return False
        values.restore(state["values"])
        return values.told(value)

    def recording(self) -> dict:
        """The calls kept so far, normalised: a cassette's `current`. Raises
        `SecretInRecording` when a secret would be in it."""
        return self._recording(_Writer({**names_from(), **self.names}), [])

    def _recording(self, values: _Writer, before: list[dict]) -> dict:
        """The calls kept so far after `before`, the scenario's other processes'."""
        calls: list[dict] = []
        for _ in range(2):  # the second time, every value the first met is known everywhere
            calls = self._normalised(values, before)
        current = {"recorded": {"at": self.now().strftime("%Y-%m-%dT%H:%M:%SZ"), "integrations": __version__,
                                "consumer": self.consumer},
                   "volatile": values.entries, "calls": calls}
        _no_secrets(current, values)
        return current

    def _normalised(self, values: _Writer, before: list[dict]) -> list[dict]:
        calls = list(before)
        for i, (request, response, elapsed) in enumerate(self.calls, len(before)):
            normaliser = _Normaliser(self.plugins.record(request.plugin or None), values)
            who = {"plugin": request.plugin or None, "operation": request.operation or None}
            listing = self.narrowed.get(i - len(before))
            if listing is not None:
                who["narrowed"] = listing
            if isinstance(request, ProgramRequest):
                calls.append({"kind": "program", **who,
                              "request": normaliser.program_request(request, f"calls.{i}.request"),
                              "result": normaliser.program_result(response, f"calls.{i}.result"),
                              "elapsed_ms": elapsed})
                continue
            calls.append({"kind": "http", **who,
                          "request": normaliser.request(request, f"calls.{i}.request"),
                          "response": normaliser.response(response, f"calls.{i}.response"),
                          "elapsed_ms": elapsed})
        return calls

    def save(self, path: Path | str | None = None) -> Path:
        """Writes the recording to `path`. Into an existing cassette it goes as the
        candidate, `current`, and the file's previous `current` becomes its
        `baseline` unless it has one: a baseline is the last accepted recording,
        which a re-record never overwrites and only `promote()` moves."""
        given = Path(path) if path else self.path
        if given is None:
            raise ValueError("a recording needs a path to be saved to")
        root = self.root if self.root is not None else cassettes_dir(given)
        target = cassette_path(given, root)
        if self.shared is None:
            return self._save(given, target, root, None)
        with self.shared:
            state = self.shared.recorded()
            return self._save(given, target, root, state if state and state["cassette"] == str(target) else None)

    def _save(self, given: Path, target: Path, root: Path | None, state: dict | None) -> Path:
        """`state` is the scenario's other processes', when one has recorded into the
        cassette already: this one's calls go after theirs."""
        old: dict = {}
        if target.exists():
            old = json.loads(target.read_text(encoding="utf-8"))
        if state is None:
            values, before = _Writer({**names_from(), **self.names}), []
        else:
            values, before = _Writer({**names_from(), **self.names}), old["current"]["calls"]
            values.restore(state["values"])
        current = self._recording(values, before)
        if self.shared is not None:
            self.shared.keep_state({"cassette": str(target), "values": values.state()})
        baseline = None
        if state is not None:
            baseline = old.get("baseline")
        elif old.get("format") == FORMAT:
            baseline = old.get("baseline") if old.get("baseline") is not None else old.get("current")
        scenario = self.scenario or old.get("scenario") or given.stem
        return write_cassette(target, {"format": FORMAT, "scenario": scenario, "current": current, "baseline": baseline},
                              root)


def secrets_of(transport: Any) -> Callable[[str], bool]:
    """Whether a value is a secret the recording under `transport` has seen; of one that
    records nothing, never."""
    while transport is not None and not hasattr(transport, "is_secret"):
        transport = getattr(transport, "inner", None)
    return transport.is_secret if transport is not None else lambda value: False


def _no_secrets(current: dict, values: _Writer) -> None:
    for i, call in enumerate(current["calls"]):
        for side in ("request", "response", "result"):
            if side not in call:
                continue
            written = json.dumps(call[side], ensure_ascii=False)
            seen = [where for secret, where in values.secrets.items()
                    if secret in written or json.dumps(secret, ensure_ascii=False)[1:-1] in written]
            where = seen[0] if seen else values.leaked(written)
            if where:
                raise SecretInRecording(f"a secret seen at {where} would be written in calls.{i}.{side}: "
                                        "the recording is not saved")


def cassettes_dir(given: Path | str | None = None) -> Path | None:
    """The directory cassettes are written in, and an environment-named one read
    from, resolved: `INTEGRATIONS_CASSETTES` when it is set, else the directory
    holding `INTEGRATIONS_CASSETTE`, else the directory of `given`; None with none
    of them. A cassette's own name is not resolved here, so a cassette that is a
    symlink out of its directory still lands outside it."""
    if os.environ.get(CASSETTES):
        return Path(os.environ[CASSETTES]).resolve()
    named = os.environ.get(CASSETTE) or given
    return Path(named).absolute().parent.resolve() if named else None


def _refused(path: Path | str, target: Path, root: Path) -> CassettePathError:
    return CassettePathError(f"the cassette {path} is at {target}, outside the cassettes directory {root}: "
                             f"cassettes go in {CASSETTES}, else beside {CASSETTE}")


def cassette_path(path: Path | str, root: Path | str | None = None) -> Path:
    """`path` resolved, symlinks followed, when that is inside `root` (by default
    `cassettes_dir(path)`); else `CassettePathError`."""
    base = Path(root).resolve() if root is not None else cassettes_dir(path)
    target = Path(path).resolve()
    if base is None or not target.is_relative_to(base):
        raise _refused(path, target, base)
    return target


def write_cassette(path: Path | str, data: dict, root: Path | str | None = None) -> Path:
    """Writes `data` as a cassette at `path`, resolved, symlinks followed, and only
    when that is inside `root` (by default `cassettes_dir(path)`): else
    `CassettePathError`, and nothing is written. Returns where it wrote."""
    base = Path(root).resolve() if root is not None else cassettes_dir(path)
    if base is None:
        raise _refused(path, Path(path).resolve(), base)
    inside = os.path.realpath(str(base))
    target = os.path.realpath(os.path.abspath(os.fspath(path)))
    if not target.startswith(inside + os.sep):
        raise _refused(path, Path(target), base)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, "w", encoding="utf-8") as out:
        out.write(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    return Path(target)


def promote(path: Path | str) -> None:
    """Accepts the cassette's `current` recording: it becomes the baseline. The
    cassette must resolve inside `cassettes_dir(path)`, else `CassettePathError`."""
    root = cassettes_dir(path)
    target = cassette_path(path, root)
    data = json.loads(target.read_text(encoding="utf-8"))
    if data.get("format") != FORMAT:
        raise ValueError(f"{path} is not an {FORMAT} cassette")
    data["baseline"] = data["current"]
    write_cassette(target, data, root)


# --- faults ---------------------------------------------------------------------

def _glob(pattern: str) -> re.Pattern:
    return re.compile("^" + ".*".join(re.escape(p) for p in pattern.split("*")) + "$")


MALFORMED = "⟦malformed".encode("utf-8")
EFFECTS = ("no-answer", "status", "slow", "malformed", "then-recorded")
PROGRAM_EFFECTS = ("not-installed", "timeout", "exit")


class Fault:
    """One rule of `Faulty`: which calls (`match`, or `program` and `argv`), which of
    them (`nth`) and what happens to them (`effect`), with a `body` and `headers` for a
    status, `stdout` and `stderr` for an exit."""

    def __init__(self, rule: dict):
        self.rule = rule
        words = rule.get("match", "*").split()
        self.plugin, at = words[0] if words else "*", 1
        self.operation = None
        if len(words) > at and not words[at].isupper():
            self.operation, at = words[at], at + 1
        self.method = words[at] if len(words) > at else None
        # A path is matched without its leading slash: "GET repos/o/r" and "GET /repos/o/r" are one rule.
        self.path = _glob(words[at + 1].lstrip("/")) if len(words) > at + 1 else None
        self.program, self.argv = rule.get("program"), rule.get("argv")
        self.nth = str(rule.get("nth", "*"))
        self.effect, _, self.argument = str(rule["effect"]).partition(" ")
        if self.effect not in EFFECTS + PROGRAM_EFFECTS:
            raise ValueError(f"no fault {rule['effect']!r}: no-answer, status N, slow S, malformed or then-recorded, "
                             "or a program's not-installed, timeout or exit N")
        if (self.effect in PROGRAM_EFFECTS or self.argv) and not self.program:
            raise ValueError(f"the fault {rule['effect']!r} needs the program it is of")
        self.seen = 0

    def matches(self, request: Request | ProgramRequest, rename: Callable[[str], str] | None = None) -> bool:
        """Whether this rule is of `request`; its path and arguments are read through
        `rename` first, when given, so that a rule says the scenario's names (`o/r`)
        while recording, when the call holds the test org's."""
        said = rename or (lambda text: text)
        plugin = request.plugin or ""
        if self.plugin != "*" and plugin != self.plugin and not plugin.startswith(self.plugin + "."):
            return False
        if self.operation and self.operation != request.operation:
            return False
        if isinstance(request, ProgramRequest):
            if self.method:  # an answer's status, of a call of the API through gh
                asked = None if self.program or self.effect != "status" else gh_api_call(request.argv)
                return (asked is not None and self.method == asked[0]
                        and (not self.path or bool(self.path.match(said(asked[1]).lstrip("/")))))
            return (self.program in (None, request.name)
                    and (not self.argv or registry.argv_matches(self.argv, [said(a) for a in request.argv[1:]])))
        if self.program or (self.method and self.method != request.method.upper()):
            return False
        m = URL.match(request.url)
        return not self.path or bool(self.path.match(said(m.group(3) or "/" if m else request.url).lstrip("/")))

    def applies(self) -> bool:
        if self.nth == "*":
            return True
        if self.nth == "first":
            return self.seen == 1
        if self.nth.startswith("after "):
            return self.seen > int(self.nth[6:])
        return self.seen == int(self.nth)


class FaultCannotApply(LookupError):
    """A fault that has no way to answer the call it matched."""


def _refusing(request: ProgramRequest, status: int, data: bytes) -> ProgramResult:
    """A program whose provider answers `status`: of `gh api`, what gh itself makes of it,
    the answer on stdout and its message on stderr."""
    asked = gh_api_call(request.argv)
    if asked is None:
        return ProgramResult(1, data, f"{request.name}: HTTP {status}".encode("utf-8"))
    if asked[2]:
        raise FaultCannotApply(f"the fault cannot apply to gh api {asked[0]} {asked[1]}: {', '.join(asked[2])} "
                               "shapes what gh prints, which a fault does not")
    if status < 400:
        raise FaultCannotApply(f"the fault cannot apply to gh api {asked[0]} {asked[1]}: an answer of {status} is "
                               "GitHub's state, which a scenario seeds and a cassette holds")
    body = _json_of(data)
    said = body.get("message") if isinstance(body, dict) else None
    text = f"{said} (HTTP {status})" if said else f"HTTP {status}"
    return ProgramResult(1, data, f"{request.name}: {text}\n".encode("utf-8"))


class Faulty:
    """A Transport that makes calls through `inner` fail on purpose, by `rules`, each
    a dict:

    - `match`: "PLUGIN[ OPERATION][ METHOD PATH]", PATH a pattern in which `*` is
      anything (`"github.edit-pr open-pr POST /repos/*/pulls"`); "*" is any plugin,
      and a PLUGIN is also every plugin under it, before a dot (`github` is every
      github.* plugin);
    - `nth`: which of the calls it matches: "*" (every one, the default), "first",
      N (the Nth, from 1) or "after N";
    - `effect`: "no-answer"; "status N", with the rule's `body` (text, or JSON) and
      `headers`; "slow S", which advances `advance(S)`, a test's clock, and never
      sleeps, then answers, or gives no answer when S is past the call's timeout;
      "malformed", the answer with half its body and then text no parser reads; or
      "then-recorded", which passes the call through.

    A program call meets the rules with no METHOD PATH too: no-answer is its program's
    `unreachable` answer, status N an exit of 1 saying "HTTP N", malformed half its
    output. A `gh api` run meets a status N with one as well, by the method and path it asks
    for; that is what gh makes of it, an exit of 1 with the body on stdout and
    "gh: MESSAGE (HTTP N)" on stderr, and raises `FaultCannotApply` for N under 400 or
    with an option that shapes gh's output (--jq, --template, --paginate). A rule of a program alone says `program` ("gh"), and maybe `argv`, a pattern
    of its arguments ("api -X PUT *"), in place of METHOD PATH; its effects are those,
    and "not-installed", "timeout" (it does not finish in time) and "exit N", with the
    rule's `stdout` and `stderr`.

    The first rule that matches a call and whose `nth` it is decides; a call no rule
    decides passes through. Only slow, malformed and then-recorded reach `inner`, so a
    cassette under it still holds the recorded call. With `shared`, `nth` counts the
    calls of every process of the scenario.

    A rule says the scenario's names (`repos/o/r/...`) in both modes: a call's path and
    arguments are read with the test org's names as the scenario's (INTEGRATIONS_NAMES,
    and a Recorder's own where `inner` is one), so a fault holds while recording and the
    real call is never made."""

    def __init__(self, inner: Transport, rules: list[dict], *, advance: Callable[[float], None] | None = None,
                 shared: Shared | None = None):
        self.inner, self.rules, self.shared = inner, [Fault(r) for r in rules], shared
        self.advance = advance or (lambda seconds: None)
        self.slept = 0.0

    def _scenarios(self) -> Callable[[str], str] | None:
        """The test org's names as the scenario's, by INTEGRATIONS_NAMES, and the
        Recorder's own where `inner` is one: a rule says `o/r` in both modes, and so holds
        while recording, before the real call is made, whatever is under it. A replay's
        calls say `o/r` already, so nothing changes there."""
        own = self.inner.names if isinstance(self.inner, Recorder) else {}
        return _renamer({**names_from(), **own})

    def _choose(self, request: Request | ProgramRequest) -> Fault | None:
        chosen = None
        rename = self._scenarios()
        with self.shared or nullcontext():
            for entry in self.shared.news() if self.shared is not None else ():
                if "fault" in entry and entry["pid"] != os.getpid():
                    self.rules[entry["fault"]].seen += 1
            for i, fault in enumerate(self.rules):
                if fault.matches(request, rename):
                    fault.seen += 1
                    if self.shared is not None:
                        self.shared.tell({"fault": i})
                    if chosen is None and fault.applies():
                        chosen = fault
        return chosen

    def _slow(self, seconds: float, timeout: float) -> float | None:
        """The time left after a slow answer's `seconds`; None when there is none."""
        spent = min(seconds, timeout)
        self.advance(spent)
        self.slept += spent
        return timeout - seconds if seconds < timeout else None

    def run(self, request: ProgramRequest, timeout: float) -> ProgramResult:
        chosen = self._choose(request)
        if chosen is None or chosen.effect == "then-recorded":
            return self.inner.run(request, timeout)
        if chosen.effect == "not-installed":
            return ProgramResult(None, error="not installed")
        if chosen.effect == "timeout":
            self._slow(timeout, timeout)
            return ProgramResult(None, error="timeout")
        if chosen.effect == "exit":
            return ProgramResult(int(chosen.argument), *(str(chosen.rule.get(n, "")).encode("utf-8")
                                                         for n in ("stdout", "stderr")))
        if chosen.effect == "no-answer":
            owner = registry.programs().get(request.name)
            said = (owner[1].get("unreachable") if owner else None) or {"exit": 1, "stderr": "no answer: fault injected"}
            return ProgramResult(said["exit"], *(said.get(n, "").encode("utf-8") for n in ("stdout", "stderr")))
        if chosen.effect == "status":
            body = chosen.rule.get("body")
            data = b"" if body is None else (body if isinstance(body, str) else json.dumps(body)).encode("utf-8")
            return _refusing(request, int(chosen.argument), data)
        if chosen.effect == "slow":
            left = self._slow(float(chosen.argument), timeout)
            return ProgramResult(None, error="timeout") if left is None else self.inner.run(request, left)
        result = self.inner.run(request, timeout)  # malformed
        if result.exit is None:
            return result
        return replace(result, stdout=result.stdout[:len(result.stdout) // 2] + MALFORMED)

    def send(self, request: Request, timeout: float) -> Response:
        chosen = self._choose(request)
        if chosen is None or chosen.effect == "then-recorded":
            return self.inner.send(request, timeout)
        if chosen.effect == "no-answer":
            return Response(None, error="no answer: fault injected")
        if chosen.effect == "status":
            body = chosen.rule.get("body")
            data = b"" if body is None else (body if isinstance(body, str) else json.dumps(body)).encode("utf-8")
            headers = dict(chosen.rule.get("headers", {}))
            lower = {k.lower(): v for k, v in headers.items()}
            return Response(int(chosen.argument), data, etag=lower.get("etag"), retry_after=lower.get("retry-after"),
                            headers=headers)
        if chosen.effect == "slow":
            left = self._slow(float(chosen.argument), timeout)
            if left is None:
                return Response(None, error=f"no answer: timed out after {timeout:g} s")
            return self.inner.send(request, left)
        answer = self.inner.send(request, timeout)  # malformed
        if answer.status is None:
            return answer
        return replace(answer, body=answer.body[:len(answer.body) // 2] + MALFORMED)


# --- the current transport --------------------------------------------------------

_installed: ContextVar[tuple] = ContextVar("integrations_transports", default=())
_by_mode: dict[tuple[str, str], Any] = {}
_named: dict[tuple[str, str], str] = {}  # each cassette's INTEGRATIONS_CASSETTE, as it was given
_faulty: dict[tuple[str, str, str], Faulty] = {}
_clocks: ContextVar[tuple] = ContextVar("integrations_clocks", default=())


def check_mode(env: dict[str, str] | None = None) -> str:
    """INTEGRATIONS_MODE, checked: `live` (the default), `replay` or `record`. A mode
    other than live needs PUBTEST_RUN, which only a test harness sets, so a process
    misconfigured into answering from cassettes refuses to start; and
    INTEGRATIONS_CASSETTE, the cassette's file (where it may be is
    `cassettes_dir()`'s, checked by `current_transport()`)."""
    env = os.environ if env is None else env
    mode = env.get(MODE) or "live"
    if mode not in MODES:
        raise ModeError(f"{MODE} is {mode!r}: it is live, replay or record")
    if mode != "live" and not env.get(MARKER):
        raise ModeError(f"{MODE}={mode} without {MARKER}: only a test harness answers from or records cassettes, "
                        "so this process does not start")
    if mode != "live" and not env.get(CASSETTE):
        raise ModeError(f"{MODE}={mode} needs {CASSETTE}, the cassette's file")
    return mode


def fault_rules(env: dict[str, str] | None = None) -> list[dict]:
    """INTEGRATIONS_FAULTS: a JSON list of `Faulty`'s rules, which a harness sets so
    the programs it runs fail as it does; [] when it is not set. Raises `ModeError`
    when it is set without PUBTEST_RUN, and ValueError when it is no list of rules."""
    env = os.environ if env is None else env
    raw = env.get(FAULTS)
    if not raw:
        return []
    if not env.get(MARKER):
        raise ModeError(f"{FAULTS} without {MARKER}: only a test harness makes calls fail on purpose, "
                        "so this process does not start")
    try:
        rules = json.loads(raw)
    except ValueError:
        rules = None
    if not isinstance(rules, list) or not all(isinstance(r, dict) and "effect" in r for r in rules):
        raise ValueError(f"{FAULTS} is a JSON list of Faulty's rules, each with an effect, not {raw!r}")
    for rule in rules:
        Fault(rule)  # an effect that is not one is refused here, not at the call
    return rules


def current_transport() -> Transport:
    """The transport installed by `use()` in this context, else the one
    INTEGRATIONS_MODE picks: `Network()` (live), `Cassette(INTEGRATIONS_CASSETTE)`
    (replay) or `Recorder(Network(), INTEGRATIONS_CASSETTE)` (record), which saves
    when the process exits; under `Faulty` with INTEGRATIONS_FAULTS's rules when it
    names some (`fault_rules()`), which count this process's calls. Raises
    `ModeError` as `check_mode()` does, and `CassettePathError` when
    INTEGRATIONS_CASSETTE resolves outside the cassettes directory
    (`INTEGRATIONS_CASSETTES`, if set)."""
    mode = check_mode()
    installed = _installed.get()
    if installed:
        return installed[-1]
    path = str(cassette_path(os.environ[CASSETTE])) if mode != "live" else ""
    rules = fault_rules()
    key = (mode, path)
    if key not in _by_mode:
        if mode == "live":
            _by_mode[key] = Network()
        elif mode == "replay":
            _by_mode[key] = _cassette_at(path)
            _named[key] = os.environ[CASSETTE]
        else:
            recorder = Recorder(Network(), path, shared=shared_from())
            atexit.register(_save_at_exit, recorder)
            _by_mode[key] = recorder
    if not rules:
        return _by_mode[key]
    faulted = (mode, path, os.environ[FAULTS])
    if faulted not in _faulty:
        _faulty[faulted] = Faulty(_by_mode[key], rules, shared=shared_from())
    return _faulty[faulted]


def _cassette_at(path: str) -> Cassette:
    """The cassette at `path`, or, when there is none, one that says so to any call but
    a local one's."""
    if Path(path).is_file():
        return Cassette(path, mode="replay", shared=shared_from())
    # As pubtest names a scenario's cassette: the feature's stem, then the scenario's slug.
    root = os.path.realpath(os.environ.get(CASSETTES) or Path(path).parent)
    name = str(Path(path).resolve().relative_to(root)) if Path(path).resolve().is_relative_to(root) else Path(path).name
    empty = {"format": FORMAT, "scenario": name.removesuffix(".json"), "current": {"calls": []}}
    cassette = Cassette(empty, mode="replay", shared=shared_from())
    cassette.missing = f"no cassette for {cassette.scenario}: record it (`pubtest record`)"
    return cassette


def cassette_reports() -> list[dict]:
    """For a harness to check at exit what a process it ran replayed: one entry per
    cassette `current_transport()` answered from in this process, its
    INTEGRATIONS_CASSETTE as the process was given it (`cassette`) and its
    `Cassette.report()`."""
    return [{"cassette": _named[key], **transport.report()} for key, transport in list(_by_mode.items())
            if isinstance(transport, Cassette) and key in _named]


def write_report(path: Path | str | None = None) -> None:
    """What this process replayed (`cassette_reports()`), a JSON line each, at the end of
    the file `path`, by default INTEGRATIONS_CASSETTE_REPORT: a harness's hook for the
    programs a scenario runs. Nothing without either."""
    target = path or os.environ.get(REPORT)
    if not target:
        return
    with open(target, "a", encoding="utf-8") as out:
        for report in cassette_reports():
            out.write(json.dumps({"pid": os.getpid(), "language": "python", **report}) + "\n")


def child_reports(path: Path | str | None = None) -> list[dict]:
    """What the programs a scenario ran replayed, from their reports (`write_report()`)
    in `path`, by default INTEGRATIONS_CASSETTE_REPORT; [] when there is none. A harness
    gives them to the scenario's `Cassette.close()`, so a call only a program made is not
    taken for one never made."""
    target = path or os.environ.get(REPORT)
    if not target or not Path(target).is_file():
        return []
    return [json.loads(line) for line in Path(target).read_text(encoding="utf-8").splitlines() if line.strip()]


def _save_at_exit(recorder: Recorder) -> None:
    if recorder.calls:
        try:
            recorder.save()
        except (OSError, SecretInRecording) as e:
            print(f"integrations: the recording was not saved: {e}", file=sys.stderr)


def current_clock() -> tuple[Callable[[], float], Callable[[float], None], Callable[[], float]]:
    """The clock (seconds), sleep and random a `Caller` given none of them uses: the
    ones `use_clock()` installed in this context, else time.monotonic, time.sleep and
    random.random."""
    import random  # noqa: PLC0415

    clock, sleep, jitter = time.monotonic, time.sleep, random.random
    for installed in _clocks.get():
        clock, sleep, jitter = (installed[0] or clock, installed[1] or sleep, installed[2] or jitter)
    return clock, sleep, jitter


@contextmanager
def use_clock(clock: Callable[[], float] | None = None, sleep: Callable[[float], None] | None = None,
              random: Callable[[], float] | None = None) -> Iterator[None]:
    """Within the block, a Caller given no clock, sleep or random uses these, each
    looked up at each call, so a harness reaches a Caller made before it. Each one
    not given stays as it was. For test harnesses only."""
    token = _clocks.set((*_clocks.get(), (clock, sleep, random)))
    try:
        yield
    finally:
        _clocks.reset(token)


@contextmanager
def use(transport: Transport) -> Iterator[Transport]:
    """Within the block, `current_transport()` is `transport` in this context, so a
    Caller given none calls through it. For test harnesses only."""
    token = _installed.set((*_installed.get(), transport))
    try:
        yield transport
    finally:
        _installed.reset(token)
