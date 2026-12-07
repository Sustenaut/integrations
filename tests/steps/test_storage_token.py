"""`integrations storage-token`, against a fake sign-in and a stand-in for the browser."""

from __future__ import annotations

import base64
import contextlib
import hashlib
import io
import json
import stat
import threading
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

from integrations import cli, storage_token
from pubtest.core import Result
from pubtest.steps.fakes import fake
from pytest_bdd import given, parsers, scenarios, then, when

from .providers import caller, records

scenarios("storage-token.feature")

HOST = "auth.sustenaut.eu"
BASE = "/realms/team/protocol/openid-connect"
ROLES = {"corpus": ["storage-corpus"], "none": []}


def made(name: str) -> str:
    claims = {"email": "ann@example.org", "access": ROLES[name]}
    part = base64.urlsafe_b64encode(json.dumps(claims).encode()).rstrip(b"=").decode()
    return f"e30.{part}.{name}"


def session_file(ctx) -> Path:
    return ctx.directory / "state" / "storage-sign-in.json"


def keep(ctx, data) -> None:
    path = session_file(ctx)
    path.parent.mkdir(mode=0o700, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    path.chmod(0o600)


def kept(**changes) -> dict:
    return {"issuer": storage_token.ISSUER, "client": storage_token.CLIENT, "refresh_token": "r-1", **changes}


class Browser:
    """Comes back as the sign-in's redirect would, from a thread of its own: webbrowser.open returns at once."""

    def __init__(self, answer):
        self.answer, self.opened, self.shown, self.thread = answer, [], None, None

    def __call__(self, url: str) -> bool:
        self.opened.append(url)
        asked = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
        target = self.answer(asked)
        if target is not None:
            self.thread = threading.Thread(target=self._go, args=(target,))
            self.thread.start()
        return True

    def _go(self, target: str) -> None:
        try:
            with urllib.request.urlopen(target, timeout=10) as answer:  # noqa: S310 - 127.0.0.1
                self.shown = answer.read().decode()
        except urllib.error.HTTPError as e:
            self.shown = e.read().decode()


def back(asked: dict, path: str | None = None, **query) -> str:
    given_ = {"state": asked["state"], "iss": storage_token.ISSUER, "code": "c-1", **query}
    target = asked["redirect_uri"] if path is None else asked["redirect_uri"].replace("/callback", path)
    return f"{target}?" + urlencode({k: v for k, v in given_.items() if v is not None})


COMES_BACK = {
    "another sign-in's state": lambda asked: back(asked, state="another"),
    "no state": lambda asked: back(asked, state=None),
    "another path": lambda asked: back(asked, path="/elsewhere"),
    "another issuer": lambda asked: back(asked, iss="https://evil.example/realms/team"),
    'the error "access_denied"': lambda asked: back(asked, code=None, error="access_denied"),
    "nothing at all": lambda asked: None,
}


@given(parsers.parse('the sign-in answers with the token "{name}" and the refresh token "{refresh}"'))
def answers_tokens(ctx, monkeypatch, name, refresh):
    fake(ctx, monkeypatch, HOST).answer(f"POST {BASE}/token", 200,
                                        json.dumps({"access_token": made(name), "refresh_token": refresh}))


@given(parsers.parse('the sign-in answers with the token "{name}" and no refresh token'))
def answers_token(ctx, monkeypatch, name):
    fake(ctx, monkeypatch, HOST).answer(f"POST {BASE}/token", 200, json.dumps({"access_token": made(name)}))


@given(parsers.parse('the sign-in refuses with {status:d} "{error}"'))
def refuses(ctx, monkeypatch, status, error):
    fake(ctx, monkeypatch, HOST).answer(f"POST {BASE}/token", status, json.dumps({"error": error}))


@given(parsers.parse('the sign-in starts a device with the code "{code}", every {interval:d} seconds for {expires:d}'))
def starts_device(ctx, monkeypatch, code, interval, expires):
    fake(ctx, monkeypatch, HOST).answer(f"POST {BASE}/auth/device", 200, json.dumps({
        "device_code": "d-1", "user_code": code, "verification_uri": "https://auth.sustenaut.eu/realms/team/device",
        "interval": interval, "expires_in": expires}))


@given("the sign-in ends a session")
def ends_session(ctx, monkeypatch):
    fake(ctx, monkeypatch, HOST).answer(f"POST {BASE}/revoke", 200)


@given("the person signs in")
def signs_in(ctx):
    ctx.browser = Browser(back)


@given(parsers.parse("the person's browser comes back with {what}"))
def comes_back(ctx, what):
    ctx.browser, ctx.patience = Browser(COMES_BACK[what]), 0.5


@given(parsers.parse('the session holds the refresh token "{refresh}"'))
def holds(ctx, refresh):
    keep(ctx, kept(refresh_token=refresh))


@given(parsers.parse("the session file is {how}"))
def session_file_is(ctx, how):
    path = session_file(ctx)
    if how == "readable by others":
        path.chmod(0o644)
    elif how == "a link to another file":
        path.rename(path.with_name("elsewhere.json"))
        path.symlink_to("elsewhere.json")
    else:
        keep(ctx, {"not JSON": "{", "another sign-in's": kept(issuer="https://evil.example"),
                   "without a refresh token": kept(refresh_token="")}[how])


def ask(ctx, **options):
    ctx.browser = getattr(ctx, "browser", None) or Browser(lambda asked: None)
    ctx.naps = []
    ctx.sleep = ctx.naps.append
    ctx.acting()
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = storage_token.run(caller(ctx), path=session_file(ctx), browse=ctx.browser,
                                 wait=getattr(ctx, "patience", 10), **options)
    if ctx.browser.thread:
        ctx.browser.thread.join()
    ctx.ran(Result(code=code, stdout=out.getvalue(), stderr=err.getvalue(), argv=["integrations", "storage-token"]))


@given(parsers.parse('the session holds the refresh token "{refresh}" of the client "{client}"'))
def holds_of_client(ctx, refresh, client):
    keep(ctx, kept(refresh_token=refresh, client=client))


@when("I ask for an engine token")
def ask_engine_token(ctx):
    ask(ctx, service=storage_token.ENGINE)


@when("I ask for an engine token, starting no sign-in")
def ask_engine_token_no_sign_in(ctx):
    ask(ctx, service=storage_token.ENGINE, sign_in_here=False)


@when("a program asks for the engine's tokens, starting no sign-in")
def program_asks(ctx):
    ctx.attempt(lambda: storage_token.access_token(caller(ctx), storage_token.ENGINE, sign_in_here=False,
                                                   path=session_file(ctx)).access_token == made("corpus"))


@when(parsers.re(r'I ask where the engine\'s session is kept, with HOME "(?P<home>[^"]*)"'))
def where_engine_kept(ctx, home):
    ctx.attempt(lambda: str(storage_token.state_file({"HOME": home}, storage_token.ENGINE)))


@when("I ask for a storage token")
def ask_token(ctx):
    ask(ctx)


@when("I ask for a storage token, starting no sign-in")
def ask_token_no_sign_in(ctx):
    ask(ctx, sign_in_here=False)


@when("I ask for a storage token on another machine")
def ask_token_device(ctx):
    ask(ctx, device=True)


@when("I sign out")
def sign_out(ctx):
    ask(ctx, sign_out=True)


@when(parsers.re(r'I ask where the session is kept, with XDG_STATE_HOME "(?P<xdg>[^"]*)" and HOME "(?P<home>[^"]*)"'))
def where_kept(ctx, xdg, home):
    ctx.attempt(lambda: str(storage_token.state_file({"XDG_STATE_HOME": xdg, "HOME": home})))


@when(parsers.parse('I run the command "integrations {arguments}" with an empty home'))
def run_command(ctx, monkeypatch, arguments):
    monkeypatch.setenv("XDG_STATE_HOME", str(ctx.directory / "empty"))
    ctx.acting()
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(arguments.split())
    ctx.ran(Result(code=code, stdout=out.getvalue(), stderr=err.getvalue(), argv=["integrations", *arguments.split()]))


@then(parsers.parse('it prints exactly the token "{name}"'))
def prints_token(ctx, name):
    assert (ctx.outcome.code, ctx.outcome.stdout) == (0, made(name) + "\n"), ctx.outcome.describe()


@then("it prints nothing")
def prints_nothing(ctx):
    assert ctx.outcome.stdout == "", ctx.outcome.describe()


@then(parsers.parse("it ends with {code:d}"))
def ends_with(ctx, code):
    assert ctx.outcome.code == code, ctx.outcome.describe()


@then("no browser was opened")
def no_browser(ctx):
    assert ctx.browser.opened == []


@then(parsers.parse('the browser was shown "{text}"'))
def browser_shown(ctx, text):
    assert ctx.browser.shown.strip() == text


def asked(ctx) -> dict:
    [url] = ctx.browser.opened
    return {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}


@then("the browser was sent to sign in with PKCE, back to this machine")
def sent_to_sign_in(ctx):
    [url] = ctx.browser.opened
    given_ = asked(ctx)
    assert url.startswith(f"{storage_token.ISSUER}/protocol/openid-connect/auth?")
    assert given_["redirect_uri"].startswith("http://127.0.0.1:") and given_["redirect_uri"].endswith("/callback")
    assert {k: given_[k] for k in ("client_id", "response_type", "scope", "code_challenge_method")} == {
        "client_id": "storage-cli", "response_type": "code", "scope": "openid email offline_access",
        "code_challenge_method": "S256"}


def forms(ctx) -> list[dict]:
    return [{k: v[0] for k, v in parse_qs(r["body"]).items()} for r in ctx.fakes[HOST].requests]


@then("the code was exchanged with the verifier the browser's challenge is made of")
def exchanged(ctx):
    [form] = forms(ctx)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(form["code_verifier"].encode()).digest()).rstrip(b"=").decode()
    assert challenge == asked(ctx)["code_challenge"]
    assert (form["code"], form["redirect_uri"], form["grant_type"]) == ("c-1", asked(ctx)["redirect_uri"],
                                                                        "authorization_code")


