"""npm.publish's, pypi.publish's and crates-io.publish's `release` and `archive`:
what a registry says of one release of a package, and its files.

    from integrations.clients.registries import Registries

    registries = Registries(caller)
    release = registries.release("npm", "left-pad", "1.3.0")    # or None: no such release
    release.record                                              # the registry's own JSON
    data = registries.archive("npm", release.files[0].url)

Ecosystems are named as OSV's client names them: `npm`, `pypi`, `crates`. Each file
has its name, its address, the hashes the registry gives (`sha512-…` for npm,
`sha256:…` for the others, as their lock files write them) and its size where the
registry says it. An archive is only read from its registry's own host. Its bytes
are returned as they came: whether they match a hash is the caller's to check, with
`File.matches`, against the lock's as well as the registry's.

Nothing is sent but the request and a User-Agent, which crates.io asks every client
for: no token. No answer, a 429 or a 5xx, after every try, raises `Unavailable`; any
other answer that is not a release or an archive raises `Refused`.
"""

from __future__ import annotations

import base64
import hashlib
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
_HASHES = ("sha512", "sha384", "sha256")  # not npm's old sha1, which two archives can be made to share


@dataclass(frozen=True)
class File:
    """One file of a release."""

    name: str
    url: str
    hashes: frozenset[str] = frozenset()
    size: int | None = None

    def matches(self, data: bytes) -> bool:
        return matches(data, self.hashes)


@dataclass(frozen=True)
class Release:
    """One release, as its registry describes it."""

    ecosystem: str
    name: str
    version: str
    files: tuple[File, ...]
    record: dict[str, Any] = field(default_factory=dict, compare=False)


def matches(data: bytes, hashes: Iterable[str]) -> bool:
    """Whether bytes have one of these hashes, written `sha256:HEX` or `sha512-BASE64`.
    A hash of a kind too weak to trust, or not known, is none."""
    for one in hashes:
        kind, mark, value = one[:6], one[6:7], one[7:]
        if kind in _HASHES:
            found = hashlib.new(kind, data)
            if (mark == ":" and value.lower() == found.hexdigest()) or (
                    mark == "-" and value == base64.b64encode(found.digest()).decode()):
                return True
    return False


class Registries:
    def __init__(self, caller: Caller, *, user_agent: str = USER_AGENT):
        self.caller = caller
        self.user_agent = user_agent

    def release(self, ecosystem: str, name: str, version: str) -> Release | None:
        """One release, or None where the registry has no such package or version."""
        if not _NAMES[ecosystem].fullmatch(name) or not _VERSION.fullmatch(version):
            raise ValueError(f"{name!r} {version!r} is not a release's name and version on {ecosystem}")
        at = quote(name, safe="@"), quote(version, safe="")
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
            return Release(ecosystem, name, version, _FILES[ecosystem](name, version, record), record)
        except (ValueError, KeyError, TypeError, AttributeError) as unlike:
            raise Refused(plugin, "release", f"its answer for {name} {version} is no release: {unlike!r}") from unlike

    def archive(self, ecosystem: str, url: str) -> bytes:
        """One file's bytes, from the registry's own host."""
        at = urlsplit(url)
        if (at.scheme, at.netloc) != ("https", HOSTS[ecosystem]):
            raise ValueError(f"{url!r} is not on {HOSTS[ecosystem]}")
        response = self._get(ecosystem, "archive", url, "*/*")
        if not response.ok:
            raise Refused(PLUGINS[ecosystem], "archive", f"it answered {response.status} for {url}")
        return response.body

    def _get(self, ecosystem: str, operation: str, url: str, accept: str) -> Any:
        return self.caller.call(PLUGINS[ecosystem], operation,
                                Request("GET", url, {"User-Agent": self.user_agent, "Accept": accept}))

    def check(self) -> Check:
        """There is no account or token: the operations work wherever the network
        reaches the registries."""
        return Check(PLUGINS["npm"], True)


def _npm(name: str, version: str, record: dict[str, Any]) -> tuple[File, ...]:
    given = record["dist"]
    return (File(given["tarball"].rsplit("/", 1)[1], given["tarball"], frozenset(str(given.get("integrity") or "").split())),)


def _pypi(name: str, version: str, record: dict[str, Any]) -> tuple[File, ...]:
    return tuple(File(one["filename"], one["url"], frozenset({f"sha256:{one['digests']['sha256']}"}), one.get("size"))
                 for one in record["urls"])


def _crates(name: str, version: str, record: dict[str, Any]) -> tuple[File, ...]:
    given = record["version"]
    file = f"{name}-{version}.crate"
    return (File(file, f"https://{HOSTS['crates']}/crates/{name}/{quote(file)}", frozenset({f"sha256:{given['checksum']}"}),
                 given.get("crate_size")),)


_FILES = {"npm": _npm, "pypi": _pypi, "crates": _crates}


@dataclass
class FakeRegistries:
    """A stand-in for a program's tests: the releases there are, and the archives by address."""

    releases: list[Release] = field(default_factory=list)
    archives: dict[str, bytes] = field(default_factory=dict)

    def release(self, ecosystem: str, name: str, version: str) -> Release | None:
        asked = (ecosystem, name, version)
        return next((one for one in self.releases if (one.ecosystem, one.name, one.version) == asked), None)

    def archive(self, ecosystem: str, url: str) -> bytes:
        if url not in self.archives:
            raise Refused(PLUGINS[ecosystem], "archive", f"it answered 404 for {url}")
        return self.archives[url]

    def check(self) -> Check:
        return Check(PLUGINS["npm"], True)
