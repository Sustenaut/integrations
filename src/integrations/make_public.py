"""`integrations make-public check|copy PLAN`: the storage half of publishing a signed record.

publet's `pub make-public --verify --json` checks a project's list of published records from
the checkout alone (each carried file against its name, each `published` annotation signed by
a listed publisher, the link rule against the list) and writes the plan this reads: the
schema `pub.make-public/1`, the public tenant, each listed record's files in the order the
copy writes them, and the links the list does not settle, with their addresses in the public
tenants to try.

    pub make-public --verify --json > plan.json
    integrations make-public check plan.json                      # CI on the pull request
    integrations make-public copy plan.json --private sources     # the copy workflow, at main

`check` looks each such link up in the public tenants, and fails on any it finds
in none (a file counts only if its bytes hash to its name). It never reads the private tenant. Storage takes no call without a token, so both ask with the
job's own GitHub OIDC token (the job needs `id-token: write`); a public tenant answers any.
`copy` checks the same, then copies each record's files from the private tenant (or the
checkout, for the files the pull request carries) to the public one, in order: content,
renders, keys, the record and its signatures, the published annotation last. A file already in
the public tenant is skipped, so a run can be repeated and a partial one finishes. It writes
with the job's own GitHub OIDC token (the job needs `id-token: write`): the public tenant's
write list and the private tenant's read list name the copy workflow at main alone.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

from .calls import Caller, IntegrationError
from .clients.storage import NotFound, Storage
from .doc_link_checks import NotFacts, allowed_roots, confined, oidc_token

URL = "https://storage.sustenaut.eu"
SCHEMA = "pub.make-public/1"


class NotPlan(ValueError):
    """A file that is not pub make-public's plan."""


def read_plan(path: Path) -> dict:
    try:
        plan = json.loads(confined(path, allowed_roots()).read_text(encoding="utf-8"))
    except NotFacts as e:
        raise NotPlan(str(e)) from None
    except (OSError, ValueError) as e:
        raise NotPlan(f"{path}: {e}") from None
    if not isinstance(plan, dict) or plan.get("schema") != SCHEMA:
        raise NotPlan(f"{path} is not pub make-public --verify --json's output ({SCHEMA})")
    if not isinstance(plan.get("public_tenant"), str) or not isinstance(plan.get("published"), list):
        raise NotPlan(f"{path} names no public tenant or no list")
    return plan


def _where(address: str, url: str) -> tuple[str, str, str, str]:
    """(storage's base URL, tenant, file id, file name) of `tenant/f/id/name` (on `url`) or of
    `https://host/tenant/f/id/name`."""
    if address.startswith("https://"):
        parts = urlsplit(address)
        base, path = f"{parts.scheme}://{parts.netloc}", parts.path.lstrip("/")
    else:
        base, path = url, address
    tenant, f, file_id, name = (path.split("/", 3) + ["", "", ""])[:4]
    if f != "f" or not tenant or not file_id or not name:
        raise NotPlan(f"{address} is not a file's address")
    return base, tenant, file_id, name


def _token(caller: Caller, url: str):
    """The job's OIDC token for storage at `url`, asked for on each call, as it expires."""
    host = urlsplit(url).hostname or ""
    return lambda: oidc_token(caller, host)


def _fetch(caller: Caller, base: str, tenant: str, file_id: str, name: str) -> bytes | None:
    """The file's bytes when it is there and hashes to its id; None when it is not there."""
    try:
        data = Storage(caller, tenant, base_url=base, token=_token(caller, base)).get_file(file_id, name)
    except NotFound:
        return None
    return data if hashlib.sha256(data).hexdigest() == file_id else None


def unsettled(caller: Caller, plan: dict, url: str) -> list[str]:
    """The links found in none of the public tenants their addresses name."""
    missing = []
    for lookup in plan.get("lookups", []):
        found = any(_fetch(caller, *_where(a, url)) is not None for a in lookup.get("addresses", []))
        if not found:
            missing.append(f"{lookup.get('cid')} (linked by {lookup.get('needed_by')})")
    return missing


def check(caller: Caller, plan_file: Path, *, url: str = URL) -> int:
    try:
        plan = read_plan(plan_file)
    except NotPlan as e:
        print(f"integrations: {e}", file=sys.stderr)
        return 2
    if not plan.get("ok"):
        for problem in plan.get("problems", []):
            print(f"problem  {problem}")
        print("integrations: pub make-public --verify found problems; nothing is looked up", file=sys.stderr)
        return 1
    try:
        missing = unsettled(caller, plan, url)
    except NotPlan as e:
        print(f"integrations: {e}", file=sys.stderr)
        return 2
    except IntegrationError as e:
        print(f"integrations: {e}", file=sys.stderr)
        return 1
    for m in missing:
        print(f"not published  {m}")
    print(f"{len(plan['published'])} record(s) listed; {len(plan.get('lookups', []))} link(s) looked up; "
          f"{len(missing)} not published")
    return 1 if missing else 0


def copy(caller: Caller, plan_file: Path, private: str, *, url: str = URL, root: Path | None = None) -> int:
    """Check the chain again, then copy what is not in the public tenant yet."""
    code = check(caller, plan_file, url=url)
    if code:
        print("integrations: the chain does not check; nothing is copied", file=sys.stderr)
        return code
    plan = read_plan(plan_file)
    root = root or Path.cwd()
    token = _token(caller, url)
    public = Storage(caller, plan["public_tenant"], base_url=url, token=token)
    source = Storage(caller, private, base_url=url, token=token)
    copied = skipped = 0
    try:
        for entry in plan["published"]:
            for f in entry["files"]:
                file_id, name = f["id"], f["name"]
                if _fetch(caller, url, plan["public_tenant"], file_id, name) is not None:
                    skipped += 1
                    continue
                data = _bytes(source, root, f)
                stored = public.upload_file(data, name=name, kept=True)
                if stored.get("id") != file_id:
                    raise IntegrationError("storage.api", "write", f"{name} was stored as {stored.get('id')}")
                copied += 1
                print(f"copied  {f['role']:<9}  {name}")
    except (IntegrationError, NotPlan, NotFacts, OSError) as e:
        print(f"integrations: {e}; run the copy again to finish it", file=sys.stderr)
        return 1
    print(f"{copied} file(s) copied to {plan['public_tenant']}, {skipped} already there")
    return 0


def _bytes(source: Storage, root: Path, f: dict) -> bytes:
    """A file's bytes: from the checkout where the pull request carried it, else from the
    private tenant, found under its hash; either must hash to its id."""
    if f.get("carried"):
        data = confined(root / f["carried"], [root.resolve()]).read_bytes()
    else:
        listed = source.list_files(prefix=f"f/{f['id']}/")
        if not listed:
            raise NotPlan(f"{f['cid']} ({f['role']}) is in neither the checkout nor the private tenant")
        data = source.get_file(f["id"], listed[0]["name"])
    if hashlib.sha256(data).hexdigest() != f["id"]:
        raise NotPlan(f"{f['cid']}'s bytes do not hash to its name")
    return data
