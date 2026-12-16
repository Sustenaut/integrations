"""google.kms: a release's ML-DSA-87 signature, made by Cloud KMS from mu alone.

The convergence engine's release Job signs with the key of the person who
approved the release: `release-<package>-<login>`, in the key ring
`release-keys`, which shared-infra's infra/release-keys.json makes and grants
to convergence-release-signer only. The Job has pubsign prepare the request,
which carries mu (FIPS 204's message representative, 64 bytes) and never the
message; this signs mu; pubsign attaches the signature only once it verifies
against the public key and the message.

    from integrations.clients.google_kms import ReleaseSigner

    signer = ReleaseSigner(caller, credential)  # the "release" provider's external_account
    signature = signer.sign_mu("pubsign", "schryer", mu)
    public = signer.public_key("pubsign", "schryer")

Two operations, asymmetricSign and getPublicKey, and nothing else: no key is
listed, made or changed here. `public_key` reads the key's ML-DSA-87 public key
(FIPS 204 bytes, 2592) with its CRC32C, so the engine can check a request names
the key it was enrolled with before it signs. The package and the login are checked against strict patterns
before any call, so neither can reach another path. mu goes as
`digest.externalMu` with its CRC32C, which KMS checks; the signature comes
back with its own, which is checked here. The credential is the Workload
Identity provider's external_account for convergence-release-signer: a key
file is refused, and so is any other account.

KMS answering no is `KmsRefused`, `KeyNotFound` when there is no such key (a
package or holder not yet in infra/release-keys.json: a 404, or the 403 "or it
may not exist" Google gives a caller granted only other keys); every refusal
names infra/release-keys.json. An answer that fails a
CRC32C check is `IntegrityError`; KMS failing or not answering is
`Unavailable`.
"""

from __future__ import annotations

import base64
import json
import re
import time
from dataclasses import dataclass, field
from typing import Callable

from ..calls import Caller, Refused, Request, Response
from ..ingest.google_token import FederatedToken, project_of

PLUGIN, OPERATION = "google.kms", "sign"
PUBLIC_KEY = "public-key"
API = "https://cloudkms.googleapis.com/v1"
SCOPE = "https://www.googleapis.com/auth/cloudkms"
ACCOUNT = "convergence-release-signer"
KEY_RING = "release-keys"
LOCATION = "europe-north1"
MU_LENGTH = 64
SIGNATURE_LENGTH = 4627
PUBLIC_KEY_LENGTH = 2592
ALGORITHM = "PQ_SIGN_ML_DSA_87_EXTERNAL_MU"
# A release.json package: lower-case words joined by single hyphens.
PACKAGE = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
# A GitHub login: letters, digits and single inner hyphens, at most 39.
LOGIN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}")
# Google's words when the caller may not use a resource that may not be there.
MAY_NOT_EXIST = re.compile(r"may not exist", re.IGNORECASE)
# Cloud KMS's limit on a key's name.
KEY_NAME_LENGTH = 63


class BadKey(ValueError):
    """A package or login that cannot name a release key: no call is made."""


class KmsRefused(Refused):
    """KMS said no: `status` is its HTTP status, `error` its status name (PERMISSION_DENIED)."""

    def __init__(self, detail: str, status: int | None = None, error: str = "", operation: str = OPERATION):
        super().__init__(PLUGIN, operation, detail)
        self.status, self.error = status, error


class KeyNotFound(KmsRefused):
    """There is no such key, or key version: its package and holder are not in
    shared-infra's infra/release-keys.json yet, or Terraform has not made it. KMS
    says so with 404, or, as the signer is granted each key on its own, with 403
    PERMISSION_DENIED "... (or it may not exist)"; `status` is which."""


class IntegrityError(Refused):
    """KMS's answer failed a CRC32C check: what it signed, or what came back, is not
    what was meant. Nothing in it is used."""

    def __init__(self, detail: str, operation: str = OPERATION):
        super().__init__(PLUGIN, operation, detail)


def crc32c(data: bytes) -> int:
    """CRC32C (Castagnoli, RFC 3720), the checksum KMS uses."""
    crc = 0xFFFFFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0x82F63B78 if crc & 1 else crc >> 1
    return crc ^ 0xFFFFFFFF


