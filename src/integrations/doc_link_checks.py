"""`integrations doc-link-checks FACTS`: a content repository's nightly link checks, from the
facts pubdoc wrote (`pubdoc review --only links --json FACTS`, one JSON object a line), as one
file in storage's doc-link-checks buffer, which the ingest pod loads into BigQuery's
platform.doc_link_checks for observability's link_dead and links_unchecked rules.

    integrations doc-link-checks "$FACTS" --repository "$GITHUB_REPOSITORY" \\
        --run-url "$GITHUB_SERVER_URL/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID"

One row per fact: when it was found (its `at`), the repository, the doc, the checker and its
version, its status as the checker gave it (`unchecked` among them, where no home node was there
to try its links through), whether the run let it block nothing (`advisory`), its findings and
notes, each a line, the pubdoc that wrote it, and the run. It writes with the job's own GitHub
OIDC token (the job needs `id-token: write`), for the audience that is storage's host name; the
tenant takes it from the repository's ci.yml on main. `--out FILE` writes the file there instead.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlsplit

from .avrofile import encode_doc_link_checks
from .calls import Caller, IntegrationError, Request
from .clients.storage import Storage

FOLDER = "inbox/doc-link-checks/"
TENANT = "doc-link-checks"
URL = "https://storage.sustenaut.eu"
OIDC = "github.actions-oidc"


class NotFacts(ValueError):
    """A line that is not one of pubdoc's facts."""


def _lines(value) -> str:
    return "\n".join(str(v) for v in value) if isinstance(value, list) else str(value or "")


def rows(text: str, repository: str, run_url: str, now: datetime) -> list[dict]:
    """The rows of pubdoc's facts: one a line, blank lines skipped."""
    out = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            fact = json.loads(line)
        except ValueError:
            raise NotFacts(f"line {number} is not JSON") from None
        if not isinstance(fact, dict) or not all(isinstance(fact.get(k), str) and fact[k] for k in ("doc", "checker", "status")):
            raise NotFacts(f"line {number} is not a fact of pubdoc's: it needs doc, checker and status")
        try:
            at = datetime.fromisoformat(str(fact["at"]).replace("Z", "+00:00")) if fact.get("at") else now
        except ValueError:
            raise NotFacts(f"line {number}'s at is not a time") from None
        out.append({"observed_at": at.astimezone(timezone.utc), "repository": repository, "doc": fact["doc"],
                    "checker": fact["checker"], "version": str(fact.get("version") or ""), "status": fact["status"],
                    "advisory": fact.get("advisory") is True, "findings": _lines(fact.get("findings")),
                    "notes": _lines(fact.get("notes")), "pubdoc": str(fact.get("pubdoc") or ""), "run_url": run_url})
    return out


def place(now: datetime, data: bytes) -> str:
    """Where the file goes in the tenant's buffer, one a run."""
    return f"{FOLDER}{now:%Y-%m-%d}/{now:%H%M%S}-nightly-{hashlib.sha256(data).hexdigest()[:16]}.avro"


def oidc_token(caller: Caller, audience: str) -> str:
    """The GitHub Actions job's OIDC token for `audience`."""
    url, bearer = os.environ.get("ACTIONS_ID_TOKEN_REQUEST_URL"), os.environ.get("ACTIONS_ID_TOKEN_REQUEST_TOKEN")
    if not url or not bearer:
        raise IntegrationError(OIDC, "identity", "no OIDC token: run in a GitHub Actions job with id-token: write")
    answer = caller.call(OIDC, "identity", Request(
        "GET", f"{url}{'&' if '?' in url else '?'}audience={quote(audience, safe='')}",
        {"Authorization": f"Bearer {bearer}", "Accept": "application/json"}))
    value = (answer.json() or {}).get("value") if answer.ok else None
    if not isinstance(value, str) or not value:
        raise IntegrationError(OIDC, "identity", f"GitHub gave no OIDC token (HTTP {answer.status})")
    return value


def allowed_roots() -> list[Path]:
    """Where the facts may be read from and the file written to: the working directory, the
    job's temporary directory (RUNNER_TEMP) and the system's."""
    roots = [Path.cwd(), Path(tempfile.gettempdir())]
    if os.environ.get("RUNNER_TEMP"):
        roots.append(Path(os.environ["RUNNER_TEMP"]))
    return [r.resolve() for r in roots]


def confined(path: Path, roots: list[Path]) -> Path:
    """`path`, resolved (links followed), when it lies under one of `roots`; NotFacts otherwise."""
    resolved = Path(path).resolve()
    if not any(resolved == root or resolved.is_relative_to(root) for root in roots):
        raise NotFacts(f"{path} is not under the working directory or a temporary directory")
    return resolved


def run(caller: Caller, facts: Path, repository: str, run_url: str, *, url: str = URL, tenant: str = TENANT,
        out: Path | None = None, now: datetime | None = None) -> int:
    now = (now or datetime.now(timezone.utc)).replace(microsecond=0)
    roots = allowed_roots()
    try:
        source = confined(facts, roots)
        target = confined(out, roots) if out is not None else None
        found = rows(source.read_text(encoding="utf-8"), repository, run_url, now)
    except (OSError, NotFacts) as e:
        print(f"integrations: {facts}: {e}", file=sys.stderr)
        return 2
    data = encode_doc_link_checks(found)
    if target is not None:
        target.write_bytes(data)
    else:
        try:
            storage = Storage(caller, tenant, base_url=url, token=lambda: oidc_token(caller, urlsplit(url).hostname))
            storage.put_buffer(place(now, data), data)
        except IntegrationError as e:
            print(f"integrations: {e}", file=sys.stderr)
            return 1
    unchecked = sum(r["status"] == "unchecked" for r in found)
    failed = sum(r["status"] == "failed" for r in found)
    print(f"{len(found)} doc link checks written, {failed} failed, {unchecked} unchecked")
    return 0
