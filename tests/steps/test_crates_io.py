"""The crates.io client, against pubtest's fake services (providers.py); its fake, in memory."""

from __future__ import annotations

import json

from pytest_bdd import parsers, scenarios, then, when

from integrations.calls import Caller, Response
from integrations.clients.crates_io import CratesIo, FakeCratesIo
from integrations.transports import Cassette, Recorder

from .providers import caller

scenarios("crates-io.feature")


@when(parsers.parse('the newest release of the crate "{name}" is asked for'))
def asked(ctx, name):
    ctx.attempt(lambda: CratesIo(caller(ctx)).latest(name))


class _Answers:
    """crates.io, answering every request with a crate at `version`."""

    def __init__(self, version):
        self.body = json.dumps({"crate": {"max_stable_version": version}}).encode()

    def send(self, request, timeout):
        return Response(200, self.body)


@when(parsers.parse('the newest release of "{name}" is recorded, crates.io answering "{version}"'))
def recorded(ctx, name, version):
    recorder = Recorder(_Answers(version), ctx.directory / "crates.json")
    CratesIo(Caller("a-repo", transport=recorder, sleep=lambda _: None)).latest(name)
    recorder.save()


@when(parsers.parse('the recording is replayed for the crate "{name}"'))
def replayed(ctx, name):
    cassette = Cassette(ctx.directory / "crates.json")
    ctx.attempt(lambda: CratesIo(Caller("a-repo", transport=cassette, sleep=lambda _: None)).latest(name))


@when(parsers.parse('the fake is asked for the crate "{name}", knowing it at "{version}"'))
def fake(ctx, name, version):
    ctx.attempt(lambda: FakeCratesIo({name: version}).latest(name))


@then(parsers.parse('the error is "{kind}"'))
def error_is(ctx, kind):
    raised = ctx.outcome.refused.error if ctx.outcome.refused else None
    assert type(raised).__name__ == kind, f"it raised {raised!r}"
