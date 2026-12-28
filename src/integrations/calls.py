"""Every call to an outside service goes through a `Caller`, which makes it and
writes one record of it.

A record says who called what, how long it took and how it ended. It never holds
a body, a full URL or a token, so a sink can keep it anywhere. `Network` is the
only thing that reaches the network, and `Programs` the only thing that runs a
program; a client takes a `Caller` and nothing else,
so its tests run on a cassette (`integrations.transports`) or a client's fake. A
`Caller` given no transport calls through `transports.current_transport()`: the
network, unless a test harness says otherwise.

The operation's class sets its timeout and how often it is tried, so a call a
person is waiting on is not retried behind their back. A retry is only for a call
that is safe to repeat, or that says it is. It waits a random time up to 2**n
seconds (full jitter, so callers that failed together don't retry together), or what
the provider's Retry-After says, up to the class's timeout. A call never runs past its
class's timeout times its tries, waits included.
"""

from __future__ import annotations

import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from copy import copy
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Callable, Mapping, Protocol, Sequence

from . import __version__, registry

IDEMPOTENT = {"GET", "HEAD", "PUT", "DELETE"}
RETRY_STATUSES = {429, 502, 503, 504}
# The statuses whose Retry-After says how long to wait.
WAIT_STATUSES = {429, 503}


@dataclass(frozen=True)
class Policy:
    timeout: float
    tries: int


# Each class's timeout (seconds) and tries, from classes.json, which clients/js/caller.js
# is generated from too, so both languages call the same way.
POLICIES = {name: Policy(c["timeout"], c["tries"]) for name, c in registry.classes().items()}


@dataclass(frozen=True)
class Request:
    method: str
    url: str
    headers: dict[str, str] = field(default_factory=dict)
    body: bytes | None = None
    # A call that is safe to repeat though its method does not say so.
    repeatable: bool = False
    # The call's plugin and operation, which `Caller.call` sets, for a transport that
    # answers by them (a Cassette, Faulty).
    plugin: str = ""
    operation: str = ""
    # An HTTP proxy the request goes through (net.exit's egress), else none but the
    # environment's own.
    proxy: str | None = None
    # The most bytes an answer's body may have. A larger one is not read: its error says so.
    limit: int | None = None
    # Whether a redirect is followed, wherever it leads. If not, it is the answer.
    redirects: bool = True


@dataclass(frozen=True)
class Response:
    """What came back: a status and a body, or the error that stopped it."""

    status: int | None
    body: bytes = b""
    error: str | None = None
    etag: str | None = None
    retry_after: str | None = None
    # Every header of the answer, for a Recorder to keep the ones its rules name.
    headers: dict[str, str] = field(default_factory=dict, compare=False)

    @property
    def ok(self) -> bool:
        return self.status is not None and 200 <= self.status < 300 and self.error is None

    def json(self) -> Any:
        return json.loads(self.body) if self.body.strip() else None


class IntegrationError(Exception):
    """A call did not do what was asked."""

    def __init__(self, plugin: str, operation: str, detail: str):
        super().__init__(f"{plugin} {operation}: {detail}")
        self.plugin, self.operation, self.detail = plugin, operation, detail


class Unavailable(IntegrationError):
    """The provider did not answer, or failed: another try may work. `response` is
    the last answer, if there was one, for a client that reads a failure's body."""

    def __init__(self, plugin: str, operation: str, detail: str, response: Response | None = None):
        super().__init__(plugin, operation, detail)
        self.response = response


class Refused(IntegrationError):
    """The provider answered no: trying again will not change that."""


class UndeclaredProgram(ValueError):
    """A program, or an argv of one, no plugin's program block declares."""


class SecretInArgv(ValueError):
    """An argument is a secret's value, which any process on the machine can read."""


@dataclass(frozen=True)
class ProgramRequest:
    """One run of a program: `argv`, what it reads on standard input, the variables
    set for it over this process's own (None: it doesn't get this process's), and where it runs."""

    argv: tuple[str, ...]
    input: bytes | None = None
    env: Mapping[str, str | None] = field(default_factory=dict)
    cwd: str | os.PathLike[str] | None = None
    # What it reads is a secret's value: never recorded, never an argument.
    secret_input: bool = False
    # The call's plugin and operation, and whether the operation is local, which
    # `Caller.run` (and integrations-shim) set, for a transport that answers by them.
    plugin: str = ""
    operation: str = ""
    local: bool = False

    @property
    def name(self) -> str:
        return registry.program_name(self.argv[0])


