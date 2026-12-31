"""What a call is made of: the request and the answer, a program's run and how it
ended, and the two that do it for real.

`Network` is the only thing that reaches the network, and `Programs` the only thing
that runs a program. `calls.Caller` hands each request to a transport: one of these,
or one of `transports`' (a recording's). Code outside imports all of this from `calls`.
"""

from __future__ import annotations

import http.client
import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Mapping, Protocol

from . import __version__, registry

# A value shorter than this is not looked for as a secret.
MIN_SECRET = 4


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
