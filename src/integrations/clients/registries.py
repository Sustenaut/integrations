"""npm.publish's, pypi.publish's and crates-io.publish's `release` and `archive`:
what a registry says of one release of a package, and its files.

    from integrations.clients.registries import Registries

    registries = Registries(caller)
    release = registries.release("npm", "left-pad", "1.3.0")    # or None: no such release
    release.record                                              # the registry's own JSON
    data = registries.archive("npm", release.files[0].url, hashes_of_the_lock)

    said = registries.provenance(release, release.files[0], data)   # or None: it gave none
    said.repository, said.commit                                    # what its publisher says it was built from

Ecosystems are named as OSV's client names them: `npm`, `pypi`, `crates`. Each file
has its name, its address, the hashes the registry gives (`sha512-…` for npm,
`sha256:…` for the others, as their lock files write them) and its size where the
registry says it. An answer about another package or version than the one asked for is
refused. An archive is only read from its registry's own host, with no redirect
followed, and only returned when it has one of the hashes given: the lock's where there
is a lock, else the registry's. `limit` is the most bytes it may have.

Provenance is what npm and PyPI keep of the job that published a file, and it must
name these bytes. Its signature is NOT checked here: a false one can only name a commit,
so hold the files to that commit before believing it. crates.io keeps none.

Nothing is sent but the request and a User-Agent, which crates.io asks every client
for: no token. No answer, a 429 or a 5xx, after every try, raises `Unavailable`; any
other answer that is not a release or an archive raises `Refused`.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote, urlsplit

from ..calls import Caller, Check, Refused, Request
from .crates_io import USER_AGENT

PLUGINS = {"npm": "npm.publish", "pypi": "pypi.publish", "crates": "crates-io.publish"}
HOSTS = {"npm": "registry.npmjs.org", "pypi": "files.pythonhosted.org", "crates": "static.crates.io"}
_NAMES = {"npm": re.compile(r"(?:@[a-z0-9~-][a-z0-9._~-]*/)?[A-Za-z0-9~_-][A-Za-z0-9._~-]*"),
          "pypi": re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?"),
          "crates": re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}")}
_VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9.+!_-]*")
_HASHES = ("sha512", "sha384", "sha256")  # the strongest first; not npm's old sha1, which two archives can be made to share


@dataclass(frozen=True)
class File:
    """One file of a release."""

    name: str
    url: str
    hashes: frozenset[str] = frozenset()
    size: int | None = None


@dataclass(frozen=True)
class Release:
    """One release, as its registry describes it."""

    ecosystem: str
    name: str
    version: str
    files: tuple[File, ...]
    record: dict[str, Any] = field(default_factory=dict, compare=False)


@dataclass(frozen=True)
class Provenance:
    """Where a file's publisher says it was built from. Nobody checked its signature."""

    repository: str
    commit: str


def matches(data: bytes, hashes: Iterable[str]) -> bool:
    """Whether bytes have one of these hashes, written `sha256:HEX` or `sha512-BASE64`.
    Of several kinds the strongest decides alone, as for npm. A hash of a kind too weak
    to trust, or not known, is none."""
    given = list(hashes)
    for kind in _HASHES:
        ones = [one for one in given if one.startswith((f"{kind}:", f"{kind}-"))]
        if ones:
            found = hashlib.new(kind, data)
            written = {f"{kind}:{found.hexdigest()}", f"{kind}-{base64.b64encode(found.digest()).decode()}"}
            return any((one.lower() if one[len(kind)] == ":" else one) in written for one in ones)
    return False


def _checked(ecosystem: str, url: str, data: bytes, hashes: Iterable[str]) -> bytes:
    if not matches(data, hashes):
        raise Refused(PLUGINS[ecosystem], "archive", f"{url} has none of the hashes given")
    return data


def _pypi_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _pypi_version(version: str) -> str:
    """A Python version in one spelling: 1.16 is 1.16.0, and 1.0-beta.2 is 1.0b2."""
    said = version.lower().removeprefix("v").replace("_", ".").replace("-", ".")
    number, rest = re.match(r"((?:\d+!)?\d+(?:\.\d+)*)(.*)", said, re.S).groups() if said[:1].isdigit() else ("", said)
    for word, one in (("alpha", "a"), ("beta", "b"), ("preview", "rc"), ("pre", "rc"), ("rev", "post")):
        rest = rest.replace(word, one)
    rest = re.sub(r"^\.?c(?=\W|\d|$)", "rc", rest)
    rest = re.sub(r"\.?(a|b|rc|post|dev)\.?(\d*)", lambda found: f".{found[1]}{found[2] or 0}", rest)
    return re.sub(r"(\.0)+$", "", number) + rest


