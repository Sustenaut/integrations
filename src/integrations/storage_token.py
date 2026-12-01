"""`integrations storage-token`: a token for storage.sustenaut.eu, for the person at this
machine, on standard output and nothing else there:

    export SOURCES_TOKEN="$(integrations storage-token)"

The first time, and once the session has ended (a day after signing in), it opens the
team sign-in in a browser; `--device` prints an address to open on any machine instead.
Until then it only refreshes. The access token it prints lasts five minutes. What it keeps
is the session's refresh token alone, in $XDG_STATE_HOME/integrations/storage-sign-in.json
(~/.local/state without it), mode 600 in a directory of mode 700. `--sign-out` ends the
session at the sign-in and removes the file.

The browser comes back to http://127.0.0.1:<a free port>/callback with a code, taken only
with this sign-in's own state and from this issuer, and worth nothing without the verifier,
which never leaves this process.
"""

from __future__ import annotations

import http.server
import json
import os
import stat
import sys
import time
import webbrowser
from pathlib import Path
from typing import Callable
from urllib.parse import parse_qs, urlsplit

from .calls import Caller, IntegrationError
from .clients.sign_in import Pkce, SignIn, SignInRefused, Tokens

ISSUER = "https://auth.sustenaut.eu/realms/team"
CLIENT = "storage-cli"
# How long a person has to sign in.
WAIT = 300.0
PENDING = "authorization_pending"
SLOW_DOWN = "slow_down"


class NotSignedIn(Exception):
    """There is no session, and none may be started here."""


class SignInFailed(Exception):
    """The person did not sign in: what the browser came back with, or that it did not."""


class UnsafeFile(Exception):
    """The session's file is one another person could have read or written."""


def state_file(env: dict[str, str] | None = None) -> Path:
    env = dict(os.environ) if env is None else env
    base = env.get("XDG_STATE_HOME") or ""
    root = Path(base) if base.startswith("/") else Path(env.get("HOME") or Path.home()) / ".local" / "state"
    return root / "integrations" / "storage-sign-in.json"