@then(parsers.parse('the sign-in was sent the form field "{name}" set to "{value}"'))
def sent_field(ctx, name, value):
    assert value in [f.get(name) for f in forms(ctx)], forms(ctx)


@then(parsers.parse('the session file holds the refresh token "{refresh}", and only its owner may read it'))
def file_holds(ctx, refresh):
    path = session_file(ctx)
    assert json.loads(path.read_text(encoding="utf-8")) == kept(refresh_token=refresh)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600 and stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    assert [p.name for p in path.parent.iterdir()] == [path.name]


@then(parsers.parse('the session file does not hold the token "{name}"'))
def file_without(ctx, name):
    assert made(name) not in session_file(ctx).read_text(encoding="utf-8")


@then("there is no session file")
def no_file(ctx):
    assert not session_file(ctx).exists()


@then(parsers.parse('nothing it said holds "{text}"'))
def said_without(ctx, text):
    assert text not in ctx.outcome.stdout + ctx.outcome.stderr


@then(parsers.parse("it waited {first:d}, {second:d} and {third:d} seconds"))
def waited(ctx, first, second, third):
    assert ctx.naps == [first, second, third]


@then(parsers.parse('the calls recorded are "{calls}"'))
def calls_recorded(ctx, calls):
    assert [f"{r.plugin} {r.operation}" for r in records(ctx).records] == calls.split(", ")
