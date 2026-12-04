"""The web.links client, against pubtest's fake services (providers.py); its fake, in memory."""

from __future__ import annotations

from dataclasses import asdict

from pytest_bdd import parsers, scenarios, when

from integrations.clients.links import FakeLinks, Links

from .providers import caller

scenarios("links.feature")


@when(parsers.parse('the link "{url}" is resolved'))
def resolved(ctx, url):
    ctx.attempt(lambda: asdict(Links(caller(ctx)).resolve(url)))


@when(parsers.parse('the fake resolves "{url}" answering {status:d}'))
def fake_resolves(ctx, url, status):
    ctx.attempt(lambda: asdict(FakeLinks({url: status}).resolve(url)))