@dataclass(frozen=True)
class ProgramResult:
    """How a program ended: its exit (a signal's number, negative, as subprocess gives
    it) and what it wrote, or the error that stopped it, "timeout" or "not installed"."""

    exit: int | None
    stdout: bytes = b""
    stderr: bytes = b""
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.exit == 0

    def text(self) -> str:
        return self.stdout.decode("utf-8", "replace")

    def error_text(self) -> str:
        return self.stderr.decode("utf-8", "replace")

    def json(self) -> Any:
        return json.loads(self.stdout) if self.stdout.strip() else None


class Transport(Protocol):
    def send(self, request: Request, timeout: float) -> Response:
        ...

    def run(self, request: ProgramRequest, timeout: float) -> ProgramResult:
        ...


SHIM = "integrations-shim"


def is_shim(path: str) -> bool:
    """Whether `path` is integrations-shim under a program's name."""
    return os.path.basename(os.path.realpath(path)) in (SHIM, f"{SHIM}.js")


def find_program(name: str, path: str, cwd: str | os.PathLike[str] | None = None) -> tuple[str | None, str]:
    """The file argv[0] is, on `path` (or under `cwd`, when it names a directory),
    and `path` without the directories in which it is integrations-shim: what runs is
    the real program, and what that runs is not recorded a second time."""
    if os.path.dirname(name):
        whole = os.path.join(os.fspath(cwd) if cwd is not None else os.getcwd(), name)
        return (whole if os.path.isfile(whole) and os.access(whole, os.X_OK) else None), path
    kept = os.pathsep.join(d for d in path.split(os.pathsep) if not is_shim(os.path.join(d or os.curdir, name)))
    return shutil.which(name, path=kept), kept


def environment(request: ProgramRequest) -> dict[str, str]:
    """What a program finds in its environment: this process's, with the request's variables over it."""
    return {name: value for name, value in {**os.environ, **request.env}.items() if value is not None}


class Programs:
    """Runs programs: no shell, the program found on PATH here and nowhere else, its
    environment this process's with the request's variables over it. With no input it
    reads an empty one."""

    def run(self, request: ProgramRequest, timeout: float) -> ProgramResult:
        env = environment(request)
        found, path = find_program(request.argv[0], env.get("PATH", os.defpath), request.cwd)
        if found is None:
            return ProgramResult(None, error="not installed")
        try:
            # The argv is a declared program's (registry.program_call), and no shell reads it.
            done = subprocess.run([found, *request.argv[1:]], input=request.input or b"", capture_output=True,
                                  env={**env, "PATH": path}, cwd=request.cwd, timeout=timeout, check=False)
        except subprocess.TimeoutExpired:
            return ProgramResult(None, error="timeout")
        except PermissionError:
            return ProgramResult(None, error="not installed")
        return ProgramResult(done.returncode, done.stdout, done.stderr)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        """No request to where it leads: the redirect comes back as the refusal it then is."""


# What no address holds as it is: http.client refuses some of these, and urllib drops others unsaid.
_NO_ADDRESS = re.compile(r"[\x00-\x20\x7f]")


class Network(Programs):
    """The live transport: the network, and (`Programs`) the programs on this machine."""

    def send(self, request: Request, timeout: float) -> Response:
        if not request.url.startswith("https://"):
            return Response(None, error="not https")
        if _NO_ADDRESS.search(request.url):
            return Response(None, error="not an address: it has a space or a control character")
        # Cloudflare refuses urllib's own User-Agent with a 403 before the request
        # reaches whoever it was for.
        outgoing = urllib.request.Request(request.url, data=request.body, method=request.method,
                                          headers={"User-Agent": f"integrations/{__version__}", **request.headers})
        # A request with a proxy (net.exit's egress) goes through that proxy alone.
        handlers: list[Any] = [urllib.request.ProxyHandler({"https": request.proxy})] if request.proxy else []
        handlers += [] if request.redirects else [_NoRedirect]
        open_ = urllib.request.build_opener(*handlers).open if handlers else urllib.request.urlopen
        try:
            with open_(outgoing, timeout=timeout) as answer:  # noqa: S310 - https only
                body, error = _body(answer, request.limit)
                return Response(answer.status, body, error, etag=answer.headers.get("ETag"), headers=_headers(answer.headers))
        except urllib.error.HTTPError as e:
            return Response(e.code, _refusal(e), retry_after=e.headers.get("Retry-After") if e.headers else None,
                            headers=_headers(e.headers))
        except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as e:
            return Response(None, error=f"no answer: {getattr(e, 'reason', e)}")


