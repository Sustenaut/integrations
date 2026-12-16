"""google.kms's ReleaseSigner, against fake Google services."""

from __future__ import annotations

import base64
import json
from pathlib import Path

from pytest_bdd import given, parsers, scenarios, then, when

from integrations.calls import Caller
from integrations.clients.google_kms import FakeReleaseSigner, KeyNotFound, ReleaseSigner, crc32c
from integrations.transports import Cassette

from .providers import caller

scenarios("google-kms.feature")

SIGNER = "convergence-release-signer@a-project.iam.gserviceaccount.com"
IMPERSONATE = "https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/{}:generateAccessToken"
RELEASE = {"type": "external_account",
           "audience": "//iam.googleapis.com/projects/1/locations/global/workloadIdentityPools/convergence/providers/release",
           "subject_token_type": "urn:ietf:params:oauth:token-type:jwt",
           "token_url": "https://sts.googleapis.com/v1/token",
           "credential_source": {"file": "/var/run/secrets/google/release-token"},
           "service_account_impersonation_url": IMPERSONATE.format(SIGNER)}
KEYS = "/v1/projects/a-project/locations/europe-north1/keyRings/release-keys/cryptoKeys"
# A stand-in signature of ML-DSA-87's length: KMS's is checked by pubsign, not here.
SIGNATURE = bytes(i % 251 for i in range(4627))
# A stand-in public key of ML-DSA-87's length.
PUBLIC = bytes((i * 7) % 253 for i in range(2592))


def fake(ctx, name):
    from pubtest.steps.fakes import fake as make  # noqa: PLC0415 - pubtest's own fixture helper

    return make(ctx, ctx.monkeypatch, name)


def kms_path(key):
    return f"POST {KEYS}/{key}/cryptoKeyVersions/1:asymmetricSign"


@given(parsers.parse('the release credential, its pod token "{token}"'))
def release_credential(ctx, token, monkeypatch):
    ctx.monkeypatch = monkeypatch
    ctx.credential = RELEASE
    ctx.read = lambda path: f"{token}\n"


@given(parsers.parse('Google trades it for the access token "{token}"'))
def google_trades(ctx, token):
    fake(ctx, "sts.googleapis.com").answer("POST /v1/token", 200, json.dumps({"access_token": "federated"}))
    fake(ctx, "iamcredentials.googleapis.com").answer(
        f"POST /v1/projects/-/serviceAccounts/{SIGNER}:generateAccessToken", 200,
        json.dumps({"accessToken": token, "expireTime": "2026-12-15T13:00:00Z"}))


@given(parsers.parse("the mu is 64 bytes of {value:d}"))
def the_mu(ctx, value):
    ctx.mu = bytes([value]) * 64


def answer(key, *, signature=SIGNATURE, crc=None, verified=True, name=None):
    return json.dumps({"name": name or f"projects/a-project/locations/europe-north1/keyRings/release-keys/"
                                       f"cryptoKeys/{key}/cryptoKeyVersions/1",
                       "signature": base64.b64encode(signature).decode(),
                       "signatureCrc32c": str(crc32c(signature) if crc is None else crc),
                       "verifiedDigestCrc32c": verified, "protectionLevel": "SOFTWARE"})


@given(parsers.parse('KMS signs it with "{key}"'))
def kms_signs(ctx, key):
    fake(ctx, "cloudkms.googleapis.com").answer(kms_path(key), 200, answer(key))


FAULTS = {
    "does not say it verified the mu's CRC32C": lambda key: answer(key, verified=False),
    "the signature changed on the way": lambda key: answer(key, signature=b"\x01" + SIGNATURE[1:],
                                                            crc=crc32c(SIGNATURE)),
    "answers for another key version": lambda key: answer(key, name=f"projects/a-project/locations/europe-north1/"
                                                                    f"keyRings/release-keys/cryptoKeys/{key}/cryptoKeyVersions/2"),
    "the signature is short": lambda key: answer(key, signature=SIGNATURE[:100]),
}


@given(parsers.parse('KMS signs it with "{key}", but {fault}'))
def kms_signs_badly(ctx, key, fault):
    fake(ctx, "cloudkms.googleapis.com").answer(kms_path(key), 200, FAULTS[fault](key))


@given(parsers.parse('KMS has no key "{key}"'))
def kms_has_no_key(ctx, key):
    fake(ctx, "cloudkms.googleapis.com").answer(kms_path(key), 404, json.dumps(
        {"error": {"code": 404, "message": f"{KEYS}/{key} not found.", "status": "NOT_FOUND"}}))


@given(parsers.parse('KMS refuses "{key}" with {status:d} "{error}", saying "{message}"'))
def kms_refuses_saying(ctx, key, status, error, message):
    fake(ctx, "cloudkms.googleapis.com").answer(kms_path(key), status, json.dumps(
        {"error": {"code": status, "message": message, "status": error}}))


@given(parsers.parse('KMS refuses "{key}" with {status:d} "{error}"'))
def kms_refuses(ctx, key, status, error):
    kms_refuses_saying(ctx, key, status, error, "no")


@then("the refusal is not a KeyNotFound")
def not_key_not_found(ctx):
    ctx.refusal_read = True
    assert ctx.refused is not None and not isinstance(ctx.refused.error, KeyNotFound), ctx.refused


def signer(ctx):
    return ReleaseSigner(caller(ctx, "convergence-engine"), ctx.credential, read=ctx.read)