class Session:
    """The refresh token, kept in a file only its owner reads."""

    def __init__(self, path: Path, sign_in: SignIn):
        self.path, self.whose = path, {"issuer": sign_in.issuer, "client": sign_in.client}

    def read(self) -> str | None:
        try:
            fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW)
        except FileNotFoundError:
            return None
        except OSError:
            raise UnsafeFile(f"{self.path} is not a file of yours: remove it") from None
        with os.fdopen(fd, encoding="utf-8") as file:
            info = os.fstat(file.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise UnsafeFile(f"{self.path} must be yours alone (mode 600): remove it, and sign in again")
            try:
                kept = json.load(file)
            except ValueError:
                return None
        if not isinstance(kept, dict) or {k: kept.get(k) for k in self.whose} != self.whose:
            return None
        token = kept.get("refresh_token")
        return token if isinstance(token, str) and token else None

    def write(self, refresh_token: str) -> None:
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(self.path.parent, 0o700)
        part = self.path.with_name(f"{self.path.name}.{os.getpid()}.part")
        fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as file:
                json.dump({**self.whose, "refresh_token": refresh_token}, file)
            os.replace(part, self.path)
        except BaseException:
            part.unlink(missing_ok=True)
            raise

    def forget(self) -> None:
        self.path.unlink(missing_ok=True)


class _Callback(http.server.BaseHTTPRequestHandler):
    """The one address the browser comes back to. It answers nothing of what it was sent."""

    def do_GET(self) -> None:  # noqa: N802 - the base class's name
        url = urlsplit(self.path)
        given = {k: v[0] for k, v in parse_qs(url.query).items()}
        # Anything else on this machine may ask here: only this sign-in's own answer counts.
        if url.path != "/callback" or given.get("state") != self.server.state:
            return self._say(404, "Not here.\n")
        self.server.given = given
        self._say(200, "Signed in. You can close this tab.\n" if "code" in given
                  else "Not signed in. You can close this tab.\n")

    def _say(self, status: int, text: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(text.encode())

    def log_message(self, *args: object) -> None:
        """Nothing: a request's line holds the code."""


def in_browser(sign_in: SignIn, say: Callable[[str], None], browse: Callable[[str], object] = webbrowser.open,
               wait: float = WAIT) -> Tokens:
    pkce = Pkce()
    with http.server.HTTPServer(("127.0.0.1", 0), _Callback) as server:
        server.state, server.given, server.timeout = pkce.state, None, 1
        redirect = f"http://127.0.0.1:{server.server_address[1]}/callback"
        url = sign_in.authorize_url(redirect, pkce)
        say(f"Sign in, in the browser that opens, or at:\n{url}")
        browse(url)
        until = time.monotonic() + wait
        while server.given is None:
            if time.monotonic() > until:
                raise SignInFailed("nobody signed in: run it again, or with --device")
            server.handle_request()
        given = server.given
    if given.get("iss", sign_in.issuer) != sign_in.issuer:
        raise SignInFailed("the browser came back from another sign-in")
    if "code" not in given:
        raise SignInFailed(f"the sign-in said {given.get('error', 'no')[:100]!r}")
    return sign_in.exchange(given["code"], redirect, pkce)


def on_a_device(sign_in: SignIn, say: Callable[[str], None], sleep: Callable[[float], None] | None = None) -> Tokens:
    sleep = sleep or sign_in.caller.sleep
    device = sign_in.start_device()
    say(f"Open {device.url}\nand check that it shows the code {device.user_code}")
    interval, waited = device.interval, 0.0
    while waited < device.expires_in:
        sleep(interval)
        waited += interval
        try:
            return sign_in.poll_device(device)
        except SignInRefused as e:
            if e.error == SLOW_DOWN:
                interval += 5
            elif e.error != PENDING:
                raise
    raise SignInFailed("nobody signed in: run it again")


def tokens(sign_in: SignIn, session: Session, start: Callable[[], Tokens] | None) -> Tokens:
    """The person's tokens, refreshed, or after `start`, a sign-in; `NotSignedIn` where there is
    none to start. The session is kept, or forgotten once the sign-in has ended it."""
    kept = session.read()
    found = None
    if kept:
        try:
            found = sign_in.refresh(kept)
        except SignInRefused as e:
            if e.error != "invalid_grant":
                raise
            session.forget()
    if found is None:
        if start is None:
            raise NotSignedIn("not signed in: run `integrations storage-token` at a terminal")
        found = start()
    if found.refresh_token:
        session.write(found.refresh_token)
    return found


def run(caller: Caller, *, device: bool = False, sign_in_here: bool = True, sign_out: bool = False,
        path: Path | None = None, browse: Callable[[str], object] = webbrowser.open, wait: float = WAIT) -> int:
    def say(line: str) -> None:
        print(line, file=sys.stderr, flush=True)

    sign_in = SignIn(caller, CLIENT, ISSUER)
    session = Session(path or state_file(), sign_in)
    start = (lambda: on_a_device(sign_in, say)) if device else (lambda: in_browser(sign_in, say, browse, wait))
    try:
        if sign_out:
            kept = session.read()
            if kept:
                sign_in.revoke(kept)
            session.forget()
            say("Signed out." if kept else "Not signed in.")
            return 0
        found = tokens(sign_in, session, start if sign_in_here else None)
    except (NotSignedIn, UnsafeFile) as e:
        say(f"integrations: {e}")
        return 2
    except (IntegrationError, SignInFailed) as e:
        say(f"integrations: {e}")
        return 1
    if not found.claims.get("access"):
        say(f"integrations: {found.claims.get('email', 'you')} holds no storage role: a controller gives one on "
            f"{ISSUER}/access")
    print(found.access_token)
    return 0