def _body(answer: Any, limit: int | None) -> tuple[bytes, str | None]:
    """An answer's body, or none and why. Raises IncompleteRead for one that was cut off."""
    if limit is None:
        return answer.read(), None
    body = answer.read(limit + 1)
    if len(body) > limit:
        return b"", f"larger than {limit} bytes"
    if getattr(answer, "length", None):  # http.client says nothing of this when given a size
        raise http.client.IncompleteRead(body, answer.length)
    return body, None


def _refusal(e: urllib.error.HTTPError) -> bytes:
    """An error answer's body, or what came of it: its status is an answer even when the body is cut off."""
    try:
        return e.read()
    except http.client.IncompleteRead as cut:
        return cut.partial
    except OSError:
        return b""


def _headers(headers: Any) -> dict[str, str]:
    try:
        return {k: v for k, v in headers.items()} if headers else {}
    except AttributeError:
        return {}


@dataclass(frozen=True)
class CallRecord:
    """One call, as schemas/call-record.schema.json describes it."""

    at: str
    repo: str
    app: str
    plugin: str
    operation: str
    request_id: str
    latency_ms: int
    status: int | None
    outcome: str
    retries: int
    bytes_in: int
    bytes_out: int
    mode: str
    route: str


class Sink(Protocol):
    def write(self, record: CallRecord) -> None:
        ...


class NullSink:
    def write(self, record: CallRecord) -> None:
        """Keep nothing: the default until the call log exists."""


class MemorySink:
    def __init__(self) -> None:
        self.records: list[CallRecord] = []

    def write(self, record: CallRecord) -> None:
        self.records.append(record)


class StdoutSink:
    """One JSON line per call, for a service's log until the call log exists."""

    def write(self, record: CallRecord) -> None:
        print(json.dumps(asdict(record), sort_keys=True), flush=True)


class JsonlSink:
    def __init__(self, path: Path):
        self.path = path

    def write(self, record: CallRecord) -> None:
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(asdict(record), sort_keys=True) + "\n")


def read_modes(root: Path) -> dict[str, str]:
    """Each plugin's mode in the integrations.json under `root`. A plugin
    declared both ways counts as required."""
    data = json.loads((root / "integrations.json").read_text(encoding="utf-8"))
    pairs = [(u["plugin"], u.get("mode", "required")) for u in data.get("uses", [])]
    pairs += [(p, s.get("mode", "required")) for s in data.get("terraform", []) for p in s["plugins"]]
    modes: dict[str, str] = {}
    for plugin, mode in pairs:
        modes[plugin] = "required" if "required" in (mode, modes.get(plugin)) else mode
    return modes


def _retry_after(value: str | None) -> float | None:
    """Retry-After's seconds, from a number of them or an HTTP date; None if it says neither."""
    if not value:
        return None
    if value.strip().isdigit():
        return float(value)
    try:
        return max(0.0, parsedate_to_datetime(value).timestamp() - time.time())
    except (TypeError, ValueError):
        return None


# A value shorter than this is not looked for as a secret.
MIN_SECRET = 4


