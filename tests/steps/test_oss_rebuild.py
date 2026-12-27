"""Steps for integrations.clients.oss_rebuild: statements shaped as OSS Rebuild's, signed
here, and answered by a transport of our own."""

from __future__ import annotations

import base64
import hashlib
import json

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from integrations.calls import Caller, Response
from integrations.clients.oss_rebuild import BUCKET, KEY, FakeOssRebuild, OssRebuild, Rebuilt
from pytest_bdd import given, parsers, scenarios, then, when

scenarios("oss_rebuild.feature")

ARCHIVE, FILE = b"the archive", "left-1.3.0.tgz"
BUILDS = "https://docs.oss-rebuild.dev/builds/"


serialization.load_pem_public_key(KEY.encode())  # the key it ships is one


def _digest(data):
    return {"sha256": hashlib.sha256(data).hexdigest()}


def _statement(subject, kind, asked, used):
    return {"_type": "https://in-toto.io/Statement/v1", "subject": [subject], "predicateType": "https://slsa.dev/provenance/v1",
            "predicate": {"buildDefinition": {"buildType": BUILDS + kind, "externalParameters": asked, "resolvedDependencies": used}}}


@given(parsers.parse('OSS Rebuild has a signed statement of "{file}" of {ecosystem}\'s "{name}" {version}'), target_fixture="said")
def signed_statement(ecosystem, file, name, version):
    rebuilt = {"name": f"rebuild/{file}", "digest": _digest(b"rebuilt")}
    return {"asked": (ecosystem, name, version, file), "key": ec.generate_private_key(ec.SECP256R1()), "spoil": lambda lines: lines, "statements": [
        _statement({"name": file, "digest": _digest(ARCHIVE)}, "ArtifactEquivalence@v0.1", {"candidate": f"rebuild/{file}", "target": "x"},
                   [rebuilt, {"name": "x", "digest": _digest(ARCHIVE)}]),
        _statement(rebuilt, "Rebuild@v0.1", {"artifact": file, "ecosystem": ecosystem, "package": name, "version": version},
                   [{"name": "git+https://github.com/left/left", "digest": {"sha1": "a" * 40}}, {"name": "docker", "digest": _digest(b"")}])]}


@given("OSS Rebuild has no statement")
def no_statement(said):
    said["statements"] = None


def _used(said):
    return said["statements"][1]["predicate"]["buildDefinition"]["resolvedDependencies"]


@given("in the statement the signatures are another key's")
def other_key(said):
    said["signer"] = ec.generate_private_key(ec.SECP256R1())


@given("in the statement the payload is changed after it was signed")
def changed(said):
    said["spoil"] = lambda lines: [json.dumps({**json.loads(one), "payload": base64.b64encode(base64.b64decode(json.loads(one)["payload"]) + b" ").decode()})
                                   for one in lines]


@given("in the statement a line is no envelope")
def no_envelope(said):
    said["spoil"] = lambda lines: [*lines, "[1]"]


@given("in the statement the archive has another digest")
def other_bytes(said):
    said["statements"][0]["subject"][0]["digest"] = _digest(b"other")


@given(parsers.parse('in the statement the rebuilt package is "{name}"'))
def other_package(said, name):
    said["statements"][1]["predicate"]["buildDefinition"]["externalParameters"]["package"] = name


@given("in the statement the rebuilt file has another digest")
def other_rebuilt(said):
    said["statements"][1]["subject"][0] = {"name": "x", "digest": _digest(b"other")}


@given("in the statement the second statement is missing")
def one_only(said):
    said["statements"].pop()


@given("in the statement the second statement has no parameters")
def no_parameters(said):
    said["statements"][1]["predicate"]["buildDefinition"]["externalParameters"] = {}


@given(parsers.parse('in the statement the source is at "{ref}"'))
def no_commit(said, ref):
    _used(said)[0]["digest"] = {"sha1": ref}


@given("in the statement the source is missing")
def no_source(said):
    _used(said).pop(0)


@given(parsers.parse("in the statement a definition sets aside {aside}"))
def set_aside(said, aside):
    text = json.dumps({"custom_stabilizers": [json.loads(aside)]})
    _used(said).append({"name": "build.fix.json", "content": base64.b64encode(text.encode()).decode()})


def _sealed(said, statement):
    payload, kind = json.dumps(statement).encode(), "application/vnd.in-toto+json"
    signed = b"DSSEv1 %d %b %d %b" % (len(kind), kind.encode(), len(payload), payload)
    signature = said.get("signer", said["key"]).sign(signed, ec.ECDSA(hashes.SHA256()))
    return json.dumps({"payloadType": kind, "payload": base64.b64encode(payload).decode(),
                       "signatures": [{"keyid": "k", "sig": base64.b64encode(signature).decode()}]})


@when("OSS Rebuild is asked about the archive")
@when(parsers.parse('OSS Rebuild is asked about the archive as "{spelled}"'))
def asked(ctx, said, spelled=None):
    ecosystem, name, version, file = said["asked"]

    class Bucket:
        def send(self, request, timeout):
            assert request.url == f"{BUCKET}/{'/'.join(said['asked'])}/rebuild.intoto.jsonl"
            if said["statements"] is None:
                return Response(404)
            return Response(200, "\n".join(said["spoil"]([_sealed(said, one) for one in said["statements"]])).encode())
    key = said["key"].public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    ctx.attempt(lambda: OssRebuild(Caller("a-repo", transport=Bucket()), key=key).of(ecosystem, spelled or name, version, file, ARCHIVE))


@then(parsers.parse('it covers "{path}"'))
def covers(ctx, path):
    assert ctx.result.covers(path)


@then(parsers.re('of the files "(?P<files>.*)" it covers "(?P<covered>.*)"'))
def covers_only(ctx, files, covered):
    assert [one for one in files.split() if ctx.result.covers(one)] == covered.split()


@when(parsers.parse('a fake that has rebuilt "{file}" is asked about it and another'))
def fake_asked(ctx, file):
    fake = FakeOssRebuild({file: Rebuilt("https://github.com/left/left", "a" * 40)})
    ctx.attempt(lambda: [fake.of("npm", "left", "1.3.0", one, ARCHIVE) for one in (file, "other.tgz")])


@then("the result is the first's only")
def first_only(ctx):
    assert ctx.result == [Rebuilt("https://github.com/left/left", "a" * 40), None]
