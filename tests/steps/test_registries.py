"""The registries client, against pubtest's fake services (providers.py); its fake, in memory."""

from __future__ import annotations

import base64
import hashlib
import json
import sys
from datetime import datetime

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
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


# Provenance


def _in_toto(text, predicate=None, kind="sha512"):
    digest = {kind: hashlib.new(kind, text.encode()).hexdigest()}
    return base64.b64encode(json.dumps({"subject": [{"name": "left", "digest": digest}], "predicate": predicate}).encode()).decode()


def _certificate(said):
    """A certificate with what Fulcio writes in one: each a DER UTF8String."""
    key, name = ec.generate_private_key(ec.SECP256R1()), x509.Name([])
    made = x509.CertificateBuilder(name, name, key.public_key(), 1, datetime(2026, 1, 1), datetime(2026, 1, 2))
    for oid, text in said.items():
        made = made.add_extension(x509.UnrecognizedExtension(x509.ObjectIdentifier(oid), bytes([12, len(text)]) + text.encode()), critical=False)
    return base64.b64encode(made.sign(key, hashes.SHA256()).public_bytes(serialization.Encoding.DER)).decode()


@given(parsers.parse('"{ecosystem}" keeps provenance of "{text}" in the form "{form}", from "{repository}" at "{commit}"'))
def keeps_provenance(ctx, ecosystem, text, form, repository, commit):
    source = {"uri": f"git+{repository}@refs/heads/main"}
    predicates = {"SLSA 1": {"buildDefinition": {"resolvedDependencies": [{**source, "digest": {"gitCommit": commit}}]}},
                  "SLSA 0.2": {"materials": [{**source, "digest": {"sha1": commit}}]}, "another": {}}
    if ecosystem == "pypi":
        fulcio = "1.3.6.1.4.1.57264.1."
        answer = {"attestation_bundles": [{"attestations": [{
            "envelope": {"statement": _in_toto(text, kind="sha256")},
            "verification_material": {"certificate": _certificate({f"{fulcio}12": repository, f"{fulcio}13": commit})}}]}]}
    else:
        answer = {"attestations": [
            {"predicateType": "https://github.com/npm/attestation/tree/main/specs/publish/v0.1", "bundle": {}},
            {"predicateType": "https://slsa.dev/provenance/v1", "bundle": {"dsseEnvelope": {"payload": _in_toto(text, predicates[form])}}}]}
    ctx.kept = json.dumps(answer).encode()


@given("cryptography isn't installed")
def no_cryptography(monkeypatch):
    monkeypatch.setitem(sys.modules, "cryptography", None)


@when(parsers.parse('the provenance of "{text}" is asked for on "{ecosystem}"'))
def provenance(ctx, text, ecosystem):
    file, kept = File("left-1.3.0-py3-none-any.whl", URL), getattr(ctx, "kept", None)
    where = {"npm": "https://registry.npmjs.org/-/npm/v1/attestations/left@1.3.0",
             "pypi": f"https://pypi.org/integrity/left/1.3.0/{file.name}/provenance"}

    class Registry:
        def send(self, request, timeout):
            assert request.url == where[ecosystem]
            return Response(200, kept) if kept else Response(404)
    ctx.attempt(lambda: Registries(Caller("a-repo", transport=Registry())).provenance(
        Release(ecosystem, "left", "1.3.0", (file,)), file, text.encode()))
