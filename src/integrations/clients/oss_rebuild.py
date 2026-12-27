"""google.oss-rebuild's `statement`: whether Google's OSS Rebuild built a release from
its source again and got the same archive.

    from integrations.clients.oss_rebuild import OssRebuild

    rebuilt = OssRebuild(caller).of("npm", "semver", "7.8.5", "semver-7.8.5.tgz", archive_bytes)
    rebuilt.repository, rebuilt.commit         # what it was built from; None: no such statement
    rebuilt.covers("package/index.js")         # False for a file its definition set aside

A statement is a public file, one for each archive, and holds two in-toto statements,
each signed with OSS Rebuild's published key. `ArtifactEquivalence` says that our archive
equals a rebuilt one once what builds never repeat (times, orders) is set aside, and
names no source. `Rebuild` says what the rebuilt one was built from. They are joined by
the rebuilt archive's digest. One that isn't about these bytes and this release, or
isn't signed with the key, raises `Refused`. So does no Python package `cryptography`
(`pubint[evidence]`).

It is OSS Rebuild's word about how an archive was made, never that the source is good.
No answer, a 429 or a 5xx, after every try, raises `Unavailable`.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote

from ..calls import Caller, Refused, Request
from .crates_io import USER_AGENT
from .registries import _pypi_name

PLUGIN = "google.oss-rebuild"
BUCKET = "https://storage.googleapis.com/google-rebuild-attestations"
ECOSYSTEMS = {"npm": "npm", "pypi": "pypi", "crates": "cratesio"}
# In its cmd/oss-rebuild/verify.go; projects/oss-rebuild/…/signing-key/cryptoKeyVersions/1.
KEY = """-----BEGIN PUBLIC KEY-----
MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEXkyL5IFxz/Hg6DwUy0HBumXcMxt9
nQSECAK6r262hPwIzjd6LpE7IPlUbwgheE87vU8EUE9tsS02MShFZGo1gg==
-----END PUBLIC KEY-----
"""
MOST_BYTES = 5_000_000
_SAME = "https://docs.oss-rebuild.dev/builds/ArtifactEquivalence@v0.1"
_BUILT = "https://docs.oss-rebuild.dev/builds/Rebuild@v0.1"
# What OSS Rebuild sets aside in every package: a wheel's list of its own files and its bills
# of materials, and the commit in a crate.
ALWAYS = ("**/*.dist-info/RECORD", "**/*.dist-info/sboms/**", "**/.cargo_vcs_info.json")
_COMMIT = re.compile(r"[0-9a-f]{40}")


@dataclass(frozen=True)
class Rebuilt:
    """What a release's archive was built from again."""

    repository: str
    commit: str
    # The files, as patterns, that were taken out or rewritten before the two were
    # compared, always or by this build's definition: of these the statement says nothing.
    set_aside: tuple[str, ...] = field(default=())

    def covers(self, path: str) -> bool:
        return not any(_pattern(one).fullmatch(path) for one in self.set_aside)


def _pattern(glob: str) -> re.Pattern:
    """A path pattern as OSS Rebuild reads it. One with a sign not read here is any path."""
    if re.search(r"[\[\]{}\\]", glob):
        return re.compile(r".*", re.S)
    parts = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}
    return re.compile("".join(parts.get(one) or re.escape(one) for one in re.findall(r"\*\*/|\*\*|\*|\?|[^*?]+", glob)), re.S)


