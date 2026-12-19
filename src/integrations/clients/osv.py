"""osv.audit's `query` and `advisory`: the advisories OSV knows for locked
package versions, for the fleet nightly's floor proposals. OSV's API is
public: nothing is sent but the packages asked about and a User-Agent, no
token.

    from integrations.clients.osv import Osv

    osv = Osv(caller)
    found = osv.advisories([("npm", "minimatch", "11.0.8"), ("pypi", "urllib3", "2.5.0")])
    [a.entry() for a in found if not a.withdrawn]   # pubfleet `floors --propose` input entries
    osv.withdrawn(["GHSA-3924-r96c-gp9w"])          # {id: when} for those OSV withdrew

A package is (ecosystem, name, version) with the fleet's ecosystem names:
`npm`, `crates`, `pypi`. `advisories` asks OSV's `querybatch` which
advisories affect each version, then reads each advisory once. It returns
one `Advisory` per advisory and package it affects among those asked about,
with the package's affected ranges from every `affected` entry that names it (`introduced` with `fixed` or
`last_affected`; an open range has `introduced` alone) and its `source`:

- `ghsa-reviewed`: a GitHub advisory GitHub has reviewed;
- `rustsec`: a RustSec advisory;
- `pysec`: a PyPA advisory;
- `other`: anything else (an unreviewed GHSA, a distribution's record ...).

Only the first three may propose a floor (David, 2026-12-15); the client
reports every source and leaves that rule to its caller. An advisory its
database withdrew keeps OSV's `withdrawn` time on `Advisory.withdrawn`; it
must propose nothing, and `withdrawn(ids)` says which of the advisories a
floor names were withdrawn since. `Advisory.fixed` is true for a range that
ends at `last_affected` too; only a `fixed` event names a version to raise to. No answer, a 429
or a 5xx, after every try, raises `Unavailable`; any other answer that is
not what OSV documents raises `Refused`.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from ..calls import Caller, Check, Refused, Request

PLUGIN = "osv.audit"
API = "https://api.osv.dev/v1"
USER_AGENT = "integrations (https://github.com/Sustenaut/integrations)"
# The fleet's ecosystem names and OSV's.
ECOSYSTEMS = {"npm": "npm", "crates": "crates.io", "pypi": "PyPI"}
FLEET = {osv: fleet for fleet, osv in ECOSYSTEMS.items()}
# OSV ids: a prefix, a dash, then letters, digits, dashes and dots.
ID = re.compile(r"[A-Z][A-Za-z0-9]*-[A-Za-z0-9.:_-]+")
# OSV takes at most 1,000 queries in one batch.
BATCH = 1000
# Pages OSV may hand back for one query before the client stops asking.
PAGES = 20


@dataclass(frozen=True)
class Advisory:
    id: str
    ecosystem: str
    package: str
    affected: tuple[dict, ...]
    source: str
    aliases: tuple[str, ...] = ()
    # OSV's `withdrawn` time, when the advisory's database withdrew it.
    withdrawn: str = ""

    @property
    def fixed(self) -> bool:
        """Whether some affected range ends: a floor needs a version past it."""
        return any("fixed" in r or "last_affected" in r for r in self.affected)

    def entry(self) -> dict:
        """The advisory as an entry of pubfleet `floors --propose` input."""
        out = {"id": self.id, "ecosystem": self.ecosystem, "package": self.package,
               "affected": [dict(r) for r in self.affected], "source": self.source}
        if self.aliases:
            out["aliases"] = list(self.aliases)
        return out


def source(record: dict) -> str:
    vid = record.get("id", "")
    if vid.startswith("RUSTSEC-"):
        return "rustsec"
    if vid.startswith("PYSEC-"):
        return "pysec"
    if vid.startswith("GHSA-") and (record.get("database_specific") or {}).get("github_reviewed") is True:
        return "ghsa-reviewed"
    return "other"


def withdrawn_at(record: dict) -> str:
    when = record.get("withdrawn")
    if when is None:
        return ""
    if not isinstance(when, str) or not when:
        raise Refused(PLUGIN, "advisory", f"OSV's record for {record.get('id')} has withdrawn {when!r}")
    return when


def ranges(affected: dict) -> list[dict]:
    """A package's affected ranges, from OSV's ordered events. GIT ranges
    name commits, not versions, and are left out."""
    out = []
    for r in affected.get("ranges") or []:
        if r.get("type") not in ("SEMVER", "ECOSYSTEM"):
            continue
        start = None
        for event in r.get("events") or []:
            if "introduced" in event:
                if start is not None:
                    out.append({"introduced": start})
                start = event["introduced"]
            elif start is not None and ("fixed" in event or "last_affected" in event):
                end = "fixed" if "fixed" in event else "last_affected"
                out.append({"introduced": start, end: event[end]})
                start = None
        if start is not None:
            out.append({"introduced": start})
    return out


class Osv:
    def __init__(self, caller: Caller, *, user_agent: str = USER_AGENT):
        self.caller = caller
        self.headers = {"User-Agent": user_agent, "Accept": "application/json"}

    def advisories(self, packages: list[tuple[str, str, str]]) -> list[Advisory]:
        queries = []
        for ecosystem, name, version in packages:
            if ecosystem not in ECOSYSTEMS:
                raise ValueError(f"{ecosystem!r} is not one of {', '.join(ECOSYSTEMS)}")
            queries.append({"package": {"ecosystem": ECOSYSTEMS[ecosystem], "name": name}, "version": version})
        # Each advisory, with the packages whose own query OSV listed it for: an
        # advisory naming two packages asked about counts only where it hit.
        hits: dict[str, set[tuple[str, str]]] = {}
        for start in range(0, len(queries), BATCH):
            for query, vid in self._ids(queries[start:start + BATCH]):
                package = query["package"]
                hits.setdefault(vid, set()).add((package["ecosystem"], package["name"]))
        found = []
        for vid, asked in hits.items():
            record = self._record(vid)
            # OSV may list one package in several `affected` entries (GitHub's records give
            # each vulnerable range its own): their ranges are one advisory's.
            by_package: dict[tuple[str, str], list[dict]] = {}
            for affected in record.get("affected") or []:
                package = affected.get("package") or {}
                key = (package.get("ecosystem"), package.get("name"))
                if key in asked:
                    by_package.setdefault(key, []).extend(ranges(affected))
            for key, spans in by_package.items():
                found.append(Advisory(vid, FLEET[key[0]], key[1], tuple(spans), source(record),
                                      tuple(record.get("aliases") or ()), withdrawn_at(record)))
        return found

    def withdrawn(self, ids: list[str]) -> dict[str, str]:
        """Of these advisory ids, those OSV's records say were withdrawn,
        with when; each is read once through `advisory`."""
        out = {}
        for vid in dict.fromkeys(ids):
            if not ID.fullmatch(vid):
                raise ValueError(f"{vid!r} is not an OSV id")
            if when := withdrawn_at(self._record(vid)):
                out[vid] = when
        return out

    def _ids(self, queries: list[dict]) -> list[tuple[dict, str]]:
        """Each (query, advisory id) OSV listed, over every page."""
        ids, pending = [], list(queries)
        for _ in range(PAGES):
            if not pending:
                return ids
            results = self._batch(pending)
            if len(results) != len(pending):
                raise Refused(PLUGIN, "query", f"OSV answered {len(results)} results for {len(pending)} queries")
            again = []
            for query, result in zip(pending, results, strict=True):
                ids.extend((query, v["id"]) for v in (result or {}).get("vulns") or []
                           if ID.fullmatch(v.get("id", "")))
                if (result or {}).get("next_page_token"):
                    again.append({**query, "page_token": result["next_page_token"]})
            pending = again
        raise Refused(PLUGIN, "query", f"OSV still had pages after {PAGES}")

    def _batch(self, queries: list[dict]) -> list:
        body = json.dumps({"queries": queries}, separators=(",", ":")).encode()
        response = self.caller.call(PLUGIN, "query", Request(
            "POST", f"{API}/querybatch", {**self.headers, "Content-Type": "application/json"}, body,
            repeatable=True))
        if not response.ok:
            raise Refused(PLUGIN, "query", f"OSV answered {response.status} to querybatch")
        results = (response.json() or {}).get("results")
        if not isinstance(results, list):
            raise Refused(PLUGIN, "query", "OSV's querybatch answer has no results")
        return results

    def _record(self, vid: str) -> dict:
        response = self.caller.call(PLUGIN, "advisory", Request("GET", f"{API}/vulns/{vid}", dict(self.headers),
                                                                 repeatable=True))
        if not response.ok:
            raise Refused(PLUGIN, "advisory", f"OSV answered {response.status} for {vid}")
        record = response.json() or {}
        if record.get("id") != vid:
            raise Refused(PLUGIN, "advisory", f"OSV's record for {vid} names {record.get('id')!r}")
        return record

    def check(self) -> Check:
        """There is no account or token: the operations work wherever the
        network reaches api.osv.dev."""
        return Check(PLUGIN, True)


@dataclass
class FakeOsv:
    """A stand-in for a program's tests: `known` lists the advisories; each
    is returned when its package is asked about at a version inside one of
    its ranges (exact versions only: no ordering is applied)."""

    known: list[Advisory] = field(default_factory=list)
    affected_versions: dict[tuple[str, str], set[str]] = field(default_factory=dict)
    asked: list[tuple[str, str, str]] = field(default_factory=list)
    # Advisory id -> OSV's withdrawn time, for `withdrawn`.
    gone: dict[str, str] = field(default_factory=dict)

    def advisories(self, packages: list[tuple[str, str, str]]) -> list[Advisory]:
        self.asked.extend(packages)
        hit = {(e, n) for e, n, v in packages if v in self.affected_versions.get((e, n), set())}
        return [a for a in self.known if (a.ecosystem, a.package) in hit]

    def withdrawn(self, ids: list[str]) -> dict[str, str]:
        return {i: self.gone[i] for i in dict.fromkeys(ids) if i in self.gone}

    def check(self) -> Check:
        return Check(PLUGIN, True)