def key_name(package: str, login: str) -> str:
    """`release-<package>-<login>`, as infra/release-keys.tf names it, the login in lower
    case. Raises BadKey for a package or login that is not one, before any call."""
    if not isinstance(package, str) or not PACKAGE.fullmatch(package):
        raise BadKey(f"{package!r} is not a package name")
    if not isinstance(login, str) or not LOGIN.fullmatch(login):
        raise BadKey(f"{login!r} is not a GitHub login")
    name = f"release-{package}-{login.lower()}"
    if len(name) > KEY_NAME_LENGTH:
        raise BadKey(f"{name} is longer than a KMS key's name may be")
    return name


def _account_of(credential: dict) -> str:
    url = str(credential.get("service_account_impersonation_url", ""))
    return url.rsplit("/", 1)[-1].split(":", 1)[0]


def _reason(response: Response) -> tuple[str, str]:
    """Google's {"error": {"status", "message"}}, or empty strings."""
    try:
        error = (response.json() or {}).get("error") or {}
    except (ValueError, AttributeError):
        return "", ""
    return str(error.get("status", "")), str(error.get("message", ""))[:300]


class ReleaseSigner:
    """Signs mu with a release key, as convergence-release-signer.

    `credential` is the external_account credential of the Workload Identity provider
    "release" (shared-infra's convergence-keys.tf), whose token file the pod has
    projected; `read` reads that file, for tests. `token`, for tests only, replaces the
    federated token. `project` is the credential's account's project unless given."""

    def __init__(self, caller: Caller, credential: dict, *, project: str | None = None,
                 location: str = LOCATION, version: int = 1, clock: Callable[[], float] = time.time,
                 read: Callable[[str], str] | None = None, token: Callable[[], str] | None = None):
        if credential.get("type") != "external_account":
            raise ValueError("google.kms signs only through Workload Identity: an external_account "
                             "credential, never a key file")
        account = _account_of(credential)
        if account.split("@", 1)[0] != ACCOUNT:
            raise ValueError(f"google.kms signs only as {ACCOUNT}, not {account or 'no account'}")
        self.caller = caller
        self.project = project or project_of(credential)
        self.location, self.version = location, version
        self.token = token or FederatedToken(caller, credential, clock, read, scope=SCOPE,
                                             plugin=(PLUGIN, OPERATION))

    def key_version(self, package: str, login: str) -> str:
        """The resource name of the key version that signs for this package and holder."""
        return (f"projects/{self.project}/locations/{self.location}/keyRings/{KEY_RING}"
                f"/cryptoKeys/{key_name(package, login)}/cryptoKeyVersions/{self.version}")

    def sign_mu(self, package: str, login: str, mu: bytes) -> bytes:
        """The ML-DSA-87 signature of `mu` by `login`'s key for `package`."""
        if not isinstance(mu, (bytes, bytearray)) or len(mu) != MU_LENGTH:
            raise ValueError(f"mu is {MU_LENGTH} bytes")
        name = self.key_version(package, login)
        body = json.dumps({"digest": {"externalMu": base64.b64encode(bytes(mu)).decode()},
                           "digestCrc32c": str(crc32c(bytes(mu)))}).encode()
        response = self.caller.call(PLUGIN, OPERATION, Request(
            "POST", f"{API}/{name}:asymmetricSign",
            {"Authorization": f"Bearer {self.token()}", "Content-Type": "application/json"}, body,
            repeatable=True))
        if not response.ok:
            _refuse(response, name, package, login, OPERATION)
        return _signature(response, name)

    def public_key(self, package: str, login: str) -> bytes:
        """The ML-DSA-87 public key of `login`'s key for `package`: the 2592 bytes FIPS 204
        defines, read as NIST_PQC, its CRC32C checked, and refused unless KMS says it is
        the external-mu ML-DSA-87 key version asked for."""
        name = self.key_version(package, login)
        response = self.caller.call(PLUGIN, PUBLIC_KEY, Request(
            "GET", f"{API}/{name}/publicKey?publicKeyFormat=NIST_PQC",
            {"Authorization": f"Bearer {self.token()}"}, b"", repeatable=True))
        if not response.ok:
            _refuse(response, name, package, login, PUBLIC_KEY)
        return _public_key(response, name)


