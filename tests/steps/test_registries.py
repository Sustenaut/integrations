"""The registries client, against pubtest's fake services (providers.py); its fake, in memory."""

from __future__ import annotations

import pytest
from pytest_bdd import parsers, scenarios, then, when

from integrations.calls import Refused
from integrations.clients.registries import FakeRegistries, File, Registries, Release, matches

from .providers import caller

scenarios("registries.feature")

URL = "https://registry.npmjs.org/left/-/left-1.3.0.tgz"


@when(parsers.parse('the release "{version}" of "{name}" is asked for on "{ecosystem}"'))
def release(ctx, version, name, ecosystem):
    ctx.attempt(lambda: Registries(caller(ctx)).release(ecosystem, name, version))


@when(parsers.parse('the archive "{url}" is read from "{ecosystem}"'))
def archive(ctx, url, ecosystem):
    ctx.attempt(lambda: Registries(caller(ctx)).archive(ecosystem, url))


@then("its files are:")
def files_are(ctx, datatable):
    said = [[one.name, one.url, " ".join(one.hashes), str(one.size or "")] for one in ctx.result.files]
    assert said == datatable[1:]


@then(parsers.parse('the bytes are "{text}"'))
def bytes_are(ctx, text):
    assert ctx.result.strip() == text.encode()


@when(parsers.parse('"{text}" is held against the hash "{given}"'))
def held(ctx, text, given):
    ctx.attempt(lambda: {matches(text.encode(), [given]), File("a", URL, frozenset({given})).matches(text.encode())})


@then(parsers.re("it (?P<does>does|does not) match$"))
def hash_matches(ctx, does):
    assert ctx.result == {does == "does"}


@when(parsers.parse('the fake registries are asked for "{name}" {version}, knowing it with the bytes "{text}"'))
def fake(ctx, name, version, text):
    ctx.fake = FakeRegistries([Release("npm", name, version, (File("left.tgz", URL),))], {URL: text.encode()})
    ctx.attempt(lambda: ctx.fake.archive("npm", ctx.fake.release("npm", name, version).files[0].url))


@then("the fake knows no other release or archive")
def fake_only(ctx):
    assert ctx.fake.release("npm", "left", "9.9.9") is None
    with pytest.raises(Refused):
        ctx.fake.archive("npm", "https://registry.npmjs.org/other.tgz")