def shown(signature: bytes) -> str:
    return "the signature KMS made" if signature == SIGNATURE else f"another signature: {signature[:8].hex()}"


@when(parsers.parse('I sign the mu for "{package}", approved by "{login}"'))
def sign(ctx, package, login):
    ctx.attempt(lambda: shown(signer(ctx).sign_mu(package, login, ctx.mu)))


@when(parsers.parse('I sign {count:d} bytes for "{package}", approved by "{login}"'))
def sign_bytes(ctx, count, package, login):
    ctx.attempt(lambda: signer(ctx).sign_mu(package, login, bytes(count)))


CREDENTIALS = {
    "a service account key": {"type": "service_account", "client_email": SIGNER, "private_key": "k"},
    "the \"read\" provider's credential": {**RELEASE, "service_account_impersonation_url":
                                            IMPERSONATE.format("convergence-key-reader@a-project.iam.gserviceaccount.com")},
}


@when(parsers.parse("I make a release signer with {credential}"))
def make_signer(ctx, credential):
    ctx.attempt(lambda: ReleaseSigner(caller(ctx), CREDENTIALS[credential]))


@given(parsers.parse('a fake release signer with the key "{key}"'))
def fake_signer(ctx, key):
    ctx.fake_signer = FakeReleaseSigner({key: lambda mu: b"signed:" + mu}, {key: b"public:" + key.encode()})


@when(parsers.parse('the fake signs the mu for "{package}", approved by "{login}"'))
def fake_signs(ctx, package, login):
    ctx.attempt(lambda: ctx.fake_signer.sign_mu(package, login, ctx.mu))


@then(parsers.parse("the fake signed {count:d} mu"))
def fake_signed(ctx, count):
    assert len(ctx.fake_signer.signed) == count, ctx.fake_signer.signed


@when(parsers.parse('I sign the mu for "{package}", approved by "{login}", replaying "{path}"'))
def sign_replaying(ctx, package, login, path):
    def replay():
        cassette = Cassette(Path(__file__).resolve().parents[2] / path)
        signed = ReleaseSigner(Caller("convergence-engine", transport=cassette), RELEASE,
                               read=lambda _: "another-pod-token\n").sign_mu(package, login, ctx.mu)
        cassette.close()
        return shown(signed)

    ctx.attempt(replay)


def public_path(key):
    return f"GET {KEYS}/{key}/cryptoKeyVersions/1/publicKey?publicKeyFormat=NIST_PQC"


def public_answer(key, *, public=PUBLIC, crc=None, name=None, algorithm="PQ_SIGN_ML_DSA_87_EXTERNAL_MU",
                  held=True):
    body = {"name": name or f"projects/a-project/locations/europe-north1/keyRings/release-keys/"
                            f"cryptoKeys/{key}/cryptoKeyVersions/1",
            "algorithm": algorithm, "publicKeyFormat": "NIST_PQC", "protectionLevel": "SOFTWARE", "pem": ""}
    if held:
        body["publicKey"] = {"data": base64.b64encode(public).decode(),
                             "crc32cChecksum": str(crc32c(public) if crc is None else crc)}
    return json.dumps(body)


@given(parsers.parse('KMS holds the public key of "{key}"'))
def kms_public(ctx, key):
    fake(ctx, "cloudkms.googleapis.com").answer(public_path(key), 200, public_answer(key))


PUBLIC_FAULTS = {
    "the key changed on the way": lambda key: public_answer(key, public=b"\x01" + PUBLIC[1:], crc=crc32c(PUBLIC)),
    "it answers for another key version": lambda key: public_answer(
        key, name=f"projects/a-project/locations/europe-north1/keyRings/release-keys/cryptoKeys/{key}/cryptoKeyVersions/2"),
    "the key is not an external-mu ML-DSA-87 key": lambda key: public_answer(key, algorithm="PQ_SIGN_ML_DSA_87"),
    "the key is short": lambda key: public_answer(key, public=PUBLIC[:100]),
    "the answer has no public key": lambda key: public_answer(key, held=False),
}


@given(parsers.parse('KMS holds the public key of "{key}", but {fault}'))
def kms_public_badly(ctx, key, fault):
    fake(ctx, "cloudkms.googleapis.com").answer(public_path(key), 200, PUBLIC_FAULTS[fault](key))


@given(parsers.parse('KMS has no public key "{key}"'))
def kms_no_public(ctx, key):
    fake(ctx, "cloudkms.googleapis.com").answer(public_path(key), 404, json.dumps(
        {"error": {"code": 404, "message": f"{KEYS}/{key} not found.", "status": "NOT_FOUND"}}))


@given(parsers.parse('KMS refuses the public key of "{key}" with {status:d} "{error}"'))
def kms_refuses_public(ctx, key, status, error):
    fake(ctx, "cloudkms.googleapis.com").answer(public_path(key), status, json.dumps(
        {"error": {"code": status, "message": "no", "status": error}}))


def shown_public(public: bytes) -> str:
    if public == PUBLIC:
        return "the public key KMS holds"
    return "the fake's public key" if public.startswith(b"public:") else f"another key: {public[:8].hex()}"


@when(parsers.parse('I read the public key for "{package}", held by "{login}"'))
def read_public(ctx, package, login):
    ctx.attempt(lambda: shown_public(signer(ctx).public_key(package, login)))


@when(parsers.parse('the fake reads the public key for "{package}", held by "{login}"'))
def fake_reads_public(ctx, package, login):
    ctx.attempt(lambda: shown_public(ctx.fake_signer.public_key(package, login)))