class Registries:
    def __init__(self, caller: Caller, *, user_agent: str = USER_AGENT):
        self.caller = caller
        self.user_agent = user_agent

    def release(self, ecosystem: str, name: str, version: str) -> Release | None:
        """One release, or None where the registry has no such package or version."""
        if not _NAMES[ecosystem].fullmatch(name) or not _VERSION.fullmatch(version):
            raise ValueError(f"{name!r} {version!r} is not a release's name and version on {ecosystem}")
        # PyPI redirects from any other spelling of a name.
        at = quote(_pypi_name(name) if ecosystem == "pypi" else name, safe="@"), quote(version, safe="")
        url = {"npm": f"https://registry.npmjs.org/{at[0]}/{at[1]}",
               "pypi": f"https://pypi.org/pypi/{at[0]}/{at[1]}/json",
               "crates": f"https://crates.io/api/v1/crates/{at[0]}/{at[1]}"}[ecosystem]
        response = self._get(ecosystem, "release", url, "application/json")
        if response.status == 404:
            return None
        plugin = PLUGINS[ecosystem]
        if not response.ok:
            raise Refused(plugin, "release", f"it answered {response.status} for {name} {version}")
        try:
            record = response.json()
            own_name, own_version, files = _READ[ecosystem](record)
        except (ValueError, KeyError, TypeError, AttributeError, IndexError, RecursionError) as unlike:
            raise Refused(plugin, "release", f"its answer for {name} {version} is no release: {type(unlike).__name__}") from unlike
        if _spelled(ecosystem, own_name, own_version) != _spelled(ecosystem, name, version):
            raise Refused(plugin, "release", f"asked for {name} {version}, it answered with {own_name} {own_version}")
        return Release(ecosystem, own_name, own_version, files, record)

    def archive(self, ecosystem: str, url: str, hashes: Iterable[str], limit: int | None = None) -> bytes:
        """One file's bytes, from the registry's own host, when they have one of these hashes."""
        at = urlsplit(url)
        if (at.scheme, at.netloc) != ("https", HOSTS[ecosystem]) or re.search(r"[\x00-\x20\x7f]", url):
            raise ValueError(f"{url!r} is not on {HOSTS[ecosystem]}")
        response = self._get(ecosystem, "archive", url, "*/*", limit)
        if not response.ok:
            raise Refused(PLUGINS[ecosystem], "archive", f"{url} is {response.error}" if response.error
                          else f"it answered {response.status} for {url}")
        return _checked(ecosystem, url, response.body, hashes)

    def provenance(self, release: Release, file: File, archive: bytes) -> Provenance | None:
        """Where the publisher says a file came from, or None when the registry has nothing of it."""
        name, version = quote(release.name, safe="@/"), quote(release.version, safe="")
        if release.ecosystem == "npm":
            url = f"https://registry.npmjs.org/-/npm/v1/attestations/{name}@{version}"
        elif release.ecosystem == "pypi":
            url = f"https://pypi.org/integrity/{_pypi_name(name)}/{version}/{quote(file.name, safe='')}/provenance"
        else:
            return None
        response = self._get(release.ecosystem, "provenance", url, "application/json", 5_000_000)
        if response.status == 404:
            return None
        plugin, what = PLUGINS[release.ecosystem], f"{release.name} {release.version}"
        if not response.ok:
            raise Refused(plugin, "provenance", f"{response.error or f'it answered {response.status}'} for {what}")
        try:
            return _PROVENANCE[release.ecosystem](response.json(), archive)
        except (ValueError, KeyError, TypeError, AttributeError, IndexError, RecursionError) as unlike:
            raise Refused(plugin, "provenance", f"its answer for {what} is no provenance: {type(unlike).__name__}") from unlike

    def _get(self, ecosystem: str, operation: str, url: str, accept: str, limit: int | None = None) -> Any:
        return self.caller.call(PLUGINS[ecosystem], operation, Request(
            "GET", url, {"User-Agent": self.user_agent, "Accept": accept}, limit=limit, redirects=False))

    def check(self) -> Check:
        """There is no account or token: the operations work wherever the network
        reaches the registries."""
        return Check(PLUGINS["npm"], True)


def _spelled(ecosystem: str, name: str, version: str) -> tuple[str, str]:
    """A release's name and version in the one spelling its registry tells apart."""
    if ecosystem == "pypi":
        return _pypi_name(name), _pypi_version(version)
    return (name.replace("-", "_").lower() if ecosystem == "crates" else name), version


def _npm(record: dict[str, Any]) -> tuple[str, str, tuple[File, ...]]:
    given = record["dist"]
    file = File(given["tarball"].rsplit("/", 1)[1], given["tarball"], frozenset(str(given.get("integrity") or "").split()))
    return record["name"], record["version"], (file,)


def _pypi(record: dict[str, Any]) -> tuple[str, str, tuple[File, ...]]:
    return record["info"]["name"], record["info"]["version"], tuple(
        File(one["filename"], one["url"], frozenset({f"sha256:{one['digests']['sha256']}"}), one.get("size"))
        for one in record["urls"])


