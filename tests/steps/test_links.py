"""The web.links client, against pubtest's fake services (providers.py); its fake, in memory."""

from __future__ import annotations

from dataclasses import asdict

from pytest_bdd import parsers, scenarios, then, when

from integrations.calls import Caller, Response
from integrations.clients.exit import FakeExit
from integrations.clients.links import FakeLinks, Links
from integrations.transports import Cassette, Recorder

from .providers import caller, providers

scenarios("links.feature")


@when(parsers.parse('the link "{url}" is resolved'))
def resolved(ctx, url):
    ctx.attempt(lambda: asdict(Links(caller(ctx)).resolve(url)))


@when(parsers.parse('the fake resolves "{url}" answering {status:d}'))
def fake_resolves(ctx, url, status):
    ctx.attempt(lambda: asdict(FakeLinks({url: status}).resolve(url)))


@when(parsers.parse('the link "{url}" is resolved through the egress of "{node}"'))
def resolved_through(ctx, url, node):
    inner, ctx.proxies = providers(ctx), []

    class Noting:
        def send(self, request, timeout):
            ctx.proxies.append(request.proxy)
            return inner.send(request, timeout)

    egress = FakeExit({node: None}).egress(node)
    noting = caller(ctx)
    noting.transport = Noting()
    ctx.attempt(lambda: asdict(Links(noting, egress=egress).resolve(url)))


@then(parsers.parse('every request went through the proxy "{proxy}"'))
def through(ctx, proxy):
    assert ctx.proxies and all(p == proxy for p in ctx.proxies), ctx.proxies


class _Answers:
    """A network that answers every request with `status`."""

    def __init__(self, status):
        self.status = status

    def send(self, request, timeout):
        return Response(self.status)


@when(parsers.parse('the link "{url}" is recorded through the egress of "{node}", answering {status:d}'))
def recorded_through(ctx, url, node, status):
    recorder = Recorder(_Answers(status), ctx.directory / "links.json")
    egress = FakeExit({node: None}).egress(node)
    Links(Caller("a-repo", transport=recorder, sleep=lambda _: None), egress=egress).resolve(url)
    recorder.save()


@when(parsers.parse('the recording is replayed for "{url}" with no egress'))
def replayed(ctx, url):
    cassette = Cassette(ctx.directory / "links.json")
    ctx.attempt(lambda: asdict(Links(Caller("a-repo", transport=cassette, sleep=lambda _: None)).resolve(url)))
