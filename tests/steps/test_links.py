"""The web.links client, against pubtest's fake services (providers.py); its fake, in memory."""

from __future__ import annotations

from dataclasses import asdict

from pytest_bdd import parsers, scenarios, then, when

from integrations.clients.exit import FakeExit
from integrations.clients.links import FakeLinks, Links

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
