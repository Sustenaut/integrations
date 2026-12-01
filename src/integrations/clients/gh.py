"""GitHub through gh, with the sign-in gh has: one call to its API, and setting a secret
or a variable. Each is a run of github.repo-ops' program through a `Caller`, so it is
recorded, replayed and tried again as its operation says. A value is always on standard
input, never an argument, and gh prints the same wherever it runs: no pager, no prompt,
no colour, no word of a new version."""

from __future__ import annotations

import json
import re
from typing import Any

from ..calls import Caller, ProgramResult, Refused

PLUGIN = "github.repo-ops"
ENV = {"GH_NO_UPDATE_NOTIFIER": "1", "GH_PROMPT_DISABLED": "1", "GH_PAGER": "cat", "NO_COLOR": "1", "TERM": "dumb"}
ACCEPT = "Accept: application/vnd.github+json"
KINDS = ("secret", "variable")


class GhRefused(Refused):
    """GitHub, or gh, said no: gh's message, then the reasons GitHub's answer gives.
    `status` is the HTTP status, None when gh named none."""

    def __init__(self, operation: str, asked: str, result: ProgramResult):
        said = result.error_text().strip() or f"gh exited {result.exit}"
        m = re.search(r"\(HTTP (\d+)\)", said)
        self.status = int(m.group(1)) if m else None
        super().__init__(PLUGIN, operation, "; ".join([f"{asked}: {said}", *_reasons(result)]))


def _reasons(result: ProgramResult) -> list[str]:
    try:
        errors = result.json().get("errors") or []
    except (ValueError, AttributeError):
        return []
    return [e if isinstance(e, str) else e.get("message") or json.dumps(e) for e in errors]


def gh_api(caller: Caller, method: str, path: str, body: Any = None) -> Any:
    """One GitHub API call through `gh api`: its JSON, or None when it is empty. Raises
    `GhRefused` when it is refused."""
    method = method.upper()
    argv = ["gh", "api", "-X", method, "-H", ACCEPT, path]
    if body is not None:
        argv += ["--input", "-"]
    operation = "settings-read" if method == "GET" else "settings-write"
    result = caller.run(PLUGIN, operation, argv, input=None if body is None else json.dumps(body), env=ENV)
    if not result.ok:
        raise GhRefused(operation, f"gh api -X {method} {path}", result)
    return result.json()


def gh_set(caller: Caller, kind: str, name: str, repo: str, value: str, env: str | None = None) -> str | None:
    """Set one secret or variable in `repo`, or in its environment `env`, the value on
    standard input; what gh said if it refused, else None."""
    if kind not in KINDS:
        raise ValueError(f"gh sets a secret or a variable, not {kind!r}")
    argv = ["gh", kind, "set", name, "-R", repo, *(["--env", env] if env else [])]
    result = caller.run(PLUGIN, "secret-set", argv, input=value, env=ENV, secret_input=kind == "secret")
    return None if result.ok else result.error_text().strip() or f"gh exited {result.exit}"