def program_request(argv: Sequence[str], *, input: bytes | str | None = None,  # noqa: A002 - as subprocess names it
                    env: Mapping[str, str | None] | None = None, cwd: str | os.PathLike[str] | None = None,
                    secret_input: bool = False, operation: str | None = None,
                    known: Callable[[str], bool] = lambda value: False) -> tuple[ProgramRequest, dict[str, Any]]:
    """A run of `argv` as its plugin's program block declares it, and the block's row
    for it. `operation` is what the caller says it is, where the row allows it. An argument may be no secret's value: of a variable any plugin's
    `record.secret.env` names, of a secret input, or one `known` says a recording has
    seen (`transports.secrets_of`). Raises `SecretInArgv`, then `UndeclaredProgram`; neither says a value."""
    argv = tuple(argv)
    if not argv or not all(isinstance(a, str) for a in argv):
        raise TypeError("argv is a program's name and its arguments, each text")
    called = registry.program_call(argv, operation)
    row = called[1] if called else {}
    secret_input = secret_input or bool(row.get("secret_input"))
    data = input.encode("utf-8") if isinstance(input, str) else input
    # The caller's own variables, and this process's: a value set over another is still one.
    secrets = {v for given in (os.environ, env or {}) for v in (given.get(n) for n in registry.secret_env()) if v}
    if secret_input and data:
        secrets |= {data.decode("utf-8", "replace"), data.decode("utf-8", "replace").strip()}
    for i, arg in enumerate(argv):
        for value in (arg, arg.partition("=")[2]):
            if len(value) >= MIN_SECRET and (value in secrets or known(value)):
                raise SecretInArgv(f"argument {i} of {registry.program_name(argv[0])} is a secret's value: "
                                   "pass it on standard input")
    if called is None:
        raise UndeclaredProgram(f"no plugin declares the program call: {' '.join(argv)}")
    return ProgramRequest(argv, data, dict(env or {}), cwd, secret_input, called[0], row["operation"],
                          row["local"]), row


def transient(request: ProgramRequest, result: ProgramResult) -> bool:
    """Whether a try's end is one another try may not meet: it ran out of time, or its
    program names the exit, or what it said, as transient."""
    if result.error == "timeout":
        return True
    owner = registry.programs().get(request.name)
    rule = owner[1].get("transient", {}) if owner else {}
    if result.exit in (None, 0):
        return False
    return (result.exit in rule.get("exits", [])
            or bool(rule.get("stderr") and re.search(rule["stderr"], result.error_text())))


def _policy(operation: dict) -> Policy:
    """The operation's class's timeout and tries, or its own where it names them."""
    policy = POLICIES[operation["class"]]
    return Policy(operation.get("timeout", policy.timeout), operation.get("tries", policy.tries))


