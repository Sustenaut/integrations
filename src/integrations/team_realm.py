"""Checks a person's sign-in token for a service: who they are, and the roles they have.

    from integrations.team_realm import TeamRealm, TokenRefused

    realm = TeamRealm(caller, issuer="https://sign-in.example/realms/team",
                      audience="https://service.example", client="console")
    try:
        person = realm.person(request.headers.get("Authorization", ""))
    except TokenRefused as no:
        ...  # answer no.status, and say no.reason

A token counts when one of the realm's published keys signed it, the realm issued it to
`client` for `audience`, it has not expired, and its person's email is verified. None of the
three has a default: a service that forgets one doesn't start, rather than let in a token
meant for another. The keys are read through the integrations Caller (auth.sign-in keys) and
reused for an hour.

What a service answers to each kind of token is in tests/vectors/team-realm/tokens.json. No
token is ever in a refusal. Needs the `team-realm` extra, which checks the signature.
"""

from __future__ import annotations

import base64
import json
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from .calls import Caller, IntegrationError
from .clients.sign_in import SignIn

if TYPE_CHECKING:
    from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey

KEYS_SECONDS = 3600  # how long the realm's keys are reused
RETRY_SECONDS = 60  # a key they don't have reads them again, at most this often
LEEWAY = 60  # clock skew allowed on exp and nbf


class TokenRefused(Exception):
    """A token that doesn't count: the HTTP status to answer, and the reason's name."""

    def __init__(self, status: int, reason: str):
        super().__init__(reason)
        self.status, self.reason = status, reason


@dataclass(frozen=True)
class Person:
    """Who a token is of: their verified email, their id in the realm, and their roles."""

    email: str
    subject: str
    access: tuple[str, ...] = ()


class TeamRealm:
    """The check of one realm's tokens, for one service and one client of the realm."""

    def __init__(self, caller: Caller, *, issuer: str, audience: str, client: str,
                 clock: Callable[[], float] = time.time):
        if not (issuer and audience and client):
            raise ValueError("a TeamRealm needs its issuer, its audience and its client")
        self.issuer, self.audience, self.client, self.clock = issuer, audience, client, clock
        self._read = SignIn(caller, client, issuer).keys
        self._keys: dict[str, RSAPublicKey] = {}
        self._read_at = float("-inf")
        self._lock = threading.Lock()

    def person(self, authorization: str) -> Person:
        """The person whose token an `Authorization: Bearer` header carries, or `TokenRefused`."""
        scheme, _, token = authorization.strip().partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            raise TokenRefused(401, "no-token")
        return self.verify(token.strip())

    def verify(self, token: str) -> Person:
        """The person this token is of, or `TokenRefused`."""
        return self._person(self._claims(token))

    def _claims(self, token: str) -> dict[str, Any]:
        """What the token says, once one of the realm's keys is known to have signed it."""
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding

        try:
            head64, body64, signature64 = token.split(".")
            head, claims, signature = json.loads(_b64(head64)), json.loads(_b64(body64)), _b64(signature64)
        except (ValueError, RecursionError):
            raise TokenRefused(401, "not-a-token") from None
        if not isinstance(head, dict) or not isinstance(claims, dict) or head.get("alg") != "RS256":
            raise TokenRefused(401, "not-a-token")
        key = self._key(str(head.get("kid", "")))
        try:
            key.verify(signature, f"{head64}.{body64}".encode(), padding.PKCS1v15(), hashes.SHA256())
        except InvalidSignature:
            raise TokenRefused(401, "bad-signature") from None
        return claims

    def _person(self, claims: dict[str, Any]) -> Person:
        now, audience = self.clock(), claims.get("aud")
        if claims.get("iss") != self.issuer:
            raise TokenRefused(401, "wrong-issuer")
        if self.audience not in (audience if isinstance(audience, list) else [audience]):
            raise TokenRefused(401, "wrong-audience")
        if claims.get("azp") != self.client:
            raise TokenRefused(401, "wrong-client")
        if not isinstance(claims.get("exp"), (int, float)) or claims["exp"] + LEEWAY < now:
            raise TokenRefused(401, "expired")
        if isinstance(claims.get("nbf"), (int, float)) and claims["nbf"] - LEEWAY > now:
            raise TokenRefused(401, "not-yet-valid")
        email, subject, access = claims.get("email"), claims.get("sub"), claims.get("access")
        if not isinstance(email, str) or not email or claims.get("email_verified") is not True:
            raise TokenRefused(403, "no-verified-email")
        if not isinstance(subject, str) or not subject:
            raise TokenRefused(401, "no-subject")
        return Person(email, subject, tuple(r for r in access if isinstance(r, str)) if isinstance(access, list) else ())

    def _key(self, kid: str) -> RSAPublicKey:
        """The realm's key of this id. They are read when first needed, once they are old, and
        for an id they don't have."""
        with self._lock:
            age = self.clock() - self._read_at
            if age > KEYS_SECONDS or (kid not in self._keys and age > RETRY_SECONDS):
                try:
                    self._keys = _public(self._read())
                except (IntegrationError, AttributeError, KeyError, TypeError, ValueError):
                    raise TokenRefused(503, "keys-unavailable") from None
                self._read_at = self.clock()
            if kid not in self._keys:
                raise TokenRefused(401, "unknown-key")
            return self._keys[kid]


def _public(jwks: dict[str, Any]) -> dict[str, RSAPublicKey]:
    """The keys of a JWKS that sign: a realm publishes one for encryption too."""
    from cryptography.hazmat.primitives.asymmetric import rsa

    return {k["kid"]: rsa.RSAPublicNumbers(_int(k["e"]), _int(k["n"])).public_key()
            for k in jwks["keys"] if k.get("kty") == "RSA" and k.get("kid") and k.get("use", "sig") == "sig"}


def _b64(part: str) -> bytes:
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))


def _int(part: str) -> int:
    return int.from_bytes(_b64(part), "big")


__all__ = ["Person", "TeamRealm", "TokenRefused"]
