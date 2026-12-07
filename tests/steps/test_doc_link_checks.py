"""integrations doc-link-checks, against stand-ins of GitHub's token service and storage."""

from __future__ import annotations

import contextlib
import io
from datetime import datetime, timezone

from pubtest.core import Result
from pytest_bdd import given, parsers, scenarios, then, when

from integrations import doc_link_checks
from integrations.avrofile import decode_doc_link_checks
from integrations.calls import Caller, Response

from .providers import records

scenarios("doc-link-checks.feature")

RUN = "https://github.com/Sustenaut/docs/actions/runs/7"
NOW = datetime(2026, 12, 7, 3, 20, tzinfo=timezone.utc)


class Stands:
    """GitHub's token service (token.example) and storage, answering as they would."""

    def __init__(self):
        self.asked: list = []

    def send(self, request, timeout):
        self.asked.append(request)
        if request.url.startswith("https://token.example/"):
            return Response(200, b'{"value": "oidc-for-storage"}')
        if request.method == "PUT":
            return Response(200, b'{"ok": true}')
        return Response(404, b"{}")


@given(parsers.parse('the facts file "{name}" holds:'))
def facts_file(ctx, name, docstring):
    (ctx.directory / name).write_text(docstring + "\n", encoding="utf-8")


@given("the job may ask GitHub for an OIDC token")
def oidc(monkeypatch):
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_URL", "https://token.example/token?api-version=2.0")
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN", "request-token")


def _write(ctx, monkeypatch, out, facts=None):
    ctx.stands = Stands()
    caller = Caller("Sustenaut/docs", "doc-link-checks", sink=records(ctx), transport=ctx.stands, sleep=lambda _: None)
    ctx.out = ctx.directory / "out.avro"
    stdout, stderr = io.StringIO(), io.StringIO()
    ctx.acting()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = doc_link_checks.run(caller, facts or ctx.directory / "facts.jsonl", "Sustenaut/docs", RUN,
                                   out=ctx.out if out else None, now=NOW)
    ctx.ran(Result(code=code, stdout=stdout.getvalue(), stderr=stderr.getvalue(),
                   argv=["integrations", "doc-link-checks"]))


@when("the facts are written to a file")
def to_file(ctx, monkeypatch):
    _write(ctx, monkeypatch, True)


@when(parsers.parse('the facts at "{path}" are written to a file'))
def from_elsewhere(ctx, monkeypatch, path):
    from pathlib import Path
    _write(ctx, monkeypatch, True, Path(path))


@when("the facts are written to storage")
def to_storage(ctx, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    _write(ctx, monkeypatch, False)


@then("the file's rows are:")
def file_rows(ctx, datatable):
    rows = decode_doc_link_checks(ctx.out.read_bytes())
    keys, *wanted = datatable
    assert len(rows) == len(wanted), rows
    for row, cells in zip(rows, wanted, strict=True):
        for key, cell in zip(keys, cells, strict=True):
            got = row[key]
            got = got.isoformat() if isinstance(got, datetime) else str(got).lower() if isinstance(got, bool) else got
            assert got == cell.replace("\\n", "\n"), (key, got, cell)


@then(parsers.parse('every row\'s repository is "{repository}" and its run "{run}"'))
def every_row(ctx, repository, run):
    rows = decode_doc_link_checks(ctx.out.read_bytes())
    assert all(r["repository"] == repository and r["run_url"] == run for r in rows), rows


@then(parsers.parse('GitHub was asked for a token for "{audience}"'))
def asked_token(ctx, audience):
    first = ctx.stands.asked[0]
    assert first.url == f"https://token.example/token?api-version=2.0&audience={audience}", first.url
    assert first.headers["Authorization"] == "Bearer request-token"


@then(parsers.parse('storage was sent one file under "{folder}" of the tenant "{tenant}", with that token'))
def sent_file(ctx, folder, tenant):
    puts = [r for r in ctx.stands.asked if r.method == "PUT"]
    assert len(puts) == 1, puts
    assert puts[0].url.startswith(f"https://storage.sustenaut.eu/{tenant}/{folder}2026-12-07/032000-nightly-"), puts[0].url
    assert puts[0].headers["Authorization"] == "Bearer oidc-for-storage"
    assert len(decode_doc_link_checks(puts[0].body)) == 2
