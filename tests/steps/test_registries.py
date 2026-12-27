"""The registries client, against pubtest's fake services (providers.py); its fake, in memory."""

from __future__ import annotations

import hashlib

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from integrations.calls import Caller, Refused, Response
from integrations.clients.registries import FakeRegistries, File, Registries, Release, matches

from .providers import caller

scenarios("registries.feature")

URL = "https://registry.npmjs.org/left/-/left-1.3.0.tgz"


@when(parsers.parse('the release "{version}" of "{name}" is asked for on "{ecosystem}"'))
def release(ctx, version, name, ecosystem):
    asking = Caller("a-repo", transport=ctx.transport) if hasattr(ctx, "transport") else caller(ctx)
    ctx.attempt(lambda: Registries(asking).release(ecosystem, name, version))


def _hash(text):
    return f"sha256:{hashlib.sha256(text.encode()).hexdigest()}"


@given(parsers.parse('the "{name}" service answers "{asked}" with JSON nested {deep:d} deep'))
def nested(ctx, name, asked, deep):
    class Deep:
        def send(self, request, timeout):
            return Response(200, b"[" * deep + b"]" * deep)
    ctx.transport = Deep()


@when(parsers.re('the archive "(?P<url>.+)" is read from "(?P<ecosystem>.+)", with (?:the hash of "(?P<text>.+)"|no hash)$'))
def archive(ctx, url, ecosystem, text):
    ctx.attempt(lambda: Registries(caller(ctx)).archive(ecosystem, url, [_hash(text)] if text else []))


@then("its files are:")
def files_are(ctx, datatable):
    said = [[one.name, one.url, " ".join(one.hashes), str(one.size or "")] for one in ctx.result.files]
    assert said == datatable[1:]


@then(parsers.parse('the bytes are "{text}"'))
def bytes_are(ctx, text):
    assert ctx.result.strip() == text.encode()


@when(parsers.parse('"{text}" is held against the hash "{given}"'))
def held(ctx, text, given):
    ctx.attempt(lambda: matches(text.encode(), given.split()))


@then(parsers.re("it (?P<does>does|does not) match$"))
def hash_matches(ctx, does):
    assert ctx.result is (does == "does")


@when(parsers.parse('the fake registries are asked for "{name}" {version}, knowing it with the bytes "{text}"'))
def fake(ctx, name, version, text):
    ctx.fake = FakeRegistries([Release("npm", name, version, (File("left.tgz", URL),))], {URL: text.encode()})
    ctx.attempt(lambda: ctx.fake.archive(
        "npm", ctx.fake.release("npm", name, version).files[0].url, [_hash(text)], len(text)))


@then("the fake refuses another release, archive, hash or a larger file")
def fake_only(ctx):
    assert ctx.fake.release("npm", "left", "9.9.9") is None
    good = [_hash("its bytes")]
    for url, hashes, limit in (("https://registry.npmjs.org/other.tgz", good, None), (URL, [_hash("other")], None), (URL, good, 3)):
        with pytest.raises(Refused):
            ctx.fake.archive("npm", url, hashes, limit)