class Caller:
    """`clock` (seconds), `sleep` and `random` default to the current ones
    (`transports.current_clock()`: time.monotonic, time.sleep and random.random unless
    a harness's `use_clock()` says otherwise), looked up at each call."""

    def __init__(self, repo: str, app: str = "", *, sink: Sink | None = None, transport: Transport | None = None,
                 modes: dict[str, str] | None = None, clock: Callable[[], float] | None = None,
                 sleep: Callable[[float], None] | None = None, new_id: Callable[[], str] = lambda: uuid.uuid4().hex,
                 random: Callable[[], float] | None = None):
        self.repo, self.app = repo, app
        self.sink = sink or NullSink()
        self._transport = transport
        self.modes = modes or {}
        self._clock, self._sleep, self._random = clock, sleep, random
        self.new_id = new_id
        self.classes = {(p.id, o["name"]): o for p in registry.plugins().values() for o in p.operations}

    def _current(self, which: int) -> Callable:
        from .transports import current_clock
        return current_clock()[which]

    @property
    def clock(self) -> Callable[[], float]:
        return self._clock or self._current(0)

    @clock.setter
    def clock(self, clock: Callable[[], float] | None) -> None:
        self._clock = clock

    @property
    def sleep(self) -> Callable[[float], None]:
        return self._sleep or self._current(1)

    @sleep.setter
    def sleep(self, sleep: Callable[[float], None] | None) -> None:
        self._sleep = sleep

    @property
    def random(self) -> Callable[[], float]:
        return self._random or self._current(2)

    @random.setter
    def random(self, random: Callable[[], float] | None) -> None:
        self._random = random

    @property
    def transport(self) -> Transport:
        """The transport it was given, else the current one (`transports.current_transport()`),
        looked up at each call so a harness's `use()` reaches a caller made before it."""
        if self._transport is not None:
            return self._transport
        from .transports import current_transport
        return current_transport()

    @transport.setter
    def transport(self, transport: Transport | None) -> None:
        self._transport = transport

    def for_repo(self, repo: str) -> Caller:
        """The same caller, on behalf of a project, so its records are that project's."""
        other = copy(self)
        other.repo = repo
        return other

    def mode(self, plugin: str) -> str:
        return self.modes.get(plugin, "required")

    def call(self, plugin: str, operation: str, request: Request, *, request_id: str | None = None,
             refused: Callable[[Response], bool] | None = None) -> Response:
        """Make the call and write its record. A provider's refusal comes back
        as its response, for the client to read. Raises `Unavailable` when
        there is no answer, or only a failure, after every try. `refused` is for
        a provider that says no in a successful response, so the record says so."""
        registered = self.classes.get((plugin, operation))
        if registered is None:
            raise ValueError(f"{plugin} {operation} is not a registered operation")
        from .transports import check_mode
        check_mode()
        transport = self.transport
        request = replace(request, plugin=plugin, operation=operation)
        policy = _policy(registered)
        tries = policy.tries if request.repeatable or request.method in IDEMPOTENT else 1
        started = self.clock()
        deadline = started + policy.timeout * tries
        response = transport.send(request, policy.timeout)
        retries = 0
        while retries + 1 < tries and self._worth_retrying(response):
            wait = self._wait(response, retries, policy.timeout)
            left = deadline - self.clock() - wait
            if left <= 0:
                break
            self.sleep(wait)
            retries += 1
            response = transport.send(request, min(policy.timeout, left))
        latency = int((self.clock() - started) * 1000)
        failed = response.status is None or response.status >= 500 or response.status == 429
        self._keep(CallRecord(
            at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), repo=self.repo, app=self.app, plugin=plugin,
            operation=operation, request_id=request_id or self.new_id(), latency_ms=latency, status=response.status,
            outcome="unavailable" if failed else "ok" if response.ok and not self._says_no(response, refused)
            else "refused", retries=retries,
            bytes_in=len(response.body), bytes_out=len(request.body or b""), mode=self.mode(plugin),
            route=registered["route"]))
        if failed:
            raise Unavailable(plugin, operation, response.error or f"HTTP {response.status}",
                              response if response.status is not None else None)
        return response

    def run(self, plugin: str, operation: str, argv: Sequence[str], *, input: bytes | str | None = None,  # noqa: A002
            env: Mapping[str, str | None] | None = None, cwd: str | os.PathLike[str] | None = None,
            secret_input: bool = False, refused: Callable[[ProgramResult], bool] | None = None,
            request_id: str | None = None) -> ProgramResult:
        """Run a program a plugin declares and write its record, whose status is its
        exit. An exit other than 0 comes back as its result, for the client to read.
        Raises `Unavailable` when it is not installed or ran out of time in every try,
        `UndeclaredProgram` when the plugin's program block does not give `argv` to this
        operation, and `SecretInArgv` when an argument is a secret's value. Only an
        operation the plugin marks repeatable is tried again, and only when it ran out
        of time or its exit is one the plugin names as transient. `secret_input` is for
        an input that is a secret's value; `refused`, as in `call`, for a program that
        says no with exit 0."""
        registered = self.classes.get((plugin, operation))
        if registered is None:
            raise ValueError(f"{plugin} {operation} is not a registered operation")
        from .transports import check_mode, secrets_of
        check_mode()
        transport = self.transport
        request, row = program_request(argv, input=input, env=env, cwd=cwd, secret_input=secret_input,
                                       operation=operation, known=secrets_of(transport))
        if (request.plugin, request.operation) != (plugin, operation):
            raise UndeclaredProgram(f"{' '.join(request.argv)} is {request.plugin} {request.operation}, "
                                    f"not {plugin} {operation}")
        run = getattr(transport, "run", None)
        if run is None:
            raise TypeError(f"{type(transport).__name__} runs no programs: a transport needs run() beside send()")
        policy = _policy(registered)
        timeout, tries = row["timeout"] or policy.timeout, policy.tries if row["repeatable"] else 1
        started = self.clock()
        deadline = started + timeout * tries
        result = run(request, timeout)
        retries = 0
        while retries + 1 < tries and transient(request, result):
            wait = self.random() * 2 ** retries
            left = deadline - self.clock() - wait
            if left <= 0:
                break
            self.sleep(wait)
            retries += 1
            result = run(request, min(timeout, left))
        latency = int((self.clock() - started) * 1000)
        failed = result.exit is None
        self._keep(CallRecord(
            at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), repo=self.repo, app=self.app, plugin=plugin,
            operation=operation, request_id=request_id or self.new_id(), latency_ms=latency, status=result.exit,
            outcome="unavailable" if failed else "ok" if result.ok and not self._says_no(result, refused) else "refused",
            retries=retries, bytes_in=len(result.stdout) + len(result.stderr), bytes_out=len(request.input or b""),
            mode=self.mode(plugin), route=registered["route"]))
        if failed:
            raise Unavailable(plugin, operation, f"{request.name}: {result.error or 'no answer'}")
        return result

    def opener(self, plugin: str, operation: str, *, refused: Callable[[Response], bool] | None = None,
               repeatable: bool = False) -> Callable[..., Response]:
        """A function `open(method, url, headers=None, body=None) -> Response` for code
        that takes one in place of making its own requests: each request it opens is
        `call(plugin, operation, ...)`, with the policy, retries, record and transport
        that come with it. `body` is bytes or text. A refusal comes back as its
        Response; no answer raises `Unavailable`."""
        if (plugin, operation) not in self.classes:
            raise ValueError(f"{plugin} {operation} is not a registered operation")

        def open_(method: str, url: str, headers: dict[str, str] | None = None,
                  body: bytes | str | None = None) -> Response:
            data = body.encode("utf-8") if isinstance(body, str) else body
            return self.call(plugin, operation, Request(method, url, dict(headers or {}), data, repeatable),
                             refused=refused)
        return open_

    def note(self, plugin: str, operation: str, *, request_id: str, latency_ms: int, status: int | None,
             outcome: str) -> None:
        """A record of time that wasn't a call to a provider: how long a request took
        the service, or the app that made it."""
        registered = self.classes.get((plugin, operation))
        if registered is None:
            raise ValueError(f"{plugin} {operation} is not a registered operation")
        self._keep(CallRecord(
            at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), repo=self.repo, app=self.app, plugin=plugin,
            operation=operation, request_id=request_id, latency_ms=latency_ms, status=status, outcome=outcome,
            retries=0, bytes_in=0, bytes_out=0, mode=self.mode(plugin), route=registered["route"]))

    @staticmethod
    def _says_no(response: Any, refused: Callable[[Any], bool] | None) -> bool:
        """A body that can't be read isn't a refusal here: the client deals with it."""
        try:
            return refused is not None and refused(response)
        except ValueError:
            return False

    def _wait(self, response: Response, retries: int, timeout: float) -> float:
        """Seconds before the next try: the provider's Retry-After, up to the timeout, else
        a random time up to 2**retries."""
        asked = _retry_after(response.retry_after) if response.status in WAIT_STATUSES else None
        return min(asked, timeout) if asked is not None else self.random() * 2 ** retries

    @staticmethod
    def _worth_retrying(response: Response) -> bool:
        return response.status is None or response.status in RETRY_STATUSES

    def _keep(self, record: CallRecord) -> None:
        """A sink that fails loses the record, not the call."""
        try:
            self.sink.write(record)
        except Exception as e:  # noqa: BLE001 - whatever a sink raises
            print(f"integrations: could not keep a call record: {e}", file=sys.stderr)


@dataclass(frozen=True)
class Check:
    """Whether a plugin works now, from its client's `check()`."""

    plugin: str
    ok: bool
    detail: str = ""


@dataclass(frozen=True)
class Health:
    healthy: bool
    unhealthy: tuple[Check, ...] = ()
    alerts: tuple[Check, ...] = ()


def health(checks: list[Check], modes: dict[str, str]) -> Health:
    """A required plugin that fails makes the service unhealthy; an advisory
    one only alerts."""
    failed = [c for c in checks if not c.ok]
    unhealthy = tuple(c for c in failed if modes.get(c.plugin, "required") == "required")
    alerts = tuple(c for c in failed if c not in unhealthy)
    return Health(not unhealthy, unhealthy, alerts)
