"""auth.sign-in: someone signed in to our sign-in (auth.sustenaut.eu) at their own machine,
with a public client and no secret: the code flow with PKCE, the device flow, a refresh.

    from integrations.clients.sign_in import SignIn

    sign_in = SignIn(caller, "storage-cli", "https://auth.sustenaut.eu/realms/team")
    tokens = sign_in.refresh(refresh_token)

A service that checks such a token reads the realm's public keys, its JWKS, with
`keys()`, the operation `keys`, which needs no client.

The sign-in answering no is `SignInRefused`, with its `error`; failing or not answering is
`Unavailable`. Neither holds a token or a code.
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
from dataclasses import dataclass, field
from urllib.parse import urlencode

from ..calls import Caller, Refused, Request, Response

PLUGIN = "auth.sign-in"
SCOPE = "openid email offline_access"


class SignInRefused(Refused):
    """The sign-in said no: `error` is its code, such as invalid_grant."""

    def __init__(self, operation: str, status: int | None, error: str):
        super().__init__(PLUGIN, operation, f"HTTP {status} {error}".rstrip())
        self.status, self.error = status, error


@dataclass(frozen=True)
class Tokens:
    access_token: str = field(repr=False)
    refresh_token: str | None = field(default=None, repr=False)

    @property
    def claims(self) -> dict:
        """What the access token says, for a message: nothing here checks its signature."""
        try:
            part = self.access_token.split(".")[1]
            claims = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
        except (ValueError, IndexError):
            return {}
        return claims if isinstance(claims, dict) else {}


@dataclass(frozen=True)
class Pkce:
    """One sign-in's verifier, and its state, which come back with the code."""

    verifier: str = field(default_factory=lambda: secrets.token_urlsafe(48), repr=False)
    state: str = field(default_factory=lambda: secrets.token_urlsafe(16), repr=False)

    @property
    def challenge(self) -> str:
        return base64.urlsafe_b64encode(hashlib.sha256(self.verifier.encode()).digest()).rstrip(b"=").decode()


@dataclass(frozen=True)
class Device:
    """The device flow, begun: where the person goes, and what they compare."""

    code: str = field(repr=False)
    user_code: str
    url: str
    interval: float
    expires_in: float


class SignIn:
    def __init__(self, caller: Caller, client: str, issuer: str):
        self.caller, self.client, self.issuer = caller, client, issuer.rstrip("/")
        self.base = f"{self.issuer}/protocol/openid-connect"

    def authorize_url(self, redirect: str, pkce: Pkce) -> str:
        """Where the person's browser goes to sign in."""
        return f"{self.base}/auth?" + urlencode({
            "client_id": self.client, "response_type": "code", "scope": SCOPE, "redirect_uri": redirect,
            "state": pkce.state, "code_challenge": pkce.challenge, "code_challenge_method": "S256"})

    def exchange(self, code: str, redirect: str, pkce: Pkce) -> Tokens:
        return self._tokens({"grant_type": "authorization_code", "code": code, "redirect_uri": redirect,
                             "code_verifier": pkce.verifier})

    def refresh(self, refresh_token: str) -> Tokens:
        return self._tokens({"grant_type": "refresh_token", "refresh_token": refresh_token})

    def start_device(self) -> Device:
        answer = self._post("device", "auth/device", {"client_id": self.client, "scope": SCOPE})
        try:
            return Device(str(answer["device_code"]), str(answer["user_code"]),
                          str(answer.get("verification_uri_complete") or answer["verification_uri"]),
                          float(answer.get("interval", 5)), float(answer["expires_in"]))
        except (KeyError, TypeError, ValueError):
            raise SignInRefused("device", 200, "answered without a code") from None

    def poll_device(self, device: Device) -> Tokens:
        """The tokens, or `SignInRefused`, whose error is authorization_pending or slow_down until the person is done."""
        return self._tokens({"grant_type": "urn:ietf:params:oauth:grant-type:device_code", "device_code": device.code})

    def revoke(self, refresh_token: str) -> None:
        """End the session the refresh token is from."""
        self._post("revoke", "revoke", {"client_id": self.client, "token": refresh_token,
                                        "token_type_hint": "refresh_token"})

    def keys(self) -> dict:
        """The realm's public keys (a JWKS), which a service checks a person's token against."""
        response = self.caller.call(PLUGIN, "keys", Request("GET", f"{self.base}/certs", {"Accept": "application/json"}))
        answer = _json(response)
        if not response.ok or not isinstance(answer.get("keys"), list):
            raise SignInRefused("keys", response.status, "answered without keys")
        return answer

    def _tokens(self, form: dict[str, str]) -> Tokens:
        answer = self._post("token", "token", {"client_id": self.client, **form})
        token = answer.get("access_token")
        if not isinstance(token, str) or not token:
            raise SignInRefused("token", 200, "answered without a token")
        refresh = answer.get("refresh_token")
        return Tokens(token, refresh if isinstance(refresh, str) and refresh else None)

    def _post(self, operation: str, path: str, form: dict[str, str]) -> dict:
        response = self.caller.call(PLUGIN, operation, Request(
            "POST", f"{self.base}/{path}", {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
            urlencode(form).encode()))
        answer = _json(response)
        if not response.ok:
            raise SignInRefused(operation, response.status, str(answer.get("error", ""))[:100])
        return answer


def _json(response: Response) -> dict:
    if not response.body:
        return {}
    try:
        answer = response.json()
    except ValueError:
        return {}
    return answer if isinstance(answer, dict) else {}


__all__ = ["Device", "Pkce", "SignIn", "SignInRefused", "Tokens"]
