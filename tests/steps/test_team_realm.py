"""TeamRealm, on tests/vectors/team-realm/tokens.json and a realm that is a transport here."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from pytest_bdd import given, parsers, scenarios, then, when

from integrations.calls import Request, Response
from integrations.team_realm import TeamRealm, TokenRefused

from .providers import caller, records

scenarios("team-realm.feature")

VECTORS = json.loads((Path(__file__).resolve().parents[1] / "vectors" / "team-realm" / "tokens.json").read_text())
MEANT = {name: VECTORS[name] for name in ("issuer", "audience", "client")}


class Realm:
    """The realm's address, which answers its keys, or nothing."""

    def __init__(self, keys: dict):
        self.keys: dict | None = keys

    def send(self, request: Request, timeout: float) -> Response:
        assert request.url == f"{VECTORS['issuer']}/protocol/openid-connect/certs"
        return Response(None, error="no answer") if self.keys is None else Response(200, json.dumps(self.keys).encode())


def token(name: str) -> str:
    return next(each["token"] for each in VECTORS["tokens"] if each["name"] == name)


def b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def check(ctx, header: str) -> None:
    ctx.person = ctx.no = None
    try:
        ctx.person = ctx.gate.person(header)
    except TokenRefused as no:
        ctx.no = no


def publishes(ctx, keys: dict) -> None:
    ctx.now, ctx.providers = VECTORS["now"], Realm(keys)
    ctx.gate = TeamRealm(caller(ctx), clock=lambda: ctx.now, **MEANT)


@given("the realm publishes the vectors' keys")
def realm_keys(ctx):
    publishes(ctx, VECTORS["jwks"])


@given(parsers.re(r"the realm's keys are (?P<answer>\{.*)"))
def realm_answers(ctx, answer):
    publishes(ctx, json.loads(answer))


@given("the realm publishes a key that signs what the scenario says")
def own_key(ctx):
    ctx.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = ctx.key.public_key().public_numbers()
    publishes(ctx, {"keys": [{"kty": "RSA", "kid": "k", "n": b64(public.n.to_bytes(256, "big")), "e": "AQAB"}]})


@when("the realm stops answering")
def realm_stops(ctx):
    ctx.providers.keys = None


@when("the service checks each of the vectors' tokens")
def check_each(ctx):
    ctx.said = {}
    for each in VECTORS["tokens"]:
        check(ctx, f"Bearer {each['token']}")
        ctx.said[each["name"]] = (ctx.no.status, ctx.no.reason, None) if ctx.no else (
            200, "", {"email": ctx.person.email, "subject": ctx.person.subject, "access": list(ctx.person.access)})


@when(parsers.re('the service checks the header "(?P<header>.*)"'))
def check_header(ctx, header):
    check(ctx, header)


@when(parsers.re('the service checks a token whose "(?P<claim>.*)" is "(?P<value>.*)"'))
def check_signed(ctx, claim, value):
    claims = {"iss": MEANT["issuer"], "aud": MEANT["audience"], "azp": MEANT["client"], "exp": ctx.now + 60,
              "sub": "someone", "email": "someone@example.org", "email_verified": True, "access": [], claim: value}
    signed = ".".join(b64(json.dumps(part).encode()) for part in ({"alg": "RS256", "kid": "k"}, claims))
    check(ctx, f"Bearer {signed}.{b64(ctx.key.sign(signed.encode(), padding.PKCS1v15(), hashes.SHA256()))}")


@when("the service checks the valid token")
def check_valid(ctx):
    check(ctx, f"Bearer {token('valid')}")


@when("the service checks the token of an unknown key")
def check_unknown(ctx):
    check(ctx, f"Bearer {token('of a key the realm does not publish')}")


@when(parsers.parse("{seconds:d} seconds later it checks the valid token again"))
def check_valid_later(ctx, seconds):
    ctx.now += seconds
    check_valid(ctx)


@when(parsers.parse("{seconds:d} seconds later it checks the token of an unknown key again"))
def check_unknown_later(ctx, seconds):
    ctx.now += seconds
    check_unknown(ctx)


@when(parsers.parse("a service makes its check without its {missing}"))
def without(ctx, missing):
    with pytest.raises(ValueError) as raised:
        TeamRealm(caller(ctx), **{**MEANT, missing: ""})
    ctx.said = str(raised.value)


@then("each gets the answer written beside it")
def each_answered(ctx):
    assert ctx.said == {t["name"]: (t["status"], t["refused"], VECTORS["person"] if t["status"] == 200 else None)
                        for t in VECTORS["tokens"]}


@then(parsers.parse('the token is refused with {status:d} "{reason}"'))
def refused(ctx, status, reason):
    assert ctx.no is not None and (ctx.no.status, ctx.no.reason) == (status, reason), ctx.no


@then("the person has no roles")
def no_roles(ctx):
    assert ctx.no is None and ctx.person.access == (), ctx.no


@then(parsers.parse("the realm's keys were read {times}"))
def read_times(ctx, times):
    assert len(records(ctx).records) == {"once": 1, "twice": 2}[times]


@then(parsers.parse('it says "{text}"'))
def says(ctx, text):
    assert ctx.said == text
