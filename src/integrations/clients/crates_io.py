"""crates-io.publish's `versions`: the newest release of a crate on crates.io,
read from its public API. Nothing is sent but the request and a User-Agent,
which crates.io asks every client for: no token.

    from integrations.clients.crates_io import CratesIo

    crates = CratesIo(caller)
    crates.latest("serde")          # "1.0.230", or None if there is no such crate

`latest` is the crate's newest stable release (`max_stable_version`), or its
newest release when it has only pre-releases. A crate crates.io does not
have is None. No answer, a 429 or a 5xx, after every try, raises
`Unavailable`, so a caller can tell "no such crate" from "could not ask";
any other answer that is not a crate raises `Refused`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..calls import Caller, Check, Refused, Request

PLUGIN = "crates-io.publish"
API = "https://crates.io/api/v1/crates"
USER_AGENT = "integrations (https://github.com/Sustenaut/integrations)"
# crates.io's own rule for a crate's name.
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}")


class CratesIo:
    def __init__(self, caller: Caller, *, user_agent: str = USER_AGENT):
        self.caller = caller
        self.headers = {"User-Agent": user_agent, "Accept": "application/json"}

    def latest(self, name: str) -> str | None:
        if not NAME.fullmatch(name):
            raise ValueError(f"{name!r} is not a crate name")
        response = self.caller.call(PLUGIN, "versions", Request("GET", f"{API}/{name}", dict(self.headers),
                                                                repeatable=True))
        if response.status == 404:
            return None
        if not response.ok:
            raise Refused(PLUGIN, "versions", f"crates.io answered {response.status} for {name}")
        crate = (response.json() or {}).get("crate") or {}
        return crate.get("max_stable_version") or crate.get("max_version") or None

    def check(self) -> Check:
        """There is no account or token: the operation works wherever the
        network reaches crates.io."""
        return Check(PLUGIN, True)


@dataclass
class FakeCratesIo:
    """A stand-in for a program's tests: `versions` maps a crate to its
    newest release; any other crate is not on crates.io."""

    versions: dict[str, str] = field(default_factory=dict)
    asked: list[str] = field(default_factory=list)

    def latest(self, name: str) -> str | None:
        self.asked.append(name)
        return self.versions.get(name)

    def check(self) -> Check:
        return Check(PLUGIN, True)