def _crates(record: dict[str, Any]) -> tuple[str, str, tuple[File, ...]]:
    given = record["version"]
    name, version = given["crate"], given["num"]  # its own spelling, which the address needs
    file = f"{name}-{version}.crate"
    return name, version, (File(file, f"https://{HOSTS['crates']}/crates/{quote(name)}/{quote(file)}",
                                frozenset({f"sha256:{given['checksum']}"}), given.get("crate_size")),)


_READ = {"npm": _npm, "pypi": _pypi, "crates": _crates}


def _about(statement: dict[str, Any], archive: bytes) -> dict[str, Any]:
    """An in-toto statement, when the bytes are its subject."""
    said = {kind: digest for one in statement["subject"] for kind, digest in one["digest"].items()}
    if not any(said.get(kind) == hashlib.new(kind, archive).hexdigest() for kind in ("sha512", "sha256")):
        raise ValueError("it is about other bytes")
    return statement


def _built_from(used: Iterable[dict[str, Any]]) -> Provenance | None:
    """The first repository among what a build used, by a commit."""
    for one in used:
        uri, digest = one.get("uri", ""), one.get("digest", {})
        commit = digest.get("gitCommit") or digest.get("sha1")
        if uri.startswith("git+https://") and commit:
            return _from(uri.removeprefix("git+").partition("@")[0], commit)
    return None


def _from(repository: str, commit: str) -> Provenance:
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("it names no commit")
    return Provenance(repository.removesuffix(".git"), commit)


def _npm_provenance(answer: dict[str, Any], archive: bytes) -> Provenance | None:
    for one in answer["attestations"]:
        if one["predicateType"].startswith("https://slsa.dev/provenance/"):
            said = _about(json.loads(base64.b64decode(one["bundle"]["dsseEnvelope"]["payload"])), archive)["predicate"]
            return _built_from(said["buildDefinition"]["resolvedDependencies"] if "buildDefinition" in said else said["materials"])
    return None


# What Fulcio writes in a certificate of the job it is for: the source's address, and its commit.
_REPOSITORY, _COMMIT = "1.3.6.1.4.1.57264.1.12", "1.3.6.1.4.1.57264.1.13"


def _pypi_provenance(answer: dict[str, Any], archive: bytes) -> Provenance | None:
    try:
        from cryptography import x509
    except ImportError as missing:
        raise Refused(PLUGINS["pypi"], "provenance", "no cryptography to read its certificate with: install pubint[evidence]") from missing
    for bundle in answer["attestation_bundles"]:
        for one in bundle["attestations"]:
            _about(json.loads(base64.b64decode(one["envelope"]["statement"])), archive)
            certificate = x509.load_der_x509_certificate(base64.b64decode(one["verification_material"]["certificate"]))
            said = {each.oid.dotted_string: each.value.value for each in certificate.extensions
                    if each.oid.dotted_string in (_REPOSITORY, _COMMIT)}
            if len(said) == 2:
                return _from(_utf8(said[_REPOSITORY]), _utf8(said[_COMMIT]))
    return None


def _utf8(der: bytes) -> str:
    """A DER UTF8String shorter than 128 bytes, or 256."""
    start = 3 if der[1] == 0x81 else 2
    if der[0] != 0x0C or der[start - 1] != len(der) - start:
        raise ValueError("no string")
    return der[start:].decode()


_PROVENANCE = {"npm": _npm_provenance, "pypi": _pypi_provenance}


@dataclass
class FakeRegistries:
    """A stand-in for a program's tests: the releases there are, the archives by
    address, and what the publisher says of each, by address too."""

    releases: list[Release] = field(default_factory=list)
    archives: dict[str, bytes] = field(default_factory=dict)
    provenances: dict[str, Provenance] = field(default_factory=dict)

    def release(self, ecosystem: str, name: str, version: str) -> Release | None:
        asked = _spelled(ecosystem, name, version)
        return next((one for one in self.releases
                     if one.ecosystem == ecosystem and _spelled(ecosystem, one.name, one.version) == asked), None)

    def archive(self, ecosystem: str, url: str, hashes: Iterable[str], limit: int | None = None) -> bytes:
        if url not in self.archives:
            raise Refused(PLUGINS[ecosystem], "archive", f"it answered 404 for {url}")
        if limit is not None and len(self.archives[url]) > limit:
            raise Refused(PLUGINS[ecosystem], "archive", f"{url} is larger than {limit} bytes")
        return _checked(ecosystem, url, self.archives[url], hashes)

    def provenance(self, release: Release, file: File, archive: bytes) -> Provenance | None:
        return self.provenances.get(file.url)

    def check(self) -> Check:
        return Check(PLUGINS["npm"], True)