class OssRebuild:
    def __init__(self, caller: Caller, *, key: str = KEY, user_agent: str = USER_AGENT):
        self.caller, self.key, self.user_agent = caller, key, user_agent

    def of(self, ecosystem: str, name: str, version: str, file: str, archive: bytes) -> Rebuilt | None:
        """What the archive was built from again, or None when OSS Rebuild has no statement of it."""
        if ecosystem not in ECOSYSTEMS:
            raise ValueError(f"{ecosystem!r} is none of {', '.join(ECOSYSTEMS)}")
        if ecosystem == "pypi":  # filed under PyPI's one spelling of a name
            name = _pypi_name(name)
        where = [ECOSYSTEMS[ecosystem], *name.split("/"), version, file]
        if any(one in ("", ".", "..") for one in where):
            raise ValueError(f"no release has the name {name!r}, version {version!r} and file {file!r}")
        response = self.caller.call(PLUGIN, "statement", Request(
            "GET", f"{BUCKET}/{'/'.join(quote(one, safe='@') for one in where)}/rebuild.intoto.jsonl",
            {"User-Agent": self.user_agent}, limit=MOST_BYTES, redirects=False))
        if response.status == 404:
            return None
        if not response.ok:
            raise self._refused(response.error or f"it answered {response.status} for {name} {version}")
        said = [self._signed(line) for line in response.body.splitlines() if line.strip()]
        try:
            return self._joined(said, (ECOSYSTEMS[ecosystem], name, version, file), hashlib.sha256(archive).hexdigest())
        except (KeyError, IndexError, TypeError, AttributeError, ValueError, RecursionError) as unlike:
            raise self._refused(f"its statement of {name} {version} can't be read: {type(unlike).__name__}") from unlike

    def _refused(self, why: str) -> Refused:
        return Refused(PLUGIN, "statement", why)

    def _signed(self, line: bytes) -> dict[str, Any]:
        """A DSSE envelope's statement, when the key signed it."""
        try:
            from cryptography.exceptions import InvalidSignature
            from cryptography.hazmat.primitives import hashes, serialization
            from cryptography.hazmat.primitives.asymmetric import ec
        except ImportError as missing:
            raise self._refused("no cryptography to check its signature with: install pubint[evidence]") from missing
        key: Any = serialization.load_pem_public_key(self.key.encode())
        try:
            envelope = json.loads(line)
            kind, payload = envelope["payloadType"].encode(), base64.b64decode(envelope["payload"], validate=True)
            signed = b"DSSEv1 %d %b %d %b" % (len(kind), kind, len(payload), payload)
            for one in envelope["signatures"]:
                try:
                    key.verify(base64.b64decode(one["sig"], validate=True), signed, ec.ECDSA(hashes.SHA256()))
                    return json.loads(payload)["predicate"] | {"subject": json.loads(payload)["subject"]}
                except InvalidSignature:
                    continue
        except (KeyError, TypeError, AttributeError, ValueError, RecursionError) as unlike:
            raise self._refused(f"its statement is no signed envelope: {type(unlike).__name__}") from unlike
        raise self._refused("its statement isn't signed with OSS Rebuild's key")

    def _joined(self, said: list[dict[str, Any]], release: tuple[str, ...], digest: str) -> Rebuilt:
        by_kind: dict[str, list[dict]] = {}
        for one in said:
            by_kind.setdefault(one["buildDefinition"]["buildType"], []).append(one)
        for same in by_kind.get(_SAME, []):
            if [one["digest"]["sha256"] for one in same["subject"]] != [digest]:
                continue
            rebuilt = same["buildDefinition"]["externalParameters"]["candidate"]
            made = [one["digest"]["sha256"] for one in same["buildDefinition"]["resolvedDependencies"] if one["name"] == rebuilt]
            for built in by_kind.get(_BUILT, []):
                asked = built["buildDefinition"]["externalParameters"]
                if [one["digest"]["sha256"] for one in built["subject"]] == made \
                        and tuple(asked[key] for key in ("ecosystem", "package", "version", "artifact")) == release:
                    return self._source(built["buildDefinition"]["resolvedDependencies"])
        raise self._refused(f"its statement is not about these bytes of {release[1]} {release[2]}")

    def _source(self, used: list[dict[str, Any]]) -> Rebuilt:
        """The first repository named; any after it are its submodules."""
        source = next((one for one in used if one.get("name", "").startswith("git+")), {})
        commit = next((one for one in source.get("digest", {}).values() if _COMMIT.fullmatch(one)), None)
        if commit is None:
            raise self._refused("its statement names no repository and commit")
        aside = list(ALWAYS)
        for one in used:
            if "content" in one:  # a definition a person wrote, as JSON
                aside += _set_aside(json.loads(base64.b64decode(one["content"])))
        return Rebuilt(source["name"].removeprefix("git+"), commit, tuple(aside))


def _set_aside(definition: dict[str, Any]) -> list[str]:
    """The paths of a build definition's own normalising. Any that isn't read here is of every path."""
    paths: list[str] = []
    for one in definition.get("custom_stabilizers") or []:
        ways = [{key.lower(): each for key, each in way.items()}.get("paths") for way in _within(one) if isinstance(way, dict)]
        found = [path for way in ways if isinstance(way, list) for path in way if isinstance(path, str)]
        paths += found or ["**"]
    return paths


def _within(value: Any) -> list[Any]:
    return [value, *(each for one in value.values() for each in _within(one))] if isinstance(value, dict) else [value]


@dataclass
class FakeOssRebuild:
    """A stand-in for a program's tests: what it has rebuilt, by archive file name."""

    statements: dict[str, Rebuilt] = field(default_factory=dict)

    def of(self, ecosystem: str, name: str, version: str, file: str, archive: bytes) -> Rebuilt | None:
        return self.statements.get(file)
