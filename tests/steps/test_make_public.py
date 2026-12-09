"""integrations make-public, against stand-ins of GitHub's token service and storage."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
from urllib.parse import parse_qs, urlsplit

from pubtest.core import Result
from pytest_bdd import given, parsers, scenarios, then, when

from integrations import make_public
from integrations.calls import Caller, Response

from .providers import records

scenarios("make-public.feature")

URL = "https://storage.sustenaut.eu"
CONTENT, RECORD, PUBLISHED = b"%PDF-1.7 content\n", b"record bytes", b"published bytes"
LINK = b"the linked object"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Storage:
    """Storage and GitHub's token service (token.example): files by base, tenant, id, name."""

    def __init__(self):
        self.files: dict[tuple[str, str, str, str], bytes] = {}
        self.asked: list = []
        self.uploads: list = []

    def send(self, request, timeout):
        self.asked.append(request)
        if request.url.startswith("https://token.example/"):
            return Response(200, b'{"value": "oidc-for-storage"}')
        parts = urlsplit(request.url)
        base = f"{parts.scheme}://{parts.netloc}"
        tenant, *rest = parts.path.lstrip("/").split("/")
        if request.method == "GET" and rest[:1] == ["f"]:
            data = self.files.get((base, tenant, rest[1], rest[2]))
            return Response(200, data) if data is not None else Response(404, b'{"error": "not found"}')
        if request.method == "GET" and rest == ["list"]:
            prefix = parse_qs(parts.query)["prefix"][0]
            found = [{"name": k[3], "id": k[2]} for k in self.files
                     if k[:2] == (base, tenant) and f"f/{k[2]}/{k[3]}".startswith(prefix)]
            return Response(200, json.dumps({"files": found, "cursor": None}).encode())
        if request.method == "POST" and rest == ["files"]:
            body = request.body
            name = body.split(b'filename="', 1)[1].split(b'"', 1)[0].decode()
            data = body.split(b"\r\n\r\n", 1)[1].split(b"\r\n--", 1)[0]
            self.uploads.append((tenant, name, request.headers.get("Authorization")))
            self.files[(base, tenant, sha(data), name)] = data
            return Response(200, json.dumps({"id": sha(data), "name": name}).encode())
        return Response(404, b"{}")


def _file(cid, role, name, data, carried=None):
    return {"cid": cid, "role": role, "name": name, "id": sha(data), "carried": carried}


@given(parsers.parse('a plan publishing the record "{record}" whose link "{link}" is to be looked up in '
                     '"{tenant}" and "{other}"'))
def a_plan(ctx, record, link, tenant, other):
    ctx.storage = Storage()
    (ctx.directory / "published").mkdir()
    (ctx.directory / "published" / "record.cbor").write_bytes(RECORD)
    (ctx.directory / "published" / "published.cbor").write_bytes(PUBLISHED)
    ctx.storage.files[(URL, "example", sha(CONTENT), "paper.pdf")] = CONTENT
    ctx.plan = {
        "schema": "pub.make-public/1", "ok": True, "public_tenant": tenant, "problems": [],
        "published": [{"record": record, "published": "P", "files": [
            _file("C", "content", "content.pdf", CONTENT),
            _file(record, "record", "record.cbor", RECORD, "published/record.cbor"),
            _file("P", "published", "published.cbor", PUBLISHED, "published/published.cbor"),
        ]}],
        "lookups": [{"cid": link, "needed_by": record, "addresses": [
            f"{tenant}/f/{sha(LINK)}/link.cbor", f"{other}/f/{sha(LINK)}/link.cbor"]}],
    }
    _save(ctx)


def _save(ctx):
    (ctx.directory / "plan.json").write_text(json.dumps(ctx.plan))


@given(parsers.parse('the public tenant "{tenant}" on "{base}" holds "{link}"'))
def holds(ctx, tenant, base, link):
    ctx.storage.files[(base, tenant, sha(LINK), "link.cbor")] = LINK


@given(parsers.parse('the public tenant "{tenant}" on "{base}" holds other bytes under "{link}"\'s name'))
def holds_other(ctx, tenant, base, link):
    ctx.storage.files[(base, tenant, sha(LINK), "link.cbor")] = b"something else"


@given(parsers.parse('the plan says it found the problem "{problem}"'))
def problem(ctx, problem):
    ctx.plan.update(ok=False, problems=[problem])
    _save(ctx)


@given(parsers.parse('the file "{name}" holds "{text}"'))
def a_file(ctx, name, text):
    (ctx.directory / name).write_text(text)


@given("the job may ask GitHub for an OIDC token")
def oidc(monkeypatch):
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_URL", "https://token.example/token?api-version=2.0")
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN", "request-token")


@given("the job may not ask GitHub for an OIDC token")
def no_oidc(monkeypatch):
    monkeypatch.delenv("ACTIONS_ID_TOKEN_REQUEST_URL", raising=False)
    monkeypatch.delenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN", raising=False)


@given(parsers.parse('the public tenant "{tenant}" already holds the content and the record'))
def already(ctx, tenant):
    ctx.storage.files[(URL, tenant, sha(CONTENT), "content.pdf")] = CONTENT
    ctx.storage.files[(URL, tenant, sha(RECORD), "record.cbor")] = RECORD


def _run(ctx, monkeypatch, action, private=None):
    monkeypatch.chdir(ctx.directory)
    caller = Caller("Sustenaut/example", "make-public", sink=records(ctx), transport=ctx.storage, sleep=lambda _: None)
    stdout, stderr = io.StringIO(), io.StringIO()
    ctx.acting()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        plan = ctx.directory / "plan.json"
        code = (make_public.check(caller, plan, url=URL) if action == "check"
                else make_public.copy(caller, plan, private, url=URL, root=ctx.directory))
    ctx.ran(Result(code=code, stdout=stdout.getvalue(), stderr=stderr.getvalue(),
                   argv=["integrations", "make-public", action]))


@when("the plan is checked")
def checked(ctx, monkeypatch):
    _run(ctx, monkeypatch, "check")


@when(parsers.parse('the plan is copied from "{private}"'))
def copied(ctx, monkeypatch, private):
    _run(ctx, monkeypatch, "copy", private)


@then("nothing was asked of the private tenant")
def private_untouched(ctx):
    assert not [r for r in ctx.storage.asked if "/example/" in r.url], [r.url for r in ctx.storage.asked]


@then("storage was asked nothing")
def nothing_asked(ctx):
    assert ctx.storage.asked == []


@then(parsers.parse('the public tenant "{tenant}" was given, in order, with the job\'s token:'))
def given_in_order(ctx, tenant, datatable):
    wanted = [row[0] for row in datatable[1:]]
    assert ctx.storage.uploads == [(tenant, n, "Bearer oidc-for-storage") for n in wanted], ctx.storage.uploads


@then(parsers.parse('the public tenant "{tenant}" was given nothing'))
def given_nothing(ctx, tenant):
    assert ctx.storage.uploads == []


@then(parsers.parse('the content came from the private tenant "{private}", found under its hash'))
def from_private(ctx, private):
    urls = [r.url for r in ctx.storage.asked if r.method == "GET" and f"/{private}/" in r.url]
    assert urls == [f"{URL}/{private}/list?prefix=f%2F{sha(CONTENT)}%2F",
                    f"{URL}/{private}/f/{sha(CONTENT)}/paper.pdf"], urls