def _refuse(response: Response, name: str, package: str, login: str, operation: str) -> None:
    status, message = _reason(response)
    hint = f"is {package} held by {login} in shared-infra's infra/release-keys.json, and applied?"
    # The signer is granted each key on its own, so for a key nobody made Google
    # answers 403 PERMISSION_DENIED "... (or it may not exist)", not 404.
    if response.status == 404 or (response.status == 403 and MAY_NOT_EXIST.search(message)):
        raise KeyNotFound(f"no release key {name} that convergence-release-signer may use: {hint} "
                          f"({message or 'NOT_FOUND'})", response.status, status or "NOT_FOUND", operation)
    raise KmsRefused(f"HTTP {response.status} {status} {message}; {hint}".strip(), response.status, status,
                     operation)


def _public_key(response: Response, name: str) -> bytes:
    try:
        answer = response.json() or {}
        held = answer["publicKey"]
        public = base64.b64decode(held["data"], validate=True)
        crc = int(held["crc32cChecksum"])
    except (ValueError, KeyError, TypeError) as e:
        raise IntegrityError(f"KMS's public key cannot be read: {e}", PUBLIC_KEY) from None
    if answer.get("name") != name:
        raise IntegrityError(f"KMS answered for {answer.get('name')!r}, not {name}", PUBLIC_KEY)
    if answer.get("algorithm") != ALGORITHM or answer.get("publicKeyFormat") != "NIST_PQC":
        raise IntegrityError(f"KMS's key is {answer.get('algorithm')!r} as {answer.get('publicKeyFormat')!r}, "
                             f"not {ALGORITHM} as NIST_PQC", PUBLIC_KEY)
    if crc32c(public) != crc:
        raise IntegrityError("KMS's public key does not match its CRC32C", PUBLIC_KEY)
    if len(public) != PUBLIC_KEY_LENGTH:
        raise IntegrityError(f"KMS's public key is {len(public)} bytes, not {PUBLIC_KEY_LENGTH}", PUBLIC_KEY)
    return public


def _signature(response: Response, name: str) -> bytes:
    try:
        answer = response.json() or {}
        signature = base64.b64decode(answer["signature"], validate=True)
        signature_crc = int(answer["signatureCrc32c"])
    except (ValueError, KeyError, TypeError) as e:
        raise IntegrityError(f"KMS's answer cannot be read: {e}") from None
    if answer.get("name") != name:
        raise IntegrityError(f"KMS answered for {answer.get('name')!r}, not {name}")
    if answer.get("verifiedDigestCrc32c") is not True:
        raise IntegrityError("KMS did not verify the CRC32C of the mu it was sent")
    if crc32c(signature) != signature_crc:
        raise IntegrityError("KMS's signature does not match its CRC32C")
    if len(signature) != SIGNATURE_LENGTH:
        raise IntegrityError(f"KMS's signature is {len(signature)} bytes, not {SIGNATURE_LENGTH}")
    return signature


@dataclass
class FakeReleaseSigner:
    """ReleaseSigner's methods, for a program's tests: `keys` maps a key's name
    (release-<package>-<login>) to what signs mu with it, and `public` to its public
key; any other is KeyNotFound.
    `signed` keeps each (key name, mu) asked for."""

    keys: dict[str, Callable[[bytes], bytes]] = field(default_factory=dict)
    public: dict[str, bytes] = field(default_factory=dict)
    project: str = "a-project"
    location: str = LOCATION
    version: int = 1
    signed: list[tuple[str, bytes]] = field(default_factory=list)

    def key_version(self, package: str, login: str) -> str:
        return (f"projects/{self.project}/locations/{self.location}/keyRings/{KEY_RING}"
                f"/cryptoKeys/{key_name(package, login)}/cryptoKeyVersions/{self.version}")

    def sign_mu(self, package: str, login: str, mu: bytes) -> bytes:
        if not isinstance(mu, (bytes, bytearray)) or len(mu) != MU_LENGTH:
            raise ValueError(f"mu is {MU_LENGTH} bytes")
        name = key_name(package, login)
        if name not in self.keys:
            raise KeyNotFound(f"no release key {self.key_version(package, login)} in the fake", 404, "NOT_FOUND")
        self.signed.append((name, bytes(mu)))
        return self.keys[name](bytes(mu))

    def public_key(self, package: str, login: str) -> bytes:
        name = key_name(package, login)
        if name not in self.public:
            raise KeyNotFound(f"no release key {self.key_version(package, login)} in the fake", 404, "NOT_FOUND",
                              PUBLIC_KEY)
        return self.public[name]
